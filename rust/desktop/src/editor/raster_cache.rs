//! Persistent linear TIFF/PNG/JPEG previews. Decoding a raster precedes any
//! recipe or display transform. The export path always opens the original.
use super::{Format, Photo, Raster, cache, port, raster};
use sha2::{Digest, Sha256};
use std::io::{BufReader, BufWriter, Read, Write};
use std::path::{Path, PathBuf};
use std::{fs, time::SystemTime};

const MAX_BYTES: u64 = 2 * 1024 * 1024 * 1024;
const MAX_ENTRIES: usize = 48;
const MAX_IMAGE: u64 = 256 * 1024 * 1024;

fn source_key(path: &Path, original: &str) -> String {
    let mut hash = Sha256::new();
    hash.update(b"raster-v1");
    hash.update(original.as_bytes());
    hash.update([match raster::format(path) {
        Some(Format::Png) => 0,
        Some(Format::Tiff) => 1,
        // Do not reuse pixels decoded before the JPEG stream reader.
        Some(Format::Jpeg) => 4,
        None => 3,
    }]);
    format!("{:x}", hash.finalize())
}

// One RGB plane in the same little-endian float32 NPY format as the reference.
fn header(w: u32, h: u32) -> [u8; 128] {
    let text = format!("{{'descr': '<f4', 'fortran_order': False, 'shape': ({h}, {w}, 3), }}");
    let mut bytes = [b' '; 128];
    bytes[..10].copy_from_slice(b"\x93NUMPY\x01\x00\x76\x00");
    bytes[10..10 + text.len()].copy_from_slice(text.as_bytes());
    bytes[127] = b'\n';
    bytes
}

fn valid_name(path: &Path) -> bool {
    let Some(name) = path.file_name().and_then(|f| f.to_str()) else {
        return false;
    };
    name.len() == 133
        && name.ends_with(".npy")
        && name.as_bytes()[64] == b'-'
        && name
            .bytes()
            .take(129)
            .enumerate()
            .all(|(i, b)| i == 64 || b.is_ascii_hexdigit())
}

fn entries(root: &Path) -> impl Iterator<Item = PathBuf> {
    fs::read_dir(root)
        .into_iter()
        .flatten()
        .flatten()
        .filter_map(|e| (e.file_type().ok()?.is_file() && valid_name(&e.path())).then(|| e.path()))
}

/// Clear only the entries written by store(). A bucket can also contain
/// unrelated files, which must survive even when a preview is corrupt.
pub(super) fn clear(base: &Path, stats: &mut crate::ffi::CacheStats) -> std::io::Result<()> {
    use super::cache_cleanup::{directory, remove_empty};
    let root = base.join("raster-v1");
    if !directory(base)? || !directory(&root)? {
        return Ok(());
    }
    for entry in fs::read_dir(&root)? {
        let entry = entry?;
        if entry.file_type()?.is_file() && valid_name(&entry.path()) {
            fs::remove_file(entry.path())?;
            stats.files += 1;
        }
    }
    remove_empty(&root)?;
    Ok(())
}

fn load(path: &Path, key: &str) -> Option<Raster> {
    let file = fs::File::open(path).ok()?;
    let size = file.metadata().ok()?.len();
    if !(140..=MAX_IMAGE).contains(&size) {
        return None;
    }
    let mut reader = BufReader::new(&file);
    let mut head = [0; 128];
    reader.read_exact(&mut head).ok()?;
    let dims = std::str::from_utf8(&head[10..])
        .ok()?
        .split_once("'shape': (")?
        .1;
    let (h, w) = dims.split_once(", 3),")?.0.split_once(", ")?;
    let (h, w) = (h.parse::<u32>().ok()?, w.parse::<u32>().ok()?);
    if head != header(w, h)
        || u64::from(h).checked_mul(u64::from(w))?.checked_mul(12)? != size - 128
    {
        return None;
    }
    let mut hash = Sha256::new();
    hash.update(key);
    hash.update(head);
    let n = ((size - 128) / 4) as usize;
    let mut rgb = Vec::with_capacity(n);
    let mut buf = [0u8; 16384];
    while rgb.len() < n {
        let step = ((n - rgb.len()) * 4).min(buf.len());
        let data = &mut buf[..step];
        reader.read_exact(data).ok()?;
        hash.update(&*data);
        rgb.extend(
            data.chunks_exact(4)
                .map(|p| f32::from_le_bytes(p.try_into().unwrap())),
        );
    }
    if path.file_name()?.to_str()? != format!("{key}-{:x}.npy", hash.finalize()) {
        return None;
    }
    if let Ok(handle) = fs::OpenOptions::new().write(true).open(path) {
        let _ = handle.set_modified(SystemTime::now());
    }
    Some(Raster {
        width: w,
        height: h,
        rgb,
        icc: None,
        software: None,
    })
}

