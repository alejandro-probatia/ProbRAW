# Rust migration plan: ICCRAW (Python)

1 package, 87 source files (44663 lines), 34 test files, 0 UI files, grouped into 7 units.

| Ready | Caution | Blocked | Keep in source language |
| ---: | ---: | ---: | ---: |
| 3 | 3 | 1 | 0 |

## Start here

Check runtime dependencies and side effects before porting. Priority combines readiness, loops, tests and size. Test counts show direct runtime imports.

| # | Unit | Status | Next step | Lines | Priority | Readiness | Tests | Bridge | Main risks |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| 1 | `src/probraw/core/` | caution | review | 646 | 38 | 26 | 18 | PyO3 | numpy array parameters (10); String offsets and slicing (4); Hash iteration order (3) |
| 2 | `src/probraw/chart/` | caution | review | 783 | 47 | 27 | 3 | PyO3 | numpy array parameters (30); String offsets and slicing (24); Hash iteration order (4) |

### `src/probraw/core/`

646 lines in 6 files, full import wave 0, priority 38, readiness 26, bridge **PyO3**.

- 2 PyPI dependencies not in the crate table: check them by hand.
- Leaf: imports no other unit.
- 18 test files import it directly.
- Status caution: read its risks before you pick it.
- numpy array parameters x10: `src/probraw/core/color.py:7`, `src/probraw/core/color.py:11`, `src/probraw/core/color.py:15`
- String offsets and slicing x4: `src/probraw/core/utils.py:90`, `src/probraw/core/utils.py:197`, `src/probraw/core/utils.py:202`
- Hash iteration order x3: `src/probraw/core/external.py:51`, `src/probraw/core/recipe.py:26`, `src/probraw/core/utils.py:14`
- Dynamic typing x27: `src/probraw/core/external.py:29`, `src/probraw/core/external.py:54`, `src/probraw/core/external.py:84`
- State outside the arguments (globals, environment) x4: `src/probraw/core/external.py:16`, `src/probraw/core/external.py:20`, `src/probraw/core/external.py:73`
- Division and modulo x1: `src/probraw/core/utils.py:194`
- Number semantics x38: `src/probraw/core/external.py:13`, `src/probraw/core/external.py:14`, `src/probraw/core/external.py:52`
- Exceptions x9: `src/probraw/core/recipe.py:19`, `src/probraw/core/recipe.py:101`, `src/probraw/core/recipe.py:117`

### `src/probraw/chart/`

783 lines in 3 files, full import wave 1, priority 47, readiness 27, bridge **PyO3**.

- 1 PyPI dependency not in the crate table: check it by hand.
- 3 test files import it directly.
- Imports `src/probraw/core/`: port it first, or port them together.
- Status caution: read its risks before you pick it.
- numpy array parameters x30: `src/probraw/chart/detection.py:30`, `src/probraw/chart/detection.py:79`, `src/probraw/chart/detection.py:113`
- String offsets and slicing x24: `src/probraw/chart/detection.py:32`, `src/probraw/chart/detection.py:33`, `src/probraw/chart/detection.py:87`
- Hash iteration order x4: `src/probraw/chart/detection.py:308`, `src/probraw/chart/sampling.py:43`, `src/probraw/chart/sampling.py:88`
- Dynamic typing x1: `src/probraw/chart/sampling.py:55`
- State outside the arguments (globals, environment) x1: `src/probraw/chart/detection.py:164`
- Number semantics x12: `src/probraw/chart/detection.py:121`, `src/probraw/chart/detection.py:122`, `src/probraw/chart/detection.py:225`
- Exceptions x6: `src/probraw/chart/detection.py:72`, `src/probraw/chart/detection.py:84`, `src/probraw/chart/detection.py:393`

## Why these picks, and what is left to decide

- `src/probraw/core/`: Pick 1 of 2: priority 38, readiness 26, 646 lines, status caution. Runtime wave 0. Review the flagged boundaries before recording.
  - Check for shared state on this path. Compare repeated calls and a fresh run.
  - No Rust crate is known for `colour`, `tifffile`: find one, or port them first.
  - 27 of 44 exports cannot cross the bridge as declared: `bridge` keeps them in the original and says why.
  - Look at `src/probraw/core/external.py:16`, `src/probraw/core/color.py:7`, `src/probraw/core/color.py:11`, `src/probraw/core/color.py:15`, `src/probraw/core/utils.py:90`.
