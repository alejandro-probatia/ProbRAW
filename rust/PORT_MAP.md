# Port map: ICCRAW

3 of 8 units have a Rust port; no original changed since it was recorded.

| Stage | Done | Progress |
| --- | ---: | --- |
| Ported | 3 of 8 units | `████████░░░░░░░░░░░░` 38% |
| Recorded | 3 of 3 ports | `████████████████████` 100% |
| Matching the original | 3 of 3 ports | `████████████████████` 100% |
| Gate passed | 3 of 3 ports | `████████████████████` 100% |
| Switched on | 0 of 3 ports | `░░░░░░░░░░░░░░░░░░░░` 0% |

**Next:** `src/probraw/core/recipe.py` (gate passed): switch it on with `rust-anything enable rust/recipe-rs`. 2 more ports have a next step in the table below.

## Ports

| Unit | Crate | Status | Cases | Last diff | Last gate | Next step |
| --- | --- | --- | ---: | ---: | --- | --- |
| [`src/probraw/core/recipe.py`](../src/probraw/core/recipe.py) | [`rust/recipe-rs`](../rust/recipe-rs) | gate passed | 229 | 229/229 | passed | switch it on with `rust-anything enable rust/recipe-rs` |
| [`src/probraw/core/utils.py`](../src/probraw/core/utils.py) | [`rust/core-rs`](../rust/core-rs) | gate passed | 488 | 488/488 | passed | switch it on with `rust-anything enable rust/core-rs` |
| [`src/probraw/profile/development.py`](../src/probraw/profile/development.py) | [`rust/calibration-rs`](../rust/calibration-rs) | gate passed | 247 | 247/247 | passed | switch it on with `rust-anything enable rust/calibration-rs` |

## Whole app

| Glue | Runs |
| --- | --- |
| `rust/app/src/units/builder.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/c2pa.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/calibration.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/cgats.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/chart_pixels.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/color.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/core.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/diagnostics.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/metadata.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/performance.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/proof.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/qa.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/raw.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/recipe.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/roi.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/tools.rs` | Rust, handing some cases to the original |
| `rust/app/src/units/workflow.rs` | Rust, handing some cases to the original |

## Not ported yet

In the order `analyze` suggests.

| Unit | Status | Lines | Exports | Readiness |
| --- | --- | ---: | ---: | ---: |
| [`src/probraw/chart/`](../src/probraw/chart/) | caution | 783 | 14 | 27 |
| [`packaging/macos/`](../packaging/macos/) | ready | 6 | 0 | 100 |
| [`packaging/windows/`](../packaging/windows/) | ready | 6 | 0 | 100 |
| [`src/probraw/resources/`](../src/probraw/resources/) | ready | 1 | 0 | 100 |
| [`scripts/`](../scripts/) | caution | 2361 | 56 | 0 |

## Port details

### `src/probraw/core/recipe.py` in `rust/recipe-rs`

- **Status:** gate passed
- **Next step:** switch it on with `rust-anything enable rust/recipe-rs`
- **Source:** [`src/probraw/core/recipe.py`](../src/probraw/core/recipe.py)
- **Crate:** [`rust/recipe-rs`](../rust/recipe-rs), Python (`pyo3`): [`src/port.rs`](../rust/recipe-rs/src/port.rs), [`cases.jsonl`](../rust/recipe-rs/cases.jsonl), [`rust-anything.json`](../rust/recipe-rs/rust-anything.json)
- **Recording:** 229 cases, 246.6 KB
- **Original:** unchanged
- **Last diff:** 229/229 cases match, 2026-12-14
- **Last gate:** passed, 229/229 cases match, 2026-12-14
- **Speed:** not measured (`rust-anything report` measures it)
- **In Rust:** `load_recipe`, `scientific_guard`
- **Kept in the original:** `save_recipe`
- **Switched on:** no
- **Last change:** 2026-12-14: wired to batch-develop, gate SKIPPED

### `src/probraw/core/utils.py` in `rust/core-rs`

- **Status:** gate passed
- **Next step:** switch it on with `rust-anything enable rust/core-rs`
- **Source:** [`src/probraw/core/utils.py`](../src/probraw/core/utils.py)
- **Crate:** [`rust/core-rs`](../rust/core-rs), Python (`pyo3`): [`src/port.rs`](../rust/core-rs/src/port.rs), [`cases.jsonl`](../rust/core-rs/cases.jsonl), [`rust-anything.json`](../rust/core-rs/rust-anything.json)
- **Recording:** 488 cases, 92.5 KB
- **Original:** unchanged
- **Last diff:** 488/488 cases match, 2026-12-14
- **Last gate:** passed, 488/488 cases match, 2026-12-14
- **Speed:** not measured (`rust-anything report` measures it)
- **In Rust:** `normalize_tiff_compression`, `tiff_compression_for_metadata`
- **Kept in the original:** `sha256_file`, `ensure_parent`, `versioned_output_path`, `list_raw_files`, `read_image`, `resolve_tiff_maxworkers`, `write_tiff16`, `rewrite_tiff_compression`, `robust_trimmed_mean`, `as_float_list`
- **Switched on:** no
- **Last change:** 2026-12-14: wired to probraw-local, develop, replay 73/73

### `src/probraw/profile/development.py` in `rust/calibration-rs`

- **Status:** gate passed
- **Next step:** switch it on with `rust-anything enable rust/calibration-rs`
- **Source:** [`src/probraw/profile/development.py`](../src/probraw/profile/development.py)
- **Crate:** [`rust/calibration-rs`](../rust/calibration-rs), Python (`pyo3`): [`src/port.rs`](../rust/calibration-rs/src/port.rs), [`cases.jsonl`](../rust/calibration-rs/cases.jsonl), [`rust-anything.json`](../rust/calibration-rs/rust-anything.json)
- **Recording:** 247 cases, 134.5 KB
- **Original:** unchanged
- **Last diff:** 247/247 cases match, 2026-12-14
- **Last gate:** passed, 247/247 cases match, 2026-12-14
- **Speed:** not measured (`rust-anything report` measures it)
- **In Rust:** `build_development_profile`
- **Kept in the original:** -
- **Switched on:** no
- **Last change:** 2026-12-14: wired to build-develop-profile, gate SKIPPED

Regenerate with `rust-anything map --write`. Commit this file: when the original changes upstream, the next map marks every port whose recording it outdated.
