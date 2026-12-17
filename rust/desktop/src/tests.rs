use super::*;

const RAMP: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../fixtures/images/ramp.tiff");
const RECIPE: &str = concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/../../testdata/recipes/scientific_recipe.yml"
);

fn loaded() -> Editor {
    let mut e = Editor::new();
    e.start_image(RAMP, RECIPE).unwrap();
    assert!(e.start_image(RAMP, RECIPE).is_err());
    assert_eq!(e.finish_image(true).unwrap(), "ramp.tiff");
    e
}

#[test]
fn neutral_tiff_has_the_same_balance_in_the_menu_strip_and_pending_panel() {
    let mut menu = Editor::new();
    menu.start_image(RAMP, "").unwrap();
    menu.finish_image(true).unwrap();
    assert_eq!(menu.recipe["white_balance_mode"], "fixed");
    let mut strip = Editor::new();
    strip.select_controls(RAMP).unwrap();
    assert_eq!(strip.panel_source().2["white_balance_mode"], "fixed");
    strip.start_selection(RAMP).unwrap();
    strip.finish_image(true).unwrap();
    for field in [
        "white_balance_mode",
        "wb_multipliers",
        "tone_curve",
        "exposure_compensation",
    ] {
        assert_eq!(strip.recipe[field], menu.recipe[field], "{field}");
    }
    assert_eq!(strip.photo.space, menu.photo.space);
}

#[test]
fn raster_strip_exposure_is_rendered_and_survives_history() {
    let mut e = Editor::new();
    e.start_selection(RAMP).unwrap();
    e.finish_image(true).unwrap();
    assert_eq!(e.settings.curve, 0);
    let frame = |e: &mut Editor| {
        e.request(false, false).unwrap();
        e.take_frame(true).unwrap().rgb
    };
    let initial = frame(&mut e);
    e.change(Settings {
        exposure: -1.,
        ..e.settings
    })
    .unwrap();
    let darker = frame(&mut e);
    assert_ne!(darker, initial);
    assert_eq!(
        darker,
        e.image
            .as_ref()
            .unwrap()
            .rgb
            .iter()
            .map(|&v| (v * 0.5 * 255.).round_ties_even() as u8)
            .collect::<Vec<_>>()
    );
    e.undo(false);
    assert_eq!(frame(&mut e), initial);
    e.undo(true);
    assert_eq!(frame(&mut e), darker);
    e.change(Settings {
        curve: 1,
        ..e.settings
    })
    .unwrap();
    assert_ne!(frame(&mut e), darker);
}

#[test]
fn opening_a_replaced_tiff_never_reuses_edits_by_filename() {
    let tmp = tempfile::tempdir().unwrap();
    let file = tmp.path().join("control.tiff");
    fs::copy(RAMP, &file).unwrap();
    let path = file.to_str().unwrap();
    let mut e = Editor::new();
    e.start_image(path, "").unwrap();
    e.finish_image(true).unwrap();
    let hash = e.photo.original_hash.clone();
    e.change(Settings {
        exposure: -0.75,
        ..e.settings
    })
    .unwrap();
    e.adjust(true, "sharpen", 70.).unwrap();
    e.start_image(path, "").unwrap();
    e.finish_image(true).unwrap();
    assert_eq!(e.settings.exposure, -0.75);
    assert_eq!(e.photo.data["detail_adjustments"]["sharpen"], 70);
    // A changed file with the same name can still have decodable pixels.
    let mut data = fs::read(&file).unwrap();
    data.extend_from_slice(b"version 2");
    fs::write(&file, data).unwrap();
    assert!(raster_cache::open(&file, &e.photo).is_err());
    e.start_image(path, "").unwrap();
    e.finish_image(true).unwrap();
    assert_ne!(e.photo.original_hash, hash);
    assert_eq!(e.settings.exposure, 0.);
    assert!(e.photo.data["detail_adjustments"]["sharpen"].is_null());
}

#[test]
fn a_raster_recipe_loaded_from_the_menu_restores_its_icc_on_undo_and_redo() {
    let mut editor = Editor::new();
    editor.start_selection(RAMP).unwrap();
    editor.finish_image(true).unwrap();
    let mut recipe = editor.recipe.clone();
    select_space(&mut recipe, "sRGB");
    editor.replace_recipe(recipe, false).unwrap();
    assert_eq!(editor.preview, "sRGB");
    assert_eq!(editor.photo.space, "sRGB");
    assert_eq!(editor.settings.curve, 1);
    editor.undo(false);
    assert_eq!(editor.preview, "ProPhoto RGB");
    assert_eq!(editor.photo.space, "ProPhoto RGB");
    assert_eq!(editor.settings.curve, 0);
    editor.undo(true);
    assert_eq!(editor.preview, "sRGB");
    assert_eq!(editor.photo.space, "sRGB");
    assert_eq!(editor.settings.curve, 1);
}

#[test]
fn export_snapshot_contains_the_visible_chart_and_argyll_without_editing_the_photo() {
    let editor = loaded();
    let before = editor.recipe.clone();
    let controls = test_controls();
    let recipe = editor
        .control_recipe("  carta local.json  ", &controls.setup)
        .unwrap();
    assert_eq!(recipe["chart_reference"], "carta local.json");
    assert_eq!(
        recipe["argyll_colprof_args"],
        serde_json::json!(["-qm", "-al", "-u", "-R"])
    );
    let cleared = editor.control_recipe("   ", &controls.setup).unwrap();
    assert!(cleared["chart_reference"].is_null());
    assert_eq!(editor.recipe, before);
}

#[test]
fn tiff_export_never_uses_the_previous_raster_during_thumbnail_selection() {
    let mut editor = loaded();
    let dir = tempfile::tempdir().unwrap();
    let next = dir.path().join("next.tiff");
    fs::copy(RAMP, &next).unwrap();
    let previous = editor.path.to_string_lossy().into_owned();
    let incoming = next.to_str().unwrap();
    let output = dir.path().join("result.tiff");
    editor.select_controls(incoming).unwrap();
    for requested in [previous.as_str(), incoming] {
        assert!(
            editor
                .start_derivative(
                    requested,
                    output.to_str().unwrap(),
                    "none",
                    1,
                    &test_controls()
                )
                .is_err()
        );
    }
    assert!(editor.selecting() && editor.export.is_none());
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
}

#[test]
fn tiff_export_rejects_a_stale_dialog_even_with_the_same_basename() {
    let mut editor = loaded();
    let dir = tempfile::tempdir().unwrap();
    let other = dir.path().join(editor.path.file_name().unwrap());
    fs::copy(RAMP, &other).unwrap();
    let prior = editor.path.clone();
    editor.start_selection(other.to_str().unwrap()).unwrap();
    editor.finish_image(true).unwrap();
    let out = dir.path().join("result.tiff");
    assert!(
        editor
            .start_derivative(
                prior.to_str().unwrap(),
                out.to_str().unwrap(),
                "none",
                1,
                &test_controls()
            )
            .is_err()
    );
    assert_eq!(editor.path, other);
    assert!(editor.export.is_none());
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
}

