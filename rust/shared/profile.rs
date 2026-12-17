use std::{
    env,
    path::{Path, PathBuf},
};

pub fn profile_file(name: &str) -> Option<PathBuf> {
    let dirs = ["PROBRAW_STANDARD_ICC_DIR", "PROBRAW_ARGYLL_REF_DIR"]
        .into_iter()
        .filter_map(env::var_os)
        .filter(|s| !s.is_empty())
        .map(PathBuf::from)
        .collect();
    find_profile(name, dirs, env::current_exe().ok().as_deref())
}

fn find_profile(name: &str, mut dirs: Vec<PathBuf>, executable: Option<&Path>) -> Option<PathBuf> {
    let names: &[&str] = match name {
        "sRGB" => &[
            "sRGB Color Space Profile.icm",
            "sRGB.icm",
            "sRGB.icc",
            "sRGB Profile.icc",
        ],
        "Adobe RGB" => &[
            "AdobeRGB1998.icc",
            "Adobe RGB (1998).icc",
            "Adobe RGB 1998.icc",
        ],
        "ProPhoto RGB" => &[
            "ProPhoto.icm",
            "ProPhoto RGB.icc",
            "ProPhotoRGB.icc",
            "ProPhoto.icc",
        ],
        path => return Path::new(path).is_absolute().then(|| PathBuf::from(path)),
    };
    // The ZIP, tarball and installers include Argyll next to both executables.
    // The application never adds it to the user's PATH. Honour explicit ICC
    // directories first and resolve the distribution independently of the cwd.
    if let Some(root) = executable.and_then(Path::parent) {
        dirs.push(root.join("tools/argyll/ref"));
    }
    for binary in ["cctiff", "xicclu", "colprof"] {
        let exe = format!("{binary}{}", env::consts::EXE_SUFFIX);
        if let Some(bin) = env::split_paths(&env::var_os("PATH").unwrap_or_default())
            .find(|p| p.is_absolute() && p.join(&exe).is_file())
        {
            let root = bin.parent().unwrap_or(&bin);
            dirs.extend([
                root.join("ref"),
                root.join("share/argyllcms/ref"),
                root.join("share/color/argyll/ref"),
                bin.join("ref"),
            ]);
        }
    }
    #[cfg(windows)]
    {
        if let Some(root) = env::var_os("ProgramFiles") {
            dirs.push(PathBuf::from(root).join("Argyll/ref"));
        }
        dirs.push(
            PathBuf::from(env::var_os("WINDIR").unwrap_or_else(|| r"C:\Windows".into()))
                .join("System32/spool/drivers/color"),
        );
    }
    #[cfg(not(windows))]
    {
        for base in ["/usr/share", "/usr/local/share", "/opt/homebrew/share"] {
            for rel in ["argyllcms/ref", "color/argyll/ref", "color/icc", "icc"] {
                dirs.push(Path::new(base).join(rel));
            }
        }
        if let Some(home) = env::var_os("HOME") {
            dirs.push(PathBuf::from(&home).join(".local/share/color/icc"));
        }
    }
    #[cfg(target_os = "macos")]
    dirs.extend(
        [
            "/System/Library/ColorSync/Profiles",
            "/Library/ColorSync/Profiles",
        ]
        .map(PathBuf::from),
    );
    dirs.iter()
        .flat_map(|p| names.iter().map(|n| p.join(n)))
        .find(|p| p.is_file())
        // Search *all* preferred locations before falling back to ClayRGB.
        .or_else(|| {
            if name != "Adobe RGB" {
                return None;
            }
            dirs.iter()
                .map(|dir| dir.join("ClayRGB1998.icm"))
                .find(|p| p.is_file())
        })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn relocatable_profiles_respect_overrides_and_absolute_paths() {
        let tmp = tempfile::tempdir().unwrap();
        let base = tmp.path().join("ProbRAW móvil");
        let bundled = base.join("tools/argyll/ref");
        let configured = tmp.path().join("local");
        std::fs::create_dir_all(&bundled).unwrap();
        std::fs::create_dir(&configured).unwrap();
        let exe = base.join("probraw");
        let find = |name: &str| find_profile(name, vec![configured.clone()], Some(&exe));
        for (label, file) in [
            ("ProPhoto RGB", "ProPhoto.icm"),
            ("sRGB", "sRGB.icm"),
            ("Adobe RGB", "AdobeRGB1998.icc"),
        ] {
            let profile = bundled.join(file);
            std::fs::write(&profile, b"bundled").unwrap();
            assert_eq!(find(label).as_ref(), Some(&profile));
            let custom = configured.join(file);
            std::fs::write(&custom, b"local").unwrap();
            assert_eq!(find(label), Some(custom));
            assert_eq!(find(profile.to_str().unwrap()), Some(profile));
        }
        assert_eq!(find("unknown"), None);
    }
}
