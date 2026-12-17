//! Native discovery for check-tools and check-display-profile.
//! Subprocess output and hardware state are collected here. The deterministic
//! report and the ordered tool / profile specifications live in tools-rs.
use core_rs::port::{quoted, sha256_file};
use qa_rs::port::{dump, dump_unicode, os_error};
use serde_json::{Value, json};
use std::{
    env,
    ffi::OsString,
    fs,
    io::{self, Read},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::OnceLock,
    thread,
    time::Duration,
};
use tools_rs::port::{profile_match, profile_specs, report, tool_specs};
use wait_timeout::ChildExt;

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

pub(crate) fn inventory() -> &'static Value {
    static INVENTORY: OnceLock<Value> = OnceLock::new();
    INVENTORY.get_or_init(|| {
        serde_json::from_str(include_str!(concat!(
            env!("OUT_DIR"),
            "/tools-environment.json"
        )))
        .unwrap_or_default()
    })
}

#[path = "../../shared/external.rs"]
mod external;
#[cfg(unix)]
use external::expand;
use external::{configured, normalized, resolved};

fn bundled_dirs() -> Vec<PathBuf> {
    let development = if cfg!(feature = "standalone") {
        None
    } else {
        inventory()["executable"].as_str().map(PathBuf::from)
    };
    external::bundled_dirs(development)
}

/// Python 3.12 shutil.which, keeping the spelling returned by PATH and PATHEXT.
pub(crate) fn which(name: &str) -> Option<PathBuf> {
    #[cfg(windows)]
    let (sep, default) = (';', r".;C:\bin");
    #[cfg(not(windows))]
    let (sep, default) = (':', "/bin:/usr/bin");
    let paths = env::var("PATH").unwrap_or_else(|_| default.into());
    if paths.is_empty() {
        return None;
    }
    let mut folders = Vec::new();
    let mut names = Vec::new();
    #[cfg(windows)]
    {
        if env::var_os("NoDefaultCurrentDirectoryInExePath").is_none() {
            folders.push(".");
        }
        let ext = env::var("PATHEXT")
            .ok()
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| ".COM;.EXE;.BAT;.CMD;.VBS;.JS;.WS;.MSC".into());
        names.extend(
            ext.split(';')
                .filter(|s| !s.is_empty())
                .map(|e| format!("{name}{e}")),
        );
    }
    folders.extend(paths.split(sep));
    names.push(name.to_string());
    for dir in folders {
        for file in &names {
            let candidate = Path::new(dir).join(file);
            #[cfg(unix)]
            if rustix::fs::access(&candidate, rustix::fs::Access::EXEC_OK).is_err() {
                continue;
            }
            if candidate.is_file() {
                return Some(candidate);
            }
        }
    }
    None
}

/// Match probraw.core.external.external_tool_path for Argyll / ExifTool commands.
pub fn external_tool_path(name: &str) -> Option<PathBuf> {
    for dir in bundled_dirs() {
        let path = dir.join(name);
        if path.is_file() {
            return Some(path);
        }
        #[cfg(windows)]
        if path.extension().is_none() {
            let exe = dir.join(format!("{name}.exe"));
            if exe.is_file() {
                return Some(exe);
            }
        }
    }
    which(name)
}

fn error(path: &Path, err: io::Error) -> String {
    let detail = err.to_string();
    serde_json::from_str::<Value>(&os_error(path, err))
        .ok()
        .and_then(|v| v["$error"]["message"].as_str().map(String::from))
        .unwrap_or(detail)
}

