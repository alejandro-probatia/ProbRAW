//! Resolve thread budgets from the original user input. Diagnostics and
//! policy generation never change the environment or activate a new profile.
use chrono::Utc;
use performance_rs::port::{MODE, environment, policy};
use qa_rs::port::{dump, dump_unicode, os_error, read_json};
use serde_json::{Value as V, json};
use std::{
    env,
    ffi::OsString,
    fs,
    path::{Component, Path, PathBuf},
};

const CONFIG: &str = "PROBRAW_PERFORMANCE_CONFIG";
const DISABLE: &str = "PROBRAW_DISABLE_PERFORMANCE_CONFIG";
const FORCE: &str = "PROBRAW_PERFORMANCE_FORCE";
const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

#[cfg(windows)]
fn hardware() -> Option<V> {
    // The extended RTL_OSVERSIONINFO structure is 284 bytes. The first
    // five words are size, major, minor, build and platform; the service
    // pack immediately follows the 128 UTF-16 characters of szCSDVersion.
    #[link(name = "ntdll")]
    unsafe extern "system" {
        fn RtlGetVersion(version: *mut u32) -> i32;
    }
    #[link(name = "kernel32")]
    unsafe extern "system" {
        safe fn GetActiveProcessorCount(group: u16) -> u32;
    }
    let mut version = [0_u32; 71];
    version[0] = std::mem::size_of_val(&version) as u32;
    // SAFETY: version has the documented size, alignment, and writable
    // lifetime for this call. The system function retains no pointers.
    if unsafe { RtlGetVersion(version.as_mut_ptr()) } != 0 || version[1] != 10 {
        return None;
    }
    let cpus = GetActiveProcessorCount(u16::MAX).max(1);
    let release = if version[3] >= 22000 { 11 } else { 10 };
    let platform = format!(
        "Windows-{release}-{}.{}.{}-SP{}",
        version[1], version[2], version[3], version[69] as u16
    );
    let machine = env::var("PROCESSOR_ARCHITEW6432")
        .or_else(|_| env::var("PROCESSOR_ARCHITECTURE"))
        .ok()?;
    let processor = env::var("PROCESSOR_IDENTIFIER").ok()?;
    Some(json!({
        "cpu_count":cpus,"affinity_count":cpus,"architecture":format!("{}bit",usize::BITS),
        "machine":machine,"processor":processor,"cpu_model":"",
        "total_memory_bytes":null,"available_memory_bytes":null,"platform":platform
    }))
}

#[cfg(all(target_os = "linux", target_env = "gnu"))]
fn hardware() -> Option<V> {
    unsafe extern "C" {
        safe fn gnu_get_libc_version() -> *const std::ffi::c_char;
    }
    // SAFETY: glibc returns a static, non-null, NUL-terminated version string.
    let libc = unsafe { std::ffi::CStr::from_ptr(gnu_get_libc_version()) }
        .to_str()
        .ok()?;
    let cpus = fs::read_to_string("/proc/stat")
        .ok()?
        .lines()
        .filter(|s| {
            s.strip_prefix("cpu")
                .is_some_and(|tail| tail.as_bytes().first().is_some_and(u8::is_ascii_digit))
        })
        .count()
        .max(1);
    let status = fs::read_to_string("/proc/self/status").ok()?;
    let allowed = status
        .lines()
        .find_map(|line| line.strip_prefix("Cpus_allowed_list:"))?;
    let mut affinity = 0usize;
    for range in allowed.trim().split(',') {
        let (a, b) = range.split_once('-').unwrap_or((range, range));
        affinity += b.parse::<usize>().ok()?.checked_sub(a.parse().ok()?)? + 1;
    }
    let memory = fs::read_to_string("/proc/meminfo").ok()?;
    let bytes = |name: &str| -> Option<u64> {
        let rest = memory.lines().find_map(|line| line.strip_prefix(name))?;
        rest.split_whitespace()
            .next()?
            .parse::<u64>()
            .ok()?
            .checked_mul(1024)
    };
    let cpuinfo = fs::read_to_string("/proc/cpuinfo").ok()?;
    let model = cpuinfo
        .lines()
        .find_map(|s| {
            let (k, v) = s.split_once(':')?;
            (matches!(k.trim().to_lowercase().as_str(), "model name" | "hardware")
                && !v.trim().is_empty())
            .then_some(v.trim())
        })
        .unwrap_or("");
    let kernel = fs::read_to_string("/proc/sys/kernel/osrelease").ok()?;
    let machine = env::consts::ARCH;
    let platform = format!("Linux-{}-{machine}-with-glibc{libc}", kernel.trim());
    Some(json!({
        "cpu_count":cpus,"affinity_count":affinity.max(1),"architecture":format!("{}bit",usize::BITS),
        "machine":machine,"processor":machine,"cpu_model":model,
        "total_memory_bytes":bytes("MemTotal:"),"available_memory_bytes":bytes("MemAvailable:"),
        "platform":platform
    }))
}

