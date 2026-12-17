"""Build the two local, self-contained visual comparisons from private test runs."""

import sys
from pathlib import Path

from comprobar import HERE, HTML, RELEASE, pantallas, records, viewer

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se necesitan aserciones")
    source = Path(sys.argv[1])
    pantallas.HERE = HERE
    pantallas.render(RELEASE / pantallas.HTML, source)
    viewer.create(source, RELEASE / HTML, records())
