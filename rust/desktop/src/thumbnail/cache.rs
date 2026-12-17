//! Optional cache shared with the reference browser. No entry is used to
//! process an export or to take color measurements.
use super::Frame;
use sha2::{Digest, Sha256};
use std::env;
use std::fs::{self, File};
use std::io::BufReader;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

fn user_root() -> Option<PathBuf> {
    let path = env::var_os("PROBRAW_HOME")
        .or_else(|| {
            env::var_os(if cfg!(windows) {
                "LOCALAPPDATA"
            } else {
                "XDG_CACHE_HOME"
            })
        })
        .map(PathBuf::from)
        .or_else(|| {
            Some(
                PathBuf::from(env::var_os("HOME")?).join(if cfg!(target_os = "macos") {
                    "Library/Caches"
                } else {
                    ".cache"
                }),
            )
        })?;
    path.is_absolute().then(|| path.join("ProbRAW/thumbnails"))
}

fn identity(file: &Path, session: Option<&Path>) -> Option<String> {
    let metadata = file.metadata().ok()?;
    let time = metadata.modified().ok()?;
    let stamp = match time.duration_since(UNIX_EPOCH) {
        Ok(d) => d.as_nanos().to_string(),
        Err(e) => format!("-{}", e.duration().as_nanos()),
    };
    let path = file.to_str()?;
    #[cfg(windows)]
    let path = if let Some(unc) = path.strip_prefix(r"\\?\UNC\") {
        format!(r"\\{unc}")
    } else {
        path.strip_prefix(r"\\?\").unwrap_or(path).to_owned()
    };
    let id = match session.and_then(|top| file.strip_prefix(top).ok()) {
        Some(rel) => format!(
            "session:{}",
            rel.iter()
                .map(|p| p.to_str())
                .collect::<Option<Vec<_>>>()?
                .join("/")
        ),
        None => path.to_owned(),
    };
    let key = format!("{id}|{stamp}:{}|thumb-v4", metadata.len());
    Some(format!("{:x}", Sha256::digest(key.as_bytes())))
}

pub(super) fn locations(file: &Path, session: &Path, work: &Path) -> Vec<PathBuf> {
    let Ok(real) = file.canonicalize() else {
        return vec![];
    };
    // The active desktop uses a root-relative thumbnail identity. A copied
    // session can reuse its on-disk master without depending on the old drive.
    let top = session
        .is_absolute()
        .then(|| session.canonicalize().ok())
        .flatten();
    let Some(id) = identity(&real, top.as_deref()) else {
        return vec![];
    };
    let mut roots = Vec::new();
    if work.is_absolute()
        && session.is_absolute()
        && let Some(top) = top
        && real.starts_with(top)
        && work.starts_with(session)
    {
        roots.push(work.join("cache/thumbnails"));
    }
    roots.extend(user_root());
    roots
        .into_iter()
        .map(|dir| dir.join(&id[..2]).join(format!("{id}.png")))
        .collect()
}

pub(super) fn read(file: &Path) -> Option<Frame> {
    let meta = file.symlink_metadata().ok()?;
    if !meta.is_file() || meta.len() > 1024 * 1024 {
        return None;
    }
    let input = File::open(file).ok()?;
    let decoder = png::Decoder::new_with_limits(
        BufReader::new(&input),
        png::Limits {
            bytes: 2 * 1024 * 1024,
        },
    );
    let mut decoder = decoder.read_info().ok()?;
    let info = decoder.info();
    if !(1..=220).contains(&info.width)
        || !(1..=220).contains(&info.height)
        || info.color_type != png::ColorType::Rgb
        || info.bit_depth != png::BitDepth::Eight
    {
        return None;
    }
    let mut rgb = vec![0; decoder.output_buffer_size()];
    let info = decoder.next_frame(&mut rgb).ok()?;
    if info.buffer_size() != rgb.len()
        || rgb.len() != info.width as usize * info.height as usize * 3
    {
        return None;
    }
    if let Ok(handle) = fs::OpenOptions::new().write(true).open(file) {
        let _ = handle.set_modified(SystemTime::now());
    }
    Some(Frame {
        width: info.width,
        height: info.height,
        rgb,
        ..Frame::default()
    })
}

pub(super) fn store(file: &Path, frame: &Frame) -> std::io::Result<()> {
    let parent = file.parent().unwrap();
    fs::create_dir_all(parent)?;
    let mut tmp = tempfile::NamedTempFile::new_in(parent)?;
    {
        let mut encoder = png::Encoder::new(tmp.as_file_mut(), frame.width, frame.height);
        encoder.set_color(png::ColorType::Rgb);
        encoder.set_depth(png::BitDepth::Eight);
        let mut writer = encoder.write_header()?;
        writer.write_image_data(&frame.rgb)?;
        writer.finish()?;
    }
    tmp.persist_noclobber(file)?;
    static WRITES: AtomicUsize = AtomicUsize::new(0);
    if WRITES.fetch_add(1, Ordering::Relaxed) % 512 == 511 {
        trim(parent.parent().unwrap());
    }
    Ok(())
}

// Keep the browser's entry and byte limits. Consider only regular files in
// matching SHA-256 buckets, so a neighboring image can never become a victim.
fn trim(root: &Path) {
    if !root.symlink_metadata().is_ok_and(|m| m.is_dir()) {
        return;
    }
    let mut entries = Vec::new();
    let mut bytes = 0u64;
    for bucket in fs::read_dir(root).into_iter().flatten().flatten() {
        let name = bucket.file_name();
        let Some(prefix) = name.to_str() else {
            continue;
        };
        if prefix.len() != 2
            || !prefix.bytes().all(|c| c.is_ascii_hexdigit())
            || !bucket.file_type().is_ok_and(|t| t.is_dir())
        {
            continue;
        }
        for entry in fs::read_dir(bucket.path()).into_iter().flatten().flatten() {
            let name = entry.file_name();
            let Some(id) = name.to_str().and_then(|s| s.strip_suffix(".png")) else {
                continue;
            };
            if id.len() != 64
                || !id.starts_with(prefix)
                || !id.bytes().all(|c| c.is_ascii_hexdigit())
            {
                continue;
            }
            let Ok(m) = entry.path().symlink_metadata() else {
                continue;
            };
            if !m.is_file() {
                continue;
            }
            bytes = bytes.saturating_add(m.len());
            entries.push((m.modified().unwrap_or(UNIX_EPOCH), m.len(), entry.path()));
        }
    }
    entries.sort_unstable_by_key(|r| r.0);
    let mut count = entries.len();
    for (_, size, path) in entries {
        if count <= 4096 && bytes <= 512 * 1024 * 1024 {
            break;
        }
        if fs::remove_file(path).is_ok() {
            count -= 1;
            bytes -= size;
        }
    }
}