- `src/probraw/chart/`: Pick 2 of 2: priority 47, readiness 27, 783 lines, status caution. Runtime wave 1. Check `src/probraw/core/` first. Review the flagged boundaries before recording.
  - Check for shared state on this path. Compare repeated calls and a fresh run.
  - No Rust crate is known for `cv2`: find one, or port it first.
  - 3 of 14 exports cannot cross the bridge as declared: `bridge` keeps them in the original and says why.
  - Look at `src/probraw/chart/detection.py:164`, `src/probraw/chart/detection.py:30`, `src/probraw/chart/detection.py:79`, `src/probraw/chart/detection.py:113`, `src/probraw/chart/detection.py:32`.
- `scripts/`: Defer this unit until the checks below are resolved. Runtime wave 3. Check `src/probraw/`, `src/probraw/core/` first.
  - `main` is defined twice. Rename one export. If they are in separate files, you can bridge a file alone.
  - Runtime dependency `src/probraw/`. Resolve the blocker or isolate this dependency behind a data-only interface.
  - Runtime dependency `src/probraw/`. Trace one entry through the cycle and test that boundary before splitting it.
  - Check for shared state on this path. Compare repeated calls and a fresh run.
  - Check for time or randomness on this path. Pin those inputs before recording.
  - Runtime dependency `src/probraw/`. Check concurrent access and verify ordering under repeated runs.
  - Compare arguments after each call as well as the return value.
  - Capture and compare stdout. Check constructor output separately from class replay.
  - No Rust crate is known for `colour`, `pyside6`, `rawpy`: find one, or port them first.
  - 21 of 56 exports cannot cross the bridge as declared: `bridge` keeps them in the original and says why.
  - Look at `scripts/_apply_i18n.py:355`, `scripts/benchmark_gui_interaction.py:308`, `scripts/_apply_i18n.py:356`, `scripts/benchmark_gui_interaction.py:69`, `src/probraw/ui/window/batch.py:303`.

## Order by package

The full import wave includes type-only dependencies. Use the runtime plan under Start here for port order.

### 1. probraw (`.`, portable, 34 test files)

| Full import wave | Unit | Status | Lines | Readiness | Bridge | Main risks |
| ---: | --- | --- | ---: | ---: | --- | --- |
| 0 | `src/probraw/resources/` | ready | 1 | 100 | PyO3 | - |
| 0 | `src/probraw/core/` | caution | 646 | 26 | PyO3 | numpy array parameters (10); String offsets and slicing (4) |
| 1 | `src/probraw/chart/` | caution | 783 | 27 | PyO3 | numpy array parameters (30); String offsets and slicing (24) |
| 2 | `src/probraw/` | blocked | 40860 | 0 | PyO3 | String offsets and slicing (338); numpy array parameters (245) |
| 3 | `packaging/macos/` | ready | 6 | 100 | PyO3 | Exceptions (2) |
| 3 | `packaging/windows/` | ready | 6 | 100 | PyO3 | Exceptions (2) |
| 3 | `scripts/` | caution | 2361 | 0 | PyO3 | Regexes built at runtime (11); String offsets and slicing (6) |

## PyPI dependencies

| Package | Units | Rust | Fit | Note |
| --- | ---: | --- | --- | --- |
| `colour` | 3 | ? | unknown |  |
| `cv2` | 2 | ? | unknown |  |
| `pyside6` | 2 | ? | unknown |  |
| `rawpy` | 2 | ? | unknown |  |
| `c2pa` | 1 | ? | unknown |  |
| `tifffile` | 1 | ? | unknown |  |
| `numpy` | 4 | ndarray | partial | Broadcasting and dtype rules differ; check numerics. |
| `pil` | 2 | image | partial |  |
| `yaml` | 2 | serde_yaml_ng, saphyr | partial | Round-tripping comments is not covered. |
| `cryptography` | 1 | ring, RustCrypto crates | partial |  |
| `scipy` | 1 | ndarray, statrs | partial |  |

## Blocked

- `src/probraw/`: Uses dynamic code (eval, code built at runtime or computed imports).

## Risk guide

