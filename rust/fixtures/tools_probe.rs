//! Disposable stand-in for command-line tools, compiled only by tools_verify.py.
use std::{env, io::Write, path::Path};

fn variable(name: &str) -> String {
    env::var(name).unwrap_or_default()
}

fn main() {
    let mut argv = env::args();
    let exe = argv.next().unwrap();
    let name = Path::new(&exe)
        .file_stem()
        .unwrap()
        .to_string_lossy()
        .to_lowercase();
    let args: Vec<_> = argv.collect();
    match name.as_str() {
        "colormgr" => {
            if args.first().map(String::as_str) == Some("get-devices-by-kind") {
                println!(
                    "Object Path: /fallback\nEnabled: Yes\nEmbedded: Yes\nObject Path: /primary\nMetadata: OutputPriority=primary\nProfile 1: /ignored\n Name\n  {}",
                    variable("PROBE_FALLBACK")
                );
            } else if args.last().map(String::as_str) == Some("/primary") {
                println!("Filename: {}", variable("PROBE_PRIMARY"));
            } else {
                println!("Filename: {}", variable("PROBE_OTHER"));
            }
        }
        "xprop" => println!("_ICC_PROFILE(CARDINAL) = {}", variable("PROBE_XPROP")),
        "cctiff" => println!("\r\n \t "),
        "exiftool" if variable("PROBE_INVALID") == "1" => {
            std::io::stdout().write_all(&[0x81, 0xff]).unwrap()
        }
        _ => {
            eprintln!("\r\n  {} {}   \rsecond line", name, args.join(", "));
            println!("third line");
            std::process::exit(7)
        }
    }
}
