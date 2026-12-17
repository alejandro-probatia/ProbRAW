"""Record only the executed functions and exception locations in ProbRAW."""

import json
import os
import runpy
import sys
from pathlib import Path

out = Path(os.environ.pop("QA_PROBRAW_CAPTURE"))
prefix = os.path.normcase(os.environ.pop("QA_PROBRAW_MODULE") + os.sep)
calls, errors = set(), set()
monitor = sys.monitoring


def identify(code):
    path = os.path.normcase(code.co_filename)
    if path.startswith(prefix):
        return "src/probraw/" + path[len(prefix) :].replace("\\", "/")
    return None


def enter(code, offset):
    if path := identify(code):
        calls.add((path, code.co_qualname, code.co_firstlineno))
    return monitor.DISABLE


def error(code, offset, exc):
    if path := identify(code):
        line = next((n for a, b, n in code.co_lines() if a <= offset < b), None)
        errors.add((path, code.co_qualname, line, type(exc).__name__))


slot = monitor.COVERAGE_ID
monitor.use_tool_id(slot, "probraw-cli")
monitor.register_callback(slot, monitor.events.PY_START, enter)
monitor.register_callback(slot, monitor.events.RAISE, error)
monitor.set_events(slot, monitor.events.PY_START | monitor.events.RAISE)
try:
    runpy.run_module("probraw", run_name="__main__", alter_sys=True)
finally:
    monitor.set_events(slot, 0)
    monitor.free_tool_id(slot)
    with out.open("x", encoding="utf-8") as file:
        json.dump({"calls": sorted(calls), "errors": sorted(errors)}, file)
