//! List every selectable file. The view bounds the cost of loading thumbnails.
use crate::photo::is_raw;
use chart_rs::raster;
use std::path::Path;

pub fn filmstrip(path: &str) -> Result<Vec<String>, String> {
    let dir = std::fs::read_dir(path).map_err(|e| e.to_string())?;
    let mut names = Vec::new();
    for entry in dir {
        let file = entry.map_err(|e| e.to_string())?.path();
        if (is_raw(&file) || raster::format(&file).is_some())
            && file.is_file()
            && let Some(name) = file.file_name().and_then(|n| n.to_str())
        {
            names.push(name.to_owned());
        }
    }
    // Break ties consistently even on case-sensitive file systems.
    names.sort_unstable();
    names.sort_by_cached_key(|s| s.to_lowercase());
    Ok(names)
}

/// An empty result tells Qt to keep the original missing-file behavior.
pub fn relocated_path(path: &str, directory: bool) -> String {
    crate::session::relocated_entry(Path::new(path), directory)
        .and_then(|p| p.into_os_string().into_string().ok())
        .unwrap_or_default()
}

pub fn is_project(path: &str) -> bool {
    ["00_configuraciones", "01_ORG", "02_DRV"]
        .iter()
        .all(|child| Path::new(path).join(child).is_dir())
}

/// Store exactly the JSON string read and written by the desktop session list.
/// Unlike a compact JSON array, it escapes non-ASCII and spaces the separators.
pub fn recent_roots(roots: Vec<String>) -> String {
    let values = roots
        .into_iter()
        .map(|path| qa_rs::port::dump(&serde_json::Value::String(path)))
        .collect::<Vec<_>>();
    format!("[{}]", values.join(", "))
}

pub(crate) fn legacy_output(name: &str) -> bool {
    matches!(
        name,
        "camera_profile.icc"
            | "camera_profile_gui.icc"
            | "profile_report_gui.json"
            | "probraw_profile_work"
            | "development_profile_gui.json"
            | "recipe_calibrated_gui.yml"
            | "probraw_preview.png"
            | "probraw_batch_tiffs"
    )
}