#[test]
fn canceling_a_strip_read_keeps_the_previous_document() {
    let mut editor = loaded();
    let original = Arc::clone(editor.image.as_ref().unwrap());
    let recipe = editor.recipe.clone();
    let folder = tempfile::tempdir().unwrap();
    let next = folder.path().join("next.tiff");
    fs::copy(RAMP, &next).unwrap();
    let file = next.to_str().unwrap();
    editor.select_controls(file).unwrap();
    editor.start_selection(file).unwrap();
    // A queued Qt repaint could otherwise install a job that has just finished.
    let start = std::time::Instant::now();
    while !editor.load.as_ref().unwrap().is_finished() {
        assert!(start.elapsed().as_secs() < 30);
        thread::sleep(std::time::Duration::from_millis(2));
    }
    assert!(editor.discard_selection().unwrap());
    assert!(!editor.decoding() && !editor.selecting());
    assert!(Arc::ptr_eq(editor.image.as_ref().unwrap(), &original));
    assert_eq!(editor.path, Path::new(RAMP));
    assert_eq!(editor.recipe, recipe);
    assert_eq!(editor.finish_image(false).unwrap(), "");
    editor.select_controls(file).unwrap();
    editor.start_selection(file).unwrap();
    assert_eq!(editor.finish_image(true).unwrap(), "next.tiff");
    assert_eq!(editor.path, next);
    assert_eq!(fs::read(next).unwrap(), fs::read(RAMP).unwrap());
}

#[test]
fn strip_cancellation_cannot_discard_a_menu_open() {
    let mut editor = Editor::new();
    editor.start_image(RAMP, RECIPE).unwrap();
    assert!(editor.discard_selection().is_err());
    assert!(editor.decoding());
    assert_eq!(editor.finish_image(true).unwrap(), "ramp.tiff");
    assert!(editor.discard_selection().is_err());
}

#[test]
fn replacing_a_selection_never_joins_an_active_worker_on_the_gui_thread() {
    let mut editor = Editor::new();
    let token = Arc::new(AtomicBool::new(false));
    editor.cancel_selection = Some(Arc::clone(&token));
    editor.transition = Transition::Select;
    let (resume, wait) = mpsc::channel();
    editor.load = Some(thread::spawn(move || {
        let _ = wait.recv_timeout(std::time::Duration::from_secs(5));
        Err("Obsolete selection".to_owned())
    }));
    assert!(!editor.discard_selection().unwrap());
    assert!(token.load(Ordering::Relaxed));
    resume.send(()).unwrap();
    let start = std::time::Instant::now();
    while !editor.discard_selection().unwrap() {
        assert!(start.elapsed().as_secs() < 30);
        thread::sleep(std::time::Duration::from_millis(2));
    }
    assert!(!editor.decoding() && editor.image.is_none());
}

#[test]
fn manual_sensor_pitch_matches_mtf_limits() {
    assert_eq!(crate::sensor_pitch(0, 0, 36., 24.), 0.);
    assert_eq!(crate::sensor_pitch(6000, 4000, 36., 20.), 5.5);
    assert_eq!(crate::sensor_pitch(6000, 4000, 0., 24.), 6.);
    assert_eq!(crate::sensor_pitch(720, 480, 36., 25.), 50.);
    assert_eq!(crate::sensor_pitch(1000, 1000, 0.1, 0.099), 0.1);
}

#[test]
fn default_recipe_preserves_history_without_closing_image() {
    let mut e = loaded();
    let initial = e.settings();
    e.change(Settings {
        exposure: -1.,
        ..initial
    })
    .unwrap();
    let previous = e.recipe.clone();
    e.reset_recipe().unwrap();
    assert_eq!(e.recipe, native::defaults());
    assert_eq!(e.undo(false).exposure, -1.);
    assert_eq!(e.recipe, previous);
    assert_eq!(e.undo(false), initial);
    assert!(!e.can_undo(false));
    assert_eq!(e.undo(true).exposure, -1.);
    e.undo(true);
    assert_eq!(e.recipe, native::defaults());
    assert!(e.image.is_some());
}

#[test]
fn load_recipe_is_one_edit_and_failed_or_identical_load_keeps_redo() {
    let mut e = loaded();
    let initial = e.settings();
    e.change(Settings {
        exposure: 1.,
        ..initial
    })
    .unwrap();
    let changed = e.recipe.clone();
    let dir = tempfile::tempdir().unwrap();
    let saved = e
        .save_recipe(dir.path().join("prueba con ñ.json").to_str().unwrap())
        .unwrap();
    e.change(Settings {
        exposure: 2.,
        ..initial
    })
    .unwrap();
    let second = e.recipe.clone();
    e.load_recipe(RECIPE).unwrap();
    assert_eq!(e.settings(), initial);
    e.undo(false);
    assert_eq!(e.recipe, second);
    e.undo(false);
    assert_eq!(e.recipe, changed);
    assert!(e.load_recipe("not-a-recipe-123.yml").is_err());
    e.load_recipe(&saved).unwrap();
    assert!(e.can_undo(true));
    assert_eq!(e.undo(true).exposure, 2.);
    e.load_recipe(&saved).unwrap();
    assert_eq!(e.recipe, changed);
    assert!(!e.can_undo(true));
    e.undo(false);
    assert_eq!(e.recipe, second);
    e.start_image(RAMP, RECIPE).unwrap();
    e.finish_image(true).unwrap();
    assert!(!e.can_undo(false) && !e.can_undo(true));
}

#[test]
fn load_recipe_rejects_a_pending_open_without_changing_the_document() {
    let mut e = loaded();
    e.change(Settings {
        exposure: -2.,
        ..e.settings()
    })
    .unwrap();
    let previous = e.recipe.clone();
    e.start_image("missing.tiff", "").unwrap();
    assert!(e.load_recipe(RECIPE).is_err());
    assert!(e.finish_image(true).is_err());
    assert_eq!(e.recipe, previous);
    assert!(e.can_undo(false));
}

#[test]
fn leaving_a_folder_detaches_the_document_and_invalidates_its_frame() {
    let mut e = loaded();
    e.request(false, false).unwrap();
    e.release_selection().unwrap();
    assert!(e.image.is_none());
    assert!(e.path.as_os_str().is_empty());
    assert!(e.request(false, false).is_err());
    assert!(e.take_frame(false).unwrap().rgb.is_empty());
    e.start_selection(RAMP).unwrap();
    assert!(e.release_selection().is_err());
    assert_eq!(e.finish_image(true).unwrap(), "ramp.tiff");
    assert_eq!(e.recipe["output_space"], "prophoto_rgb");
    assert_eq!(e.recipe["white_balance_mode"], "fixed");
    assert_eq!(e.recipe["wb_multipliers"], json!([1.0, 1.0, 1.0, 1.0]));
    assert_eq!(e.recipe["profiling_mode"], false);
}

#[test]
fn revisiting_an_original_requires_the_same_bytes_recipe_and_color_space() {
    let mut e = loaded();
    let path = Path::new("one.dng");
    e.photo.original_hash = "original".to_owned();
    e.photo.space = "ProPhoto RGB".to_owned();
    let snapshot = ReleasedRaw {
        path: path.into(),
        hash: e.photo.original_hash.clone(),
        recipe: e.recipe.clone(),
        space: e.photo.space.clone(),
        image: e.image.take().unwrap(),
    };
    assert!(snapshot.matches(path, &e.photo, &e.recipe));
    assert!(!snapshot.matches(Path::new("two.dng"), &e.photo, &e.recipe));
    let mut other = e.photo.clone();
    other.original_hash = "replaced".to_owned();
    assert!(!snapshot.matches(path, &other, &e.recipe));
    other = e.photo.clone();
    other.space = "sRGB".to_owned();
    assert!(!snapshot.matches(path, &other, &e.recipe));
    e.recipe["demosaic_algorithm"] = json!("changed");
    assert!(!snapshot.matches(path, &e.photo, &e.recipe));
}