fn decode(bytes: &[u8]) -> Result<String, String> {
    let label = inventory()["encoding"].as_str().unwrap_or("utf-8");
    let enc = encoding_rs::Encoding::for_label(label.as_bytes()).unwrap_or(encoding_rs::UTF_8);
    if enc == encoding_rs::UTF_8 {
        return std::str::from_utf8(bytes).map(str::to_owned).map_err(|e| {
            let i = e.valid_up_to();
            let len = e.error_len().unwrap_or(bytes.len() - i);
            let reason = if e.error_len().is_none() {
                "unexpected end of data"
            } else if (0xc2..=0xf4).contains(&bytes[i]) {
                "invalid continuation byte"
            } else {
                "invalid start byte"
            };
            let at = if len == 1 {
                format!("byte 0x{:02x} in position {i}", bytes[i])
            } else {
                format!("bytes in position {i}-{}", i + len - 1)
            };
            format!("'utf-8' codec can't decode {at}: {reason}")
        });
    }
    if enc == encoding_rs::WINDOWS_1252
        && let Some(i) = bytes
            .iter()
            .position(|b| matches!(b, 0x81 | 0x8d | 0x8f | 0x90 | 0x9d))
    {
        return Err(format!(
            "'charmap' codec can't decode byte 0x{:02x} in position {i}: character maps to <undefined>",
            bytes[i]
        ));
    }
    let (text, _) = enc.decode_without_bom_handling(bytes);
    Ok(text.into_owned())
}

fn capture(program: &Path, args: &[&str], seconds: u64, merge: bool) -> Result<String, String> {
    let (code, text) = probe(program, args, seconds, merge)?;
    if !merge && code != 0 {
        return Err(format!("exit status: {code}"));
    }
    Ok(text)
}

/// Capture one process, optionally merging stderr, with a wall-clock timeout.
pub(crate) fn probe(
    program: &Path,
    args: &[&str],
    seconds: u64,
    merge: bool,
) -> Result<(i32, String), String> {
    let err = |e| error(program, e);
    // Argyll often sends its banner to stderr. One pipe preserves ordering.
    let (mut reader, writer) = io::pipe().map_err(err)?;
    let mut command = Command::new(program);
    command.args(args).stdin(Stdio::null());
    if merge {
        command.stderr(writer.try_clone().map_err(err)?);
    } else {
        command.stderr(Stdio::null());
    }
    command.stdout(writer);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000); // CREATE_NO_WINDOW
    }
    let mut child = command.spawn().map_err(|e| {
        #[cfg(windows)]
        if let Some(code) = e.raw_os_error() {
            let text = e.to_string();
            let message = text.split(" (os error ").next().unwrap_or(&text);
            return format!("[WinError {code}] {message}");
        }
        err(e)
    })?;
    drop(command);
    let read = thread::spawn(move || {
        let mut data = Vec::new();
        reader.read_to_end(&mut data).map(|_| data)
    });
    let status = child.wait_timeout(Duration::from_secs(seconds));
    let Ok(Some(status)) = status else {
        let _ = child.kill();
        let _ = child.wait();
        if let Err(e) = status {
            return Err(err(e));
        }
        let argv = std::iter::once(quoted(&program.to_string_lossy()))
            .chain(args.iter().map(|s| quoted(s)))
            .collect::<Vec<_>>()
            .join(", ");
        return Err(format!(
            "Command '[{argv}]' timed out after {seconds} seconds"
        ));
    };
    let bytes = read.join().map_err(|_| "pipe failed")?.map_err(err)?;
    #[cfg(unix)]
    let code = {
        use std::os::unix::process::ExitStatusExt;
        status
            .code()
            .unwrap_or_else(|| -status.signal().unwrap_or(1))
    };
    #[cfg(windows)]
    let code = status.code().unwrap_or(-1);
    Ok((code, decode(&bytes)?))
}

