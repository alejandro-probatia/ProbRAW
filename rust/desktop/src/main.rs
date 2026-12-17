//! Qt owns its widgets. Rust owns document state, calculations and filesystem access.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
mod adjustments;
mod browser;
use browser::{filmstrip, is_project, recent_roots, relocated_path, startup_folder};
mod calibrate;
mod delivery;
mod editor;
use editor::{SensorProbe, illuminants, sensor_pitch};
mod gamut;
mod geometry;
use geometry::crop_axis;
mod tiff_threads;
use gamut::gamut_pair;
mod metadata;
#[path = "../../shared/methods.rs"]
mod methods;
#[path = "../../shared/white_balance.rs"]
mod white_balance;
use metadata::metadata_display;
mod photo;
mod preferences;
#[path = "../../shared/profile.rs"]
mod profile;
use preferences::{active_monitor, configure, detected_monitor, identity_files, monitor_status};
mod screen;
mod session;
mod thumbnail;
mod viewport;
use adjustments::tone_plot;
use editor::catalogue::{catalogue, chart_reference, swatch};
use editor::{EdgeSearch, Editor, ExportTarget, prefetch_preview};
use thumbnail::{embedded_preview, thumbnail_badges, thumbnail_raster};
use viewport::{control_rows, view_layout, viewer_bar_spacing};

