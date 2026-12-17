//! Test the shared raster reader in a separate process, including its exact errors.
use serde_json::json;
use std::{
    io::{self, Write},
    path::Path,
};

fn main() -> io::Result<()> {
    let list: Vec<String> = serde_json::from_reader(io::stdin().lock())?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for name in list {
        let path = Path::new(&name);
        assert!(path.file_name().unwrap() == path.as_os_str());
        let meta = match chart_rs::raster::read(path) {
            Ok(image) => {
                let mut file =
                    io::BufWriter::new(std::fs::File::create_new(path.with_extension("rgb"))?);
                for sample in image.rgb {
                    file.write_all(&sample.to_le_bytes())?;
                }
                file.flush()?;
                json!([image.height, image.width, 3])
            }
            Err(error) => json!(error),
        };
        writeln!(out, "{}", meta)?;
    }
    out.flush()
}