fn profile_dirs() -> Vec<PathBuf> {
    let mut dirs: Vec<_> = ["PROBRAW_STANDARD_ICC_DIR", "PROBRAW_ARGYLL_REF_DIR"]
        .into_iter()
        .filter_map(configured)
        .collect();
    for name in ["cctiff", "xicclu", "colprof"] {
        let Some(tool) = external_tool_path(name) else {
            continue;
        };
        let full = resolved(&tool);
        let Some(bin) = full.parent() else { continue };
        let root = bin.parent().unwrap_or(bin);
        dirs.extend([
            root.join("ref"),
            root.join("share/argyllcms/ref"),
            root.join("share/color/argyll/ref"),
            bin.join("ref"),
        ]);
    }
    for base in ["/usr/share", "/usr/local/share", "/opt/homebrew/share"] {
        for rel in ["argyllcms/ref", "color/argyll/ref"] {
            dirs.push(Path::new(base).join(rel))
        }
    }
    #[cfg(windows)]
    dirs.push(
        PathBuf::from(env::var_os("WINDIR").unwrap_or_else(|| r"C:\Windows".into()))
            .join("System32/spool/drivers/color"),
    );
    #[cfg(target_os = "macos")]
    {
        dirs.extend(
            [
                "/System/Library/ColorSync/Profiles",
                "/Library/ColorSync/Profiles",
            ]
            .map(PathBuf::from),
        );
        dirs.push(expand("~/Library/ColorSync/Profiles"));
    }
    #[cfg(not(any(windows, target_os = "macos")))]
    {
        let home = env::var("XDG_DATA_HOME")
            .ok()
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| "~/.local/share".into());
        let xdg =
            env::var("XDG_DATA_DIRS").unwrap_or_else(|_| "/usr/local/share:/usr/share".into());
        let roots = tools_rs::port::split_xdg(xdg).unwrap_or_default();
        for sub in ["color/icc", "icc"] {
            dirs.push(expand(&home).join(sub))
        }
        for sub in ["color/icc", "icc"] {
            dirs.extend(
                roots
                    .iter()
                    .filter(|s| !s.trim().is_empty())
                    .map(|s| expand(s).join(sub)),
            );
        }
        dirs.extend(
            [
                "/usr/share/color/icc",
                "/usr/share/color/icc/colord",
                "/usr/share/icc",
                "/usr/local/share/color/icc",
                "/usr/local/share/icc",
                "/var/lib/colord/icc",
                "~/.local/share/color/icc",
            ]
            .map(expand),
        );
    }
    let mut seen = std::collections::HashSet::new();
    dirs.into_iter()
        .filter(|p| p.is_dir())
        .map(|p| resolved(&p))
        .filter(|p| seen.insert(p.clone()))
        .collect()
}

fn is_icc(path: &Path) -> bool {
    path.extension()
        .and_then(|e| e.to_str())
        .is_some_and(|e| e.eq_ignore_ascii_case("icc") || e.eq_ignore_ascii_case("icm"))
}
fn valid(path: &Path) -> bool {
    path.metadata().is_ok_and(|m| m.is_file() && m.len() >= 128)
}
fn profiles(dirs: &[PathBuf]) -> Vec<PathBuf> {
    let mut out = vec![];
    let mut seen = std::collections::HashSet::new();
    for root in dirs {
        let mut pending = vec![root.clone()];
        let mut files = vec![];
        while let Some(folder) = pending.pop() {
            let Ok(entries) = fs::read_dir(folder) else {
                continue;
            };
            for entry in entries.flatten() {
                let path = entry.path();
                if entry.file_type().is_ok_and(|t| t.is_dir()) {
                    pending.push(path)
                } else if is_icc(&path) && valid(&path) {
                    files.push(path)
                }
            }
        }
        files.sort_by_cached_key(|p| {
            (
                p.components().count(),
                p.file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .to_lowercase(),
                p.clone(),
            )
        });
        out.extend(files.into_iter().filter(|p| seen.insert(resolved(p))));
    }
    out
}
fn description(path: &Path) -> Option<String> {
    let profile = lcms2::Profile::new_file(path).ok()?;
    let desc = profile.info(lcms2::InfoType::Description, lcms2::Locale::new("en_US"))?;
    (!desc.trim().is_empty()).then(|| desc.trim().to_owned())
}

fn standard_profiles() -> Option<Vec<String>> {
    let dirs = profile_dirs();
    let files = OnceLock::new();
    let mut matches = std::collections::HashMap::new();
    let mut paths = vec![];
    for (i, spec) in profile_specs().ok()?.iter().enumerate() {
        let mut path = None;
        for group in ["preferred", "compatible"] {
            let names: Vec<_> = spec[group]
                .as_array()?
                .iter()
                .filter_map(Value::as_str)
                .collect();
            if names.is_empty() {
                continue;
            }
            path = dirs
                .iter()
                .flat_map(|dir| names.iter().map(|name| dir.join(name)))
                .find(|p| valid(p));
            if path.is_none() {
                path = files
                    .get_or_init(|| profiles(&dirs))
                    .iter()
                    .find(|p| {
                        p.file_name()
                            .and_then(|s| s.to_str())
                            .is_some_and(|n| names.contains(&n))
                    })
                    .cloned();
            }
            if path.is_some() {
                break;
            }
        }
        if path.is_none() {
            for slot in [i * 2, i * 2 + 1] {
                path = files
                    .get_or_init(|| profiles(&dirs))
                    .iter()
                    .find(|p| {
                        let flags = matches.entry(*p).or_insert_with(|| {
                            profile_match(description(p).unwrap_or_default()).unwrap_or_default()
                        });
                        flags.get(slot) == Some(&true)
                    })
                    .cloned();
                if path.is_some() {
                    break;
                }
            }
        }
        paths.push(path.unwrap_or_default().to_str()?.to_owned());
    }
    Some(paths)
}

