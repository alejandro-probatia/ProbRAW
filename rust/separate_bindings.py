"""Keep Python bindings optional after a rust-anything refresh.

The generated wrapper uses crate-relative module imports and inner attributes.
Move its crate attributes to the entry point, without changing wrapper bodies.
"""
from pathlib import Path

root = Path(__file__).resolve().parent
for config in [*root.glob("*/rust-anything.json"), *root.glob("*/*/rust-anything.json")]:
    if any(part in {"target", "app-cases", ".rust-anything", ".app-record"} for part in config.parts):
        continue
    crate = config.parent
    manifest = crate / "Cargo.toml"
    if not manifest.is_file():
        continue
    cargo = manifest.read_text(encoding="utf-8")
    if "python-module =" not in cargo:
        continue
    lib = crate / "src/lib.rs"
    lines = lib.read_text(encoding="utf-8").splitlines(keepends=True)
    entry = crate / "src/entry.rs"
    if not lines[0].startswith("//! Python bindings for"):
        if not entry.is_file():
            raise RuntimeError(f"Unexpected header in {lib}")
        continue
    prelude = next(i for i, s in enumerate(lines) if s.startswith("use pyo3::prelude::"))
    if not any(s.strip() == "pub mod port;" for s in lines):
        raise RuntimeError(f"Missing native module in {lib}")
    header = "".join(lines[:prelude])
    entry.write_text(header + '#[cfg(not(feature = "python-module"))]\npub mod port;\n'
                     '#[cfg(feature = "python-module")]\ninclude!("lib.rs");\n', encoding="utf-8", newline="\n")
    lib.write_text("".join(lines[prelude:]), encoding="utf-8", newline="\n")
    if 'path = "src/entry.rs"' not in cargo:
        cargo = cargo.replace("[lib]\n", '[lib]\npath = "src/entry.rs"\n', 1)
    cargo = cargo.replace("pyo3 = { version =", "pyo3 = { optional = true, version =")
    cargo = cargo.replace('python-module = ["global-allocator"]',
                          'python-module = ["global-allocator", "dep:pyo3"]')
    manifest.write_text(cargo, encoding="utf-8", newline="\n")
    print(crate.relative_to(root))