#[test]
fn stale_previews_cannot_win() {
    let mut e = loaded();
    for n in 0..80 {
        let settings = Settings {
            exposure: n as f64 / 10.,
            ..e.settings()
        };
        e.change(settings).unwrap();
        e.request(false, false).unwrap();
    }
    e.request(true, false).unwrap();
    let frame = e.take_frame(true).unwrap();
    assert_eq!((frame.width, frame.height), (24, 16));
    let expected = port::read_tiff(Path::new(RAMP))
        .unwrap()
        .rgb
        .into_iter()
        .map(|x| (x * 255.).round_ties_even() as u8)
        .collect::<Vec<_>>();
    assert_eq!(frame.rgb, expected);
    let source = port::read_tiff(Path::new(RAMP)).unwrap();
    let mut reference = vec![0; 4 * 64];
    for rgb in source.rgb.chunks_exact(3) {
        let y = rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
        for (c, v) in [y, rgb[0], rgb[1], rgb[2]].into_iter().enumerate() {
            reference[c * 64 + (v * 64.).floor().clamp(0., 63.) as usize] += 1;
        }
    }
    assert_eq!(frame.tone_histogram, reference);
    for channel in frame.histogram.chunks_exact(256) {
        assert_eq!(channel.iter().sum::<u32>(), 24 * 16);
    }
    assert!(e.take_frame(false).unwrap().rgb.is_empty());
}

#[test]
fn loading_errors_preserve_the_active_document() {
    let mut e = loaded();
    let image = e.image.clone().unwrap();
    let recipe = e.recipe.clone();
    e.start_image("missing.tiff", "").unwrap();
    assert!(e.finish_image(true).is_err());
    assert!(e.load_recipe("missing.yml").is_err());
    assert!(Arc::ptr_eq(&image, e.image.as_ref().unwrap()));
    assert_eq!(e.recipe, recipe);
    assert!(
        e.change(Settings {
            gamma: f64::NAN,
            ..e.settings()
        })
        .is_err()
    );
    assert!(e.start_export("image.raw").is_err());
    assert!(e.save_recipe(RAMP).is_err());
}

#[test]
fn reset_edits_is_reversible_and_keeps_samples_and_exports() {
    let mut e = loaded();
    assert!(!e.can_undo(false) && !e.can_undo(true));
    e.recipe["demosaic_algorithm"] = json!("amaze");
    e.change(Settings {
        exposure: 1.0,
        ..e.settings()
    })
    .unwrap();
    e.photo.data["color_samples"] = json!({"samples":[{"x":3, "y":1}]});
    e.photo.data["render_adjustments"] =
        json!({"geometry":{"rotation_degrees":8,"crop_rect":[0,0,8,2]}});
    e.photo.data["detail_adjustments"] = json!({"amount":11});
    let before = e.snapshot(false);
    let count = e.history.len();
    e.clear_adjustments().unwrap();
    e.clear_adjustments().unwrap();
    assert_eq!(e.history.len(), count + 1);
    assert_eq!(e.recipe, native::defaults());
    assert_eq!(e.photo.data["render_adjustments"], json!({}));
    assert_eq!(e.photo.data["detail_adjustments"], json!({}));
    assert_eq!(
        e.photo.data["color_samples"],
        before.adjustments["color_samples"]
    );
    e.photo.data["outputs"] = json!(["salida.tiff"]);
    assert!(e.can_undo(false) && !e.can_undo(true));
    assert_eq!(e.undo(false), before.settings);
    assert_eq!(e.recipe, before.recipe);
    for field in ["color_samples", "render_adjustments", "detail_adjustments"] {
        assert_eq!(e.photo.data[field], before.adjustments[field]);
    }
    assert!(e.can_undo(true));
    e.undo(true);
    assert_eq!(e.recipe, native::defaults());
    assert_eq!(e.photo.data["outputs"], json!(["salida.tiff"]));
    assert!(!e.can_undo(true));
}

#[test]
fn opening_auto_white_balance_shows_the_warning_without_changing_the_recipe() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("perfil.json");
    for name in [
        "auto",
        "auto_wb",
        " LiBrAw_AuTo ",
        "fixed",
        "camera_metadata",
    ] {
        let bytes =
            serde_json::to_vec(&json!({"white_balance_mode":name,"profiling_mode":true})).unwrap();
        fs::write(&path, &bytes).unwrap();
        let mut editor = Editor::new();
        editor.start_image(RAMP, path.to_str().unwrap()).unwrap();
        editor.finish_image(true).unwrap();
        let expected = if matches!(name, "fixed" | "camera_metadata") {
            ""
        } else {
            "balance automatico LibRaw habilitado en profiling_mode"
        };
        assert_eq!(editor.warnings(), expected, "{name}");
        let hint = match name {
            "fixed" => "Balance fijo",
            "camera_metadata" => "Balance de cámara",
            _ => "Balance automático de LibRaw",
        };
        assert_eq!(editor.balance_hint(), hint);
        assert_eq!(editor.recipe["white_balance_mode"], name);
        assert_eq!(fs::read(&path).unwrap(), bytes);
    }
}

#[test]
fn settings_roundtrip_history_and_versioning() {
    let mut e = loaded();
    let initial = e.settings();
    assert!(e.warnings().is_empty());
    let change = Settings {
        exposure: 0.5,
        curve: 2,
        gamma: 1.8,
        ..initial
    };
    e.change(change).unwrap();
    e.change(change).unwrap();
    assert_eq!(e.history.len(), 1);
    assert!(!e.warnings().is_empty());
    assert_eq!(e.undo(false), initial);
    assert_eq!(e.undo(true), change);
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("ajustes.yml");
    fs::write(&path, "Intacto").unwrap();
    let new = e.save_recipe(path.to_str().unwrap()).unwrap();
    assert!(new.ends_with("ajustes_v002.yml"));
    assert_eq!(fs::read_to_string(path).unwrap(), "Intacto");
    assert_eq!(Editor::new().load_recipe(&new).unwrap(), change);
    for n in 0..120 {
        e.change(Settings {
            exposure: n as f64 / 100.,
            ..initial
        })
        .unwrap();
    }
    assert_eq!(e.history.len(), 80);
    e.undo(false);
    e.change(initial).unwrap();
    assert!(e.future.is_empty());
}

#[test]
fn charts_and_qa_use_the_native_libraries() {
    let e = loaded();
    assert_eq!(e.chart(false).unwrap().len(), 24 * 8);
    assert_eq!(e.chart(true).unwrap().len(), 120 * 8);
    let reports = ["initial", "current"]
        .map(|stem| format!("{}/../qa-rs/tests/{stem}.json", env!("CARGO_MANIFEST_DIR")));
    let result = e.compare(reports.to_vec()).unwrap();
    let v: Value = serde_json::from_str(&result.report).unwrap();
    assert_eq!(v["report_count"], 2);
    assert_eq!(result.status, "Comparados 2 reportes QA");
    assert!(
        result
            .summary
            .starts_with("Reportes QA comparados: 2\nEstados: ")
    );
}