pub(crate) fn check_tools() -> Option<Value> {
    let deps: Vec<Value> =
        serde_json::from_str(include_str!(concat!(env!("OUT_DIR"), "/dependencies.json"))).ok()?;
    let flags = inventory()["rawpy_flags"].as_object()?;
    let keys = flags.keys().cloned().collect();
    let values = flags
        .values()
        .map(Value::as_bool)
        .collect::<Option<Vec<_>>>()?;
    let mut versions = vec![];
    for key in ["rawpy", "rawpy-distribution", "libraw"] {
        versions.push(
            deps.iter().find(|d| d["name"] == key)?["version"]
                .as_str()?
                .to_owned(),
        );
    }
    let mut paths = vec![];
    let mut outputs = vec![];
    let mut failures = vec![];
    for spec in tool_specs().ok()? {
        let args: Vec<_> = spec["version_args"]
            .as_array()?
            .iter()
            .filter_map(Value::as_str)
            .collect();
        let mut selected = false;
        for command in spec["commands"].as_array()? {
            let mut path = String::new();
            let mut output = String::new();
            let mut failure = String::new();
            if !selected && let Some(p) = external_tool_path(command.as_str()?) {
                path = p.to_str()?.to_owned();
                selected = true;
                match capture(&p, &args, 10, true) {
                    Ok(s) => output = s,
                    // On Windows CPython reports decoder failures via the reader
                    // thread's traceback. Never fabricate that diagnostic. The
                    // reference may repeat these read-only version probes.
                    #[cfg(windows)]
                    Err(s) if s.contains(" codec can't decode ") => return None,
                    Err(s) => failure = s,
                }
            }
            paths.push(path);
            outputs.push(output);
            failures.push(failure);
        }
    }
    let profiles = standard_profiles()?;
    let hashes = profiles
        .iter()
        .map(|p| sha256_file(Path::new(p)).unwrap_or_default())
        .collect();
    report(
        paths, outputs, failures, profiles, hashes, versions, keys, values,
    )
    .ok()
}

#[cfg(windows)]
pub fn detect_system_display_profile() -> Option<PathBuf> {
    use std::{os::windows::ffi::OsStringExt, ptr::null_mut};
    use windows_sys::Win32::{
        Graphics::Gdi::{GetDC, ReleaseDC},
        UI::ColorSystem::GetICMProfileW,
    };
    // SAFETY: a null HWND selects the desktop. Query the required WCHAR count,
    // read into a buffer of that capacity and release the DC on this thread.
    let mut buffer = Vec::new();
    let ok = unsafe {
        let hdc = GetDC(null_mut());
        if hdc.is_null() {
            return None;
        }
        let mut size = 0;
        GetICMProfileW(hdc, &mut size, null_mut());
        let ok = if size == 0 {
            false
        } else {
            buffer.resize(size as usize, 0);
            GetICMProfileW(hdc, &mut size, buffer.as_mut_ptr()) != 0
        };
        ReleaseDC(null_mut(), hdc);
        ok
    };
    if !ok {
        return None;
    }
    buffer.truncate(buffer.iter().position(|v| *v == 0).unwrap_or(buffer.len()));
    let path = PathBuf::from(OsString::from_wide(&buffer));
    path.exists().then_some(path)
}

