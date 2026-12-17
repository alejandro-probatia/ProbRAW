//! Number arrays stored by numpy.savez. ZIP records use ZIP64 local headers
//! even for small entries. The central directory uses 32-bit sizes and the
//! operating system identifier of the writer.
use std::fmt::Display;
use std::io::Write;

pub fn header(dtype: &str, dimensions: impl Display) -> Option<Vec<u8>> {
    let text = format!("{{'descr': '{dtype}', 'fortran_order': False, 'shape': ({dimensions}), }}");
    let size = (text.len() + 10) / 64 * 64 + 64;
    let mut buf = b"\x93NUMPY\x01\x00".to_vec();
    buf.extend_from_slice(&u16::try_from(size - 10).ok()?.to_le_bytes());
    buf.extend_from_slice(text.as_bytes());
    buf.resize(size - 1, b' ');
    buf.push(b'\n');
    Some(buf)
}

pub fn write(mut file: impl Write, image: &[u8], metadata: &[u8]) -> std::io::Result<()> {
    let mut central = Vec::new();
    let mut offset = 0u32;
    for (name, bytes) in [("image.npy", image), ("meta.npy", metadata)] {
        let checksum = crc32fast::hash(bytes);
        let size = u32::try_from(bytes.len()).map_err(|_| std::io::ErrorKind::InvalidData)?;
        let version = if cfg!(windows) { 45u16 } else { 45 | (3 << 8) };
        // Both records carry the same method, flags, date (1980-01-01) and CRC.
        let mut common = Vec::from([45, 0, 0, 0, 0, 0, 0, 0, 33, 0]);
        common.extend(checksum.to_le_bytes());
        let name_len = (name.len() as u16).to_le_bytes();
        file.write_all(b"PK\x03\x04")?;
        file.write_all(&common)?;
        file.write_all(&[255; 8])?;
        file.write_all(&name_len)?;
        file.write_all(&20_u16.to_le_bytes())?;
        file.write_all(name.as_bytes())?;
        file.write_all(&[1, 0, 16, 0])?;
        file.write_all(&u64::from(size).to_le_bytes().repeat(2))?;
        file.write_all(bytes)?;

        central.extend(*b"PK\x01\x02");
        central.extend(version.to_le_bytes());
        central.extend(&common);
        central.extend(size.to_le_bytes().repeat(2));
        central.extend(name_len);
        central.extend([0; 8]);
        central.extend((0o600_u32 << 16).to_le_bytes());
        central.extend(offset.to_le_bytes());
        central.extend(name.as_bytes());
        offset = offset
            .checked_add(50 + name.len() as u32)
            .and_then(|v| v.checked_add(size))
            .ok_or(std::io::ErrorKind::InvalidData)?;
    }
    file.write_all(&central)?;
    file.write_all(b"PK\x05\x06\0\0\0\0\x02\0\x02\0")?;
    file.write_all(&(central.len() as u32).to_le_bytes())?;
    file.write_all(&offset.to_le_bytes())?;
    file.write_all(&[0, 0])?;
    file.flush()
}