- **String offsets and slicing** (High): Rust slices strings at UTF-8 byte offsets that fall on character boundaries. Convert offsets from the source's indexing units as needed and test with non-ASCII text.
- **Regex features the `regex` crate lacks** (High): Lookaround, backreferences and the `y` flag are not in the `regex` crate. Use `fancy-regex` for those patterns, or rewrite them, and test them on non-ASCII text: `\w`, `\b` and case-insensitive matching differ between engines even where a pattern compiles. JS `/i` without `u` never matches a non-ASCII letter to an ASCII one, Rust `(?i)` does (`ſ` matches `s`, the Kelvin sign `K` matches `k`): write `(?i-u)` or compare with `eq_ignore_ascii_case`.
- **Regexes built at runtime** (High): Patterns come from data or config, in the original language's regex syntax. Rust regex syntax differs, so user-visible behavior can change. Pin it with tests on real patterns.
- **Dynamic code (eval, code built at runtime, computed import)** (High): eval, code built and run at runtime, and computed imports have no Rust equivalent. Keep this part in the original language or replace it with an explicit registry.
- **Dynamic typing** (Medium): Values whose shape is checked at runtime need an explicit Rust enum or `serde_json::Value`.
- **Exceptions** (Low): Represent source exceptions with `Result`. Preserve the original exception type and message when errors cross the bridge.
- **Generators** (Medium): Lazy generators become iterators, or return a collected Vec across the bridge.
- **Class inheritance** (Medium): Class hierarchies become traits plus composition; `instanceof` checks become enums.
- **Reflection and prototypes** (Medium): Proxy, Reflect, Symbol and prototype tricks need a redesign, not a translation.
- **Number semantics** (Low): Python ints have no width: `&`, `|`, `^` and `>>` work on any size and read a negative number as two's complement with endless sign bits (`(1 << 70) | 1` is exact). A Rust integer has a fixed width: pick `i64`, `i128` or a bignum crate deliberately, and test negative values and values past 64 bits.
- **Integer width and overflow** (Medium): Python ints never overflow; C, Go and Java ints wrap or are undefined on overflow. Pick i64, i128 or a bignum crate deliberately, and use wrapping_* where the source wraps.
- **Division and modulo** (Medium): Python integer `//` and `%` floor toward negative infinity and the remainder takes the sign of the divisor. Rust `/` and `%` truncate. `div_euclid` and `rem_euclid` equal the floor forms only for a positive divisor (`7.div_euclid(-2)` is -3, Python's `7 // -2` is -4): write `q = a / b; if a % b != 0 && (a < 0) != (b < 0) { q - 1 }` and `r = a % b; if r != 0 && (r < 0) != (b < 0) { r + b }`, and record negative divisors. Floats floor too, but the formulas are for ints: `1.0 // 0.1` is 9.0 where `(1.0 / 0.1).floor()` is 10. A zero divisor raises ZeroDivisionError for ints and floats, where Rust panics for ints and gives an infinity or NaN for floats. Ints never overflow in Python, but `i64::MIN / -1` and `i64::MIN % -1` panic in Rust: use `checked_div` for the first and `wrapping_rem` for the second, whose answer is 0.
- **Hash iteration order** (High): Set and map iteration order comes from the source language's hash function. A port cannot reproduce it: sort before output, or make the order part of the contract.
- **Concurrency** (Medium): Threads, goroutines and locks need a design in Rust (channels, Send/Sync), not a line-by-line translation; keep concurrency in the caller where possible.
- **numpy array parameters** (High): `record` passes JSON values, never numpy arrays, so a function that takes `np.ndarray` gets no valid cases on the unit path. Record the app instead (`app record`, `app replay`), or port the function together with a caller that takes and returns plain lists.
- **Clock and random numbers** (Low): Results that depend on the time or on random numbers differ on every run, so a plain recording cannot pin them down. Record with `record --pin-clock` (TS/JS with the napi bridge, Python): `Date.now()`, `new Date()` and `Math.random` (`time.time`, `datetime.now` and `random`) then return fixed values during record, diff and gate, and the port reads the same ones from `src/port/pinned.rs` (`now_ms()`, `random()`, a documented mulberry32). Or pass the time and the seed in as parameters.
- **State outside the arguments (globals, environment)** (Medium): A function that reads or changes a module, package or global variable, or reads the environment, does not depend on its arguments alone: a port owns a second copy of the variable (other code of the source module no longer sees its changes) and a recording holds this machine's value. `bridge` keeps such an export in the source language; port it together with the state, or pass the state in as a parameter.

## Whole app

Shape: **cli**.

| Entry point | Kind | Found from |
| --- | --- | --- |
| probraw: `probraw.cli:main` | cli | pyproject.toml scripts |
| probraw-ui: `probraw.gui:main` | cli | pyproject.toml scripts |
| `packaging/macos/launcher_cli.py` | cli | `if __name__ == "__main__"` at packaging/macos/launcher_cli.py:4 |
| `packaging/macos/launcher_gui.py` | cli | `if __name__ == "__main__"` at packaging/macos/launcher_gui.py:4 |
| `packaging/windows/launcher_cli.py` | cli | `if __name__ == "__main__"` at packaging/windows/launcher_cli.py:4 |
| `packaging/windows/launcher_gui.py` | cli | `if __name__ == "__main__"` at packaging/windows/launcher_gui.py:4 |
| `scripts/_apply_i18n.py` | cli | `if __name__ == "__main__"` at scripts/_apply_i18n.py:392 |
| `scripts/_fill_translations.py` | cli | `if __name__ == "__main__"` at scripts/_fill_translations.py:710 |
| `scripts/benchmark_gui_interaction.py` | cli | `if __name__ == "__main__"` at scripts/benchmark_gui_interaction.py:415 |
| `scripts/benchmark_pipeline.py` | cli | `if __name__ == "__main__"` at scripts/benchmark_pipeline.py:160 |
| `scripts/benchmark_preview_load.py` | cli | `if __name__ == "__main__"` at scripts/benchmark_preview_load.py:121 |
| `scripts/benchmark_raw_pipeline.py` | cli | `if __name__ == "__main__"` at scripts/benchmark_raw_pipeline.py:294 |
| `scripts/build_rawpy_demosaic_wheel.py` | cli | `if __name__ == "__main__"` at scripts/build_rawpy_demosaic_wheel.py:199 |
| `scripts/check_amaze_support.py` | cli | `if __name__ == "__main__"` at scripts/check_amaze_support.py:43 |
| `scripts/check_performance_regression.py` | cli | `if __name__ == "__main__"` at scripts/check_performance_regression.py:97 |
| `scripts/install_amaze_backend.py` | cli | `if __name__ == "__main__"` at scripts/install_amaze_backend.py:138 |
| `scripts/profile_pipeline.py` | cli | `if __name__ == "__main__"` at scripts/profile_pipeline.py:99 |
| `scripts/regenerate_golden_hashes.py` | cli | `if __name__ == "__main__"` at scripts/regenerate_golden_hashes.py:62 |
| `src/probraw/__main__.py` | cli | `if __name__ == "__main__"` at src/probraw/__main__.py:3 |
| `src/probraw/analysis/mtf_roi.py` | cli | `if __name__ == "__main__"` at src/probraw/analysis/mtf_roi.py:168 |
| `src/probraw/cli.py` | cli | `if __name__ == "__main__"` at src/probraw/cli.py:629 |
| `src/probraw/gui.py` | cli | `if __name__ == "__main__"` at src/probraw/gui.py:666 |

### Every dependency

| Dependency | Declared | Used by | Rust | Fit | Note |
| --- | --- | --- | --- | --- | --- |
| `colour` | no | 3 | ? | unknown |  |
| `cv2` | no | 2 | ? | unknown |  |
| `pyside6` | no | 2 | ? | unknown |  |
| `rawpy` | yes | 2 | ? | unknown |  |
| `c2pa` | no | 1 | ? | unknown |  |
| `tifffile` | yes | 1 | ? | unknown |  |
| `colour-science` | yes | 0 | ? | unknown |  |
| `imagecodecs` | yes | 0 | ? | unknown |  |
| `opencv-python-headless` | yes | 0 | ? | unknown |  |
| `numpy` | yes | 4 | ndarray | partial | Broadcasting and dtype rules differ; check numerics. |
| `pillow` (also `pil`) | yes | 2 | image | partial |  |
| `pyyaml` (also `yaml`) | yes | 2 | serde_yaml_ng, saphyr | partial | Round-tripping comments is not covered. |
| `cryptography` | yes | 1 | ring, RustCrypto crates | partial |  |
| `scipy` | yes | 1 | ndarray, statrs | partial |  |

### Pieces, in port order

- wave 0: `src/probraw/core/` (646 lines)
- wave 0: `src/probraw/resources/` (1 line)
- wave 1: `src/probraw/chart/` (783 lines)
- wave 2: `src/probraw/`, `src/probraw/analysis/`, `src/probraw/profile/`, `src/probraw/provenance/`, `src/probraw/raw/`, `src/probraw/ui/`, `src/probraw/ui/window/`, tangled: one piece (40860 lines)
- wave 3: `packaging/macos/` (6 lines)
- wave 3: `packaging/windows/` (6 lines)
- wave 3: `scripts/` (2361 lines)

### Decisions for the user

**D1** (shape): The app is a cli, entered through probraw (probraw.cli:main), probraw-ui (probraw.gui:main), packaging/macos/launcher_cli.py, packaging/macos/launcher_gui.py, packaging/windows/launcher_cli.py, packaging/windows/launcher_gui.py, scripts/_apply_i18n.py, scripts/_fill_translations.py, scripts/benchmark_gui_interaction.py, scripts/benchmark_pipeline.py, scripts/benchmark_preview_load.py, scripts/benchmark_raw_pipeline.py, scripts/build_rawpy_demosaic_wheel.py, scripts/check_amaze_support.py, scripts/check_performance_regression.py, scripts/install_amaze_backend.py, scripts/profile_pipeline.py, scripts/regenerate_golden_hashes.py, src/probraw/__main__.py, src/probraw/analysis/mtf_roi.py, src/probraw/cli.py, src/probraw/gui.py. Port every entry point, in that shape?

> Yes: a clap front door (`app front-door`) takes every command over first

**D2** (error text): `app replay` compares the original's error messages (standard error) byte for byte. Is their exact wording part of the contract (scripts or users match on it)?

> Keep it exact (the default) when anything reads the messages; otherwise record with `--stderr status-only`, so a case that fails with the original's exit code or status passes on other wording

**D3** (blocked src/probraw/): src/probraw/ is blocked: Uses dynamic code (eval, code built at runtime or computed imports). Rework that part in Rust, or keep the unit outside?

> Research the blocker first; then port it with the piece that uses it

**D4** (dependency colour): Which crate replaces colour (used by 3 units)?

> Research it against primary sources into rust/research/colour.md before porting what uses it

**D5** (dependency cv2): Which crate replaces cv2 (used by 2 units)?

> Research it against primary sources into rust/research/cv2.md before porting what uses it

**D6** (dependency pyside6): Which crate replaces pyside6 (used by 2 units)?

> Research it against primary sources into rust/research/pyside6.md before porting what uses it

**D7** (dependency rawpy): Which crate replaces rawpy (used by 2 units)?

> Research it against primary sources into rust/research/rawpy.md before porting what uses it

**D8** (dependency c2pa): Which crate replaces c2pa (used by 1 unit)?

> Research it against primary sources into rust/research/c2pa.md before porting what uses it

**D9** (dependency tifffile): Which crate replaces tifffile (used by 1 unit)?

> Research it against primary sources into rust/research/tifffile.md before porting what uses it

**D10** (dependency colour-science): Which crate replaces colour-science (declared, no unit imports it)?

> Research it against primary sources into rust/research/colour-science.md before porting what uses it

**D11** (dependency imagecodecs): Which crate replaces imagecodecs (declared, no unit imports it)?

> Research it against primary sources into rust/research/imagecodecs.md before porting what uses it

**D12** (dependency opencv-python-headless): Which crate replaces opencv-python-headless (declared, no unit imports it)?

> Research it against primary sources into rust/research/opencv-python-headless.md before porting what uses it

**D13** (dependency numpy): numpy maps to ndarray only in part (used by 4 units; Broadcasting and dtype rules differ; check numerics). Use it?

> Use ndarray, and record cases for the behavior it does not cover

**D14** (dependency pillow): pillow maps to image only in part (used by 2 units). Use it?

> Use image, and record cases for the behavior it does not cover

**D15** (dependency pyyaml): pyyaml maps to serde_yaml_ng, saphyr only in part (used by 2 units; Round-tripping comments is not covered). Use it?

> Use serde_yaml_ng, saphyr, and record cases for the behavior it does not cover

**D16** (dependency cryptography): cryptography maps to ring, RustCrypto crates only in part (used by 1 unit). Use it?

> Use ring, RustCrypto crates, and record cases for the behavior it does not cover

**D17** (dependency scipy): scipy maps to ndarray, statrs only in part (used by 1 unit). Use it?

> Use ndarray, statrs, and record cases for the behavior it does not cover

**D18** (tangled units): src/probraw/, src/probraw/analysis/, src/probraw/profile/, src/probraw/provenance/, src/probraw/raw/, src/probraw/ui/, src/probraw/ui/window/ import each other (40860 lines). Port them as one piece?

> Yes: one piece in wave 2, no glue between its parts

