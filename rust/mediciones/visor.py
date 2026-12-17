"""Construye una comparación autónoma a partir de las parejas PNG intactas."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "plataformas" / "visor.html"
VIEWER = "probraw-nitidez-sfdb0pw9.html"


def records():
    for index, system in enumerate(("windows", "linux")):
        report = json.loads((HERE / "results" / system / "plots.json").read_bytes())
        for case in report["cases"]:
            for row in case["pairs"]:
                name = row["pair"]
                w, h = row["dimensions"]
                key = f'{w}x{h}-{case["case"]}-{name}'
                file = f'{system}/{case["case"]}/{name}-{{}}.png'
                yield index, key, file, [w, h], row["differences"], "rgba", row["rgba"]
    for index, (report, subdir) in enumerate((("x11", "x11"), ("x11-before", "before")), 2):
        data = json.loads((HERE / "results" / "linux" / (report + ".json")).read_bytes())
        for size, views in data["sizes"].items():
            for kind, row in views.items():
                if index == 3 and not row["pixels"]:
                    continue
                file = f"{subdir}/{size}/{{}}-{kind}.png"
                yield index, f"{size}-{kind}", file, list(map(int, size.split("x"))), row["pixels"], "png", [row["python"], row["rust"]]


def template():
    html = TEMPLATE.read_text(encoding="utf-8")
    def replace_section(start, end, replacement):
        nonlocal html
        a = html.index(start)
        b = html.index(end, a)
        html = html[:a] + replacement + html[b:]

    replace_section("<h1>", "</small>", """<h1>ProbRAW · Nitidez y ventana completa</h1><small>Versión 0.4.4 · 15 de diciembre de 2026 · 1.516 comparaciones · 1.472 gráficas, 43 ventanas y una diferencia corregida""")
    replace_section('<label>Vista', '<label>Tamaño', """<label id="cases">Caso <select id="sample"></select></label>
<label>Vista <select id="view"></select></label>
""")
    replace_section('<p class="hint">', '</p>', """<p class="hint">Arrastra la línea o usa las flechas. Python queda a la izquierda y Rust a la derecha. La serie X11 recorre las tres pestañas de la aplicación. En «Antes de la corrección» puedes ver los rótulos que aparecían en la gráfica vacía de Nitidez. Selecciona Windows o Linux con Qt para comparar gráficas individuales. El recuento incluye todos los píxeles de cada pareja.</p>""".removesuffix("</p>"))
    html = html.replace("Windows · Diferencias iniciales", "Linux WSL2 · Antes de la corrección")
    html = html.replace("Configuracion", "Configuración")
    replace_section("const offscreen=", "const xviews=", """const samples={vertical:"Vertical",sharp:"Nítido",blur:"Desenfocado",horizontal:"Horizontal",reversed:"Invertido",rgb:"Canales RGB","channel-flat":"Canal uniforme",axis:"Paralelo al eje",diagonal:"Diagonal",halo:"Halo",textured:"Textura"};
const plots={ES:"ESF",LS:"LSF",MT:"MTF",CA:"CA lateral"};
const states={empty:"Vacía",data:"Con datos",hover:"Con el puntero",clear:"Tras borrar"};
""")
    replace_section("function selectView", "function draw", """function selectView(system){
  const n=get("os").selectedIndex;
  const area=records[n];
  const sizes=[...new Set(Object.keys(area).map(k=>k.split("-")[0]))];
  const sz=get("size"),view=get("view"),sample=get("sample");
  get("cases").style.display=n<2?"flex":"none";
  if(system)choices(sz,sizes.map(s=>[s,s]),n<2?"944x560":"1440x900");
  if(n<2){
    const keys=[...new Set(Object.keys(area).map(k=>k.split("-").slice(1,-2).join("-")))];
    const label=k=>samples[k]||("Tamaño "+(+k.slice(-2)+1));
    choices(sample,keys.map(s=>[s,label(s)]),sample.value||"rgb");
    const options=Object.entries(plots).flatMap(([code,title])=>
      Object.entries(states).map(([state,text])=>[code+"-"+state,title+" · "+text]));
    choices(view,options,system?"MT-hover":view.value);
  }else{
    choices(view,xviews.filter(([k])=>area[sz.value+"-"+k]),system?"nitidez":view.value);
  }
  draw();
}
""")
    replace_section("  const row=records", "  const [w,h]", """  const n=get("os").selectedIndex;
  const key=n<2?get("sample").value+"-"+view.replace("-",size.value.split("x")[0]+"-"):view;
  const row=records[n][size.value+"-"+key];
""")
    html = html.replace("const records=__PAIRS__;", "const images=__IMAGES__;\nconst records=__PAIRS__;")
    html = html.replace('get("rust").src=row.rust;get("original").src=row.python;', 'get("rust").src=images[row.rust];get("original").src=images[row.python];')
    html = html.replace('get("view").onchange=draw;', 'get("view").onchange=draw;get("sample").onchange=draw;')
    return html


def create(folder, dest):
    images, pairs = {}, [{}, {}, {}, {}]
    for index, key, file, size, delta, _, _ in records():
        info = dict(size=size, different_pixels=delta)
        for side in ("python", "rust"):
            data = (folder / file.format(side)).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest not in images:
                images[digest] = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
            info[side] = digest
        pairs[index][key] = info
    assert list(map(len, pairs)) == [736, 736, 43, 1]
    result = template().replace("__PAIRS__", json.dumps(pairs)).replace("__IMAGES__", json.dumps(images))
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        f.write(result)
    print(sum(map(len, pairs)), "parejas", len(images), "PNG únicos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path, nargs="?", default=HERE.parent / "target" / VIEWER)
    args = parser.parse_args()
    create(args.folder, args.dest)
