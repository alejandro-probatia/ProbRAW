"""Build the small, non-photographic input for the CLI contract."""
from pathlib import Path

import numpy as np
import tifffile

dest = Path(__file__).with_name("images")
dest.mkdir(exist_ok=True)
rgb = np.linspace(0, 65535, 24 * 16 * 3, dtype=np.uint16).reshape(16, 24, 3)
rgb[0, :3] = [[0, 1, 2], [204, 205, 206], [65533, 65534, 65535]]
tifffile.imwrite(dest / "ramp.tiff", rgb, photometric="rgb", metadata=None)

