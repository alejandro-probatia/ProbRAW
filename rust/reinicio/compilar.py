"""Build a test-only driver around the regular desktop constructor and close event."""

import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OUT = RUST / "target/functional-inicio"


def build():
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".inicio-") as name:
        crate = Path(name)
        for f in ("Cargo.toml", "Cargo.lock", "build.rs"):
            shutil.copyfile(RUST / "desktop" / f, crate / f)
        shutil.copytree(RUST / "desktop/src", crate / "src")
        path = crate / "src/widgets.cpp"
        code = path.read_text(encoding="utf-8")
        # Only the probe substitutes the roots visible in the tree. In
        # particular start.check and start.layout are both empty/false.
        for marker, replacement in [
            (
                "demoRoot(start.layout ? QDir(text(start.image)).absolutePath() : QString())",
                "demoRoot(QDir::homePath())",
            ),
            (
                "    void open(const Startup &start) {",
                (HERE / "prueba.inc").read_text(encoding="utf-8")
                + "\n    void open(const Startup &start) {",
            ),
            (
                "    if(start.layout) {\n        require(app.platformName()",
                "    if(start.check.empty()) {\n        require(app.platformName()",
            ),
            (
                "    window.show();\n    return app.exec();",
                """    require(app.platformName()=="offscreen" && !settingsPath.isEmpty() &&
            QFileInfo(QDir(QDir::homePath()).filePath(".qa-reinicio")).isFile(),"Entorno de prueba no aislado");
    window.inspectStartup();
    return 0;""",
            ),
        ]:
            if code.count(marker) != 1:
                raise RuntimeError("Entrada de prueba desconocida " + marker)
            code = code.replace(marker, replacement)
        # On Windows Qt resolves the shell profile even with USERPROFILE
        # redirected. The platform-specific native home must stay out of QA.
        home = 'QDir::fromNativeSeparators(qEnvironmentVariable("USERPROFILE"))'
        code = code.replace("QDir::homePath()", home).replace(
            "QDir::home()", "QDir(" + home + ")"
        )
        path.write_text(code, encoding="utf-8")
        subprocess.run(
            [
                "cargo",
                "build",
                "--offline",
                "--release",
                "--locked",
                "--manifest-path",
                crate / "Cargo.toml",
                "--target-dir",
                OUT,
            ],
            cwd=RUST.parent,
            check=True,
        )


if __name__ == "__main__":
    build()
