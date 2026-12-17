//! MTF pixel pitch. Estimate only from sensor metadata, never print DPI or preview pixels.
use serde_json::Value;

#[derive(Clone, Copy, Debug, PartialEq)]
struct Estimate(pub f64, pub &'static str);

fn first<T>(exif: &Value, keys: &[&str], parse: impl Fn(&Value) -> Option<T>) -> Option<T> {
    keys.iter().find_map(|key| exif.get(*key).and_then(&parse))
}

fn number(value: &Value) -> Option<f64> {
    let result = if let Some(x) = value.as_f64() {
        x
    } else {
        let raw = value.as_str()?.split_whitespace().next()?.replace(',', ".");
        if let Some((n, d)) = raw.split_once('/') {
            n.parse::<f64>().ok()? / d.parse::<f64>().ok()?
        } else {
            raw.parse::<f64>().ok()?
        }
    };
    (result.is_finite() && result > 0.).then_some(result)
}

fn mm(value: &Value) -> Option<f64> {
    let n = number(value)?;
    let unit = value
        .as_str()
        .and_then(|s| s.split_whitespace().nth(1))
        .unwrap_or("")
        .to_lowercase();
    match unit.trim_end_matches('.') {
        "um" | "µm" | "μm" | "microns" | "micrometers" | "micrometres" => Some(n / 1000.),
        "cm" | "centimeters" | "centimetres" => Some(n * 10.),
        "in" | "inch" | "inches" | "\"" => Some(n * 25.4),
        "" | "mm" | "millimeters" | "millimetres" => Some(n),
        _ => None,
    }
}

fn unit_um(value: &Value) -> Option<f64> {
    if let Some(n) = value.as_f64() {
        return match n {
            2. => Some(25400.),
            3. => Some(10000.),
            4. => Some(1000.),
            5. => Some(1.),
            _ => None,
        };
    }
    let text = value.as_str()?.trim().to_lowercase();
    match text.as_str() {
        "2" | "inch" | "inches" | "in" => Some(25400.),
        "3" | "cm" | "centimeter" | "centimeters" | "centimetre" | "centimetres" => Some(10000.),
        "4" | "mm" | "millimeter" | "millimeters" | "millimetre" | "millimetres" => Some(1000.),
        "5" | "um" | "µm" | "μm" | "micron" | "microns" | "micrometer" | "micrometre"
        | "micrometers" | "micrometres" => Some(1.),
        _ => None,
    }
}

fn physical(value: f64) -> Option<f64> {
    (0.1..=30.).contains(&value).then_some(value)
}

fn axes(x: Option<f64>, y: Option<f64>, labels: [&'static str; 3]) -> Option<Estimate> {
    match (x, y) {
        (Some(a), Some(b)) => Some(Estimate((a + b) / 2., labels[2])),
        (Some(a), _) => Some(Estimate(a, labels[0])),
        (_, Some(b)) => Some(Estimate(b, labels[1])),
        _ => None,
    }
}

fn estimate(exif: &Value, raster: [u32; 2]) -> Option<Estimate> {
    // Never pair one RAW dimension with a height from a scaled thumbnail.
    let pixels = |key: &str| {
        let v = exif.get(key)?;
        v.as_u64()
            .and_then(|n| u32::try_from(n).ok())
            .or_else(|| v.as_str()?.trim().parse().ok())
            .filter(|&n| n > 0)
    };
    let [w, h] = [
        ["RawImageFullWidth", "RawImageFullHeight"],
        ["ImageWidth", "ImageHeight"],
        ["ExifImageWidth", "ExifImageHeight"],
    ]
    .into_iter()
    .find_map(|[x, y]| Some([pixels(x)?, pixels(y)?]))
    .unwrap_or(raster);
    let (w, h) = (f64::from(w), f64::from(h));
    let sensor = |keys: &[&str], px| physical(first(exif, keys, mm)? * 1000. / px);
    if let Some(value) = axes(
        sensor(
            &[
                "SensorWidth",
                "Sensor Width",
                "SensorSizeWidth",
                "SensorPhysicalWidth",
                "FocalPlaneXSize",
            ],
            w,
        ),
        sensor(
            &[
                "SensorHeight",
                "Sensor Height",
                "SensorSizeHeight",
                "SensorPhysicalHeight",
                "FocalPlaneYSize",
            ],
            h,
        ),
        ["sensor_width", "sensor_height", "sensor_width_height"],
    ) {
        return Some(value);
    }
    if let Some(unit) = first(
        exif,
        &["FocalPlaneResolutionUnit", "Focal Plane Resolution Unit"],
        unit_um,
    ) {
        let axis = |keys: &[&str]| physical(unit / first(exif, keys, number)?);
        if let Some(value) = axes(
            axis(&[
                "FocalPlaneXResolution",
                "Focal Plane X Resolution",
                "FocalPlaneResolutionX",
            ]),
            axis(&[
                "FocalPlaneYResolution",
                "Focal Plane Y Resolution",
                "FocalPlaneResolutionY",
            ]),
            ["focal_plane_resolution"; 3],
        ) {
            return Some(value);
        }
    }
    if w == 0. || h == 0. {
        return None;
    }
    let scale = first(
        exif,
        &[
            "ScaleFactor35efl",
            "ScaleFactor35EFL",
            "Scale Factor To 35 mm Equivalent",
        ],
        number,
    )
    .or_else(|| {
        let focal = first(exif, &["FocalLength", "Focal Length"], mm)?;
        let equiv = first(
            exif,
            &[
                "FocalLengthIn35mmFormat",
                "FocalLength35efl",
                "FocalLength35EFL",
                "Focal Length In 35mm Format",
            ],
            mm,
        )?;
        Some(equiv / focal)
    })?;
    let ratio = w / h;
    let height = (43.266_615_305_567_875 / scale) / (ratio * ratio + 1.).sqrt();
    axes(
        physical(height * ratio * 1000. / w),
        physical(height * 1000. / h),
        ["35mm_equivalent"; 3],
    )
}

pub(crate) fn sensor_pitch(width: u32, height: u32, mm_x: f64, mm_y: f64) -> f64 {
    let axis = |mm, px| {
        let v = mm * 1000. / f64::from(px);
        (0.1..=50.).contains(&v).then_some(v)
    };
    axes(
        axis(mm_x, width),
        axis(mm_y, height),
        ["manual_sensor_size"; 3],
    )
    .map_or(0., |value| value.0)
}

use super::Editor;
use crate::ffi::SensorEstimate;
use std::{
    io::{Read, Seek},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

fn read_metadata(path: &Path, cancel: &AtomicBool) -> Option<Value> {
    let exe = crate::desktop_tool(&["exiftool"])?;
    let mut command = Command::new(exe);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut result = tempfile::tempfile().ok()?;
    // Ask only for the tags needed here. Raw dimensions must take precedence
    // over ExifImageWidth/Height from a camera's JPEG thumbnail.
    command.args([
        "-json",
        "-RawImageFullWidth",
        "-RawImageFullHeight",
        "-ImageWidth",
        "-ImageHeight",
        "-ExifImageWidth",
        "-ExifImageHeight",
        "-SensorWidth",
        "-SensorHeight",
        "-SensorSizeWidth",
        "-SensorSizeHeight",
        "-SensorPhysicalWidth",
        "-SensorPhysicalHeight",
        "-FocalPlaneXSize",
        "-FocalPlaneYSize",
        "-FocalPlaneXResolution",
        "-FocalPlaneYResolution",
        "-FocalPlaneResolutionX",
        "-FocalPlaneResolutionY",
        "-FocalPlaneResolutionUnit",
        "-ScaleFactor35efl",
        "-FocalLength",
        "-FocalLengthIn35mmFormat",
        "-FocalLength35efl",
        "--",
    ]);
    if cancel.load(Ordering::Relaxed) {
        return None;
    }
    let mut child = command
        .arg(path)
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .stdout(Stdio::from(result.try_clone().ok()?))
        .spawn()
        .ok()?;
    let start = Instant::now();
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(_)) => return None,
            Ok(None)
                if !cancel.load(Ordering::Relaxed) && start.elapsed() < Duration::from_secs(10) =>
            {
                thread::sleep(Duration::from_millis(15))
            }
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
        }
    }
    result.rewind().ok()?;
    let data: Vec<Value> = serde_json::from_reader(result.take(512 * 1024)).ok()?;
    data.into_iter().next()
}

