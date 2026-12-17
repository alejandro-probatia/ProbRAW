//! Clear the caches shared with the Python desktop. Only files with a
//! recognized cache key and extension belong to ProbRAW. Leave unrelated
//! files, external references, and measurements untouched.
use crate::ffi::CacheStats;
use std::fs;
use std::io::{self, ErrorKind};
use std::path::Path;

pub(super) fn directory(path: &Path) -> io::Result<bool> {
    let meta = match path.symlink_metadata() {
        Ok(meta) => meta,
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(false),
        Err(e) => return Err(e),
    };
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        // A junction is a reparse point even when is_symlink() is false.
        if meta.file_attributes() & 0x400 != 0 {
            return Ok(false);
        }
    }
    Ok(meta.is_dir())
}

pub(super) fn remove_empty(path: &Path) -> io::Result<bool> {
    match fs::remove_dir(path) {
        Ok(()) => Ok(true),
        Err(e) if matches!(e.kind(), ErrorKind::DirectoryNotEmpty | ErrorKind::NotFound) => {
            Ok(false)
        }
        Err(e) => Err(e),
    }
}

fn purge(base: &Path, section: &str, suffix: &str, stats: &mut CacheStats) -> io::Result<()> {
    let root = base.join(section);
    if !directory(&root)? {
        return Ok(());
    }
    let raw = section == "raw-demosaic";
    let tree = if raw {
        root.join("demosaic")
    } else {
        root.clone()
    };
    if directory(&tree)? {
        for bucket in fs::read_dir(&tree)? {
            let path = bucket?.path();
            let Some(prefix) = path.file_name().and_then(|n| n.to_str()) else {
                continue;
            };
            if prefix.len() != 2
                || !prefix.bytes().all(|c| c.is_ascii_hexdigit())
                || !directory(&path)?
            {
                continue;
            }
            for entry in fs::read_dir(&path)? {
                let entry = entry?;
                let name = entry.file_name();
                let Some(id) = name.to_str().and_then(|s| s.strip_suffix(suffix)) else {
                    continue;
                };
                if id.len() == 64
                    && id.starts_with(prefix)
                    && id.bytes().all(|c| c.is_ascii_hexdigit())
                    && entry.file_type()?.is_file()
                {
                    fs::remove_file(entry.path())?;
                    stats.files += 1;
                }
            }
            remove_empty(&path)?;
        }
        if raw {
            remove_empty(&tree)?;
        }
    }
    if remove_empty(&root)? {
        stats.directories += 1;
    }
    Ok(())
}

pub(super) fn clean(base: &Path, stats: &mut CacheStats) {
    match directory(base) {
        Ok(true) => {}
        Ok(false) => return,
        Err(e) => {
            stats.errors.push(format!("{}: {e}", base.display()));
            return;
        }
    }
    for (name, ext) in [
        ("previews", ".npy"),
        ("raw-demosaic", ".npy"),
        ("thumbnails", ".png"),
    ] {
        if let Err(e) = purge(base, name, ext, stats) {
            stats
                .errors
                .push(format!("{}: {e}", base.join(name).display()));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_removes_probraw_entries() {
        let folder = tempfile::tempdir().unwrap();
        let base = folder.path();
        for (dir, ext) in [
            ("previews", "npy"),
            ("raw-demosaic/demosaic", "npy"),
            ("thumbnails", "png"),
            ("mtf-roi", "npz"),
        ] {
            let bucket = base.join(dir).join("fa");
            fs::create_dir_all(&bucket).unwrap();
            fs::write(bucket.join(format!("{}.{ext}", "fa".repeat(32))), b"test").unwrap();
        }
        let other = base.join("thumbnails/fa/imagen.png");
        fs::write(&other, b"keep").unwrap();
        let mut stats = CacheStats {
            directories: 0,
            files: 0,
            errors: vec![],
        };
        clean(base, &mut stats);
        assert!(stats.errors.is_empty());
        assert_eq!((stats.directories, stats.files), (2, 3));
        assert_eq!(fs::read(other).unwrap(), b"keep");
        assert!(
            base.join("mtf-roi/fa")
                .join(format!("{}.npz", "fa".repeat(32)))
                .is_file()
        );
        assert!(!base.join("previews").exists());
        assert!(!base.join("raw-demosaic").exists());
    }
    #[cfg(unix)]
    #[test]
    fn linked_buckets_are_not_traversed() {
        let folder = tempfile::tempdir().unwrap();
        let outside = tempfile::tempdir().unwrap();
        let base = folder.path();
        let original = outside.path().join(format!("{}.png", "ab".repeat(32)));
        fs::write(&original, b"keep").unwrap();
        fs::create_dir(base.join("thumbnails")).unwrap();
        std::os::unix::fs::symlink(outside.path(), base.join("thumbnails/ab")).unwrap();
        let mut stats = CacheStats {
            directories: 0,
            files: 0,
            errors: vec![],
        };
        clean(base, &mut stats);
        assert_eq!(stats.files, 0);
        assert_eq!(fs::read(original).unwrap(), b"keep");
    }
}