#[cxx::bridge(namespace = "probraw")]
mod ffi {
    struct QaComparison {
        report: String,
        summary: String,
        status: String,
    }
    struct RawMethod {
        id: String,
        caption: String,
        available: bool,
    }
    struct SensorEstimate {
        pending: bool,
        pitch: f64,
        origin: String,
    }
    struct NeutralReading {
        label: String,
        status: String,
    }
    struct CropAxis {
        start: u32,
        length: u32,
    }
    struct ViewRequest {
        width: f64,
        height: f64,
        columns: f64,
        rows: f64,
        zoom: f64,
        dx: f64,
        dy: f64,
        angle: f64,
        actual_pixels: bool,
        device_ratio: f64,
    }
    struct ViewLayout {
        zoom: f64,
        scale: f64,
        width: f64,
        height: f64,
        dx: f64,
        dy: f64,
        can_pan: bool,
        grid_alpha: u8,
    }
    struct DirectOptions {
        folder: String,
        codec: String,
        workers: i32,
        apply: bool,
        reference: String,
    }
    #[derive(Clone, Default)]
    struct CacheActivity {
        total: usize,
        created: usize,
        reused: usize,
        failed: usize,
        current: String,
        stopping: bool,
    }
    struct CacheStats {
        files: u64,
        directories: u64,
        errors: Vec<String>,
    }
    struct ProfileSetup {
        it8: bool,
        minimum: f64,
        fallback: bool,
        model: String,
        quality: String,
        extra: String,
    }
    struct ProfileControls {
        project: String,
        reference: String,
        chart: String,
        setup: ProfileSetup,
    }
    struct Startup {
        image: String,
        recipe: String,
        check: String,
        inspect: bool,
        balance: bool,
        session: bool,
        layout: bool,
    }
    #[derive(Clone, Copy, Debug, PartialEq)]
    struct Settings {
        exposure: f64,
        curve: u8,
        gamma: f64,
        profiling: bool,
        linear: bool,
    }
    struct BatchResult {
        payload: String,
        status: String,
        detail: String,
    }
    #[derive(Default)]
    struct RowEvent {
        index: i32,
        stage: i32,
        record: String,
        error: String,
    }
    #[derive(Default)]
    struct Frame {
        // A patch replaces only these source coordinates in the current image.
        patch: bool,
        origin_x: u32,
        origin_y: u32,
        width: u32,
        height: u32,
        rgb: Vec<u8>,
        display: Vec<u8>,
        colorimetric: Vec<u8>,
        display_status: String,
        histogram: Vec<u32>,
        tone_histogram: Vec<u32>,
        description: String,
    }
    extern "Rust" {
        type Editor;
        type SensorProbe;
        fn sensor_identity(self: &Editor) -> &str;
        fn sensor_extent(self: &Editor) -> [u32; 2];
        fn start_pitch(self: &Editor) -> Box<SensorProbe>;
        fn poll_pitch(self: &Editor, probe: &mut SensorProbe) -> SensorEstimate;
        type ExportTarget;
        fn mtf_target(self: &Editor, selected: &str) -> Result<Box<ExportTarget>>;
        fn save_mtf_csv(
            self: &Editor,
            target: &ExportTarget,
            measurement: &str,
            pitch: f64,
            origin: &str,
        ) -> Result<()>;
        fn png_suggestion(self: &Editor) -> String;
        fn png_target(self: &Editor, selected: &str) -> Result<Box<ExportTarget>>;
        fn output_path(self: &ExportTarget) -> String;
        fn replaces_file(self: &ExportTarget) -> bool;
        fn save_png(
            self: &ExportTarget,
            width: u32,
            height: u32,
            stride: usize,
            rgb: &[u8],
        ) -> Result<()>;
        fn configure(data: &str, secret: &str, certificate_secret: &str) -> Result<()>;
        fn gamut_pair(a: &str, b: &str) -> Result<String>;
        fn crop_axis(start: f64, length: f64, size: u32) -> CropAxis;
        fn view_layout(request: ViewRequest) -> ViewLayout;
        fn viewer_bar_spacing(available: i32, reserved: i32, gaps: i32) -> i32;
        fn control_rows(min_widths: &[i32], width: i32, spacing: i32) -> Vec<i32>;
        fn filmstrip(path: &str) -> Result<Vec<String>>;
        fn is_project(path: &str) -> bool;
        fn relocated_path(path: &str, directory: bool) -> String;
        fn recent_roots(roots: Vec<String>) -> String;
        fn startup_folder(value: &str, home: &str, temp: &str, session: bool) -> String;
        fn select_controls(self: &mut Editor, path: &str) -> Result<()>;
        fn selecting(self: &Editor) -> bool;
        fn start_selection(self: &mut Editor, path: &str) -> Result<()>;
        fn discard_selection(self: &mut Editor) -> Result<bool>;
        fn release_selection(self: &mut Editor) -> Result<()>;
        fn embedded_preview(path: &str) -> Frame;
        fn thumbnail_badges(path: &str) -> u8;
        fn preview_input(self: &Editor) -> String;
        fn prefetch_preview(path: &str, recipe: &str, input: &str) -> Result<bool>;
        fn thumbnail_raster(path: &str, side: u32, session: &str, work: &str) -> Frame;
        fn tone_plot(data: &str, black: f64, white: f64, dragging: bool) -> Vec<f32>;
        fn raw_methods() -> Vec<RawMethod>;
        fn active_monitor() -> String;
        fn monitor_status(auto_mode: bool, file: &str, detected: &str) -> String;
        fn detected_monitor() -> String;
        fn identity_files(passphrase: &str) -> Result<String>;
        fn clear_cache(self: &Editor) -> Result<u64>;
        fn clear_view_caches(self: &mut Editor) -> Result<CacheStats>;
        fn set_method(self: &mut Editor, method: &str) -> Result<()>;
        fn change_decode(
            self: &mut Editor,
            four: bool,
            border: i32,
            passes: i32,
            mode: &str,
            level: i32,
        ) -> Result<()>;
        fn catalogue(path: &str) -> Result<String>;
        fn swatch(l: f64, a: f64, b: f64) -> u32;
        fn save_catalogue(self: &mut Editor, request: &str) -> Result<String>;
        fn chart_reference(path: &str) -> Result<String>;
        fn sensor_pitch(width: u32, height: u32, mm_x: f64, mm_y: f64) -> f64;
        fn activate_session(self: &mut Editor, root: &str, create: bool) -> Result<String>;
        fn save_session(
            self: &mut Editor,
            name: &str,
            illumination: &str,
            capture: &str,
            changes: &str,
        ) -> Result<String>;
        fn edit_queue(
            self: &mut Editor,
            action: &str,
            sources: Vec<String>,
            rows: Vec<i32>,
            changes: &str,
        ) -> Result<String>;
        fn start_image(self: &mut Editor, path: &str, recipe: &str) -> Result<()>;
        fn sync_direct(self: &mut Editor) -> Result<bool>;
        fn saved_photo(self: &Editor) -> bool;
        fn start_overview(self: &mut Editor, path: &str, strip: bool) -> Result<()>;
        fn is_overview(self: &Editor) -> bool;
        fn refine_source(self: &mut Editor) -> Result<()>;
        fn preview_cached(self: &Editor) -> bool;
        fn finish_image(self: &mut Editor, wait: bool) -> Result<String>;
        fn load_recipe(self: &mut Editor, path: &str) -> Result<Settings>;
        fn reset_recipe(self: &mut Editor) -> Result<()>;
        fn recipe_file(self: &Editor) -> &str;
        fn bind_recipe_file(self: &mut Editor, path: &str);
        fn save_recipe(self: &Editor, path: &str) -> Result<String>;
        fn save_control_recipe(
            self: &Editor,
            path: &str,
            reference: &str,
            options: &ProfileSetup,
        ) -> Result<String>;
        fn settings(self: &Editor) -> Settings;
        fn change(self: &mut Editor, settings: Settings) -> Result<()>;
        fn can_undo(self: &Editor, redo: bool) -> bool;
        fn clear_adjustments(self: &mut Editor) -> Result<()>;
        fn undo(self: &mut Editor, redo: bool) -> Settings;
        fn balance_hint(self: &Editor) -> String;
        fn balance(self: &Editor) -> String;
        fn change_balance(self: &mut Editor, values: &str) -> Result<()>;
        fn set_balance(self: &mut Editor, values: &str, camera: bool) -> Result<()>;
        fn format_measurement(
            self: &Editor,
            measurement: &str,
            pitch: f64,
            origin: &str,
            csv: bool,
        ) -> Result<String>;
        fn save_measurement(
            self: &mut Editor,
            measurement: &str,
            pitch: f64,
            origin: &str,
            session_name: &str,
        ) -> Result<bool>;
        fn measurement_tables(
            self: &Editor,
            measurement: &str,
            pitch: f64,
            origin: &str,
        ) -> Result<String>;
        fn restore_measurement(self: &Editor) -> String;
        fn saved_measurement(self: &Editor, file: &str) -> Result<String>;
        fn current_measurement(self: &EdgeSearch) -> Result<String>;
        type EdgeSearch;
        fn auto_edge(self: &Editor, x: u32, y: u32, w: u32, h: u32) -> Result<Box<EdgeSearch>>;
        fn step(self: &mut EdgeSearch);
        fn count(self: &EdgeSearch) -> usize;
        fn evaluated(self: &EdgeSearch) -> usize;
        fn next_amount(self: &EdgeSearch) -> i32;
        fn next_radius(self: &EdgeSearch) -> i32;
        fn optimal(self: &EdgeSearch) -> Result<String>;
        fn cache_activity(self: &Editor) -> CacheActivity;
        fn cancel_cache(self: &Editor);
        fn cache_images(self: &mut Editor, entries: Vec<String>) -> Result<()>;
        fn set_block(self: &mut Editor, detail: bool, payload: &str) -> Result<()>;
        fn full_detail(self: &mut Editor) -> bool;
        fn sample_state(self: &Editor) -> Result<String>;
        fn sample_action(self: &mut Editor, cmd: &str) -> Result<String>;
        fn take_samples(self: &mut Editor, wait: bool) -> Result<String>;
        fn copy_thumbnail(self: &mut Editor, path: &str, category: &str) -> Result<()>;
        fn has_thumbnail(self: &Editor) -> bool;
        fn paste_thumbnails(self: &mut Editor, targets: Vec<String>, live: bool) -> Result<u32>;
        fn has_clipboard(self: &Editor, kind: &str) -> bool;
        fn initialize_controls(self: &mut Editor, controls: &ProfileControls) -> Result<()>;
        fn named_profile(
            self: &mut Editor,
            kind: &str,
            action: i32,
            label: &str,
            targets: Vec<String>,
            controls: &ProfileControls,
        ) -> Result<String>;
        fn adjust(self: &mut Editor, detail: bool, key: &str, value: f64) -> Result<()>;
        fn decoding(self: &Editor) -> bool;
        fn warnings(self: &Editor) -> String;
        fn preview_tone(self: &mut Editor, render: &str) -> Result<()>;
        fn request(self: &mut Editor, original: bool, interactive: bool) -> Result<()>;
        fn request_detail_preview(self: &mut Editor) -> Result<()>;
        fn request_region(self: &mut Editor, x: u32, y: u32, width: u32, height: u32)
        -> Result<()>;
        fn request_view(self: &mut Editor, detail: bool) -> Result<()>;
        fn camera_profiles(self: &Editor) -> String;
        fn profile_status(self: &Editor, path: &str) -> Result<String>;
        fn preview_space(self: &mut Editor, space: &str) -> Result<()>;
        fn flush_photo(self: &mut Editor) -> Result<()>;
        fn photo_state(self: &Editor) -> String;
        fn illuminants() -> Vec<String>;
        fn edit_slider(
            self: &mut Editor,
            key: &str,
            value: f64,
            controls: &ProfileControls,
        ) -> Result<()>;
        fn edit_detail(
            self: &mut Editor,
            key: &str,
            value: i32,
            continuation: bool,
            controls: &ProfileControls,
        ) -> Result<()>;
        fn reset_detail(self: &mut Editor, controls: &ProfileControls) -> Result<()>;
        fn reset_grade(self: &mut Editor, controls: &ProfileControls) -> Result<()>;
        fn reset_tone(self: &mut Editor, all: bool, controls: &ProfileControls) -> Result<()>;
        fn select_light(self: &mut Editor, index: i32, controls: &ProfileControls) -> Result<()>;
        fn fine_white(
            self: &mut Editor,
            temperature: i32,
            tint: f64,
            controls: &ProfileControls,
        ) -> Result<()>;
        fn reset_color(self: &mut Editor, controls: &ProfileControls) -> Result<()>;
        fn pick_white(
            self: &mut Editor,
            x: f64,
            y: f64,
            controls: &ProfileControls,
        ) -> Result<NeutralReading>;
        fn recipe_json(self: &Editor) -> String;
        fn take_frame(self: &mut Editor, wait: bool) -> Result<Frame>;
        fn start_derivative(
            self: &mut Editor,
            source: &str,
            path: &str,
            compression: &str,
            workers: i32,
            controls: &ProfileControls,
        ) -> Result<()>;
        fn configure_chart(self: &mut Editor, options: &ProfileSetup) -> Result<()>;
        fn start_chart(
            self: &mut Editor,
            output: &str,
            reference: &str,
            corners: Vec<f64>,
            options: &ProfileSetup,
            detection_only: bool,
        ) -> Result<()>;
        fn prepare_rows(
            self: &mut Editor,
            rows: Vec<i32>,
            changes: &str,
            reference: &str,
            setup: &ProfileSetup,
        ) -> Result<String>;
        fn finish_queue(self: &mut Editor, rows: Vec<i32>) -> Result<BatchResult>;
        fn start_direct(
            self: &mut Editor,
            files: Vec<String>,
            whole: bool,
            options: &DirectOptions,
            setup: &ProfileSetup,
        ) -> Result<Vec<String>>;
        fn direct_report(self: &Editor) -> Result<BatchResult>;
        fn start_queue(
            self: &mut Editor,
            folder: &str,
            codec: &str,
            workers: i32,
            apply: bool,
        ) -> Result<i32>;
        fn step_queue(self: &mut Editor, cancel: bool) -> Result<RowEvent>;
        fn release_queue(self: &mut Editor) -> String;
        fn finish_job(self: &mut Editor, wait: bool) -> Result<String>;
        fn finish_row(self: &mut Editor, row: i32, output: &str, error: &str) -> Result<String>;
        fn save_manifest(self: &Editor, folder: &str, entries: &str) -> Result<String>;
        fn start_export(self: &mut Editor, path: &str) -> Result<()>;
        fn finish_export(self: &mut Editor, wait: bool) -> Result<String>;
        fn metadata_display(payload: &str) -> Result<String>;
        fn start_inspection(self: &mut Editor, kind: u8, proof: &str) -> Result<()>;
        fn finish_inspection(self: &mut Editor, wait: bool) -> Result<String>;
        fn compare(self: &Editor, paths: Vec<String>) -> Result<QaComparison>;
        fn chart(self: &Editor, it8: bool) -> Result<Vec<f64>>;
    }
    // SAFETY: CXX verifies the matching C++ declarations. run borrows the
    // editor for this event loop and destroys all widgets before returning.
    unsafe extern "C++" {
        include!("widgets.h");
        fn browser_rgb(path: &str) -> Result<Frame>;
        fn run(editor: &mut Editor, start: &Startup, icon: &[u8], style: &str) -> Result<i32>;
    }
}

