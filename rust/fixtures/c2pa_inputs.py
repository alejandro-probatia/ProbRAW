"""Extract the real reference functions and generate synthetic C2PA inputs offline."""
import argparse
import ast
import json
from pathlib import Path
from textwrap import indent

from probraw.provenance import c2pa

HERE = Path(__file__).resolve().parent


def reference(text):
    source = Path(c2pa.__file__).read_text(encoding="utf-8")
    nodes = {}
    for item in ast.parse(source).body:
        if isinstance(item, ast.Assign) and isinstance(item.targets[0], ast.Name):
            nodes[item.targets[0].id] = ast.get_source_segment(source, item)
        if isinstance(item, ast.FunctionDef):
            nodes[item.name] = ast.get_source_segment(source, item)
    for tag, names, prefix in (
        ("constants", ("RAW_LINK_ASSERTION_LABEL", "LEGACY_RAW_LINK_ASSERTION_LABELS"), ""),
        ("functions", ("_active_manifest", "_nested_get", "_verify_render_settings_hash",
                       "_verify_external_manifest", "_evaluate_c2pa_validation_status",
                       "extract_raw_link_assertion", "verify_c2pa_raw_link"), "    "),
    ):
        before, _, body = text.partition(f"# begin {tag}\n")
        _, _, after = body.partition(f"{prefix}# end {tag}\n")
        if not after:
            raise ValueError(tag)
        segment = indent("\n\n".join(nodes[name] for name in names), prefix)
        text = f"{before}# begin {tag}\n{segment}\n{prefix}# end {tag}\n{after}"
    return text


def cases():
    labels = [c2pa.RAW_LINK_ASSERTION_LABEL, "org.probatia.probraw.raw-link",
              *sorted(c2pa.LEGACY_RAW_LINK_ASSERTION_LABELS)]
    settings = {"parameters": {"title": "Lámpara", "gain": 1.0, "ev": 1e-07, "bias": -0.0}}
    sha = c2pa._json_sha256(settings)
    raw, out, asset = "a" * 64, "b" * 64, "image.tiff"
    link = {"raw_identity": {"sha256": raw}, "render_settings": dict(settings, settings_sha256=sha)}
    hit = {"output_tiff": asset, "source_sha256": raw, "output_sha256": out}
    bad = dict(hit, output_sha256="different", output_tiff="other.tiff")

    def one(store, state="read", external=None, source=raw):
        return dict(fn="verify", args=[store, source, out, {"entries": [hit]} if external is None else external,
                                       state, "unreadable", asset])

    for store in ({}, {"assertions": None}, {"assertions": [None, 2, {}, {"data": "broken"}]},
                  {"assertions": [{"label": labels[0], "data": "invalid"}]},
                  {"manifests": {"invalid": 2, "first": {"assertions": []}}}):
        yield one(store)
    for state in ("missing_asset", "missing_source", "reader_error"):
        yield one({}, state)
    for label in labels:
        for data in (link, json.dumps(link), dict(link, schema=label)):
            store = {"assertions": [{"label": "" if isinstance(data, dict) and "schema" in data else label, "data": data}]}
            yield one(store)
    for body in ({}, {"render_settings": {}}, link,
                 dict(link, render_settings=settings, probraw={"render_settings_sha256": sha}),
                 dict(link, render_settings=dict(settings, settings_sha256="changed"))):
        for status in ([], [{"code": "signingCredential.untrusted"}], ["other", {"code": "fatal"}],
                       {"code": "warning"}, ["signingCredential.untrusted", "untrusted"], [{}]):
            active = {"assertions": [{"label": labels[0], "data": body}], "validation_status": status}
            store = {"active_manifest": "second", "manifests": {"first": {}, "second": active}}
            yield one(store)
            yield one(dict(store, validation_status=["overrides.active"]), source="different")
    for state in ("absent", "missing", "error", "read"):
        for external in ({}, {"entries": []}, {"entries": [None, {"source_sha256": "other"}]},
                         {"entries": [bad, hit]}, {"entries": [bad, dict(hit, output_tiff="elsewhere")]},
                         {"entries": [dict(hit, source_sha256="different"), bad]}):
            yield one({"assertions": [{"label": labels[0], "data": link}]}, state, external)
    for label in labels:
        for status in ([], ["signingCredential.untrusted"], [{"code": "assertion.dataHash.mismatch"}]):
            for settings_hash in (sha, "altered"):
                for external in ({"entries": [hit]}, {"entries": [dict(bad, output_tiff="\0")]},
                                 {"entries": [bad, hit]}, {"entries": []}):
                    for source in (raw, "changed"):
                        body = dict(link, render_settings=dict(settings, settings_sha256=settings_hash))
                        yield one({"assertions": [{"label": label, "data": body}], "validation_status": status},
                                  external=external, source=source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    target = HERE / "c2pa_reference.py"
    for path, text in [(target, reference(target.read_text(encoding="utf-8"))),
                       (HERE / "c2pa.jsonl", "".join(json.dumps(c) + "\n" for c in cases()))]:
        if write:
            path.write_text(text, encoding="utf-8", newline="\n")
        elif text != path.read_text(encoding="utf-8"):
            raise SystemExit(f"review {path.name} and run c2pa_inputs.py --write")