#[test]
fn fixed_white_balance_validates_channels_and_roundtrips_through_history() {
    let mut e = loaded();
    let before = e.recipe.clone();
    for bad in [
        "",
        "1,2",
        "1, 0, 2",
        "NaN,1,1",
        "1e-300,1,1",
        "1,2,3,4,5",
        "1,,3,4",
    ] {
        assert!(e.change_balance(bad).is_err(), "{bad}");
    }
    assert_eq!(e.recipe, before);
    assert!(e.history.is_empty());
    e.change_balance("1.125, 1, 0.875").unwrap();
    assert_eq!(e.recipe["wb_multipliers"], json!([1.125, 1., 0.875]));
    assert!(!e.decoding());
    e.change_balance("1.3,1.2,1.1,1.0").unwrap();
    assert_eq!(e.balance(), "1.3, 1.2, 1.1, 1.0");
    e.undo(false);
    assert_eq!(e.balance(), "1.125, 1.0, 0.875");
    e.undo(false);
    assert_eq!(e.recipe, before);
    e.undo(true);
    assert_eq!(e.balance(), "1.125, 1.0, 0.875");
    e.recipe["white_balance_mode"] = json!(" FiXeD ");
    e.change_balance("1.12, 1, 1.2").unwrap();
    assert_eq!(e.balance_hint(), "Balance fijo");
    e.recipe["white_balance_mode"] = json!("camera_metadata");
    assert!(e.change_balance("1,1,1").is_err());
}

#[test]
fn inspector_needs_a_document_for_metadata_and_proof() {
    let mut e = Editor::new();
    assert!(e.start_inspection(0, "").is_err());
    assert!(e.start_inspection(1, "missing").is_err());
    assert!(e.finish_inspection(true).is_err());
    assert!(e.finish_inspection(false).unwrap().is_empty());
}

#[test]
fn interactive_histogram_matches_float_area_reference() {
    use sha2::{Digest, Sha256};
    let mut e = loaded();
    let chart = Path::new(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../testdata/charts/synthetic_colorchecker.tiff"
    ));
    e.image = Some(Arc::new(port::read_tiff(chart).unwrap()));
    e.high_byte = true;
    e.settings.exposure = 0.;
    e.settings.curve = 0;
    e.request(false, true).unwrap();
    let interactive = e.take_frame(true).unwrap();
    e.request(false, false).unwrap();
    let full = e.take_frame(true).unwrap();
    assert_eq!(interactive.rgb, full.rgb);
    assert_eq!(interactive.histogram, full.histogram);
    for channel in interactive.tone_histogram.chunks_exact(64) {
        assert_eq!(channel.iter().sum::<u32>(), 560 * 373);
    }
    // Pillow RGB, cv2.resize(..., INTER_AREA), then NumPy 64-bin Y/R/G/B.
    let bytes: Vec<_> = interactive
        .tone_histogram
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .collect();
    assert_eq!(
        format!("{:x}", Sha256::digest(bytes)),
        "f758ab937001a127db81369b9af21e5ef91b0fd98b55c5e6f052b45b22b62dce"
    );
}

#[test]
fn interactive_view_keeps_the_full_source_and_discards_stale_resizes() {
    use sha2::{Digest, Sha256};
    let mut e = loaded();
    let chart = Path::new(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../testdata/charts/synthetic_colorchecker.tiff"
    ));
    let source = Arc::new(port::read_tiff(chart).unwrap());
    e.image = Some(Arc::clone(&source));
    e.high_byte = true;
    e.settings.exposure = 0.;
    e.settings.curve = 0;
    let state = e.photo_state();
    let dirty = e.photo.dirty;
    e.request(false, false).unwrap();
    let original = e.take_frame(true).unwrap();
    e.request_view(false).unwrap();
    let small = e.take_frame(true).unwrap();
    assert_eq!((small.width, small.height), (560, 373));
    // Pillow RGB / 255 (f32), OpenCV INTER_AREA, np.rint(255 * rgb).astype('uint8').
    assert_eq!(
        format!("{:x}", Sha256::digest(&small.rgb)),
        "bf24cb7feabd191db74e500cb55632719e2edb29b3f3e5c015baefceb4e798f8"
    );
    e.request_view(false).unwrap();
    e.request_view(true).unwrap();
    let full = e.take_frame(true).unwrap();
    assert_eq!((full.width, full.height), (720, 480));
    assert_eq!(full.rgb, original.rgb);
    assert_eq!(full.histogram, original.histogram);
    for channel in full.tone_histogram.chunks_exact(64) {
        assert_eq!(channel.iter().sum::<u32>(), full.width * full.height);
    }
    assert_eq!(full.tone_histogram, original.tone_histogram);
    assert!(Arc::ptr_eq(e.image.as_ref().unwrap(), &source));
    assert_eq!(e.photo_state(), state);
    assert_eq!(e.photo.dirty, dirty);
}

#[test]
fn transient_curve_never_mutates_photo_or_wins_after_release() {
    let mut e = loaded();
    let before = e.photo_state();
    let dirty = e.photo.dirty;
    e.request(false, false).unwrap();
    let original = e.take_frame(true).unwrap();
    let changes = r#"{"tone_curve_enabled":true,"tone_curve_points":[[0,0],[0.4,0.2],[1,1]],"tone_curve_black_point":0.22,"tone_curve_white_point":0.84}"#;
    e.preview_tone(changes).unwrap();
    let draft = e.take_frame(true).unwrap();
    assert_ne!(draft.rgb, original.rgb);
    assert_eq!(e.photo_state(), before);
    assert_eq!(e.photo.dirty, dirty);
    for _ in 0..5 {
        e.preview_tone(changes).unwrap();
    }
    e.request(false, false).unwrap();
    assert_eq!(e.take_frame(true).unwrap().rgb, original.rgb);
    assert_eq!(e.photo_state(), before);
}

#[test]
fn raw_preview_uses_display_precision_without_quantizing_export() {
    let source = json!({"exposure_compensation":0.125,"output_space":"adobe_rgb",
        "white_balance_mode":"fixed","wb_multipliers":[1.,1.,1.,1.]});
    let mut preview = source.clone();
    preview_controls(&mut preview);
    assert_eq!(preview["exposure_compensation"], 0.13);
    assert_eq!(preview["white_balance_mode"], "camera_metadata");
    assert_eq!(source["exposure_compensation"], 0.125);
    preview["exposure_compensation"] = json!(-0.125);
    preview_controls(&mut preview);
    assert_eq!(preview["exposure_compensation"], -0.13);
}

#[test]
fn save_visible_chart_controls_roundtrips_without_applying_or_overwriting() {
    let editor = loaded();
    let original = editor.recipe.clone();
    let dir = tempfile::tempdir().unwrap();
    let target = dir.path().join("perfil.yml");
    let name = target.to_str().unwrap();
    let mut setup = test_controls().setup;
    setup.quality = "h".into();
    setup.model = "-ax".into();
    setup.extra = "-D 'Prueba de carta'".into();
    let first = editor
        .save_control_recipe(name, "  Carta propia.json  ", &setup)
        .unwrap();
    assert_eq!(first, name);
    let second = editor.save_control_recipe(name, " ", &setup).unwrap();
    assert_ne!(first, second);
    let mut loaded = Editor::new();
    loaded.load_recipe(&first).unwrap();
    assert_eq!(loaded.recipe["chart_reference"], "Carta propia.json");
    assert_eq!(
        loaded.recipe["argyll_colprof_args"],
        json!(["-qh", "-ax", "-D", "Prueba de carta", "-u", "-R"])
    );
    loaded.load_recipe(&second).unwrap();
    assert!(loaded.recipe["chart_reference"].is_null());
    setup.extra = "-D 'sin cierre".into();
    assert!(editor.save_control_recipe(name, "carta", &setup).is_err());
    assert_eq!(dir.path().read_dir().unwrap().count(), 2);
    assert_eq!(original, editor.recipe);
    assert!(!editor.can_undo(false));
}