fn available_methods() -> &'static Vec<&'static str> {
    static DETECTED: std::sync::OnceLock<Vec<&str>> = std::sync::OnceLock::new();
    DETECTED.get_or_init(|| {
        let data = editor::native_cli()
            .ok()
            .and_then(|mut cmd| cmd.arg("check-amaze").output().ok())
            .and_then(|p| serde_json::from_slice::<serde_json::Value>(&p.stdout).ok())
            .unwrap_or_default();
        methods::METHODS
            .iter()
            .enumerate()
            .filter_map(|(i, &name)| methods::supported(i, &data["rawpy_flags"]).then_some(name))
            .collect()
    })
}
// Display order is independent of LibRaw's numeric user_qual values.
// Show the optional decoder even when the installed package lacks it.
fn method_choices(available: &[&str]) -> Vec<ffi::RawMethod> {
    const MENU: [&str; 8] = ["dcb", "dht", "ahd", "aahd", "vng", "ppg", "linear", "amaze"];
    MENU.into_iter()
        .chain(available.iter().copied().filter(|id| !MENU.contains(id)))
        .map(|id| {
            let enabled = available.contains(&id);
            let caption = match id {
                "dcb" => "DCB (LibRaw, alta calidad)".into(),
                "linear" => "Lineal".into(),
                "amaze" if enabled => "AMaZE (GPL3, disponible)".into(),
                "amaze" => "AMaZE (GPL3, no disponible: requiere LibRaw con GPL3)".into(),
                _ => id.to_uppercase(),
            };
            ffi::RawMethod {
                id: id.into(),
                caption,
                available: enabled,
            }
        })
        .collect()
}

