"""Generated from probraw.profile.builder by builder_source.py."""
from __future__ import annotations
import hashlib
import inspect
import json
from types import SimpleNamespace
import numpy as np
from probraw.profile import builder

_COLPROF_CACHE_SCHEMA = "colprof-cache-v3-xyz-rgb"
_ARGYLL_MODEL_FLAGS = {
    "-as": "argyll_shaper_matrix",
    "-ag": "argyll_gamma_matrix",
    "-am": "argyll_matrix",
    "-al": "argyll_lab_clut",
    "-ax": "argyll_xyz_clut",
}


def profile_model(args: list[str], environment: str) -> list[str]:
    _inputs["ICC_ARGYLL_COLPROF_ARGS"] = environment
    name, flag = _argyll_profile_model(args)
    return [name, flag or ""]


def cache_enabled(value: str) -> bool:
    _inputs["PROBRAW_ARGYLL_COLPROF_CACHE"] = value
    return _read_env_bool("PROBRAW_ARGYLL_COLPROF_CACHE",default=True)


def cache_key(fingerprint: str, args: list[str], measured: list[float],
              lab: list[float], ids: list[str], description: str) -> str:
    return _colprof_cache_key(
        colprof=fingerprint, args=args,
        measured_rgb=np.asarray(measured,dtype=np.float64).reshape(-1,3),
        reference_lab=np.asarray(lab,dtype=np.float64).reshape(-1,3),
        patch_ids=ids, description=description,
    )


# Both external inputs are explicit parameters. Do not change the real process.
_inputs = {}
os = SimpleNamespace(environ=_inputs)
_colprof_binary_fingerprint = lambda fingerprint: fingerprint


def _argyll_profile_model(args: list[str] | None) -> tuple[str, str | None]:
    effective_args = list(args or [])
    if not effective_args:
        env_args = os.environ.get("ICC_ARGYLL_COLPROF_ARGS", "").strip()
        effective_args = env_args.split() if env_args else ["-qm", "-al", "-u", "-R"]
    for arg in effective_args:
        if arg in _ARGYLL_MODEL_FLAGS:
            return _ARGYLL_MODEL_FLAGS[arg], arg
    return "argyll_custom", None


def _read_env_bool(name: str, *, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return bool(default)
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    return bool(default)


def _colprof_cache_key(
    *,
    colprof: str,
    args: list[str],
    measured_rgb: np.ndarray,
    reference_lab: np.ndarray,
    patch_ids: list[str],
    description: str,
) -> str:
    measured = np.ascontiguousarray(np.asarray(measured_rgb, dtype=np.float64))
    reference = np.ascontiguousarray(np.asarray(reference_lab, dtype=np.float64))
    payload = {
        "schema": _COLPROF_CACHE_SCHEMA,
        "tool": _colprof_binary_fingerprint(colprof),
        "args": [str(part) for part in args],
        "description": str(description),
        "measured_shape": list(measured.shape),
        "reference_shape": list(reference.shape),
        "patch_ids": [str(pid) for pid in patch_ids],
    }
    h = hashlib.sha256()
    h.update(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    h.update(measured.tobytes(order="C"))
    h.update(reference.tobytes(order="C"))
    return h.hexdigest()


assert _ARGYLL_MODEL_FLAGS == builder._ARGYLL_MODEL_FLAGS
assert _COLPROF_CACHE_SCHEMA == builder._COLPROF_CACHE_SCHEMA
for _fn in (_argyll_profile_model, _read_env_bool, _colprof_cache_key):
    if inspect.getsource(_fn) != inspect.getsource(getattr(builder,_fn.__name__)):
        raise RuntimeError("Regenerate with builder_source.py")