/// Resolve a saved navigation entry without creating it. Empty is the Qt
/// adapter's signal to discard an invalid setting and try the next location.
pub fn startup_folder(value: &str, home: &str, temp: &str, session: bool) -> String {
    let path = Path::new(value.trim());
    if path.as_os_str().is_empty()
        || path
            .file_name()
            .and_then(|n| n.to_str())
            .is_some_and(legacy_output)
    {
        return String::new();
    }
    let expanded = match path.strip_prefix("~") {
        Ok(relative) => Path::new(home).join(relative),
        Err(_) => path.to_owned(),
    };
    let folder = match crate::session::root_path(&expanded) {
        Ok(folder) => folder,
        Err(_) if !session => match crate::session::relocated_entry(&expanded, true) {
            Some(folder) => folder,
            None => return String::new(),
        },
        Err(_) => return String::new(),
    };
    if !folder.is_dir()
        || (!temp.is_empty()
            && crate::session::root_path(Path::new(temp)).is_ok_and(|p| folder.starts_with(p)))
        || (session
            && !["00_configuraciones/session.json", "config/session.json"]
                .iter()
                .any(|entry| folder.join(entry).is_file()))
    {
        return String::new();
    }
    folder.into_os_string().into_string().unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn moved_folders_preserve_the_whole_relative_path() {
        let temp = tempfile::tempdir().unwrap();
        let root = crate::session::root_path(temp.path()).unwrap();
        for (key, new) in [
            ("config", "00_configuraciones"),
            ("raw", "01_ORG"),
            ("charts", "01_ORG"),
            ("exports", "02_DRV"),
            ("profiles", "00_configuraciones/profiles"),
            ("work", "00_configuraciones/work"),
        ] {
            let old = root.join(key).join("Serie ñ");
            let dest = root.join(new).join("Serie ñ");
            fs::create_dir_all(&dest).unwrap();
            fs::write(dest.join("foto.DNG"), b"nuevo").unwrap();
            assert_eq!(
                relocated_path(old.join("foto.DNG").to_str().unwrap(), false),
                dest.join("foto.DNG").to_str().unwrap()
            );
            assert_eq!(
                relocated_path(old.to_str().unwrap(), true),
                dest.to_str().unwrap()
            );
            assert_eq!(
                startup_folder(old.to_str().unwrap(), "", "", false),
                dest.to_str().unwrap()
            );
            assert!(relocated_path(old.to_str().unwrap(), false).is_empty());
            assert!(
                relocated_path(root.join(key).join("foto.DNG").to_str().unwrap(), false).is_empty()
            );
            assert!(!old.exists());
        }
    }
    #[test]
    fn relocation_never_shadows_an_entry_or_leaves_the_project() {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path();
        fs::create_dir_all(root.join("01_ORG")).unwrap();
        fs::create_dir_all(root.join("raw")).unwrap();
        for file in [
            "raw/a.png",
            "01_ORG/a.png",
            "01_ORG/b.png",
            "01_ORG/notes.txt",
            "x.dng",
        ] {
            fs::write(root.join(file), file.as_bytes()).unwrap();
        }
        for file in [
            "raw/a.png",
            "raw/notes.txt",
            "other/b.png",
            "nested/raw/b.png",
            "raw/../x.dng",
            "raw/absent.png",
        ] {
            assert!(relocated_path(root.join(file).to_str().unwrap(), false).is_empty());
        }
        assert!(relocated_path("raw/b.png", false).is_empty());
        assert!(relocated_path(root.join("raw/b.png").to_str().unwrap(), true).is_empty());
        assert_eq!(fs::read(root.join("raw/a.png")).unwrap(), b"raw/a.png");
    }
    #[cfg(unix)]
    #[test]
    fn relocation_does_not_follow_a_link_out_of_the_session() {
        let root = tempfile::tempdir().unwrap();
        let other = tempfile::tempdir().unwrap();
        fs::create_dir(root.path().join("01_ORG")).unwrap();
        fs::write(other.path().join("pic.png"), b"external").unwrap();
        std::os::unix::fs::symlink(other.path(), root.path().join("01_ORG/external")).unwrap();
        assert!(
            relocated_path(
                root.path().join("raw/external/pic.png").to_str().unwrap(),
                false
            )
            .is_empty()
        );
        std::os::unix::fs::symlink(other.path().join("missing"), root.path().join("raw")).unwrap();
        fs::write(root.path().join("01_ORG/pic.png"), b"new").unwrap();
        assert!(
            relocated_path(root.path().join("raw/pic.png").to_str().unwrap(), false).is_empty()
        );
    }

    #[test]
    fn recent_paths_use_the_same_ascii_json_as_the_qt_settings() {
        assert_eq!(recent_roots(vec![]), "[]");
        assert_eq!(
            recent_roots(vec![r"G:\Proyecto ñ".to_owned(), "/📷 A".to_owned()]),
            r#"["G:\\Proyecto \u00f1", "/\ud83d\udcf7 A"]"#
        );
    }

    #[test]
    fn startup_resolves_an_existing_project_and_accepts_legacy_manifests() {
        let home = tempfile::tempdir().unwrap();
        let base = home.path().to_str().unwrap();
        let project = home.path().join("Sesión ñ");
        let value = "~/Sesión ñ";
        assert!(startup_folder(value, base, "", true).is_empty());
        assert!(!project.exists());
        fs::create_dir_all(project.join("config")).unwrap();
        let canonical = crate::session::root_path(&project).unwrap();
        let expected = canonical.to_str().unwrap();
        assert_eq!(startup_folder(value, base, "", false), expected);
        assert!(startup_folder(value, base, "", true).is_empty());
        fs::write(project.join("config/session.json"), b"{}").unwrap();
        assert_eq!(startup_folder(value, base, "", true), expected);
        fs::rename(project.join("config"), project.join("00_configuraciones")).unwrap();
        assert_eq!(startup_folder(value, base, "", true), expected);
        assert!(startup_folder(" ", base, "", false).is_empty());
    }

    #[test]
    fn temporary_entries_are_rejected_without_excluding_similarly_named_folders() {
        let home = tempfile::tempdir().unwrap();
        let base = home.path().to_str().unwrap();
        let tmp = home.path().join("tmp");
        let tmp = tmp.to_str().unwrap();
        for name in ["tmp/old", "tmp2", "probraw_profile_work"] {
            fs::create_dir_all(home.path().join(name)).unwrap();
        }
        for path in [
            "~/tmp",
            "~/tmp/old",
            "~/tmp2/../tmp/old",
            "~/probraw_profile_work",
        ] {
            assert!(startup_folder(path, base, tmp, false).is_empty());
        }
        assert!(!startup_folder("~/tmp2", base, tmp, false).is_empty());
    }

    #[test]
    fn folders_are_not_photos_and_a_single_subfolder_is_not_a_project() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path();
        let name = path.to_str().unwrap();
        for folder in ["01_ORG", "02_DRV", "fake.raw"] {
            fs::create_dir(path.join(folder)).unwrap();
        }
        assert!(!is_project(name));
        fs::create_dir(path.join("00_configuraciones")).unwrap();
        assert!(is_project(name));
        for file in [
            "Z.DnG",
            "a.png",
            ".hidden.TIFF",
            "a.png.probraw.json",
            ".jpg",
        ] {
            fs::write(path.join(file), b"").unwrap();
        }
        assert_eq!(filmstrip(name).unwrap(), [".hidden.TIFF", "a.png", "Z.DnG"]);
        assert!(filmstrip(path.join("missing").to_str().unwrap()).is_err());
    }

    #[test]
    fn every_photo_is_reachable_in_sorted_order_across_the_old_limit() {
        let dir = tempfile::tempdir().unwrap();
        let mut expected = Vec::new();
        for n in (0..533).rev() {
            let suffix = if n % 2 == 0 { "dng" } else { "TIFF" };
            let name = format!("Toma ñ {n:04}.{suffix}");
            fs::write(dir.path().join(&name), b"").unwrap();
            expected.push(name);
            if matches!(expected.len(), 499 | 500 | 501 | 533) {
                let visible = filmstrip(dir.path().to_str().unwrap()).unwrap();
                assert!(visible.iter().eq(expected.iter().rev()));
            }
        }
    }
}