fn raw_methods() -> Vec<ffi::RawMethod> {
    method_choices(available_methods())
}

pub(crate) fn desktop_tool(commands: &[&str]) -> Option<std::path::PathBuf> {
    use std::env;
    #[path = "../../shared/external.rs"]
    mod external;
    let path_env = env::var_os("PATH").unwrap_or_default();
    let mut search = external::bundled_dirs(None);
    search.extend(env::split_paths(&path_env));
    commands.iter().find_map(|cmd| {
        search
            .iter()
            .filter(|p| p.is_absolute())
            .map(|p| p.join(format!("{cmd}{}", env::consts::EXE_SUFFIX)))
            .find(|p| p.is_file())
    })
}

fn start() -> Result<i32, String> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    if let [flag, first, second, dest] = args.as_slice()
        && flag == "--check-gamut-offscreen"
        && std::env::var("QT_QPA_PLATFORM").as_deref() == Ok("offscreen")
    {
        use std::io::Write;
        let result = gamut_pair(first, second)?;
        std::fs::File::create_new(dest)
            .and_then(|mut file| file.write_all(result.as_bytes()))
            .map_err(|e| e.to_string())?;
        return Ok(0);
    }
    let (image, recipe, check) = match args.as_slice() {
        [] => ("", "", ""),
        [image] if !image.starts_with('-') => (image.as_str(), "", ""),
        [image, recipe] if !image.starts_with('-') => (image.as_str(), recipe.as_str(), ""),
        [flag, image, recipe, dir]
            if matches!(
                flag.as_str(),
                "--check-offscreen"
                    | "--check-inspector-offscreen"
                    | "--check-balance-offscreen"
                    | "--check-session-offscreen"
                    | "--check-layout-offscreen"
            ) && !dir.is_empty()
                && std::env::var("QT_QPA_PLATFORM").as_deref() == Ok("offscreen") =>
        {
            (image.as_str(), recipe.as_str(), dir.as_str())
        }
        _ => return Err("Uso: probraw-desktop [imagen.tiff [receta.yml]]".into()),
    };
    let start = ffi::Startup {
        image: image.into(),
        recipe: recipe.into(),
        check: check.into(),
        layout: args
            .first()
            .is_some_and(|s| s == "--check-layout-offscreen"),
        inspect: args
            .first()
            .is_some_and(|s| s == "--check-inspector-offscreen"),
        balance: args
            .first()
            .is_some_and(|s| s == "--check-balance-offscreen"),
        session: args
            .first()
            .is_some_and(|s| s == "--check-session-offscreen"),
    };
    ffi::run(
        &mut Editor::new(),
        &start,
        include_bytes!("../../../src/probraw/resources/icons/probraw-icon.png"),
        include_str!("theme.qss"),
    )
    .map_err(|e| e.to_string())
}