#[cfg(unix)]
fn cache_display_profile(bytes: &[u8], prefix: &str) -> Option<PathBuf> {
    use sha2::{Digest, Sha256};
    if bytes.len() < 128 {
        return None;
    }
    let size = u32::from_be_bytes(bytes[..4].try_into().ok()?) as usize;
    let icc = if (128..=bytes.len()).contains(&size) {
        &bytes[..size]
    } else {
        bytes
    };
    let digest = format!("{:x}", Sha256::digest(icc));
    let dir = configured("XDG_CACHE_HOME")
        .unwrap_or_else(|| expand("~/.cache"))
        .join("probraw/display-profiles");
    fs::create_dir_all(&dir).ok()?;
    let path = dir.join(format!("{prefix}-{}.icc", &digest[..16]));
    if !path.exists() || fs::read(&path).ok()? != icc {
        fs::write(&path, icc).ok()?
    }
    Some(path)
}

#[cfg(target_os = "macos")]
pub fn detect_system_display_profile() -> Option<PathBuf> {
    use std::ffi::c_void;
    type Ref = *const c_void;
    #[link(name = "CoreGraphics", kind = "framework")]
    unsafe extern "C" {
        fn CGMainDisplayID() -> u32;
        fn CGDisplayCopyColorSpace(id: u32) -> Ref;
        fn CGColorSpaceCopyICCData(space: Ref) -> Ref;
    }
    #[link(name = "CoreFoundation", kind = "framework")]
    unsafe extern "C" {
        fn CFDataGetLength(data: Ref) -> isize;
        fn CFDataGetBytePtr(data: Ref) -> *const u8;
        fn CFRelease(object: Ref);
    }
    // SAFETY: both Copy calls return owned references. The bytes are copied
    // while their CFData is alive and each acquired reference is released once.
    let profile = unsafe {
        let space = CGDisplayCopyColorSpace(CGMainDisplayID());
        if space.is_null() {
            return None;
        }
        let data = CGColorSpaceCopyICCData(space);
        CFRelease(space);
        if data.is_null() {
            return None;
        }
        let len = CFDataGetLength(data);
        let bytes = CFDataGetBytePtr(data);
        let result = (len >= 128 && !bytes.is_null())
            .then(|| std::slice::from_raw_parts(bytes, len as usize).to_vec());
        CFRelease(data);
        result?
    };
    cache_display_profile(&profile, "macos-main-display")
}

#[cfg(all(unix, not(target_os = "macos")))]
mod linux {
    use super::*;
    use regex::Regex;

    fn fallback(block: &str) -> Option<PathBuf> {
        let profile = Regex::new(r"^\s*Profile\s+\d+:").ok()?;
        let key = Regex::new(r"^[A-Za-z ]+:").ok()?;
        let looks_like = |s: &str| s.starts_with(['/', '~']) && is_icc(Path::new(s));
        let lines: Vec<_> = block.lines().collect();
        for (i, line) in lines.iter().enumerate() {
            if !profile.is_match(line) {
                continue;
            }
            let tail = line.split_once(':')?.1.trim();
            let path = if looks_like(tail) {
                Some(tail)
            } else {
                lines[i + 1..]
                    .iter()
                    .take(3)
                    .map(|s| s.trim())
                    .take_while(|s| !key.is_match(s))
                    .find(|s| looks_like(s))
            };
            if let Some(path) = path.map(expand).filter(|p| p.exists()) {
                return Some(path);
            }
        }
        None
    }

    fn colord() -> Option<PathBuf> {
        let mgr = which("colormgr")?;
        let devices = capture(&mgr, &["get-devices-by-kind", "display"], 3, false).ok()?;
        let mut blocks: Vec<String> = vec![];
        for line in devices.lines() {
            if line.starts_with("Object Path:") {
                blocks.push(String::new())
            }
            if let Some(b) = blocks.last_mut() {
                b.push_str(line);
                b.push('\n')
            }
        }
        let name = Regex::new(r"(?m)^Object Path:\s+(.+)$").ok()?;
        let enabled = Regex::new(r"(?m)^Enabled:\s+Yes\s*$").ok()?;
        let primary = Regex::new(r"(?m)^Metadata:\s+OutputPriority=primary\s*$").ok()?;
        let embedded = Regex::new(r"(?m)^Embedded:\s+Yes\s*$").ok()?;
        let filename = Regex::new(r"^Filename:\s+(.+)$").ok()?;
        let mut candidates = vec![];
        for (i, block) in blocks.iter().enumerate() {
            if let Some(captures) = name.captures(block) {
                let score = 1000 - i as i64
                    + 100 * i64::from(enabled.is_match(block))
                    + 1000 * i64::from(primary.is_match(block))
                    + 10 * i64::from(embedded.is_match(block));
                candidates.push((-score, captures[1].trim().to_owned(), block));
            }
        }
        candidates.sort_by_key(|c| c.0);
        for (_, device, block) in candidates {
            if let Ok(info) = capture(&mgr, &["device-get-default-profile", &device], 3, false) {
                for line in info.lines() {
                    if let Some(fields) = filename.captures(line.trim()) {
                        let path = expand(fields[1].trim());
                        if path.exists() {
                            return Some(path);
                        }
                    }
                }
            }
            if let Some(path) = fallback(block) {
                return Some(path);
            }
        }
        None
    }

