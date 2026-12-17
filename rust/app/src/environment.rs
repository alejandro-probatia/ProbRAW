//! Inspect the reference installation and the active graphics session.
use crate::{
    cli,
    tools::{
        check_tools, detect_system_display_profile, display_profile_label, external_tool_path,
        inventory, probe,
    },
};
use core_rs::port::sha256_file;
use serde_json::{Value as V, json};
use std::{
    env,
    ffi::OsString,
    fs,
    path::{Path, PathBuf},
    process::ExitCode,
};

fn session() -> V {
    let mut vars = json!({});
    for name in [
        "XDG_SESSION_TYPE",
        "XDG_CURRENT_DESKTOP",
        "DESKTOP_SESSION",
        "KDE_FULL_SESSION",
        "KDE_SESSION_VERSION",
        "WAYLAND_DISPLAY",
        "DISPLAY",
        "QT_QPA_PLATFORM",
        "XDG_DATA_HOME",
        "XDG_DATA_DIRS",
        "SESSIONNAME",
        "USERDOMAIN",
    ] {
        if let Ok(text) = env::var(name)
            && !text.is_empty()
        {
            vars[name] = V::String(text);
        }
    }
    let tag = vars["XDG_SESSION_TYPE"]
        .as_str()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .unwrap_or("unknown")
        .to_lowercase();
    json!({"session_type":tag,"is_wayland":tag=="wayland"||vars["WAYLAND_DISPLAY"].is_string(),
        "is_x11":matches!(tag.as_str(),"x11"|"xorg")||vars["DISPLAY"].is_string(),"environment":vars})
}

fn display() -> V {
    let Some(p) = detect_system_display_profile() else {
        return json!({"status":"fallback_srgb","path":null,"label":"sRGB","sha256":null,"size_bytes":null,
            "message":"no se detecto perfil ICC de monitor; se usara fallback visual sRGB"});
    };
    let exists = p.exists();
    json!({"status":if exists{"ok"}else{"missing"},"path":p,"label":display_profile_label(Some(&p)),
        "sha256":sha256_file(&p).ok(),"size_bytes":p.metadata().ok().map(|m|m.len()),
        "message":if exists{"ok"}else{"perfil detectado pero no accesible"}})
}

fn policy(platform: &str, wayland: bool, display: &V) -> Option<V> {
    let (system, provider, surface) = match platform {
        "win32" => (
            "Windows WCS/ICM",
            "GetICMProfileW",
            "ProbRAW convierte previews con LittleCMS2; Windows gestiona el perfil de pantalla del dispositivo.",
        ),
        "darwin" => (
            "macOS ColorSync",
            "CoreGraphics/ColorSync",
            "ProbRAW convierte previews con LittleCMS2; ColorSync proporciona el perfil ICC de la pantalla principal.",
        ),
        "linux" => (
            "Linux colord/Wayland/X11",
            "colord en Linux, _ICC_PROFILE en X11 como fallback",
            if wayland {
                "ProbRAW usa LittleCMS2 para la preview gestionada. En Wayland, KWin/compositor puede gestionar superficies etiquetadas; evitar doble conversion requiere validacion por plataforma."
            } else {
                "ProbRAW usa LittleCMS2 para convertir la preview hacia el ICC de monitor detectado."
            },
        ),
        _ => return None,
    };
    Some(
        json!({"os_color_system":system,"display_profile_provider":provider,"display_profile_status":display["status"],
        "preview_cmm":"LittleCMS2 via Pillow ImageCms","profile_creation_engine":"ArgyllCMS colprof","profile_validation_engine":"ArgyllCMS xicclu/icclu",
        "derived_export_cmm":"ArgyllCMS cctiff","surface_policy":surface,"monitor_profile_is_working_space":false}),
    )
}

fn release() -> V {
    let mut info = json!({});
    if let Ok(data) = fs::read("/etc/os-release") {
        for line in String::from_utf8_lossy(&data).lines() {
            if !line.trim_start().starts_with('#')
                && let Some((k, v)) = line.split_once('=')
            {
                info[k] = json!(v.trim().trim_matches('"'));
            }
        }
    }
    info
}

fn output(tool: &Path, args: &[&str], max: usize) -> Option<(i32, String)> {
    let (status, mut text) = probe(tool, args, 5, true).ok()?;
    if let Some((idx, _)) = text.char_indices().nth(max) {
        text.truncate(idx);
        text.push_str("\n...[truncated]");
    }
    Some((status, text))
}

fn lines(s: &str, count: usize) -> Vec<&str> {
    s.lines()
        .filter(|s| !s.trim().is_empty())
        .map(str::trim_end)
        .take(count)
        .collect()
}

fn version(tool: &str, args: &[&str]) -> Option<String> {
    let Some(path) = external_tool_path(tool) else {
        return Some("not-available".into());
    };
    let (status, s) = output(&path, args, 3000)?;
    let text = lines(&s, 3).join("\n");
    Some(if !text.is_empty() {
        text
    } else if status == 0 {
        "ok".into()
    } else {
        "unknown".into()
    })
}