fn test_controls() -> crate::ffi::ProfileControls {
    crate::ffi::ProfileControls {
        project: "{}".into(),
        reference: "chart.json".into(),
        chart: "colorchecker24".into(),
        setup: crate::ffi::ProfileSetup {
            it8: false,
            minimum: 0.35,
            fallback: false,
            model: "-al".into(),
            quality: "m".into(),
            extra: "-u -R".into(),
        },
    }
}

#[test]
fn detail_gesture_is_one_undo_step_and_reset_preserves_colour() {
    let mut e = loaded();
    let controls = test_controls();
    e.edit_slider("contrast", 0.31, &controls).unwrap();
    let initial = e.photo.data["detail_adjustments"].clone();
    let render = e.photo.data["render_adjustments"].clone();
    for (key, n) in [
        ("radius", 0),
        ("sharpen", 301),
        ("noise_luma", -1),
        ("noise_color", 101),
        ("ca_red", -101),
        ("ca_blue", 101),
        ("grade_balance", 2),
    ] {
        assert!(e.edit_detail(key, n, false, &controls).is_err());
    }
    assert_eq!(e.photo.data["detail_adjustments"], initial);
    e.edit_detail("sharpen", 55, false, &controls).unwrap();
    e.edit_detail("sharpen", 185, true, &controls).unwrap();
    e.undo(false);
    assert_eq!(e.photo.data["detail_adjustments"], initial);
    e.undo(true);
    assert_eq!(e.photo.data["detail_adjustments"]["sharpen"], 185);
    for (key, n) in [
        ("radius", 16),
        ("noise_luma", 36),
        ("noise_color", 28),
        ("ca_red", 43),
        ("ca_blue", -56),
    ] {
        e.edit_detail(key, n, false, &controls).unwrap();
    }
    let prior = e.photo.data["detail_adjustments"].clone();
    e.reset_detail(&controls).unwrap();
    assert_eq!(
        e.photo.data["detail_adjustments"],
        crate::photo::queue::neutral_detail()
    );
    assert_eq!(e.photo.data["render_adjustments"], render);
    e.undo(false);
    assert_eq!(e.photo.data["detail_adjustments"], prior);
    e.undo(true);
    assert_eq!(e.photo.data["detail_adjustments"], initial);
}

#[test]
fn reset_grade_is_atomic_and_independent_from_tone_and_white() {
    let mut e = loaded();
    let controls = test_controls();
    assert!(e.edit_slider("contrast", f64::NAN, &controls).is_err());
    assert!(e.edit_slider("geometry", 0.0, &controls).is_err());
    e.fine_white(5300, 7.0, &controls).unwrap();
    for (key, value) in [
        ("saturation", 0.33),
        ("contrast", 0.21),
        ("midtone", 1.17),
        ("grade_midtones_hue", 143.0),
        ("grade_shadows_saturation", -0.19),
        ("grade_blending", 0.67),
    ] {
        e.edit_slider(key, value, &controls).unwrap();
    }
    let prior = e.photo.data["render_adjustments"].clone();
    assert!(prior["grade_midtones_hue"].is_f64());
    e.reset_grade(&controls).unwrap();
    let cleared = e.photo.data["render_adjustments"].clone();
    let defaults = crate::photo::queue::neutral_render();
    for (key, original) in prior.as_object().unwrap() {
        assert_eq!(
            &cleared[key],
            if key.starts_with("grade_") {
                &defaults[key]
            } else {
                original
            }
        );
    }
    e.undo(false);
    assert_eq!(e.photo.data["render_adjustments"], prior);
    e.undo(true);
    assert_eq!(e.photo.data["render_adjustments"], cleared);
    e.undo(false);
    e.reset_tone(true, &controls).unwrap();
    let tone = &e.photo.data["render_adjustments"];
    assert_eq!(tone["contrast"], 0.0);
    assert_eq!(tone["midtone"], 1.0);
    for key in [
        "saturation",
        "grade_midtones_hue",
        "grade_blending",
        "temperature_kelvin",
        "tint",
        "geometry",
        "libraw",
    ] {
        assert_eq!(tone[key], prior[key]);
    }
    assert!(!e.can_undo(true));
    e.undo(false);
    assert_eq!(e.photo.data["render_adjustments"], prior);
}

#[test]
fn viewport_changes_never_modify_the_sensor_or_survive_a_full_request() {
    let mut e = loaded();
    let chart = Path::new(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../testdata/charts/synthetic_colorchecker.tiff"
    ));
    let source = Arc::new(port::read_tiff(chart).unwrap());
    e.image = Some(Arc::clone(&source));
    e.settings.exposure = 0.;
    e.settings.curve = 0;
    e.high_byte = false;
    let state = e.photo_state();
    let dirty = e.photo.dirty;
    e.request_region(651, 445, 69, 35).unwrap();
    // Reject empty, oversized and overflowing rectangles before invalidating
    // the valid frame in flight, including an odd stride at the lower right.
    for coords in [
        [0, 0, 0, 1],
        [1, 1, 1, 0],
        [0, 0, 721, 1],
        [0, 0, 1, 481],
        [652, 445, 69, 35],
        [0, u32::MAX, 1, 1],
        [u32::MAX, 0, 1, 1],
    ] {
        let [x, y, w, h] = coords;
        assert!(e.request_region(x, y, w, h).is_err());
    }
    let frame = e.take_frame(true).unwrap();
    assert!(frame.patch);
    assert_eq!(
        (frame.origin_x, frame.origin_y, frame.width, frame.height),
        (651, 445, 69, 35)
    );
    e.request_region(1, 1, 200, 75).unwrap();
    e.request(false, false).unwrap();
    let full = e.take_frame(true).unwrap();
    assert!(!full.patch);
    assert_eq!((full.width, full.height), (720, 480));
    for (row, line) in frame.rgb.chunks_exact(69 * 3).enumerate() {
        let start = 3 * ((445 + row) * 720 + 651);
        assert_eq!(line, &full.rgb[start..start + line.len()]);
    }
    assert!(Arc::ptr_eq(e.image.as_ref().unwrap(), &source));
    assert_eq!(state, e.photo_state());
    assert_eq!(dirty, e.photo.dirty);
}

#[test]
fn detail_is_applied_after_cropping_the_visible_raster() {
    let mut e = loaded();
    e.settings.exposure = 0.;
    e.settings.curve = 0;
    e.high_byte = false;
    let input: Vec<f32> = (0..51 * 25 * 3)
        .map(|i| ((i * 73 + 11) % 241) as f32 / 240.)
        .collect();
    e.image = Some(Arc::new(Raster {
        width: 51,
        height: 25,
        rgb: input.clone(),
        icc: None,
        software: None,
    }));
    e.photo.data["detail_adjustments"] =
        json!({"sharpen":140,"radius":16,"ca_red":90,"ca_blue":-64});
    let mut crop: Vec<f32> = input
        .chunks_exact(51 * 3)
        .skip(4)
        .take(16)
        .flat_map(|line| line[21..21 + 33 * 3].iter().copied())
        .collect();
    let adjustments = crate::adjustments::Adjust::read(&e.photo.data).unwrap();
    adjustments.apply(&mut crop, 33);
    let expected: Vec<u8> = crop
        .iter()
        .map(|v| (v * 255.).round_ties_even() as u8)
        .collect();
    e.request_region(7, 4, 33, 16).unwrap();
    let patch = e.take_frame(true).unwrap();
    assert_eq!(patch.rgb, expected);
    e.request(false, false).unwrap();
    let full = e.take_frame(true).unwrap();
    let other: Vec<_> = full
        .rgb
        .chunks_exact(51 * 3)
        .skip(4)
        .take(16)
        .flat_map(|line| line[21..21 + 33 * 3].iter().copied())
        .collect();
    assert_ne!(other, expected);
}

