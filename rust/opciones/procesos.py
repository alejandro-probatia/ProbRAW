"""Independent CLI processes with real files, including quoted paths and numeric arguments."""

import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lotes"))
import processes

standard = processes.trials
IMAGE = processes.IMAGE


def extra():
    yield (
        "lens",
        None,
        [
            "build-profile",
            "sin muestras.json",
            "--recipe=r.json",
            "--out=cámara de prueba.icc",
            "--report=perfil de sesión.json",
            "--camera=Prueba A",
            "--lens=50 mm f/2.8",
        ],
    )
    yield "key_required", None, ["proof-keygen", "--public-key=sub carpeta/prueba.pem"]
    yield (
        "key_missing_value",
        None,
        ["proof-keygen", "--private-key", "--public-key=sub carpeta/prueba.pem"],
    )
    yield (
        "linear_spaces",
        "tiff-linear",
        [
            "develop",
            IMAGE,
            "--recipe=r.yml",
            "--out=prueba de color.tiff",
            "--audit-linear=auditoría de color.tiff",
        ],
    )
    yield (
        "abbr_spaces",
        "tiff-linear",
        [
            "develop",
            IMAGE,
            "--rec=r.yml",
            "--ou=prueba = 2.tiff",
            "--aud=mi auditoría.tiff",
        ],
    )
    yield (
        "qa_spaces",
        "qa-unicode",
        ["compare-qa-reports", "a.json", "b.json", "--o=informe del lote.json"],
    )
    yield (
        "chart_spaces",
        "sample-patch",
        [
            "sample-chart",
            "--d=det.json",
            "--out=muestras de la carta.json",
            "--ref=ref.json",
            IMAGE,
        ],
    )
    yield (
        "develop_spaces",
        "neutrals-4",
        [
            "build-develop-profile",
            "samples.json",
            "--r=r.json",
            "--o=perfil de revelado.json",
            "--c=receta de salida.json",
        ],
    )
    yield (
        "unicode_corners",
        None,
        [
            "detect-chart",
            IMAGE,
            "--out=esquinas de carta.json",
            "--manual-corners",
            "０.０,٠",
            "２_３,۰",
            "٢٣,１５",
            "0,𝟙𝟝",
        ],
    )
    yield (
        "unicode_invalid",
        None,
        [
            "detect-chart",
            IMAGE,
            "--out=nunca.json",
            "--manual-corners",
            "½,0",
            "23,0",
            "23,15",
            "0,15",
        ],
    )
    yield (
        "unicode_workers",
        None,
        [
            "batch-develop",
            "missing",
            "--workers",
            "١_２",
            "--recipe=receta ausente.json",
            "--out=carpeta de salida",
            "--no-c2pa",
        ],
    )
    yield (
        "unicode_confidence",
        None,
        [
            "auto-profile-batch",
            "--charts",
            "charts",
            "--targets",
            "raw",
            "--recipe=receta ausente.json",
            "--reference=ref.json",
            "--profile-out=perfil de cámara.icc",
            "--profile-report=datos de cámara.json",
            "--out=carpeta de salida",
            "--workdir=trabajo",
            "--min-confidence",
            "٠.３５",
            "--profile-workers=１",
        ],
    )


def cases():
    yield from standard()
    yield from extra()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    with patch.object(processes, "trials", cases):
        sys.exit(processes.main(Path(sys.argv[1]).resolve()))