pub struct SensorProbe {
    path: PathBuf,
    hash: String,
    cancel: Arc<AtomicBool>,
    worker: Option<JoinHandle<Option<Estimate>>>,
}

impl Drop for SensorProbe {
    fn drop(&mut self) {
        self.cancel.store(true, Ordering::Relaxed);
    }
}

impl Editor {
    pub fn sensor_identity(&self) -> &str {
        &self.photo.original_hash
    }
    pub fn sensor_extent(&self) -> [u32; 2] {
        if self.overview {
            return [0, 0];
        }
        self.image
            .as_ref()
            .map_or([0, 0], |image| [image.width, image.height])
    }
    pub fn start_pitch(&self) -> Box<SensorProbe> {
        let path = self.path.clone();
        let hash = self.photo.original_hash.clone();
        let cancel = Arc::new(AtomicBool::new(false));
        let token = Arc::clone(&cancel);
        let size = self.sensor_extent();
        let worker = if size.contains(&0) || path.as_os_str().is_empty() || hash.is_empty() {
            None
        } else {
            thread::Builder::new()
                .name("sensor-mtf".into())
                .spawn(move || {
                    let info = read_metadata(&path, &token)?;
                    let value = estimate(&info, size)?;
                    // A replaced original must never supply the scale of a previous frame.
                    if token.load(Ordering::Relaxed)
                        || core_rs::port::sha256_file(&path).ok()? != hash
                    {
                        return None;
                    }
                    Some(value)
                })
                .ok()
        };
        Box::new(SensorProbe {
            path: self.path.clone(),
            hash: self.photo.original_hash.clone(),
            worker,
            cancel,
        })
    }
    pub fn poll_pitch(&self, probe: &mut SensorProbe) -> SensorEstimate {
        let mut result = SensorEstimate {
            pending: false,
            pitch: 0.,
            origin: String::new(),
        };
        if self.path != probe.path || self.photo.original_hash != probe.hash || self.overview {
            probe.cancel.store(true, Ordering::Relaxed);
            return result;
        }
        if probe.worker.as_ref().is_some_and(|job| !job.is_finished()) {
            result.pending = true;
        } else if let Some(Estimate(p, source)) = probe
            .worker
            .take()
            .and_then(|work| work.join().ok().flatten())
        {
            result.pitch = p;
            result.origin = source.to_string();
        }
        result
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn full_sensor_wins_over_exif_preview_and_focal_plane() {
        let data = json!({"RawImageFullWidth":"8256","RawImageFullHeight":5504,
          "ImageWidth":720,"ImageHeight":480,"FocalPlaneXResolution":5080,"FocalPlaneResolutionUnit":"inches",
          "SensorWidth":"35.9 mm","SensorHeight":"23.9 mm"});
        let Estimate(value, origin) = estimate(&data, [600, 400]).unwrap();
        assert_eq!(origin, "sensor_width_height");
        assert!((value - (35900. / 8256. + 23900. / 5504.) / 2.).abs() < 1e-12);
    }

    #[test]
    fn physical_lengths_and_one_axis_sensors() {
        for width in [
            json!("25400 µm"),
            json!("2,54 cm"),
            json!(25.4),
            json!("1 in"),
            json!("254/10 mm"),
        ] {
            assert_eq!(
                estimate(&json!({"SensorWidth":width}), [5080, 3000]),
                Some(Estimate(5., "sensor_width"))
            );
        }
        assert_eq!(
            estimate(
                &json!({"SensorWidth":"6000 pixels","SensorHeight":"20 mm"}),
                [6000, 4000]
            ),
            Some(Estimate(5., "sensor_height"))
        );
        assert_eq!(
            estimate(
                &json!({"SensorPhysicalWidth":"9999 mm","FocalPlaneYSize":"20 mm"}),
                [6000, 4000]
            ),
            Some(Estimate(5., "sensor_height"))
        );
    }

    #[test]
    fn resolution_uses_focal_plane_units_only() {
        for (v, unit) in [
            (json!("10160/2"), json!("inches")),
            (json!(2000), json!("cm")),
            (json!(200), json!(4)),
            (json!("0,2"), json!("µm")),
        ] {
            let data = json!({"FocalPlaneXResolution":v,"FocalPlaneResolutionUnit":unit,"ScaleFactor35efl":2});
            assert_eq!(
                estimate(&data, [6000, 4000]),
                Some(Estimate(5., "focal_plane_resolution"))
            );
        }
        assert_eq!(
            estimate(
                &json!({"Focal Plane X Resolution":"25400/4", "FocalPlaneYResolution": 5080, "FocalPlaneResolutionUnit":2}),
                [0, 0]
            ),
            Some(Estimate(4.5, "focal_plane_resolution"))
        );
    }

    #[test]
    fn focal_length_fallback_matches_known_equivalent() {
        for data in [
            json!({"FocalLength":"30.0 mm","FocalLengthIn35mmFormat":"45 mm"}),
            json!({"ScaleFactor35EFL":1.5}),
        ] {
            let Estimate(value, origin) = estimate(&data, [6000, 4000]).unwrap();
            assert_eq!(origin, "35mm_equivalent");
            assert!((value - 4.).abs() < 1e-12);
        }
    }

    #[test]
    fn reject_print_resolution_unknown_units_broken_fractions_and_outliers() {
        for data in [
            json!({"XResolution":5080,"ResolutionUnit":2}),
            json!({"FocalPlaneXResolution":5080,"FocalPlaneResolutionUnit":1}),
            json!({"SensorWidth":"0/0 mm","SensorHeight":"NaN mm","ScaleFactor35efl":"Infinity"}),
            json!({"SensorWidth":"4000 mm"}),
            json!({"FocalPlaneXResolution":"5/0","FocalPlaneResolutionUnit":2}),
            json!({"FocalLength":0,"FocalLengthIn35mmFormat":50}),
            json!({"SensorWidth":"2 pixels"}),
        ] {
            assert_eq!(estimate(&data, [100, 100]), None);
        }
        assert_eq!(sensor_pitch(6000, 4000, 36., 24.), 6.);
        assert_eq!(sensor_pitch(600, 400, 36., 24.), 0.);
    }

    #[test]
    fn pending_result_cannot_cross_a_changed_document_or_an_overview() {
        let mut editor = Editor::new();
        editor.path = "same.tif".into();
        let mut job = SensorProbe {
            path: editor.path.clone(),
            hash: "previous".into(),
            cancel: Arc::new(AtomicBool::new(false)),
            worker: Some(thread::spawn(|| Some(Estimate(5., "sensor_width")))),
        };
        assert_eq!(editor.poll_pitch(&mut job).pitch, 0.);
        assert!(job.cancel.load(Ordering::Relaxed));
        editor.overview = true;
        assert_eq!(editor.sensor_extent(), [0, 0]);
        assert!(editor.start_pitch().worker.is_none());
    }
}
