//! Test-only barrier for two real ArgyllCMS colprof processes. Each receives
//! its caller's own directory, standard streams, arguments and unmodified TI3.
//! Neither process has access through this tool to the other profile.
use std::{
    env, fs, io,
    path::PathBuf,
    process::{self, Command},
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

fn main() -> io::Result<()> {
    let own = match env::var("PAIR_CLIENT").unwrap().as_str() {
        "rust" => "rust",
        "python" => "python",
        _ => panic!("invalid client"),
    };
    let tool = PathBuf::from(env::var_os("PAIR_ARGYLL").unwrap());
    assert!(tool.is_absolute() && tool.is_file() && tool != env::current_exe()?);
    let barrier = PathBuf::from(env::var_os("PAIR_CLOCK").unwrap());
    assert!(barrier.is_absolute() && barrier.is_dir());
    let args: Vec<_> = env::args_os().skip(1).collect();
    assert_eq!(args.last().unwrap(), "camera_profile");
    let archive = barrier.join(own);
    fs::create_dir(&archive)?;
    fs::copy("camera_profile.ti3", archive.join("input.ti3"))?;
    fs::write(archive.join("args"), format!("{args:?}"))?;
    fs::write(archive.join("ready"), "")?;
    let limit = Instant::now() + Duration::from_secs(90);
    let mark = barrier.join("launch");
    while !mark.is_file() {
        assert!(Instant::now() < limit, "pair timeout");
        thread::sleep(Duration::from_millis(5));
    }
    let nanos = fs::read_to_string(mark)?.parse::<u64>().unwrap();
    let target = UNIX_EPOCH + Duration::from_nanos(nanos);
    if let Ok(delay) = target.duration_since(SystemTime::now()) {
        assert!(delay < Duration::from_secs(3));
        thread::sleep(delay);
    }
    let mut command = Command::new(tool);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let start = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let status = command.args(args).status()?;
    let end = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    fs::write(archive.join("interval"), format!("{start} {end}"))?;
    if status.success() {
        let profile = ["camera_profile.icc", "camera_profile.icm"]
            .into_iter()
            .find(|p| std::path::Path::new(p).is_file())
            .unwrap();
        fs::copy(profile, archive.join("output.icc"))?;
    }
    process::exit(status.code().unwrap_or(1))
}