#[test]
fn save_session_restores_visible_adjustments_before_reselecting_a_photo() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path().to_str().unwrap();
    let mut e = Editor::new();
    let controls = test_controls();
    e.activate_session(root, true).unwrap();
    e.initialize_controls(&controls).unwrap();
    e.start_image(RAMP, RECIPE).unwrap();
    e.finish_image(true).unwrap();
    e.edit_detail("sharpen", 143, false, &controls).unwrap();
    e.edit_slider("contrast", 0.21, &controls).unwrap();
    e.save_session("Prueba", "", "", "{}").unwrap();
    let saved = || {
        let mut next = Editor::new();
        let data = next.activate_session(root, false).unwrap();
        serde_json::from_str::<Value>(&data).unwrap()["controls"].clone()
    };
    let first = saved();
    assert_eq!(first["detail"]["sharpen"], 143);
    assert_eq!(first["render"]["contrast"], 0.21);

    // During the thumbnail delay the visible sliders already refer to the
    // newly selected image. Saving must never mix them with the prior raster.
    let other = dir.path().join("otra.tiff");
    fs::copy(RAMP, &other).unwrap();
    e.select_controls(other.to_str().unwrap()).unwrap();
    e.edit_detail("sharpen", 67, false, &controls).unwrap();
    e.edit_slider("contrast", -0.17, &controls).unwrap();
    assert!(
        e.save_session("Prueba", "", "", r#"{"tiff_maxworkers":70}"#)
            .is_err()
    );
    assert_eq!(saved(), first);
    e.save_session("Prueba", "", "", "{}").unwrap();
    let second = saved();
    assert_eq!(second["detail"]["sharpen"], 67);
    assert_eq!(second["render"]["contrast"], -0.17);
    assert_eq!(e.photo.data["detail_adjustments"]["sharpen"], 143);

    // Saving only the session notes with no selection retains the last controls.
    e.activate_session(root, false).unwrap();
    e.save_session("Prueba", "D50", "", "{}").unwrap();
    assert_eq!(saved(), second);
}

#[test]
fn pending_selection_targets_new_sliders_before_loading_any_pixels() {
    let dir = tempfile::tempdir().unwrap();
    let blue = dir.path().join("azul.tiff");
    fs::copy(RAMP, &blue).unwrap();
    let file = blue.to_str().unwrap();
    let mut e = loaded();
    let settings = test_controls();
    e.edit_detail("sharpen", 191, false, &settings).unwrap();
    let first = e.photo.data.clone();
    let prior = e.image.clone().unwrap();
    e.select_controls(file).unwrap();
    assert!(e.selecting());
    assert_eq!(e.panel_source().0, blue);
    assert!(!e.can_undo(false));
    e.edit_detail("sharpen", 67, false, &settings).unwrap();
    e.edit_slider("contrast", 0.125, &settings).unwrap();
    assert_eq!(e.panel_source().1.data["detail_adjustments"]["sharpen"], 67);
    assert_eq!(e.photo.data, first);
    assert!(Arc::ptr_eq(e.image.as_ref().unwrap(), &prior));
    e.start_selection(file).unwrap();
    assert_eq!(e.finish_image(true).unwrap(), "azul.tiff");
    assert!(!e.selecting());
    assert_eq!(e.path, blue);
    assert_eq!(e.photo.data["detail_adjustments"]["sharpen"], 67);
    assert_eq!(e.photo.data["render_adjustments"]["contrast"], 0.125);
    e.flush_photo().unwrap();
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
}

#[test]
fn returning_before_decode_restores_the_original_controls_without_a_cross_file_undo() {
    let dir = tempfile::tempdir().unwrap();
    let other = dir.path().join("otro.tiff");
    fs::copy(RAMP, &other).unwrap();
    let mut e = loaded();
    e.edit_detail("sharpen", 191, false, &test_controls())
        .unwrap();
    let history = e.history.len();
    e.select_controls(other.to_str().unwrap()).unwrap();
    e.edit_detail("sharpen", 65, false, &test_controls())
        .unwrap();
    e.select_controls(RAMP).unwrap();
    assert!(!e.selecting());
    assert_eq!(e.history.len(), history);
    assert_eq!(e.photo.data["detail_adjustments"]["sharpen"], 191);
    assert!(e.can_undo(false));
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
}

#[test]
fn failed_strip_load_restores_the_displayed_profile_and_does_not_write_the_session() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path();
    let mut e = Editor::new();
    e.activate_session(root.to_str().unwrap(), true).unwrap();
    let session = root.join("00_configuraciones/session.json");
    let mut data: serde_json::Value = serde_json::from_slice(&fs::read(&session).unwrap()).unwrap();
    data["state"]["development_profiles"] = serde_json::json!([{"id":"original"}]);
    let before = serde_json::to_vec_pretty(&data).unwrap();
    fs::write(&session, &before).unwrap();
    e.activate_session(root.to_str().unwrap(), false).unwrap();
    e.start_image(RAMP, RECIPE).unwrap();
    e.finish_image(true).unwrap();
    let original = Arc::clone(e.image.as_ref().unwrap());
    e.photo.data["development_profile"] = serde_json::json!({"id":"original"});
    let session_state = e.session.as_mut().unwrap();
    session_state.select_photo_profiles(&e.photo.data);
    assert!(session_state.has_active_development());

    let broken = root.join("01_ORG/truncado.tiff");
    fs::write(&broken, b"II*\0\x08\0\0\0").unwrap();
    let name = broken.to_str().unwrap();
    e.select_controls(name).unwrap();
    assert!(!e.session.as_ref().unwrap().has_active_development());
    e.start_selection(name).unwrap();
    assert!(e.finish_image(true).is_err());
    assert!(!e.selecting() && !e.decoding());
    assert_eq!(e.path, Path::new(RAMP));
    assert!(Arc::ptr_eq(e.image.as_ref().unwrap(), &original));
    assert!(e.session.as_ref().unwrap().has_active_development());
    assert_eq!(fs::read(session).unwrap(), before);
}

#[test]
fn failed_raw_sidecar_cannot_publish_new_controls_to_session() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path();
    let mut e = Editor::new();
    let controls = test_controls();
    e.activate_session(root.to_str().unwrap(), true).unwrap();
    e.initialize_controls(&controls).unwrap();
    let file = root.join("01_ORG/carta.dng");
    let session = root.join("00_configuraciones/session.json");
    let before = fs::read(&session).unwrap();
    fs::write(&file, b"sensor").unwrap();
    e.select_controls(file.to_str().unwrap()).unwrap();
    e.edit_detail("sharpen", 67, false, &controls).unwrap();
    fs::write(&file, b"replacement").unwrap();
    assert!(e.flush_photo().is_err());
    assert_eq!(fs::read(session).unwrap(), before);
    assert!(!root.join("01_ORG/carta.dng.probraw.json").exists());
    assert!(e.panel_source().1.dirty);
}