    fn x11() -> Option<PathBuf> {
        let xprop = which("xprop")?;
        if env::var_os("DISPLAY")?.is_empty() {
            return None;
        }
        let text = capture(&xprop, &["-root", "_ICC_PROFILE"], 2, false).ok()?;
        let bytes = Regex::new(r"-?\d+")
            .ok()?
            .find_iter(text.split_once('=')?.1)
            .map(|m| {
                m.as_str()
                    .parse::<i32>()
                    .ok()
                    .and_then(|n| u8::try_from(n).ok())
            })
            .collect::<Option<Vec<_>>>()?;
        cache_display_profile(&bytes, "x11-root")
    }

    pub fn detect_system_display_profile() -> Option<PathBuf> {
        colord().or_else(x11)
    }
}
#[cfg(all(unix, not(target_os = "macos")))]
pub use linux::detect_system_display_profile;

pub fn display_profile_label(path: Option<&Path>) -> String {
    let Some(path) = path else {
        return "sRGB".to_owned();
    };
    if !path.exists() {
        return format!("No encontrado: {}", path.display());
    }
    description(path).unwrap_or_else(|| {
        path.file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned()
    })
}
fn check_display() -> Value {
    let path = detect_system_display_profile();
    let platform = match env::consts::OS {
        "windows" => "win32",
        "macos" => "darwin",
        s => s,
    };
    json!({"status":if path.is_some() {"ok"}else{"fallback_srgb"},"platform":platform,
           "monitor_profile":path,"label":display_profile_label(path.as_deref())})
}

/// Raw args after the subcommand. Invalid options defer to argparse before probes.
pub fn run(command: &str, args: &[OsString]) -> Option<u8> {
    let mut strict = false;
    let mut out = None;
    let mut iter = args.iter();
    while let Some(arg) = iter.next() {
        let s = arg.to_str()?;
        if !s.starts_with("--") || s.len() <= 2 {
            return None;
        }
        if command == "check-tools" && "--strict".starts_with(s) {
            strict = true;
            continue;
        }
        let (key, value) = s.split_once('=').map_or((s, None), |(k, v)| (k, Some(v)));
        if key.len() <= 2 || !"--out".starts_with(key) {
            return None;
        }
        let dest = if let Some(v) = value {
            v
        } else {
            let value = iter.next()?.to_str()?;
            if value.starts_with('-') && value != "-" {
                return None;
            }
            value
        };
        out = (!dest.is_empty()).then(|| normalized(Path::new(dest)));
    }
    let result = match command {
        "check-tools" => check_tools()?,
        "check-display-profile" => check_display(),
        _ => return None,
    };
    if let Some(path) = out {
        let parent = path.parent().unwrap_or(Path::new("."));
        if let Err(msg) = fs::create_dir_all(parent)
            .map_err(|e| error(parent, e))
            .and_then(|_| fs::write(&path, dump(&result)).map_err(|e| error(&path, e)))
        {
            eprint!("ERROR: {msg}{EOL}");
            return Some(2);
        }
    }
    let text = if command == "check-tools" {
        dump(&result)
    } else {
        dump_unicode(&result)
    };
    print!("{text}{EOL}");
    Some(if strict && result["status"] != "ok" {
        2
    } else {
        0
    })
}
