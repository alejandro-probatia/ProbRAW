"""Reduce a private pytest JUnit XML file to counts and test names only."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from xml.etree import ElementTree
from battery import sha


def summarize(source):
    modules = defaultdict(Counter)
    exceptions = []
    totals = Counter()
    for case in ElementTree.parse(source).iter("testcase"):
        module = case.attrib["classname"]
        result = next((status for status in ("failure", "error", "skipped")
                       if case.find(status) is not None), "passed")
        modules[module][result] += 1
        totals[result] += 1
        if result != "passed":
            exceptions.append(dict(module=module, name=case.attrib["name"], result=result))
    return dict(xml_sha256=sha(source), total=sum(totals.values()), counts=totals,
                exceptions=exceptions, modules=modules)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    report = summarize(args.source)
    print(report["counts"], report["exceptions"])
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