#[cfg(any(test, target_os = "macos"))]
mod darwin;

#[cfg(target_os = "macos")]
fn hardware() -> Option<V> {
    let sys = darwin::detect()?;
    Some(json!({
        "cpu_count":sys.cpus,"affinity_count":sys.cpus,"architecture":"64bit",
        "machine":sys.machine,"processor":sys.processor,"cpu_model":"",
        "total_memory_bytes":null,"available_memory_bytes":null,"platform":sys.platform
    }))
}

#[cfg(not(any(
    windows,
    target_os = "macos",
    all(target_os = "linux", target_env = "gnu")
)))]
fn hardware() -> Option<V> {
    None
}

pub(crate) fn cpu_count() -> usize {
    hardware()
        .and_then(|hw| hw["cpu_count"].as_u64())
        .and_then(|n| usize::try_from(n).ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(1, usize::from))
}

fn normalized(s: &str) -> PathBuf {
    let p: PathBuf = Path::new(s)
        .components()
        .filter(|c| *c != Component::CurDir)
        .collect();
    if p.as_os_str().is_empty() {
        ".".into()
    } else {
        p
    }
}

fn expand(p: &Path) -> Option<PathBuf> {
    if let Ok(tail) = p.strip_prefix("~") {
        return Some(env::home_dir()?.join(tail));
    }
    if p.to_str()?.starts_with('~') {
        return None;
    }
    Some(p.to_owned())
}

#[derive(Default)]
struct Options<'a> {
    mode: &'a str,
    out: Option<PathBuf>,
    path: Option<PathBuf>,
    system: bool,
    quiet: bool,
}

fn options(args: &[OsString]) -> Option<Options<'_>> {
    let mut opts = Options::default();
    let mut iter = args.iter();
    while let Some(arg) = iter.next() {
        let s = arg.to_str()?;
        if s == "--quiet" {
            opts.quiet = true;
            continue;
        }
        if s == "--write-system" {
            opts.system = true;
            continue;
        }
        let (name, value) = if let Some(pair) = s.split_once('=') {
            pair
        } else {
            let v = iter.next()?.to_str()?;
            if v.starts_with('-') && v != "-" {
                return None;
            }
            (s, v)
        };
        match name {
            "--mode" if matches!(value, "conservative" | "balanced" | "aggressive") => {
                opts.mode = value
            }
            "--out" => opts.out = (!value.is_empty()).then(|| normalized(value)),
            "--path" => opts.path = (!value.is_empty()).then(|| normalized(value)),
            _ => return None,
        }
    }
    Some(opts)
}

const THREADS: [(&str, &str); 4] = [
    ("PROBRAW_NATIVE_THREADS", "native_threads"),
    ("PROBRAW_OPENCV_THREADS", "opencv_threads"),
    ("PROBRAW_BLAS_THREADS", "blas_threads"),
    ("PROBRAW_BATCH_NATIVE_THREADS", "batch_native_threads"),
];

fn count(raw: &str) -> Option<i32> {
    let text = crate::usage::signed_integer(raw)?;
    Some(text.parse::<i32>().ok()?.max(1))
}

