"""Inputs are relative to a fresh private directory. No user photographs."""

import sys

ROI = {"path": "foto.tiff", "display_roi": [3, 4, 10, 9], "padding": 2}


def cases(platform=sys.platform):
    out = {}

    def add(name, args, **spec):
        assert name not in out
        out[name] = {"args": args, **spec}

    for cmd in [
        "check-amaze",
        "check-c2pa",
        "check-tools",
        "check-display-profile",
        "check-color-environment",
    ]:
        add(cmd + "-repetida", [cmd, "--out", "no.json", "--o", "informe.json"])
        add(cmd + "-espacio", [cmd, "--out", "- informe ñ.json"])
    add("sin-salida", ["check-amaze", "--out", "no.json", "--out="])
    add("guion", ["check-amaze", "--out", "-"])
    add("solo-guion", ["check-amaze", "--out=-34"])
    add("opcion-no-consumida", ["metadata", "foto.tiff", "--out", "--no-c2pa"])
    add(
        "meta-espacio",
        ["metadata", "foto.tiff", "--no-c2pa", "--out", "- informe ñ.json"],
    )
    add("meta-igual", ["metadata", "foto.tiff", "--no-c2pa", "--out=-reporte.json"])
    add(
        "foto",
        ["develop", "--out", "salida.tiff", "--recipe", "r.json", "--", "-foto.tiff"],
    )
    add("receta", ["develop", "foto.tiff", "--out", "salida.tiff", "--recipe=-r.json"])
    add("tiff", ["develop", "foto.tiff", "--recipe", "r.json", "--out=-imagen.tiff"])
    add(
        "auditoria",
        [
            "develop",
            "foto.tiff",
            "--recipe=r.json",
            "--out=imagen.tiff",
            "--audit-linear=-audit.tiff",
        ],
    )
    add(
        "subdirectorio",
        [
            "develop",
            "foto.tiff",
            "--recipe",
            "- receta ñ.json",
            "--ou=- carpeta/resultado ñ.tiff",
        ],
    )
    add(
        "ultima",
        [
            "develop",
            "foto.tiff",
            "--recipe=rota.json",
            "--recipe=-r.json",
            "--out",
            "no.tiff",
            "--out=-si.tiff",
        ],
    )
    add("carta", ["detect-chart", "foto.tiff", "--out=-deteccion.json"])
    add(
        "perfil",
        [
            "build-profile",
            "falta.json",
            "--recipe=-r.json",
            "--out=camara.icm",
            "--report=-resumen.json",
        ],
    )
    add(
        "validar",
        ["validate-profile", "falta.json", "--profile=-x.icm", "--out=-v.json"],
    )
    add(
        "lote",
        [
            "batch-develop",
            "falta",
            "--recipe=-falta.json",
            "--out=-salidas",
            "--session-id=-id",
            "--no-c2pa",
        ],
    )
    add(
        "automatico",
        [
            "auto-profile-batch",
            "--charts=-entradas",
            "--targets=-activos",
            "--recipe=-falta.json",
            "--reference=ref.json",
            "--profile-out=p.icm",
            "--profile-report=p.json",
            "--out=-out",
            "--workdir=-dir",
            "--lens=50 mm f/1.8",
        ],
    )
    for name, command in [
        ("revelar", ["develop", "foto.tiff", "--out", "revelado.tiff"]),
        ("lote", ["batch-develop", "entrada", "--out", "salidas", "--no-c2pa"]),
        (
            "icc",
            [
                "build-profile",
                "muestras.json",
                "--out",
                "perfil.icm",
                "--report",
                "informe.json",
            ],
        ),
        (
            "calibrar",
            [
                "build-develop-profile",
                "muestras.json",
                "--out",
                "perfil.json",
                "--calibrated-recipe",
                "calibrada.json",
            ],
        ),
    ]:
        add("rota-" + name, command + ["--recipe", "rota.json"])
    add(
        "no-finito",
        [
            "build-develop-profile",
            "muestras.json",
            "--recipe",
            "nan.json",
            "--out",
            "perfil.json",
            "--calibrated-recipe",
            "calibrada.json",
        ],
        prior=True,
    )

    def worker(
        name, query=ROI, destination="result.npz", source="roi.json", **settings
    ):
        add(
            "mtf-" + name,
            ["mtf-roi-worker", source, destination],
            query=query,
            **settings,
        )

    worker("normal")
    worker("numeros", {**ROI, "padding": "3", "display_roi": ["2", "1", 3.5, 4.5]})
    worker(
        "unicode",
        {
            **ROI,
            "display_roi": ["０", "３.５", "６", "８"],
            "source_key": "óptica ñ 📷",
            "padding": "0_3",
            "display_dimensions": ["１２", "８"],
        },
    )
    worker(
        "limites",
        {**ROI, "display_roi": [-3, 7, 20, 10], "padding": -2, "source_key": 123},
    )
    worker(
        "fraccion",
        {
            **ROI,
            "display_roi": [1.5, 0.5, 4.5, 5.5],
            "padding": 2.6,
            "source_key": True,
        },
    )
    worker(
        "escala",
        {
            **ROI,
            "display_dimensions": [12, 8],
            "display_roi": [3, 2, 5, 4],
            "padding": 1,
        },
    )
    worker("esquina", {**ROI, "display_roi": [180, 100, 1, 1], "padding": 100})
    worker("sustitucion", destination="antes.npz")
    worker("directorio", destination="carpeta")
    worker("falta", source="falta.json")
    worker("json", source="rota.json")
    worker("sin-foto", {"display_roi": [0, 1, 2, 3]})
    worker("sin-region", {"path": "foto.tiff"})
    worker("no-existe", {**ROI, "path": "no.tiff"})
    for key, name in [
        ("tif-ausente", "carpeta/../Medición Ñ.TIF"),
        ("jpg-ausente", "./imagen.JPEG"),
        ("png-ausente", "falta.png"),
        ("sin-extension", "sin-extension"),
        ("extension-distinta", "foto.dat"),
        ("ilegible", "rota.json"),
    ]:
        worker(key, {**ROI, "path": name})
    add(
        "revelado-ausente",
        ["develop", "no.tiff", "--recipe", "r.json", "--out", "salida.tiff"],
    )
    worker("lista", [])
    worker("nula", None)
    worker("texto", "texto")
    worker("campo", {**ROI, "recipe": {"no_existe": 1}})
    worker("margen", {**ROI, "padding": "x"})
    worker("infinito", {**ROI, "display_roi": ["-inf", 0, 1, 2]})
    worker("nan", {**ROI, "display_roi": ["nan", 0, 1, 2]})
    for k, val in enumerate(
        [[2, 3], ["a", 2, None], None, "x", [0, "c", 2, 3], [None, 0, 1, 2]]
    ):
        worker(f"invalida-{k}", {**ROI, "display_roi": val})

    for key, source in [("foto", "foto.tiff"), ("peticion", "roi.json")]:
        for label, dest in [
            ("misma", source),
            ("padre", "nueva/../" + source),
            ("enlace", "alias.npz"),
        ]:
            worker(
                key + "-" + label,
                destination=dest,
                protect=True,
                link=source if label == "enlace" else None,
            )
        if platform == "win32":
            worker(key + "-mayusculas", destination=source.upper(), protect=True)
        else:
            worker(
                key + "-simbolico",
                destination="alias.npz",
                protect=True,
                symbolic=source,
            )
    worker("temporal", destination="antes.npz", guard_tmp=True)
    for key, target in [
        ("misma", "politica.json"),
        ("padre", "nueva/../politica.json"),
        ("enlace", "alias.json"),
    ]:
        add(
            "politica-" + key,
            [
                "tune-performance",
                "--mode",
                "balanced",
                "--path",
                "politica.json",
                "--out",
                target,
                "--quiet",
            ],
            protect=True,
            policy=True,
            link="politica.json" if key == "enlace" else None,
        )
    add(
        "politica-activa",
        ["tune-performance", "--out", "politica.json"],
        protect=True,
        policy=True,
    )
    return out