#[test]
fn selection_rejects_an_unrelated_raw_sidecar_without_changing_the_open_document() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("carta.dng");
    fs::write(&file, b"sensor").unwrap();
    let side = dir.path().join("carta.dng.probraw.json");
    let bytes = br#"{"source":{"sha256":"mismatch"},"recipe":{}}"#;
    fs::write(&side, bytes).unwrap();
    let mut e = loaded();
    let err = e.select_controls(file.to_str().unwrap()).unwrap_err();
    assert!(err.contains("otro original"));
    assert!(!e.selecting());
    assert_eq!(e.path, Path::new(RAMP));
    assert_eq!(fs::read(side).unwrap(), bytes);
}

#[test]
fn replacing_a_raster_during_selection_does_not_inherit_pending_edits() {
    let dir = tempfile::tempdir().unwrap();
    let blue = dir.path().join("azul.tiff");
    fs::copy(RAMP, &blue).unwrap();
    let file = blue.to_str().unwrap();
    let mut e = loaded();
    let previous = e.photo.data.clone();
    e.select_controls(file).unwrap();
    e.edit_detail("sharpen", 67, false, &test_controls())
        .unwrap();
    fs::write(&blue, b"changed").unwrap();
    e.start_selection(file).unwrap();
    assert!(e.finish_image(true).unwrap_err().contains("han cambiado"));
    assert_eq!(e.path, Path::new(RAMP));
    assert_eq!(e.photo.data, previous);
    assert_eq!(fs::read(&blue).unwrap(), b"changed");
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
}

#[test]
fn png_rgb_bytes_match_opencv_including_odd_width_padding() {
    use sha2::{Digest, Sha256};
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("Cámara ñ/Prueba.PNG");
    let e = loaded();
    let file = e.png_target(path.to_str().unwrap()).unwrap();
    assert!(!file.replaces_file());
    assert_eq!(Path::new(&file.output_path()), path);
    let rgb: Vec<u8> = (0..7)
        .flat_map(|y| (0..39).map(move |x| (y * 39 + x) as u8).chain([0xff]))
        .collect();
    file.save_png(13, 7, 40, &rgb).unwrap();
    // cv2.imencode(".png", np.arange(273,dtype=np.uint8).reshape(7,13,3)[:,:,::-1])
    assert_eq!(
        format!("{:x}", Sha256::digest(fs::read(path).unwrap())),
        "0e9b1c30b64cb62fc060b16fda759d49293a3c15c0c05a8d8b73889cbf24e956"
    );
}

#[test]
fn png_rechecks_destination_and_rejects_bad_buffers_without_replacing() {
    let dir = tempfile::tempdir().unwrap();
    let entered = dir.path().join("prueba.ext.jpeg");
    let actual = entered.with_extension("png");
    let e = loaded();
    let target = || e.png_target(entered.to_str().unwrap()).unwrap();
    let new = target();
    assert_eq!(Path::new(&new.output_path()), actual);
    fs::write(&actual, b"1").unwrap();
    assert!(new.save_png(1, 1, 3, &[1; 3]).is_err());
    assert_eq!(fs::read(&actual).unwrap(), b"1");
    let exists = target();
    assert!(exists.replaces_file());
    for (w, h, s) in [
        (0, 1, 3),
        (1, 0, 3),
        (2, 1, 3),
        (1, 2, 3),
        (1, 2, usize::MAX),
    ] {
        assert!(exists.save_png(w, h, s, &[1; 3]).is_err());
    }
    assert_eq!(fs::read(&actual).unwrap(), b"1");
    fs::write(&actual, b"2").unwrap();
    assert!(exists.save_png(1, 1, 3, &[1; 3]).is_err());
    assert_eq!(fs::read(&actual).unwrap(), b"2");
    target().save_png(1, 1, 3, &[1; 3]).unwrap();
    assert!(fs::read(&actual).unwrap().starts_with(b"\x89PNG"));
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 1);
}

#[test]
fn png_protects_active_source_and_session_originals_after_extension_change() {
    let dir = tempfile::tempdir().unwrap();
    let mut e = loaded();
    let source = dir.path().join("source.png");
    fs::write(&source, b"original").unwrap();
    e.path = source.clone();
    assert!(
        e.png_target(source.with_extension("tif").to_str().unwrap())
            .is_err()
    );
    assert!(e.png_target("relative.png").is_err());
    let root = dir.path().join("session");
    e.activate_session(root.to_str().unwrap(), true).unwrap();
    assert!(e.png_target(source.to_str().unwrap()).is_err());
    assert_eq!(
        Path::new(&e.png_suggestion()),
        root.join("02_DRV/preview.png")
    );
    let other = root.join("01_ORG/other.png");
    fs::write(&other, b"other original").unwrap();
    e.start_image(RAMP, RECIPE).unwrap();
    e.finish_image(true).unwrap();
    assert!(e.png_target(other.to_str().unwrap()).is_err());
    assert!(e.png_target(e.png_suggestion().as_str()).is_ok());
    #[cfg(unix)]
    {
        let link = root.join("02_DRV/link.png");
        std::os::unix::fs::symlink(&other, &link).unwrap();
        assert!(e.png_target(link.to_str().unwrap()).is_err());
    }
}

#[test]
fn mtf_csv_refuses_originals_and_stale_photographs() {
    let dir = tempfile::tempdir().unwrap();
    let mut e = loaded();
    let source = dir.path().join("a.tiff");
    let other = dir.path().join("b.tiff");
    let csv = dir.path().join("report.csv");
    fs::copy(RAMP, &source).unwrap();
    fs::copy(RAMP, &other).unwrap();
    e.path = source.clone();
    assert!(e.mtf_target(source.to_str().unwrap()).is_err());
    let target = e.mtf_target(csv.to_str().unwrap()).unwrap();
    e.select_controls(other.to_str().unwrap()).unwrap();
    assert!(e.selecting());
    assert!(e.mtf_target(csv.to_str().unwrap()).is_err());
    assert!(
        e.save_mtf_csv(&target, "{}", 0., "")
            .unwrap_err()
            .contains("fotografía")
    );
    e.select_controls("").unwrap();
    e.path = other;
    assert!(
        e.save_mtf_csv(&target, "{}", 0., "")
            .unwrap_err()
            .contains("fotografía")
    );
    assert!(!csv.exists());
    assert_eq!(fs::read(source).unwrap(), fs::read(RAMP).unwrap());
}