// A corrupt policy, like an obsolete one, must not disable native processing.
fn configured(path: &Path, defaults: &V) -> Option<V> {
    let file = read_json(path).ok()?;
    let version = &file["policy_version"];
    let values = &file["policy"];
    if !(version == 1 || version.as_str()?.trim() == "1")
        || file["hardware_signature"] != defaults["hardware_signature"]
        || !values.is_object()
    {
        return None;
    }
    let mode = values["mode"].as_str()?;
    if !matches!(mode, "balanced" | "conservative" | "aggressive") {
        return None;
    }
    let mut result = defaults.clone();
    result["mode"] = V::from(mode);
    // Trust the live affinity and memory, not the duplicated hardware fields.
    for key in THREADS
        .iter()
        .map(|&(_, key)| key)
        .chain(["interactive_worker_cap", "batch_worker_cap"])
    {
        let v = &values[key];
        let n = v
            .as_i64()
            .and_then(|n| i32::try_from(n).ok())
            .or_else(|| count(v.as_str()?))?;
        result[key] = V::from(n.max(1));
    }
    Some(result)
}

fn flag(name: &str) -> bool {
    matches!(
        env::var(name)
            .unwrap_or_default()
            .trim()
            .to_ascii_lowercase()
            .as_str(),
        "yes" | "on" | "1" | "true"
    )
}

fn save(path: &Path, body: String) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| os_error(parent, e))?;
    }
    fs::write(path, body).map_err(|e| os_error(path, e))
}

fn failure(msg: &str) -> Option<u8> {
    let value = serde_json::from_str::<V>(msg).unwrap_or_default();
    let reason = value["$error"]["message"].as_str().unwrap_or(msg);
    eprint!("ERROR: {reason}{EOL}");
    Some(2)
}

fn policy_environment() -> V {
    let mut input = json!({});
    for name in environment(&json!({}))
        .as_object()
        .unwrap()
        .keys()
        .map(String::as_str)
        .chain([MODE])
    {
        if let Ok(value) = env::var(name) {
            input[name] = V::from(value);
        }
    }
    input
}

struct Policies {
    recommended: V,
    active: V,
    loaded: bool,
    environment: V,
}

fn resolve(hw: &V, mode: &str, config: &Path, input: &V, disabled: bool, force: bool) -> Policies {
    // Never feed automatically populated variables back into policy(). Otherwise
    // --mode changes the label while retaining the process startup defaults.
    let mut explicit = json!({(MODE):input[MODE]});
    for (name, _) in THREADS {
        if let Some(n) = input[name].as_str().and_then(count) {
            explicit[name] = V::from(n.to_string());
        }
    }
    let defaults = policy(hw, "", &explicit);
    let recommended = if mode.is_empty() {
        defaults.clone()
    } else {
        policy(hw, mode, &explicit)
    };
    let stored = if !disabled && input[MODE].as_str().unwrap_or("").trim().is_empty() {
        configured(config, &defaults)
    } else {
        None
    };
    let loaded = stored.is_some();
    let mut active = stored.unwrap_or(defaults);
    if loaded && !force {
        for (name, key) in THREADS {
            if !explicit[name].is_null() {
                active[key] = recommended[key].clone();
            }
        }
    }
    let cpus = active["usable_cpus"].as_i64().unwrap_or(1);
    let per_worker = active["batch_native_threads"].as_i64().unwrap_or(1);
    let cap = active["batch_worker_cap"].as_i64().unwrap_or(1);
    active["batch_worker_cap"] = V::from(cap.min(cpus / per_worker).max(1));
    let mut variables = json!({});
    for (name, value) in environment(&active).as_object().unwrap() {
        let raw = input[name].as_str();
        if !disabled && (force || raw.is_none_or(|v| v.trim().is_empty())) {
            variables[name] = value.clone();
        } else if let Some(text) = raw {
            variables[name] = V::from(text);
        }
    }
    Policies {
        recommended,
        active,
        loaded,
        environment: variables,
    }
}

fn config_path(system: &Path) -> Option<PathBuf> {
    let raw = env::var(CONFIG).unwrap_or_default();
    if raw.trim().is_empty() {
        Some(system.to_owned())
    } else {
        expand(&normalized(raw.trim()))
    }
}

static CAPACITY: std::sync::OnceLock<(usize, usize)> = std::sync::OnceLock::new();