fn store(root: &Path, key: &str, image: &Raster) -> std::io::Result<()> {
    if 128 + image.rgb.len() as u64 * 4 > MAX_IMAGE {
        return Ok(());
    }
    fs::create_dir_all(root)?;
    if root.is_symlink() {
        return Ok(());
    }
    let mut tmp = tempfile::NamedTempFile::new_in(root)?;
    let mut hash = Sha256::new();
    hash.update(key);
    {
        let mut writer = BufWriter::new(tmp.as_file_mut());
        let head = header(image.width, image.height);
        writer.write_all(&head)?;
        hash.update(head);
        let mut buf = Vec::with_capacity(16384);
        for values in image.rgb.chunks(4096) {
            buf.clear();
            buf.extend(values.iter().flat_map(|x| x.to_le_bytes()));
            writer.write_all(&buf)?;
            hash.update(&buf);
        }
        writer.flush()?;
    }
    let dest = root.join(format!("{key}-{:x}.npy", hash.finalize()));
    tmp.persist_noclobber(dest)?;
    let mut files = entries(root)
        .filter_map(|p| {
            let m = p.symlink_metadata().ok()?;
            Some((m.modified().ok()?, m.len(), p))
        })
        .collect::<Vec<_>>();
    files.sort_unstable_by_key(|row| row.0);
    let mut count = files.len();
    let mut bytes = files
        .iter()
        .fold(0u64, |sum, row| sum.saturating_add(row.1));
    for (_, size, path) in files {
        if count <= MAX_ENTRIES && bytes <= MAX_BYTES {
            break;
        }
        if fs::remove_file(path).is_ok() {
            count -= 1;
            bytes -= size;
        }
    }
    Ok(())
}

pub(super) fn open(path: &Path, photo: &Photo) -> super::Result<(Raster, bool)> {
    let unchanged = || {
        if port::sha256_file(path).map_err(|e| e.to_string())? != photo.original_hash {
            return Err("El original ha cambiado durante la lectura".to_owned());
        }
        Ok(())
    };
    let direct = || {
        let image = raster::read(path)?;
        unchanged()?;
        Ok::<_, String>(image)
    };
    let Some(base) = cache::directory() else {
        return Ok((direct()?, false));
    };
    let root = base.join("raster-v1");
    if base.is_symlink() || root.is_symlink() || photo.original_hash.is_empty() {
        return Ok((direct()?, false));
    }
    let key = source_key(path, &photo.original_hash);
    for entry in entries(&root) {
        if entry
            .file_name()
            .and_then(|s| s.to_str())
            .is_some_and(|s| s.starts_with(&key))
            && let Some(frame) = load(&entry, &key)
        {
            unchanged()?;
            return Ok((frame, true));
        }
    }
    let image = direct()?;
    if 128 + image.rgb.len() as u64 * 4 <= MAX_IMAGE {
        let _ = store(&root, &key, &image);
    }
    Ok((image, false))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_floats_and_corruption() {
        let dir = tempfile::tempdir().unwrap();
        let image = Raster {
            width: 1,
            height: 2,
            rgb: vec![0., 0.015, 0.2, 0.7, 1., 1.02],
            icc: None,
            software: None,
        };
        let key = source_key(Path::new("x.png"), "abc");
        store(dir.path(), &key, &image).unwrap();
        let file = entries(dir.path()).next().unwrap();
        let out = load(&file, &key).unwrap();
        assert_eq!((out.width, out.height), (1, 2));
        assert_eq!(out.rgb, image.rgb);
        assert!(load(&file, &source_key(Path::new("x.png"), "abcd")).is_none());
        let mut bytes = fs::read(&file).unwrap();
        bytes[130] ^= 1;
        fs::write(&file, &bytes).unwrap();
        assert!(load(&file, &key).is_none());
        fs::write(&file, &bytes[..129]).unwrap();
        assert!(load(&file, &key).is_none());
    }
    #[test]
    fn clear_keeps_unrelated_files_and_skips_links() {
        let parent = tempfile::tempdir().unwrap();
        let base = parent.path();
        let root = base.join("raster-v1");
        fs::create_dir(&root).unwrap();
        let keep = root.join("unrelated.npy");
        fs::write(&keep, b"original").unwrap();
        fs::write(
            root.join(format!("{}-{}.npy", "a".repeat(64), "b".repeat(64))),
            b"stale",
        )
        .unwrap();
        #[cfg(unix)]
        std::os::unix::fs::symlink(
            &keep,
            root.join(format!("{}-{}.npy", "c".repeat(64), "d".repeat(64))),
        )
        .unwrap();
        let mut stats = crate::ffi::CacheStats {
            files: 0,
            directories: 0,
            errors: vec![],
        };
        clear(base, &mut stats).unwrap();
        clear(base, &mut stats).unwrap();
        assert_eq!(stats.files, 1);
        assert_eq!(fs::read(keep).unwrap(), b"original");
        assert_eq!(
            fs::read_dir(root).unwrap().count(),
            1 + usize::from(cfg!(unix))
        );
    }
    #[test]
    fn keep_recent_files_and_unrelated_arrays() {
        let dir = tempfile::tempdir().unwrap();
        let other = dir.path().join("medicion.npy");
        fs::write(&other, b"other").unwrap();
        for n in 0..=MAX_ENTRIES {
            let image = Raster {
                width: 1,
                height: 1,
                rgb: vec![n as f32; 3],
                icc: None,
                software: None,
            };
            store(
                dir.path(),
                &source_key(Path::new("x.png"), &n.to_string()),
                &image,
            )
            .unwrap();
        }
        assert_eq!(entries(dir.path()).count(), MAX_ENTRIES);
        assert_eq!(fs::read(&other).unwrap(), b"other");
    }
}
