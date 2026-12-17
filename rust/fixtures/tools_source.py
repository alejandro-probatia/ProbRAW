"""Refresh inline reference functions from ProbRAW. Python bridges scan one file.

Keep the bodies re-executable rather than storing precomputed reports. The CLI
test also compares against the real modules, independent of this extraction.
"""
import argparse
import ast
from pathlib import Path
import textwrap

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src" / "probraw"


def extract(path, names):
    text = (SRC / path).read_text(encoding="utf-8")
    bodies = {}
    for node in ast.parse(text).body:
        if isinstance(node, ast.AnnAssign):
            name = node.target.id
        elif isinstance(node, ast.FunctionDef):
            name = node.name
        else:
            continue
        if name in names:
            bodies[name] = ast.get_source_segment(text, node)
    return "\n\n".join(bodies[name] for name in names)


def refresh(text):
    for key, path, names, spacing in [
        ("tools", "reporting.py", ("EXTERNAL_TOOL_SPECS",), ""),
        ("profiles", "profile/generic.py", ("GENERIC_RGB_PROFILES",), ""),
        ("checks", "reporting.py", ("_tool_version", "_check_external_tool",
                                    "_check_standard_profiles", "check_external_tools"), "    "),
    ]:
        prefix, _, rest = text.partition(f"# begin {key}\n")
        _, _, suffix = rest.partition(f"{spacing}# end {key}\n")
        if not suffix:
            raise ValueError(f"missing marker for {key}")
        body = textwrap.indent(extract(path, names), spacing)
        text = prefix + f"# begin {key}\n{body}\n{spacing}# end {key}\n" + suffix
    return text


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    path = HERE / "tools_reference.py"
    old = path.read_text(encoding="utf-8")
    updated = refresh(old)
    if parser.parse_args().write:
        path.write_text(updated, encoding="utf-8", newline="\n")
    elif updated != old:
        raise SystemExit("ProbRAW changed. Review python rust/fixtures/tools_source.py --write")

