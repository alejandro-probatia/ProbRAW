"""Data-only boundary of reporting.check_external_tools and profile discovery.

tools_source.py synchronizes the executable bodies in the marked sections with
the Python sources. Only observations of the environment are substituted.
"""
from dataclasses import asdict
import subprocess
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

from probraw.reporting import ExternalToolCheck
from probraw.profile import generic
from probraw.profile.generic import GenericRgbProfile

# begin tools
EXTERNAL_TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "argyll-colprof",
        "commands": ["colprof"],
        "version_args": ["-?"],
        "required": True,
    },
    {
        "name": "argyll-xicclu",
        "commands": ["xicclu", "icclu"],
        "version_args": [],
        "required": True,
    },
    {
        "name": "argyll-cctiff",
        "commands": ["cctiff"],
        "version_args": ["-?"],
        "required": True,
    },
    {
        "name": "exiftool",
        "commands": ["exiftool"],
        "version_args": ["-ver"],
        "required": True,
    },
]
# end tools

# begin profiles
GENERIC_RGB_PROFILES: dict[str, GenericRgbProfile] = {
    "srgb": GenericRgbProfile(
        key="srgb",
        label="sRGB",
        colour_space="sRGB",
        gamma=2.2,
        preferred_filenames=("sRGB Color Space Profile.icm", "sRGB.icm", "sRGB.icc", "sRGB Profile.icc"),
        preferred_descriptions=("sRGB", "sRGB IEC61966"),
    ),
    "adobe_rgb": GenericRgbProfile(
        key="adobe_rgb",
        label="Adobe RGB (1998)",
        colour_space="Adobe RGB (1998)",
        gamma=2.19921875,
        preferred_filenames=("AdobeRGB1998.icc", "Adobe RGB (1998).icc", "Adobe RGB 1998.icc"),
        compatible_filenames=("ClayRGB1998.icm",),
        preferred_descriptions=("Adobe RGB (1998)", "Compatible with Adobe RGB (1998)"),
        compatible_descriptions=("ClayRGB1998", "Clay RGB 1998"),
    ),
    "prophoto_rgb": GenericRgbProfile(
        key="prophoto_rgb",
        label="ProPhoto RGB",
        colour_space="ProPhoto RGB",
        gamma=1.8,
        preferred_filenames=("ProPhoto.icm", "ProPhoto RGB.icc", "ProPhotoRGB.icc", "ProPhoto.icc"),
        compatible_filenames=("ProPhoto.icm",),
        preferred_descriptions=("ProPhoto RGB", "ROMM RGB"),
        rejected_descriptions=("Linear",),
    ),
}
# end profiles


def tool_specs() -> list[dict[str, Any]]:
    return EXTERNAL_TOOL_SPECS


def profile_specs() -> list[dict[str, Any]]:
    return [
        dict(key=p.key, label=p.label, preferred=list(p.preferred_filenames),
             compatible=list(p.compatible_filenames))
        for p in GENERIC_RGB_PROFILES.values()
    ]


def profile_match(description: str) -> list[bool]:
    result = []
    with patch.object(generic, "_profile_description", return_value=description):
        for p in GENERIC_RGB_PROFILES.values():
            for names in (p.preferred_descriptions, p.compatible_descriptions):
                result.append(generic._profile_description_matches(
                    None, names, rejected_descriptions=p.rejected_descriptions))
    return result


def split_xdg(value: str) -> list[str]:
    with patch.object(generic, "os", SimpleNamespace(environ={"XDG_DATA_DIRS": value})):
        return generic._split_xdg_data_dirs()