pub(crate) fn batch_capacity() -> (usize, usize) {
    CAPACITY.get().copied().unwrap_or_else(|| {
        let n = std::thread::available_parallelism().map_or(1, usize::from);
        (n, n)
    })
}

/// Called once by the CLI, before loading any native libraries or dispatching
/// jobs. The scheduler and the desktop diagnostic use the same active policy.
///
/// # Safety
/// The launcher must still be single-threaded, with no concurrent readers of
/// the process environment. Never invoke this from a library or worker.
pub(crate) unsafe fn initialize(command: &str) {
    if !matches!(
        command,
        "raw-info"
            | "develop"
            | "detect-chart"
            | "sample-chart"
            | "build-profile"
            | "export-cgats"
            | "build-develop-profile"
            | "batch-develop"
            | "validate-profile"
            | "auto-profile-batch"
            | "mtf-roi-worker"
    ) {
        return;
    }
    let Some(hw) = hardware() else { return };
    let system = normalized("/etc/probraw/performance.json");
    let config = config_path(&system).unwrap_or(system);
    let input = policy_environment();
    let disabled = flag(DISABLE);
    let force = flag(FORCE);
    let settings = resolve(&hw, "", &config, &input, disabled, force);
    let active = &settings.active;
    let _ = CAPACITY.set((
        active["usable_cpus"].as_u64().unwrap_or(1) as usize,
        active["batch_worker_cap"].as_u64().unwrap_or(1) as usize,
    ));
    if disabled {
        return;
    }
    // The desktop starts an individual develop process for each queue row.
    let batch =
        command == "batch-develop" || (command == "develop" && flag("PROBRAW_DESKTOP_BATCH"));
    for name in [
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ] {
        if !force && input[name].as_str().is_some_and(|v| !v.trim().is_empty()) {
            continue;
        }
        let value = if batch && name == "OMP_NUM_THREADS" {
            active["batch_native_threads"].to_string()
        } else {
            settings.environment[name].as_str().unwrap().to_owned()
        };
        // SAFETY: main has not dispatched any threads. Only fixed library
        // variable names and generated positive integers are written.
        unsafe { env::set_var(name, value) };
    }
    #[cfg(probraw_vision)]
    if matches!(
        command,
        "detect-chart"
            | "sample-chart"
            | "build-profile"
            | "auto-profile-batch"
            | "build-develop-profile"
            | "export-cgats"
    ) {
        let n = active["opencv_threads"].as_i64().unwrap_or(1);
        // SAFETY: called before the first OpenCV operation and worker launch.
        unsafe { crate::vision::set_threads(n as i32) };
    }
}

fn execute(opts: Options<'_>, system: &Path, hw: V, config: &Path) -> Option<u8> {
    let Policies {
        recommended,
        active,
        loaded,
        environment: active_env,
    } = resolve(
        &hw,
        opts.mode,
        config,
        &policy_environment(),
        flag(DISABLE),
        flag(FORCE),
    );
    let signature = &recommended["hardware_signature"];
    let target = opts
        .path
        .as_deref()
        .or_else(|| opts.system.then_some(system));
    // A report must not replace either the saved policy or the active
    // configuration being inspected. Resolve ~ as for the actual write.
    let destination = match target {
        Some(path) => Some(expand(path)?),
        None => None,
    };
    if let Some(out) = &opts.out {
        if let Err(msg) = crate::usage::check_outputs(&[config], std::slice::from_ref(out)) {
            return failure(&msg);
        }
        if let Some(path) = &destination
            && let Err(msg) = crate::usage::check_outputs(&[], &[path.clone(), out.clone()])
        {
            return failure(&msg);
        }
    }
    let result = if let Some(path) = target {
        let stamp = cgats_rs::port::utc_stamp(Utc::now().timestamp_micros()).ok()?;
        let mut report = json!({
            "schema":"probraw-performance-policy","policy_version":1,"generated_at":stamp,
            "managed_by":"probraw","hardware_signature":signature,"hardware":hw,
            "policy":recommended,"environment":environment(&recommended)
        });
        if let Err(msg) = save(destination.as_deref()?, dump_unicode(&report)) {
            return failure(&msg);
        }
        report["written_path"] = json!(path);
        report
    } else {
        json!({
            "hardware":hw,"hardware_signature":signature,"configured_policy_path":config,
            "configured_policy_loaded":loaded,"recommended_policy":recommended,
            "active_policy":active,"environment":active_env
        })
    };
    if let Some(path) = opts.out
        && let Err(msg) = save(&path, dump(&result))
    {
        return failure(&msg);
    }
    if target.is_none() || !opts.quiet {
        print!("{}{EOL}", dump_unicode(&result));
    }
    Some(0)
}

