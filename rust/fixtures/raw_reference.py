"""Call the original functions at a data boundary, without exposing LibRaw pointers."""
from probraw.raw import pipeline
from probraw.raw.metadata import _embedded_profile_description, _embedded_profile_source

def canonical_standard_output_space(space: str | None) -> str | None:
    return pipeline.canonical_standard_output_space(space)


def white_balance(values: list[float]) -> list[float] | None:
    return pipeline._libraw_wb(values)


def embedded_profile(description: str, space: str) -> list[str | None]:
    metadata = {"ProfileDescription": description, "ColorSpace": space}
    return [_embedded_profile_description(metadata), _embedded_profile_source(metadata)]


# Version the library contract at this boundary. The bridge fingerprints only
# this file, so changes in imported aliases or metadata labels must stop recording.
_EXPECTED_NAMES = {
    "srgb": ("srgb", "s_rgb", "s-rgb"),
    "adobe_rgb": ("adobe_rgb", "adobergb", "adobe-rgb", "adobe_rgb_1998",
                  "adobe-rgb-1998", "adobe rgb (1998)"),
    "prophoto_rgb": ("prophoto", "prophoto_rgb", "prophoto-rgb", "romm_rgb", "romm-rgb"),
}
if pipeline.STANDARD_OUTPUT_ALIASES != {
    alias: canonical for canonical, aliases in _EXPECTED_NAMES.items() for alias in aliases
}:
    raise RuntimeError("Review the supported aliases in raw/pipeline.py")
if (_embedded_profile_source({"ProfileDescription": "ICC"}) != "embedded_or_metadata_profile"
        or _embedded_profile_source({"ColorSpace": "sRGB"}) != "metadata_color_space:sRGB"):
    raise RuntimeError("Review profile source labels in raw/metadata.py")