def report(
    paths: list[str], outputs: list[str], failures: list[str],
    profiles: list[str], digests: list[str], versions: list[str],
    flag_keys: list[str], flag_values: list[bool],
) -> dict[str, Any]:
    known = [c for entry in EXTERNAL_TOOL_SPECS for c in entry["commands"]]
    external_tool_path = {c: p for c, p in zip(known, paths) if p}.get
    find_standard_output_profile = {k: path for k, path in zip(GENERIC_RGB_PROFILES, profiles) if path}.get
    hashes = dict(zip(profiles, digests))
    flags = dict(zip(flag_keys, flag_values))
    rawpy, distribution, libraw = (versions + ["not-available"] * 3)[:3]

    def _sha256_file_optional(path):
        return hashes.get(path) or None

    def _safe_import_version(name):
        return rawpy

    def _rawpy_distribution_version():
        return distribution

    def _libraw_version():
        return libraw

    def rawpy_feature_flags():
        return flags

    def run_external(command, **kwargs):
        index = paths.index(command[0])
        if index < len(failures) and failures[index]:
            return Mock(side_effect=OSError(failures[index]))(command, **kwargs)
        return SimpleNamespace(stdout=outputs[index] if index < len(outputs) else "")

    return _collect(external_tool_path, find_standard_output_profile, _sha256_file_optional,
                    _safe_import_version, _rawpy_distribution_version, _libraw_version,
                    rawpy_feature_flags, run_external)


def _collect(external_tool_path, find_standard_output_profile, _sha256_file_optional,
             _safe_import_version, _rawpy_distribution_version, _libraw_version,
             rawpy_feature_flags, run_external):
    # begin checks
    def _tool_version(command: list[str]) -> tuple[str, str]:
        try:
            proc = run_external(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
                timeout=10,
            )
        except Exception as exc:
            return "unknown", f"no se pudo leer version: {exc}"

        lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
        if not lines:
            return "unknown", "herramienta disponible; version no detectada"
        return lines[0], "ok"

    def _check_external_tool(spec: dict[str, Any]) -> ExternalToolCheck:
        commands = [str(c) for c in spec["commands"]]
        selected = next((command for command in commands if external_tool_path(command)), None)
        selected_path = external_tool_path(selected) if selected is not None else None
        required = bool(spec.get("required", True))

        if selected is None:
            return ExternalToolCheck(
                name=str(spec["name"]),
                commands=commands,
                selected_command=None,
                path=None,
                available=False,
                required=required,
                version="not-available",
                version_command=None,
                ok=not required,
                message="herramienta no encontrada en PATH",
            )

        version_args = [str(arg) for arg in spec.get("version_args", [])]
        version_command = [selected_path or selected, *version_args]
        version, message = _tool_version(version_command)
        return ExternalToolCheck(
            name=str(spec["name"]),
            commands=commands,
            selected_command=selected,
            path=selected_path,
            available=True,
            required=required,
            version=version,
            version_command=version_command,
            ok=True,
            message=message,
        )

    def _check_standard_profiles() -> dict[str, Any]:
        profiles: list[dict[str, Any]] = []
        missing: list[str] = []
        for key, profile in GENERIC_RGB_PROFILES.items():
            path = find_standard_output_profile(key)
            available = path is not None
            check_name = f"standard-profile-{key}"
            if not available:
                missing.append(check_name)
            profiles.append(
                {
                    "name": check_name,
                    "key": key,
                    "label": profile.label,
                    "available": available,
                    "required": True,
                    "path": str(path) if path is not None else None,
                    "sha256": _sha256_file_optional(path),
                    "ok": available,
                    "message": "ok" if available else "perfil ICC estandar no encontrado",
                }
            )
        return {
            "status": "ok" if not missing else "missing_required",
            "missing_required": missing,
            "profiles": profiles,
        }

    def check_external_tools() -> dict[str, Any]:
        checks = [_check_external_tool(spec) for spec in EXTERNAL_TOOL_SPECS]
        standard_profiles = _check_standard_profiles()
        missing_required = [check.name for check in checks if check.required and not check.available]
        missing_required.extend(standard_profiles["missing_required"])
        failing_required = [check.name for check in checks if check.required and not check.ok]
        failing_required.extend(standard_profiles["missing_required"])
        return {
            "status": "ok" if not failing_required else "missing_required",
            "missing_required": missing_required,
            "failing_required": failing_required,
            "tools": [asdict(check) for check in checks],
            "standard_profiles": standard_profiles,
            "python_runtime": {
                "rawpy": _safe_import_version("rawpy"),
                "rawpy_distribution": _rawpy_distribution_version(),
                "libraw": _libraw_version(),
                "rawpy_flags": rawpy_feature_flags(),
                "amaze_supported": bool(rawpy_feature_flags().get("DEMOSAIC_PACK_GPL3", False)),
            },
        }
    # end checks
    return check_external_tools()

