"""Generate portable, synthetic observations for reporting.check_external_tools."""
import json
from pathlib import Path


def requests():
    for tool_mask in range(32):
        for profile_mask in range(8):
            commands = ("colprof", "xicclu", "icclu", "cctiff", "exiftool")
            tools = [f"ruta con ñ/{tool}" if tool_mask & (1 << i) else ""
                     for i, tool in enumerate(commands)]
            profiles = [f"ref/{key}.icc" if profile_mask & (1 << i) else ""
                        for i, key in enumerate(("srgb", "adobe", "prophoto"))]
            versions = ["rawpy-tests", "dist-tests", "libraw-tests"]
            flags = ["LCMS", "DEMOSAIC_PACK_GPL3", "OPENMP"]
            outputs = ["\r\n \tICC builder 1.0\nother", "  ", "fallback\u2028extra",
                       "error line\rafter", "ExifTool 13"]
            failures = ["", "", "", "timed out" if profile_mask % 2 else "", ""]
            yield {"fn": "report", "args": [
                tools, outputs, failures, profiles, ["aaa", "bbb", "ccc"], versions,
                flags, [True, profile_mask % 2 == 0, False],
            ]}
    for text in ("Pro-Photo RGB", "Linear ProPhoto RGB", "ROMM RGB", "ClayRGB1998",
                 "Compatible with Adobe RGB (1998)", "sRGB IEC61966", "AdobeRGB (1998)",
                 "sRGB 1998", "ſRGB", "ProPhoto RGB, linear", "   ROMM / RGB ", ""):
        yield {"fn": "profile_match", "args": [text]}
    for text in ("/a:/b", r"C:\abc:/opt/homebrew:/usr/bin", "D:/Foo:E:/Bar",
                 ":a::", "ø:/icc:dir", "", "::::", r"Z:\:\etc"):
        yield {"fn": "split_xdg", "args": [text]}


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "tools.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in requests()), encoding="utf-8", newline="\n")