fn packages(command: &str, names: &[&str]) -> V {
    let Some(tool) = external_tool_path(command) else {
        return json!({"available":false,"packages":{}});
    };
    let mut data = json!({});
    for &pkg in names {
        let args: &[&str] = match command {
            "pacman" => &["-Q", pkg],
            "dpkg-query" => &["-W", "-f=${Version}", pkg],
            _ => &["list", "--versions", pkg],
        };
        let result = probe(&tool, args, if command == "brew" { 3 } else { 2 }, true);
        let version = match result {
            Ok((0, s)) if command == "dpkg-query" => Some(
                if s.trim().is_empty() {
                    "unknown"
                } else {
                    s.trim()
                }
                .to_owned(),
            ),
            Ok((0, s)) => s.trim().lines().next().map(|line| {
                line.split_once(char::is_whitespace)
                    .map_or("unknown", |p| p.1.trim_start())
                    .to_string()
            }),
            _ => None,
        };
        data[pkg] = json!({"installed":version.is_some(),"version":version});
    }
    json!({"available":true,"packages":data})
}

fn wayland() -> Option<V> {
    let Some(tool) = external_tool_path("wayland-info") else {
        return Some(
            json!({"available":false,"command":null,"returncode":null,"color_protocol_lines":[],"message":"wayland-info no disponible"}),
        );
    };
    let (status, stdout) = output(&tool, &[], 20000)?;
    let protocols: Vec<_> = stdout
        .lines()
        .map(str::trim)
        .filter(|s| {
            ["color", "frog", "hdr"]
                .iter()
                .any(|p| s.to_lowercase().contains(p))
        })
        .take(120)
        .collect();
    Some(
        json!({"available":true,"command":[tool],"returncode":status,"color_protocol_lines":protocols,
        "message":if status==0{"ok"}else{"command_failed"}}),
    )
}

fn colord() -> Option<V> {
    let Some(tool) = external_tool_path("colormgr") else {
        return Some(
            json!({"available":false,"devices_display":[],"profiles":[],"message":"colormgr no disponible"}),
        );
    };
    let (rc, devices) = output(&tool, &["get-devices-by-kind", "display"], 20000)?;
    let (prc, profiles) = output(&tool, &["get-profiles"], 20000)?;
    Some(
        json!({"available":true,"devices_display":lines(&devices,180),"profiles":lines(&profiles,180),
        "devices_returncode":rc,"profiles_returncode":prc,"message":if rc==0{"ok"}else{"command_failed"}}),
    )
}

fn audit() -> Option<V> {
    let inv = inventory();
    let os = inv["sys_platform"].as_str()?;
    let screen = display();
    let standard = check_tools()?.get("standard_profiles")?.clone();
    let session = session();
    let wl = wayland()?;
    let packages = json!({
        "pacman":packages("pacman",&["kwin","plasma-desktop","plasma-workspace","qt6-base","qt6-wayland","wayland-protocols","wayland-utils","colord","colord-kde","lcms2","argyllcms","displaycal","python","python-pyside6","python-pillow","python-numpy","python-rawpy"]),
        "dpkg":packages("dpkg-query",&["kwin-wayland","plasma-desktop","plasma-workspace","qt6-base-dev","wayland-protocols","wayland-utils","colord","colord-kde","liblcms2-2","argyll","displaycal"]),
        "brew":packages("brew",&["argyll-cms","exiftool","little-cms2","python","pyside"])
    });
    let mut warnings = vec![];
    if screen["status"] != "ok" {
        warnings.push(json!("display_profile_not_detected"));
    }
    warnings.extend(standard["missing_required"].as_array()?.iter().cloned());
    let is_wayland = session["is_wayland"] == true;
    if is_wayland && wl["available"] == true && wl["color_protocol_lines"].as_array()?.is_empty() {
        warnings.push(json!("wayland_color_protocols_not_reported"));
    }
    for name in ["argyllcms", "colord", "lcms2"] {
        if packages["pacman"]["packages"][name]["installed"] == false {
            warnings.push(json!(format!("pacman_package_missing:{name}")));
        }
    }
    let mut desktop = json!({});
    for tool in ["plasmashell", "kwin_wayland", "kwin_x11", "qmake6"] {
        desktop[tool] = json!(version(tool, &["--version"])?);
    }
    Some(
        json!({"status":if warnings.is_empty(){"ok"}else{"warning"},"warnings":warnings,
        "platform":{"sys_platform":os,"platform":inv["platform"],"machine":inv["machine"],"os_release":release()},
        "session":session,"toolkit":{"pyside6":inv.get("pyside6")?,"qt_runtime":inv.get("qt_runtime")?},
        "cmm":{"pillow":inv.get("pillow")?,"littlecms":inv.get("littlecms")?,
            "argyll_cctiff":version("cctiff",&["-?"])?,"argyll_xicclu":version("xicclu",&[])?},
        "color_management_policy":policy(os,is_wayland,&screen)?,"display_profile":screen,
        "standard_profiles":standard,"wayland":wl,"desktop":desktop,"packages":packages,"colord":colord()?}),
    )
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let mut strict = false;
    let mut out = None;
    let mut it = args.iter();
    while let Some(arg) = it.next() {
        match arg.to_str()? {
            "--strict" => strict = true,
            "--out" => {
                let p = it.next()?.to_str()?;
                if p.starts_with('-') {
                    return None;
                }
                out = (!p.is_empty()).then(|| PathBuf::from(p))
            }
            arg => {
                let p = arg.strip_prefix("--out=")?;
                out = (!p.is_empty()).then(|| PathBuf::from(p));
            }
        }
    }
    let data = audit()?;
    if let Some(dest) = out {
        let text = qa_rs::port::dump(&data);
        if let Err(error) = fs::create_dir_all(dest.parent()?).and_then(|()| fs::write(&dest, text))
        {
            return Some(cli::error(&error.to_string()));
        }
    }
    print!("{}{}", qa_rs::port::dump_unicode(&data), cli::lines("\n"));
    Some(if strict && data["status"] != "ok" {
        2.into()
    } else {
        ExitCode::SUCCESS
    })
}
