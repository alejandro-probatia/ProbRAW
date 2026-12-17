//! Manual zoom is relative to each panel's fit. Actual pixels use the source
//! grid. Qt dimensions and pan offsets are logical. The device ratio maps
//! those lengths to the physical pixels in the viewport backing store.
use crate::ffi::{ViewLayout, ViewRequest};

pub fn view_layout(req: ViewRequest) -> ViewLayout {
    let fit = (req.width.max(1.) / req.columns.max(1.)).min(req.height.max(1.) / req.rows.max(1.));
    let pixel = req.device_ratio.recip();
    let native = pixel / fit;
    let (zoom, scale) = if req.actual_pixels {
        (native, pixel)
    } else {
        // Permit a complete toolbar step away from 1:1 even if that
        // magnification falls exactly on a normal fit-relative limit.
        let low = if native < 0.05 {
            0.05 * native
        } else {
            0.05_f64.min(native / 1.25)
        };
        let high = if native > 64. {
            64. * native
        } else {
            64_f64.max(native * 1.25)
        };
        let zoom = req.zoom.clamp(low, high);
        (zoom, fit * zoom)
    };
    let physical_scale = scale * req.device_ratio;
    let width = req.columns * scale;
    let height = req.rows * scale;
    let can_pan = width > req.width + pixel || height > req.height + pixel;
    let clamp = |shift: f64, over: f64| {
        let half = over.max(0.) * 0.5;
        if can_pan {
            shift.clamp(-half, half)
        } else {
            0.
        }
    };
    ViewLayout {
        zoom,
        scale,
        width,
        height,
        can_pan,
        dx: clamp(req.dx, width - req.width),
        dy: clamp(req.dy, height - req.height),
        grid_alpha: if req.angle.rem_euclid(360.) > 1e-6 || physical_scale < 8. {
            0
        } else if physical_scale < 16. {
            42
        } else {
            58
        },
    }
}

/// Preserve the original three-pixel gaps whenever possible. A negative
/// result asks Qt to move the editing and cache tools to a second row.
pub fn viewer_bar_spacing(available: i32, reserved: i32, gaps: i32) -> i32 {
    if available < reserved {
        -1
    } else {
        (available.saturating_sub(reserved) / gaps.max(1)).min(3)
    }
}

