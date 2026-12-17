//! Coordinate local CLI writers before reserving names, reading a RAW history or
//! signing. The OS releases these locks on exit. Nothing is left in a photo folder.
use std::{collections::BTreeMap, fs, io, path::Path};

#[cfg(unix)]
mod platform {
    use super::*;
    use std::os::unix::fs::MetadataExt;

    pub(super) type Key = (u64, u64);
    pub(super) type Lease = fs::File;

    pub(super) fn key(dir: &Path) -> io::Result<Key> {
        let m = fs::metadata(dir)?;
        Ok((m.dev(), m.ino()))
    }

    pub(super) fn acquire(dir: &Path, expected: Key) -> io::Result<Lease> {
        let file = fs::File::open(dir)?;
        let m = file.metadata()?;
        if (m.dev(), m.ino()) != expected {
            return Err(io::Error::other("La carpeta cambió durante la operación"));
        }
        file.lock()?;
        Ok(file)
    }
}

#[cfg(windows)]
mod platform {
    use super::*;
    use sha2::{Digest, Sha256};
    use std::marker::PhantomData;
    use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle};
    use windows_sys::Win32::{
        Foundation::{WAIT_ABANDONED, WAIT_OBJECT_0},
        System::Threading::{CreateMutexW, INFINITE, ReleaseMutex, WaitForSingleObject},
    };

    pub(super) type Key = String;
    // Only the acquiring thread may release a Windows mutex.
    pub(super) struct Lease(OwnedHandle, PhantomData<*mut ()>);

    pub(super) fn key(dir: &Path) -> io::Result<Key> {
        let canonical = fs::canonicalize(dir)?;
        let path = canonical.to_string_lossy().to_lowercase();
        Ok(format!(
            r"Local\ProbRAW-batch-{:x}",
            Sha256::digest(path.as_bytes())
        ))
    }

    pub(super) fn acquire(_: &Path, name: Key) -> io::Result<Lease> {
        let wide: Vec<_> = name.encode_utf16().chain([0]).collect();
        // SAFETY: the name is NUL terminated, the handle is uniquely owned,
        // and waiting precedes any decisions about the contents of the folder.
        unsafe {
            let raw = CreateMutexW(std::ptr::null(), 0, wide.as_ptr());
            if raw.is_null() {
                return Err(io::Error::last_os_error());
            }
            let handle = OwnedHandle::from_raw_handle(raw);
            match WaitForSingleObject(raw, INFINITE) {
                WAIT_OBJECT_0 | WAIT_ABANDONED => Ok(Lease(handle, PhantomData)),
                _ => Err(io::Error::last_os_error()),
            }
        }
    }

    impl Drop for Lease {
        fn drop(&mut self) {
            // SAFETY: Lease cannot move to another thread and still holds its handle.
            unsafe { ReleaseMutex(self.0.as_raw_handle()) };
        }
    }
}

pub(super) struct Guard {
    _leases: Vec<platform::Lease>,
}

pub(super) fn acquire(dirs: &[&Path]) -> io::Result<Guard> {
    // Do not deadlock on aliases or on two batches with reversed input/output.
    let mut ordered = BTreeMap::new();
    for dir in dirs {
        ordered.insert(platform::key(dir)?, *dir);
    }
    Ok(Guard {
        _leases: ordered
            .into_iter()
            .map(|(key, dir)| platform::acquire(dir, key))
            .collect::<io::Result<_>>()?,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn aliases_lock_once_and_leave_no_files() {
        let temp = tempfile::tempdir().unwrap();
        let d = temp.path();
        fs::create_dir(d.join("sub")).unwrap();
        let locked = acquire(&[d, &d.join("sub/.."), &d.join("."), d]).unwrap();
        assert_eq!(locked._leases.len(), 1);
        drop(locked);
        assert_eq!(fs::read_dir(d).unwrap().count(), 1);
    }
}
