//! Match the input fields used by probraw.performance.detect_hardware on Darwin.
//! The CPU model and memory fields are read from /proc only in the reference.
#[cfg(target_os = "macos")]
use std::process::Command;

#[derive(Debug, PartialEq)]
pub struct System {
    pub cpus: usize,
    pub machine: String,
    pub processor: String,
    pub platform: String,
}

fn combine(cpus: usize, machine: &str, processor: &str, version: &str) -> Option<System> {
    if cpus == 0 || machine.is_empty() || version.is_empty() {
        return None;
    }
    let processor = if processor == "unknown" {
        ""
    } else {
        processor
    };
    let mut parts = vec!["macOS", version, machine];
    if !processor.is_empty() && machine != processor {
        parts.push(processor);
    }
    parts.push("64bit");
    Some(System {
        cpus,
        machine: machine.to_string(),
        processor: processor.to_string(),
        platform: parts.join("-"),
    })
}

#[cfg(target_os = "macos")]
pub fn detect() -> Option<System> {
    fn query(tool: &str, flag: &str) -> Option<String> {
        let out = Command::new(tool).arg(flag).output().ok()?;
        out.status.success().then_some(())?;
        Some(String::from_utf8(out.stdout).ok()?.trim().to_owned())
    }
    let cpus = std::thread::available_parallelism().ok()?.get();
    let machine = query("/usr/bin/uname", "-m")?;
    let processor = query("/usr/bin/uname", "-p").unwrap_or_default();
    let version = query("/usr/bin/sw_vers", "-productVersion")?;
    combine(cpus, &machine, &processor, &version)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn mac_platform_strings_preserve_processor_and_deduplicate_machine() {
        for (machine, processor, expected) in [
            ("arm64", "arm", "macOS-15.5-arm64-arm-64bit"),
            ("x86_64", "i386", "macOS-15.5-x86_64-i386-64bit"),
            ("arm64", "arm64", "macOS-15.5-arm64-64bit"),
            ("arm64", "unknown", "macOS-15.5-arm64-64bit"),
        ] {
            let info = combine(8, machine, processor, "15.5").unwrap();
            assert_eq!(info.platform, expected);
            assert_eq!(info.cpus, 8);
            assert_eq!(
                info.processor,
                if processor == "unknown" {
                    ""
                } else {
                    processor
                }
            );
        }
        assert!(combine(0, "arm64", "arm", "15.5").is_none());
    }
}