/// Return the exclusive end of each row. Keep keyboard order, prefer the
/// fewest rows, then distribute the unused width evenly across them.
pub fn control_rows(min_widths: &[i32], width: i32, spacing: i32) -> Vec<i32> {
    let n = min_widths.len();
    let mut best = vec![(usize::MAX, u64::MAX, n); n + 1];
    best[n] = (0, 0, n);
    for start in (0..n).rev() {
        let mut remaining = i64::from(width.max(0));
        for (index, &item) in min_widths.iter().enumerate().skip(start) {
            remaining -= i64::from(item.max(0));
            if remaining < 0 && start != index {
                break;
            }
            let end = index + 1;
            let (rows, waste, _) = best[end];
            let gap = remaining.max(0) as u64;
            best[start] = best[start].min((1 + rows, waste.saturating_add(gap * gap), end));
            remaining -= i64::from(spacing.max(0));
        }
    }
    let mut i = 0;
    let mut ends = Vec::new();
    while i < n {
        i = best[i].2;
        ends.push(i as i32);
    }
    ends
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn viewer_toolbar_preserves_targets_before_adding_gaps() {
        let layout = |width| viewer_bar_spacing(width, 600, 19);
        assert_eq!(layout(420), -1);
        assert_eq!(layout(599), -1);
        for spacing in 0..=3 {
            let boundary = 600 + 19 * spacing;
            assert_eq!(layout(boundary - 1), spacing - 1);
            assert_eq!(layout(boundary), spacing);
        }
        assert_eq!(layout(602), 0);
        assert_eq!(layout(688), 3);
        assert_eq!(viewer_bar_spacing(602, 603, 19), -1);
    }
    fn panel(zoom: f64) -> ViewRequest {
        ViewRequest {
            width: 762.,
            height: 462.,
            columns: 707.,
            rows: 503.,
            zoom,
            dx: 0.,
            dy: 0.,
            angle: 0.,
            actual_pixels: false,
            device_ratio: 1.,
        }
    }
    #[test]
    fn actual_pixels_use_the_source_grid_in_every_pane() {
        for (columns, rows) in [(1440., 960.), (12., 16.), (32_768., 2048.)] {
            for (width, height) in [(1800., 950.), (420., 350.), (297., 537.), (298., 537.)] {
                let view = view_layout(ViewRequest {
                    width,
                    height,
                    columns,
                    rows,
                    actual_pixels: true,
                    ..panel(2.)
                });
                assert_eq!((view.width, view.height, view.scale), (columns, rows, 1.));
                assert_eq!(view.zoom, (width / columns).min(height / rows).recip());
            }
        }
    }
    #[test]
    fn leaving_actual_pixels_does_not_reverse_zoom_steps() {
        for (columns, rows) in [(16., 12.), (72_000., 48_000.)] {
            for factor in [0.8, 1.25, 1. / 1.15, 1.15] {
                let native = view_layout(ViewRequest {
                    columns,
                    rows,
                    actual_pixels: true,
                    ..panel(1.)
                });
                let stepped = view_layout(ViewRequest {
                    columns,
                    rows,
                    ..panel(native.zoom * factor)
                });
                assert!((stepped.scale - factor).abs() < 1e-12);
            }
        }
    }
    #[test]
    fn one_source_pixel_covers_one_device_pixel_at_fractional_scales() {
        for device_ratio in [1., 1.25, 1.5, 1.75, 2., 2.5] {
            for (width, height) in [(420., 537.), (761., 462.), (1800., 950.)] {
                for (columns, rows) in [(1440., 960.), (16., 12.), (480., 720.), (72_000., 48_000.)]
                {
                    let request = ViewRequest {
                        width,
                        height,
                        columns,
                        rows,
                        device_ratio,
                        ..panel(1.)
                    };
                    let fit = view_layout(ViewRequest {
                        actual_pixels: false,
                        ..request
                    });
                    let real = view_layout(ViewRequest {
                        actual_pixels: true,
                        ..request
                    });
                    assert!((real.scale * device_ratio - 1.).abs() < 1e-12);
                    assert!((real.width * device_ratio - columns).abs() < 1e-9);
                    assert!((real.height * device_ratio - rows).abs() < 1e-9);
                    assert!((fit.scale * real.zoom * device_ratio - 1.).abs() < 1e-12);
                    for factor in [0.8, 1.25, 1.15, 1. / 1.15] {
                        let step = view_layout(ViewRequest {
                            zoom: real.zoom * factor,
                            ..request
                        });
                        assert!((step.scale * device_ratio - factor).abs() < 1e-12);
                    }
                }
            }
        }
    }
    #[test]
    fn toolbar_step_can_leave_both_fit_relative_zoom_limits() {
        for (columns, rows) in [(100., 50.), (128000., 64000.)] {
            let request = ViewRequest {
                width: 1000.,
                height: 500.,
                columns,
                rows,
                device_ratio: 2.,
                ..panel(1.)
            };
            let native = view_layout(ViewRequest {
                actual_pixels: true,
                ..request
            });
            for factor in [0.8, 1.25] {
                let view = view_layout(ViewRequest {
                    zoom: native.zoom * factor,
                    ..request
                });
                assert!((view.scale * 2. - factor).abs() < 1e-12);
            }
        }
    }
    #[test]
    fn fractional_scale_constrains_pan_in_logical_units() {
        let request = ViewRequest {
            columns: 1440.,
            rows: 480.,
            device_ratio: 1.5,
            actual_pixels: true,
            dx: 1000.,
            dy: 1000.,
            ..panel(1.)
        };
        let real = view_layout(ViewRequest {
            device_ratio: 1.5,
            ..request
        });
        assert_eq!((real.width, real.height), (960., 320.));
        assert_eq!((real.dx, real.dy), (99., 0.));
        let compact = view_layout(ViewRequest {
            device_ratio: 2.,
            ..request
        });
        assert!(!compact.can_pan);
        assert_eq!((compact.dx, compact.dy), (0., 0.));
    }
    #[test]
    fn grid_thresholds_follow_physical_magnification() {
        for (zoom, alpha) in [(3.99, 0), (4., 42), (7.99, 42), (8., 58)] {
            let view = view_layout(ViewRequest {
                columns: 762.,
                rows: 462.,
                device_ratio: 2.,
                ..panel(zoom)
            });
            assert_eq!(view.grid_alpha, alpha);
        }
    }
    #[test]
    fn scale_limits_are_relative_to_the_cropped_image() {
        assert_eq!(view_layout(panel(0.001)).zoom, 0.05);
        assert_eq!(view_layout(panel(100.)).scale, 462. / 503. * 64.);
        let small = view_layout(ViewRequest {
            columns: 100.,
            rows: 100.,
            ..panel(2.)
        });
        assert_eq!(small.scale, 9.24);
    }
    #[test]
    fn dragging_stops_at_the_exact_edge_without_moving_the_fitted_axis() {
        let view = view_layout(ViewRequest {
            dx: 99.,
            dy: -500.,
            ..panel(1.15)
        });
        assert!(view.can_pan);
        assert_eq!(view.dx, 0.);
        assert!((view.dy + 34.65).abs() < 1e-9);
        let half = view_layout(ViewRequest {
            dx: 1000.,
            dy: -1000.,
            ..panel(1.25)
        });
        assert_eq!(half.dy, -57.75);
        assert_eq!(half.dx, (half.width - 762.) / 2.);
        let fitted = view_layout(ViewRequest {
            dx: 99.,
            dy: 99.,
            ..panel(1.)
        });
        assert!(!fitted.can_pan && fitted.dx == 0. && fitted.dy == 0.);
    }
    #[test]
    fn grid_uses_the_display_scale_and_requires_unrotated_pixels() {
        for (zoom, angle, alpha) in [
            (7.99, 0., 0),
            (8., 0., 42),
            (15.9, 360., 42),
            (16., 0., 58),
            (20., 90., 0),
            (20., -45., 0),
        ] {
            let view = view_layout(ViewRequest {
                columns: 762.,
                rows: 462.,
                angle,
                ..panel(zoom)
            });
            assert_eq!(view.grid_alpha, alpha);
        }
    }
    #[test]
    fn comparison_shares_relative_zoom_across_unequal_panes() {
        let left = view_layout(ViewRequest {
            width: 380.,
            height: 439.,
            ..panel(2.)
        });
        let right = view_layout(ViewRequest {
            width: 379.,
            height: 439.,
            ..panel(left.zoom)
        });
        assert_eq!((left.width.round(), right.width.round()), (760., 758.));
        assert!(left.scale > right.scale);
    }
    #[test]
    fn narrow_sample_rows_keep_each_caption_and_selector_together() {
        let widths = [108, 99, 98];
        assert_eq!(control_rows(&widths, 202, 6), [1, 2, 3]);
        assert_eq!(control_rows(&widths, 203, 6), [1, 3]);
        assert_eq!(control_rows(&widths, 316, 6), [1, 3]);
        assert_eq!(control_rows(&widths, 317, 6), [3]);
    }

    #[test]
    fn mtf_rows_fit_all_seven_labels_across_panel_widths() {
        for widths in [
            [114, 93, 119, 62, 86, 108, 80],
            [128, 100, 134, 67, 96, 121, 85],
        ] {
            for width in 280..=1000 {
                let ends = control_rows(&widths, width, 6);
                let mut first = 0;
                for &end in &ends {
                    let row = &widths[first..end as usize];
                    assert!(!row.is_empty());
                    assert!(row.iter().sum::<i32>() + 6 * (row.len() as i32 - 1) <= width);
                    first = end as usize;
                }
                assert_eq!(first, 7);
                assert_eq!(ends.len() == 1, width >= widths.iter().sum::<i32>() + 36);
            }
        }
        assert_eq!(control_rows(&[200, 140], 120, 6), [1, 2]);
        assert!(control_rows(&[], 380, 6).is_empty());
    }
}