/// The caller supplies arguments following tune-performance.
pub fn run(args: &[OsString]) -> Option<u8> {
    let opts = options(args)?;
    let system = normalized("/etc/probraw/performance.json");
    let config = config_path(&system)?;
    execute(opts, &system, hardware()?, &config)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn isolated_system_destination_and_custom_output() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("system").join("performance.json");
        let out = dir.path().join("report.json");
        let opts = Options {
            mode: "balanced",
            system: true,
            quiet: true,
            out: Some(out.clone()),
            ..Default::default()
        };
        let hw = json!({"cpu_count":12,"affinity_count":12,"total_memory_bytes":32_u64<<30});
        assert_eq!(execute(opts, &path, hw.clone(), &path), Some(0));
        let file = read_json(&path).unwrap();
        let report = read_json(&out).unwrap();
        assert_eq!(report["written_path"], json!(path));
        assert!(file.get("written_path").is_none());
        assert_eq!(file["policy"], report["policy"]);
        let defaults = policy(&hw, "", &json!({}));
        assert_eq!(configured(&path, &defaults).unwrap(), file["policy"]);
        let changed = policy(&json!({"cpu_count":1}), "", &json!({}));
        assert!(configured(&path, &changed).is_none());
    }

    #[test]
    fn policy_and_report_must_be_distinct_before_saving() {
        let d = tempfile::tempdir().unwrap();
        let path = d.path().join("policy.json");
        let system = d.path().join("system.json");
        let alias = d.path().join("old.json");
        fs::write(&path, b"untouched").unwrap();
        fs::hard_link(&path, &alias).unwrap();
        for name in [&path, &alias, &d.path().join("new/../policy.json")] {
            let opts = Options {
                path: Some(path.clone()),
                out: Some(name.clone()),
                ..Default::default()
            };
            assert_eq!(execute(opts, &system, machine(), &system), Some(2));
            assert_eq!(fs::read(&path).unwrap(), b"untouched");
            assert_eq!(fs::read(&alias).unwrap(), b"untouched");
            assert!(!d.path().join("new").exists());
        }
        let opts = Options {
            out: Some(alias),
            ..Default::default()
        };
        assert_eq!(execute(opts, &system, machine(), &path), Some(2));
        assert_eq!(fs::read(&path).unwrap(), b"untouched");
    }

    fn machine() -> V {
        json!({"cpu_count":32, "affinity_count":32, "total_memory_bytes":null})
    }

    fn install(path: &Path) -> V {
        let saved = policy(&machine(), "conservative", &json!({}));
        let file = json!({"policy_version":1,"hardware_signature":saved["hardware_signature"],"policy":saved});
        fs::write(path, dump_unicode(&file)).unwrap();
        file
    }

    #[test]
    fn requested_mode_only_changes_the_recommendation() {
        let folder = tempfile::tempdir().unwrap();
        let path = folder.path().join("missing");
        for (mode, n, per_file, workers) in [
            ("conservative", 6, 6, 5),
            ("balanced", 12, 11, 2),
            ("aggressive", 12, 11, 2),
        ] {
            let p = resolve(&machine(), mode, &path, &json!({}), false, false);
            assert_eq!(p.active["mode"], "balanced");
            assert_eq!(p.active["native_threads"], 12);
            assert_eq!(p.environment["OMP_NUM_THREADS"], "12");
            assert!(!p.loaded);
            assert_eq!(p.recommended["mode"], mode);
            assert_eq!(p.recommended["native_threads"], n);
            assert_eq!(p.recommended["opencv_threads"], n);
            assert_eq!(p.recommended["batch_native_threads"], per_file);
            assert_eq!(p.recommended["batch_worker_cap"], workers);
        }
        let hw = json!({"cpu_count":32,"affinity_count":32,"total_memory_bytes":96_u64<<30});
        let p = resolve(&hw, "aggressive", &path, &json!({}), false, false);
        assert_eq!(p.active["native_threads"], 12);
        assert_eq!(p.recommended["native_threads"], 16);
    }

    #[test]
    fn installed_policy_does_not_leak_into_retuning() {
        let folder = tempfile::tempdir().unwrap();
        let path = folder.path().join("active.json");
        let file = install(&path);
        let p = resolve(&machine(), "balanced", &path, &json!({}), false, false);
        assert!(p.loaded);
        assert_eq!(p.active, file["policy"]);
        assert_eq!(p.environment["OMP_NUM_THREADS"], "6");
        assert_eq!(p.recommended["native_threads"], 12);
        let p = resolve(&machine(), "aggressive", &path, &json!({}), true, true);
        assert!(!p.loaded);
        assert_eq!(p.environment, json!({}));
        assert_eq!(p.active["mode"], "balanced");
        let p = resolve(
            &machine(),
            "conservative",
            &path,
            &json!({(MODE):"fast"}),
            false,
            false,
        );
        assert!(!p.loaded);
        assert_eq!(p.active["mode"], "aggressive");
        assert_eq!(p.recommended["mode"], "conservative");
        assert_eq!(read_json(&path).unwrap(), file);
    }

    #[test]
    fn overrides_respect_user_input_affinity_and_configured_ceiling() {
        let folder = tempfile::tempdir().unwrap();
        let path = folder.path().join("active.json");
        let file = install(&path);
        let vars = json!({"PROBRAW_NATIVE_THREADS":" +٣ ", "PROBRAW_OPENCV_THREADS":"auto",
            "PROBRAW_BATCH_NATIVE_THREADS":"１_６","PROBRAW_BLAS_THREADS":"-４","OMP_NUM_THREADS":"9"});
        let p = resolve(&machine(), "balanced", &path, &vars, false, false);
        assert!(p.loaded);
        assert_eq!(p.active["native_threads"], 3);
        assert_eq!(p.active["opencv_threads"], 6);
        assert_eq!(p.active["blas_threads"], 1);
        assert_eq!(p.environment["OMP_NUM_THREADS"], "9");
        assert_eq!(p.environment["PROBRAW_NATIVE_THREADS"], " +٣ ");
        assert_eq!(p.active["batch_native_threads"], 16);
        assert_eq!(p.active["batch_worker_cap"], 2);
        let p = resolve(&machine(), "balanced", &path, &vars, false, true);
        assert_eq!(p.active, file["policy"]);
        assert_eq!(p.environment["OMP_NUM_THREADS"], "6");
        let p = resolve(
            &machine(),
            "",
            &path,
            &json!({"PROBRAW_BATCH_NATIVE_THREADS":"1"}),
            false,
            false,
        );
        assert_eq!(p.active["batch_worker_cap"], 5);
    }

    #[test]
    fn bad_configuration_is_ignored_as_a_whole() {
        let folder = tempfile::tempdir().unwrap();
        let path = folder.path().join("active.json");
        let mut file = install(&path);
        file["policy"]["opencv_threads"] = json!("invalid");
        for bad in [json!([]), json!({"policy_version":"abc"}), file] {
            fs::write(&path, dump_unicode(&bad)).unwrap();
            let p = resolve(
                &machine(),
                "",
                &path,
                &json!({"PROBRAW_NATIVE_THREADS":"2__3",
                "PROBRAW_BLAS_THREADS":"9999999999999999999999"}),
                false,
                false,
            );
            assert!(!p.loaded);
            assert_eq!(p.active, policy(&machine(), "", &json!({})));
        }
    }

    #[test]
    fn malformed_options_never_create_files() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("config.json");
        let args = [
            "--path".into(),
            path.clone().into_os_string(),
            "--mode=invalid".into(),
        ];
        assert_eq!(run(&args), None);
        assert!(!path.exists());
    }
}