#[test]
fn overview_cannot_supply_measurements_or_png_pixels() {
    let mut e = loaded();
    e.overview = true;
    assert!(e.chart(false).is_err());
    assert!(e.auto_edge(1, 1, 4, 4).is_err());
    assert!(
        e.sample_action(r#"{"op":"add","x":1,"y":1,"matrix":1}"#)
            .is_err()
    );
    assert!(e.png_target("proxy.png").is_err());
    assert!(e.request_region(0, 0, 1, 1).is_err());
    assert!(e.reading.is_none());
    assert!(e.require_source().is_err());
    e.overview = false;
    assert!(e.require_source().is_ok());
}

#[test]
fn replacing_a_raw_between_overview_and_detail_keeps_the_live_document() {
    let mut e = loaded();
    let temp = tempfile::tempdir().unwrap();
    e.path = temp.path().join("tmp.NEF");
    fs::copy(RAMP, &e.path).unwrap();
    e.photo.original_hash = port::sha256_file(&e.path).unwrap();
    e.overview = true;
    let original = Arc::clone(e.image.as_ref().unwrap());
    let settings = e.recipe_json();
    fs::write(&e.path, b"Otro archivo").unwrap();
    e.refine_source().unwrap();
    assert!(e.refine_source().is_err());
    assert_eq!(
        e.finish_image(true).unwrap_err(),
        "El original ha cambiado desde la selección"
    );
    assert!(e.is_overview() && !e.decoding());
    assert!(Arc::ptr_eq(e.image.as_ref().unwrap(), &original));
    assert_eq!(settings, e.recipe_json());
}

#[test]
fn released_overview_never_warms_a_full_size_cache_entry() {
    let mut e = loaded();
    e.path = PathBuf::from("old.NEF");
    e.photo.autosave = true;
    e.overview = true;
    e.release_selection().unwrap();
    assert!(!e.is_overview() && e.released_raw.is_none() && e.image.is_none());
}

#[test]
fn recipe_rejects_an_original_replaced_before_a_raw_read_or_undo() {
    let mut e = loaded();
    let temp = tempfile::tempdir().unwrap();
    e.path = temp.path().join("carta.dng");
    fs::copy(RAMP, &e.path).unwrap();
    e.photo.original_hash = port::sha256_file(&e.path).unwrap();
    e.photo.data["color_samples"] = json!({"samples":[{"name":"Patrón"}]});
    e.bind_recipe_file("base.yml");
    e.remember();
    e.recipe["demosaic_edge_quality"] = json!(3);
    e.bind_recipe_file("cambio.yml");
    let original = e.image.clone().unwrap();
    let previous = e.snapshot(false);
    fs::write(&e.path, b"Otra toma").unwrap();
    for undo in [false, true] {
        if undo {
            e.undo(false);
        } else {
            e.load_recipe(RECIPE).unwrap();
        }
        assert!(e.decoding());
        assert_eq!(
            e.finish_image(true).unwrap_err(),
            "El original ha cambiado desde la selección"
        );
        assert_eq!(e.history.len(), 1);
        assert!(e.future.is_empty());
        assert!(Arc::ptr_eq(e.image.as_ref().unwrap(), &original));
        assert_eq!(e.recipe, previous.recipe);
        assert_eq!(e.recipe_file(), "cambio.yml");
        assert_eq!(e.photo.data, previous.adjustments);
        assert_eq!(fs::read(&e.path).unwrap(), b"Otra toma");
        assert!(!temp.path().join("carta.dng.probraw.json").exists());
    }
}

#[test]
fn recipe_file_follows_undo_without_reopening_a_changed_recipe() {
    let mut e = loaded();
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("cambio.json");
    e.bind_recipe_file("anterior.yml");
    let previous = e.recipe.clone();
    let mut next = previous.clone();
    next["exposure_compensation"] = json!(1.25);
    native::save_recipe(&next, &file).unwrap();
    e.load_recipe(file.to_str().unwrap()).unwrap();
    e.bind_recipe_file(file.to_str().unwrap());
    fs::write(&file, b"cambiado").unwrap();
    assert_eq!(e.undo(false).exposure, 0.);
    assert_eq!(e.recipe, previous);
    assert_eq!(e.recipe_file(), "anterior.yml");
    assert_eq!(e.undo(true).exposure, 1.25);
    assert_eq!(e.recipe_file(), file.to_str().unwrap());
    assert_eq!(fs::read(&file).unwrap(), b"cambiado");
}

fn with_reading() -> Editor {
    let mut editor = loaded();
    editor.photo.data["color_samples"] = json!({"samples": [
        {"x":2,"y":1,"name":"Luz","note":"control","reading_status":"ok","rgb":[0.2,0.3,0.4],"lab":[31.,2.,3.],
        "marker_color":"#ff00ff","marker_manual":true,"group":"Papel"}
    ],"group_reference":"Papel","groups":["Papel"]});
    editor
}

#[test]
fn measurements_wait_for_the_edited_pixels_and_follow_undo() {
    let mut editor = with_reading();
    let original = editor.sample_state().unwrap();
    editor
        .edit_slider("brightness_ev", -0.75, &test_controls())
        .unwrap();
    let report: Value = serde_json::from_str(&editor.sample_state().unwrap()).unwrap();
    let row = &report["data"]["samples"][0];
    assert_eq!(row["reading_status"], "pending");
    assert_eq!(row["note"], "control");
    assert_eq!(row["marker_color"], "#ff00ff");
    assert_eq!(row["marker_manual"], true);
    assert_eq!(report["summary"][0][1], "0");
    assert_eq!(report["table"][0][6], "pendiente");
    assert_eq!(report["table"][0][13], "--");
    editor.undo(false);
    assert_eq!(editor.sample_state().unwrap(), original);
    editor.undo(true);
    assert_eq!(
        editor.photo.data["color_samples"]["samples"][0]["reading_status"],
        "pending"
    );
}

#[test]
fn measurements_survive_invalid_or_unchanged_edits_but_not_real_changes() {
    let mut editor = with_reading();
    let old = editor.sample_state().unwrap();
    assert!(editor.set_block(false, "[]").is_err());
    editor.change(editor.settings()).unwrap();
    assert_eq!(editor.sample_state().unwrap(), old);
    for detail in [false, true] {
        editor
            .set_block(detail, r#"{"sharpen":12,"brightness_ev":0.5}"#)
            .unwrap();
        assert_eq!(
            editor.photo.data["color_samples"]["samples"][0]["reading_status"],
            "pending"
        );
        editor.undo(false);
        assert_eq!(editor.sample_state().unwrap(), old);
    }
    editor
        .change(Settings {
            exposure: -1.0,
            ..editor.settings()
        })
        .unwrap();
    assert_eq!(
        editor.photo.data["color_samples"]["samples"][0]["reading_status"],
        "pending"
    );
}

#[test]
fn measurements_tiff_only_persists_annotation_history_not_temporary_exposure() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("carta.tiff");
    let side = dir.path().join("carta.tiff.probraw.json");
    std::fs::copy(RAMP, &path).unwrap();
    let mut editor = Editor::new();
    editor.start_image(path.to_str().unwrap(), "").unwrap();
    editor.finish_image(true).unwrap();
    editor.photo.data["color_samples"] = with_reading().photo.data["color_samples"].clone();
    editor
        .sample_action(r#"{"op":"note","row":0,"value":"guardar"}"#)
        .unwrap();
    let stored = std::fs::read(&side).unwrap();
    editor
        .edit_slider("brightness_ev", -0.75, &test_controls())
        .unwrap();
    editor.photo.data["color_samples"]["samples"][0]["rgb"] = json!([0.1, 0.15, 0.2]);
    editor.photo.data["color_samples"]["samples"][0]["reading_status"] = json!("ok");
    for redo in [false, true, false] {
        editor.undo(redo);
        editor.flush_photo().unwrap();
        assert_eq!(std::fs::read(&side).unwrap(), stored);
    }
    for (redo, note) in [(false, "control"), (true, "guardar")] {
        editor.undo(redo);
        editor.flush_photo().unwrap();
        let persisted: Value = serde_json::from_slice(&std::fs::read(&side).unwrap()).unwrap();
        assert_eq!(persisted["color_samples"]["samples"][0]["note"], note);
    }
}
