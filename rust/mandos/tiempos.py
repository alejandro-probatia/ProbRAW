"""Trace actual deliveries on the GUI thread in a disposable offscreen build."""

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from miniaturas.estables import changed, digest


def instrument(code):
    edits = [
        (
            "    QThreadPool thumbnails,previews;",
            """
    QElapsedTimer watch;
    QJsonArray stripEvents;
    void mark(QString event,int width=0,int height=0){
        if(watch.isValid())stripEvents.append(QJsonArray{event,int(watch.elapsed()),width,height});
    }
    QThreadPool thumbnails,previews;""",
        ),
        (
            "            openImage(image);",
            "            watch.start(); openImage(image);",
        ),
        (
            "        stripTiles.insert(file,index);",
            '        mark("queue"); stripTiles.insert(file,index);',
        ),
        (
            "        if(!source.isNull()) item->setData(Qt::UserRole+1,source);",
            """
        if(!source.isNull()) {
            mark(stripTiles.contains(item->data(Qt::UserRole).toString())?"reader":"preview",source.width(),source.height());
            item->setData(Qt::UserRole+1,source);
        }""",
        ),
        (
            "            const auto pixmap=grab();",
            '            if(label=="3")mark("first");\n            const auto pixmap=grab();',
        ),
        (
            '            require(hasThumbnail,"Falta la miniatura de la carta");',
            '            mark("guard");require(hasThumbnail,"Falta la miniatura de la carta");',
        ),
        (
            '            snapshot("3");',
            """
            snapshot("3");
            require(files->count()==1,"Usar solo la carta de prueba");
            auto path=files->item(0)->data(Qt::UserRole).toString();
            while(!stripTiles.contains(path) && watch.elapsed()<30000)settle();
            require(stripTiles.contains(path) && thumbnails.waitForDone(30000),"No se ha procesado la miniatura");
            QCoreApplication::sendPostedEvents(this,QEvent::MetaCall);
            mark("complete");
            snapshot("loaded");
            QFile timing(dir.filePath("times.json"));
            require(timing.open(QIODevice::WriteOnly),"No se ha podido registrar la secuencia");
            timing.write(QJsonDocument(stripEvents).toJson());
            timing.close();
            watch.invalidate();""",
        ),
    ]
    for old, new in edits:
        assert code.count(old) == 1, old
        code = code.replace(old, new)
    return "#include <QElapsedTimer>\n" + code


def compare(folder, demo, env, dimensions, rects, planes):
    from PIL import Image

    probe = (
        RUST
        / "target/functional-detalle/release"
        / Path(os.environ["PROBRAW_NATIVE_GUI"]).name
    )
    pkg = Path(os.environ["PROBRAW_NATIVE_CLI"]).parent
    if os.name == "nt":
        env = dict(env, PATH=str(pkg) + os.pathsep + env["PATH"])
    else:
        env = dict(
            env,
            LD_LIBRARY_PATH=str(pkg / "qt/lib"),
            QT_PLUGIN_PATH=str(pkg / "qt/plugins"),
            QT_QPA_PLATFORM_PLUGIN_PATH=str(pkg / "qt/plugins/platforms"),
        )
    output = {}
    for mode in ("first", "repeat"):
        dst = folder / mode
        dst.mkdir()
        r = subprocess.run(
            [probe, "--check-layout-offscreen", demo, dimensions, dst],
            env=env,
            cwd=dst,
            capture_output=True,
            check=False,
            timeout=100,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if r.returncode:
            raise RuntimeError((r.returncode, r.stderr[-500:]))
        events = json.loads((dst / "times.json").read_bytes())
        x, y, w, h = json.loads((dst / "native.json").read_bytes())["file_list"]
        views = []
        for tag in (3, "loaded", 5, 6, 7, 4):
            with Image.open(dst / f"native{tag}.png") as photo:
                views.append(photo.crop((x, y, x + w, y + h)).convert("RGB"))
        output[mode] = {
            "events": events,
            "sha256": [digest(v.tobytes()) for v in views],
            "different": [changed(v, views[-1]) for v in views],
        }
        print(dimensions, mode, events, output[mode]["different"], flush=True)
    results[dimensions] = output
    (folder.parent / "times.json").write_text(
        json.dumps({"probe": digest(probe.read_bytes()), "sizes": results}, indent=2)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    from altura import ventana

    results = {}
    ventana.layout.compare = compare
    ventana.layout.main()
