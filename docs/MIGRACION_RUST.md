# ProbRAW migration to Rust

[Español](MIGRACION_RUST.es.md) · [34 functional areas](../rust/beta_windows/COBERTURA.md) · [Build and verification](../rust/README.md) · [User manual](MANUAL_USUARIO.md)

**17 December 2026 · ProbRAW 0.4.4 · Windows x64 beta**

The Rust command line and desktop ran without a Python interpreter in the tested workflows. The Windows beta was installed alongside the Python reference for controlled testing. Full equivalence remains open. This source update leaves the published 0.4.4 release in place. It does not publish an installer or certify the beta for forensic production.

| Item | Reference |
| --- | --- |
| Python baseline | [`ec38bcf`](https://github.com/alejandro-probatia/ProbRAW/commit/ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8) |
| Installed Windows beta | `apertura-windows-3n10u7sh` |
| Current focus | Functional validation on Windows x64. Ubuntu integration and macOS validation are deferred. Earlier Ubuntu observations under WSL2 apply to their original builds. |
| Distribution | [Local package digests](../rust/apertura_windows/paquetes.sha256) and [payload manifest](../rust/apertura_windows/results/windows/payload.sha256). The local installer has no Windows Authenticode signature. |

## Trying the installed beta

1. Copy the photographs, their `.probraw.json` sidecars, profiles and session files. Keep output in a separate directory. Both editions can edit the same file formats and save settings beside a RAW.
2. Use **ProbRAW (Rust)** on the desktop or its Start menu group. The per-user folder is `%LOCALAPPDATA%\Programs\ProbRAW Rust`. The desktop is `probraw-ui.exe` and the command line is `probraw.exe`.
3. Open an image through File, then through its thumbnail. Change the exposure, undo and redo. Export a TIFF under a new name. Repeat through the queue with image adjustments enabled and disabled.
4. Match the requested source and its hash against Proof, then check the ICC profile, samples, exposure and history after reopening. A valid signature alone cannot establish which image the user intended to export.
5. For a discrepancy, record the build, inputs, steps, expected result, observed result and exact message. Use synthetic or public test data. Close Rust before returning to the Python reference.

Earlier test builds could sign the previous photo during a rapid selection change, apply a second tone curve to a processed image or record an exposure change that did not affect the pixels. Review affected exports against the original inputs and retain earlier records. Deliberate fault reproduction cannot establish incident frequency.

## Migration process

The [manual](MANUAL_USUARIO.md) defines intended behavior. The Python beta supplies reproducible observations. When the two disagree, keep the original case, check the intended result independently and document any proposed difference for review.

[Rust Anything](https://github.com/erkamyaman/rust-anything) provided the inventory, isolated units, recordings and comparison gates. The workflow adapted from [Craft Anything](https://github.com/storytold/craft-anything) follows a user action from input to output. It includes a failing example, a change, a regression test and independent checks where possible.

| Date | Milestone and evidence |
| --- | --- |
| 14 Dec | [Inventory](../rust/analysis.md), [scope and strict comparison](../rust/DECISIONS.md), temporary PyO3 adapters, initial review of the [three tabs and workflows](../rust/functional/INFORME.md). |
| 15 Dec | [Sessions, queues and TIFF output](../rust/sesiones/RESULTADO.md), [standalone packaging](../rust/distribucion/RESULTADO.md) with libraries, tools and profiles. |
| 16 Dec | [Restoring controls](../rust/recuperacion/RESULTADO.md), navigation, [Lab samples](../rust/lecturas_lab/RESULTADO.md), [editing and input](../rust/mandos/RESULTADO.md). |
| 17 Dec | [Cropping and rotation](../rust/recorte/RESULTADO.md), [queue recovery](../rust/cola_windows/RESULTADO.md), [rapid selection](../rust/cambio_foto/RESULTADO.md), [opening and exporting](../rust/apertura_windows/RESULTADO.md), installation and verification on Windows. |

The [CLI](../rust/app/) coordinates the processing units. The [desktop](../rust/desktop/) uses Rust for editor state, adjustments, history and jobs. Qt 6 Widgets are connected through C++ and CXX. Some desktop operations call the adjacent native CLI. The standalone build omits the fallback to Python. Python remains part of the build, reference implementation, fixtures and test harnesses. The distribution uses native dependencies, ArgyllCMS and ExifTool with Perl on Windows. The import tables of 9 executables and 63 DLLs contained no Python dependency. The packaged application also ran with Python absent from the search path.

## What was measured

- The [unit migration record](../rust/units.json) contains 18 units and 11,942 matching cases. A source comparison only checks their recorded fingerprints.
- The directed command-line corpus had 20 successful cases and 20 expected errors. The additional 1,492 argument comparisons and 32 process pairs matched. The series can overlap.
- The desktop passed 187 ordinary tests and two NEF tests. Qt ran offscreen. Across 15 scenarios, 112 actions per Rust build produced 60 individual TIFFs, two batch TIFFs and 20 PNGs. Regression checks included 38 rapid-selection TIFFs and 42 history states.
- The three tabs retained 25 control positions at four sizes against the preceding Rust build. Of 48 paired images, 38 matched exactly. Three geometric differences per size remain against Python. Access to controls and correctness of the workflow take priority.
- The [coverage matrix](../rust/beta_windows/COBERTURA.md) separates 16 groups with recent exercises from 18 with older or partial evidence. The technical inventory contains 1,306 identifiers. A historical cross-check left 1,137 Windows entries without a linked test in that inventory, including maintenance items and operations with separate tests. Neither count measures a completion percentage.

## Behavior changes under review

- A rapid-selection test exposed 29 wrong origins among 51 earlier deliveries. Waiting for the new selection and cancelling obsolete requests produced 38 deliveries with the intended origin.
- Reapplying gamma changed some 16-bit samples by up to 13,970 levels. Four unedited processed inputs now preserve all 778,752 RGB samples per route. Tests also cover +1 EV, −1 EV, undo, redo, batch options and replacement of a file under the same name.
- Importing an sRGB recipe restores the profile and curve. Assigning a profile preserves samples. Unconfigured processed images use fixed unit white balance. The provisional photographic export policy assigns sRGB to a processed TIFF opened with a scientific camera RGB recipe. Scientific RAW development is unchanged.
- Python wrote five signed TIFFs and reported a subsequent color error in four cases. For the DNG, discarding the low byte gave a maximum difference of 13 levels out of 255. Rounding as the viewer does matched all 1,036,800 samples.
- Differences remain in signatures, timestamps, field order, auxiliary paths, compression, cancellation, messages and history. Local Proof and C2PA verification does not establish external trust or timestamp authority.

## Installation and verification

The Windows installer returned 0 and required no restart. Its program folder, Start menu group and uninstaller are separate from the Python installation. Both new shortcuts were checked. Eight existing program and shortcut files retained their hashes. The 695 payload files and manifest matched. The installed editor produced the same TIFF, RGB files and settings JSON as the portable build. Tool, C2PA and AMaZE diagnostics passed. This later installation supersedes the pending installation entry in the earlier build report.

[Build record](../rust/beta_windows/compilacion.json) · [Installation](../rust/beta_windows/instalacion.json) · [Git index rebuild](../rust/beta_windows/repeticion.json)

From the repository root, use Python 3.11 or newer and the development dependencies. The first three commands review saved records, unit sources and historical coverage. The fourth checks the installed files and the last runs the CLI corpus.

```powershell
python rust/beta_windows/verificar.py
python rust/verify_units.py --sources
python rust/estado/generar.py --check
$base = Join-Path $env:LOCALAPPDATA 'Programs\ProbRAW Rust'
python rust/beta_windows/verificar.py --instalacion $base
python rust/fixtures/check_native.py (Join-Path $base 'probraw.exe')
```

The source archive rebuild used the synthetic DNG and omitted the external NEF. A separate build from the Git index with the development dependencies reproduced both reference TIFFs. The rebuilt executables have different hashes from the distributed pair. Bit-for-bit executable reproducibility remains open.

Historical reports refer to their own builds. Local binaries, desktop screenshots and embedded galleries, private keys and machine-specific recordings remain outside Git. Two reports formerly called `con.json` are stored as `con_ajustes.json` for Git on Windows. The public verifier uses their original hashes.

## Remaining work

Repeat the historical workflows, especially saving and selectively pasting adjustments while switching photos. A menu probe compiled, but the suspected timing issue is unconfirmed. Expand camera and color tests, review discrepancies, run interactive Windows checks with real dialogs, scaling and monitors, test upgrades and removal in an isolated environment, and verify external timestamp and identity trust. Resume Ubuntu and macOS separately when scheduled.

The original package check returned 0 and strict equivalence returned 1. Python remains available until the remaining differences are corrected or explicitly reviewed.
