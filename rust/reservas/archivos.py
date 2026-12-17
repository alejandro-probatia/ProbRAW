"""Build a standalone comparison of the measured names, file hashes and exit codes."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = {
    "firma-vinculada": "El Proof y el original comparten el mismo archivo",
    "firma": "El Proof existe y falta el TIFF",
    "mismo": "Salida y auditoría con el mismo nombre",
    "padre": "Ruta equivalente a través de otra carpeta",
    "version": "El primer sufijo coincide con la auditoría",
    "ocupados": "Dos versiones existentes",
    "original": "Ambas rutas apuntan al original",
    "vinculo": "Enlace físico a la imagen",
    "mayusculas": "Mayúsculas y minúsculas en las rutas",
    "tildes": "Nombre con tilde y espacio",
    "folleto": "Nombre con puntos",
    "fallo-final": "Destino del TIFF bloqueado",
    "fallo-auditoria": "Destino de la auditoría bloqueado",
    "colgante": "Enlace simbólico sin destino",
    "libre": "Dos rutas libres y distintas",
    "lote": "Lote con destinos libres",
    "tiff": "Existe solo el TIFF",
    "auditoria": "Existe solo la auditoría lineal",
    "siguientes": "Tres versiones parcialmente ocupadas",
    "simultaneos": "Dos fotos con la misma raíz",
    "simultaneos-firma": "Dos fotos y un Proof previo",
    "simultaneos-caso": "Dos fotos con distinto uso de mayúsculas",
    "firma-colgante": "Enlace simbólico en el nombre del Proof",
    "tiff-colgante": "Enlace simbólico en el nombre del TIFF",
    "auditoria-colgante": "Enlace simbólico en el nombre de la auditoría",
}
PAGE = """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Conservación de archivos</title>
<style>
*{box-sizing:border-box}body{margin:26px auto;padding:0 24px;max-width:1300px;color:#17324a;background:#f0f4f6;font:16px/1.48 system-ui}
header{font-weight:700;color:#35627e;letter-spacing:.1em;font-size:13px}h1{font-size:clamp(24px,3vw,36px);line-height:1.15;margin:.35em 0}h2{font-size:20px;margin:0}
p{max-width:85ch;margin:8px 0}nav{display:flex;flex-wrap:wrap;gap:10px 24px;margin:18px 0}label{max-width:100%;font-size:14px;font-weight:600}
select{display:block;font:inherit;color:inherit;border:1px solid #8cabbc;border-radius:6px;background:white;max-width:100%;padding:8px;margin-top:4px}
main{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:18px 0}
@media(max-width:890px){main{grid-template-columns:1fr}}
article,footer{background:white;padding:18px;border-radius:9px;box-shadow:0 1px 2px #17324a12;border-top:4px solid #487698}
article:last-child{border-color:#158173}summary,select{cursor:pointer}summary{padding:5px 0;font-weight:600}footer{border:0}
.warn{color:#9c3020}.ok{color:#096457}.note{color:#735113}small{color:#4f6777}code{font-size:13px;overflow-wrap:anywhere}
ul{padding-left:17px}li{margin:5px 0}article p{font-size:15px;overflow-wrap:anywhere}.num{font-weight:700;font-variant-numeric:tabular-nums}
</style><header>PROBRAW &nbsp; / &nbsp; CONTROL DE SALIDAS</header>
<h1>Qué archivos se conservan al revelar</h1>
<p>Pruebas con imágenes sintéticas en carpetas aisladas. Cada escenario se repitió con las mismas entradas en las tres versiones. Despliega los detalles para comparar las huellas SHA-256.</p>
<nav><label>Sistema<select id="os"><option value="windows">Windows x64</option><option value="linux">Ubuntu 22.04 en WSL2</option></select></label>
<label>Escenario<select id="case"></select></label></nav>
<details><summary>Archivos iniciales</summary><div id="inputs"></div></details>
<main aria-live="polite"></main>
<footer><h2>Cuatro procesos que guardan a la vez</h2><p id="race"></p>
<small>Ensayo independiente de doce rondas con cuatro fotos distintas por ronda. Cada pareja se cotejó con el TIFF final y el lineal calculados por Python por separado. La versión intermedia ya reservaba los dos nombres y aún carecía del reintento.</small></footer>
<script>
const model=MODEL;
const node=(tag,text,cls='')=>{const obj=document.createElement(tag);obj.className=cls;obj.textContent=text;return obj};
const el=id=>document.getElementById(id);
function files(values){
 const list=node('ul','');
 for(const [name,hash] of Object.entries(values)){
   const li=node('li','');li.append(node('code',name),node('br',''),node('code',hash));list.append(li)
 }
 return list
}
for(const [code,name] of Object.entries(model.labels)){const option=node('option',name);option.value=code;el('case').append(option)}
function draw(){
 const record=model[el('os').value],scenario=record.cases[el('case').value],main=document.querySelector('main');
 el('inputs').replaceChildren(files(scenario.inputs));main.replaceChildren();
 for(const [key,label] of [['python','Beta de Python'],['anterior','Rust anterior'],['rust','Rust actual']]){
   const r=scenario[key],card=node('article',''),paths=Object.keys(r.files);
   const damage=r.changed.length,created=paths.filter(p=>!r.changed.includes(p));
   card.append(node('h2',label),node('p','Código de salida '+r.status,r.status?'note':''));
   card.append(node('p',damage?'Archivos iniciales modificados · '+damage:'Archivos iniciales intactos',damage?'warn num':'ok num'));
   if(damage)card.append(node('p',r.changed.join(' · '),'warn'));
   if(r.message)card.append(node('p',r.message,'note'));
   if(r.paths){
    const reported=r.paths.map(p=>p.replace('sub/../','')).map(p=>el('os').value==='windows'?p.toLowerCase():p);
    if(new Set(reported).size!==reported.length)card.append(node('p','Dos salidas declaradas comparten destino.','warn'));
   }
   card.append(node('p','Archivos nuevos · '+created.length,'num'));
   for(const path of created){card.append(node('code',path),node('br',''))}
   if(key==='rust' && scenario.verified)card.append(node('p','Proof verificados en Python y Rust · '+scenario.verified.length,'ok'));
   if(paths.length){const info=node('details','');info.append(node('summary','Huellas de resultados'),files(r.files));card.append(info)}
   main.append(card)
 }
 el('race').textContent='Pares completos sobre 48 intentos · Versión intermedia '+record.before+' · Rust actual '+record.after;
}
el('os').addEventListener('change',draw);el('case').addEventListener('change',draw);draw();
</script></html>
"""


def render():
    data = {"labels": LABELS}
    for system in ("windows", "linux"):

        def load(name, root=HERE / "results" / system):
            return json.loads((root / f"{name}.json").read_bytes())

        row = data[system] = {"cases": load("rutas")["cases"]}
        assert set(row["cases"]) == set(LABELS)
        for field, src in (("before", "inicial"), ("after", "concurrencia")):
            row[field] = sum(
                r["status"] == 0
                for step in load(src)["rounds"]
                for r in step["results"].values()
            )
    return PAGE.replace(
        "MODEL", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    ).encode("utf8")


if __name__ == "__main__":
    path = HERE / "archivos.html"
    path.write_bytes(render())
    print("Comparaciones disponibles", 2 * len(LABELS))