fn main() -> std::process::ExitCode {
    match start() {
        Ok(code) => std::process::ExitCode::from(code as u8),
        Err(e) => {
            eprintln!("ProbRAW: {e}");
            std::process::ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod method_menu_tests {
    use super::*;
    #[test]
    fn menu_keeps_the_decoder_order_separate_from_libraw_ids() {
        let baseline = methods::METHODS
            .iter()
            .enumerate()
            .filter_map(|(index, method)| {
                methods::supported(index, &serde_json::Value::Null).then_some(*method)
            })
            .collect::<Vec<_>>();
        let list = method_choices(&baseline);
        assert_eq!(
            list.iter().map(|m| m.id.as_str()).collect::<Vec<_>>(),
            ["dcb", "dht", "ahd", "aahd", "vng", "ppg", "linear", "amaze"]
        );
        assert_eq!(list[6].caption, "Lineal");
        assert!(list[..7].iter().all(|m| m.available));
        assert!(!list[7].available && list[7].caption.contains("no disponible"));
        let all = method_choices(&methods::METHODS);
        assert_eq!(all.len(), methods::METHODS.len());
        assert!(all.iter().all(|m| m.available));
        assert_eq!(all[7].caption, "AMaZE (GPL3, disponible)");
        for id in methods::METHODS {
            assert_eq!(all.iter().filter(|m| m.id == id).count(), 1);
        }
    }
}
