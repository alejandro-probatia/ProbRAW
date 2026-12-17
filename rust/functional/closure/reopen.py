"""Stress the real session buttons under a short concurrent read on Windows."""

import os
import sys
import tempfile
from pathlib import Path
from threading import Event, Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "desktop/tests"))
import sessions


def exercise(total, concurrent):
    base_run = sessions.subprocess.run
    failures = 0
    for n in range(total):
        with tempfile.TemporaryDirectory(dir=sessions.TARGET) as tmp:
            folder = Path(tmp)
            config = folder / "Sesión óptica ñ/00_configuraciones/session.json"
            stop = Event()

            def reader(stop=stop, config=config):
                while not stop.is_set():
                    try:
                        with config.open("rb") as file:
                            file.read()
                            stop.wait(0.006)
                    except OSError:
                        pass
                    stop.wait(0.009)

            def run(*args, reader=reader, stop=stop, **kw):
                if not concurrent:
                    return base_run(*args, **kw)
                worker = Thread(target=reader)
                worker.start()
                try:
                    return base_run(*args, **kw)
                finally:
                    stop.set()
                    worker.join()

            sessions.subprocess.run = run
            try:
                sessions.run_case(folder, ("controls", "current", "sidecar")[n % 3])
            except (OSError, AssertionError, sessions.subprocess.SubprocessError) as ex:
                print("FAILED", n, ex, flush=True)
                failures += 1
            finally:
                sessions.subprocess.run = base_run
    print("readers", concurrent, "cases", total, "failures", failures, flush=True)
    return failures


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Windows only")
    raise SystemExit(bool(exercise(int(sys.argv[1]), "--reader" in sys.argv)))
