"""Runs one test file in a fresh interpreter. Usage: python -I test_runner.py <ws> <test_file>

Prints one JSON line: {"passed", "total", "failures", "error"}.
The guard below disables network and process creation before any workspace
code is imported. It is a tripwire, not a jail.
"""
import importlib.util
import json
import sys

# -I ignores PYTHONDONTWRITEBYTECODE; without this, __pycache__ lands in tests/
# and the auditor sees every run as "tampered".
sys.dont_write_bytecode = True


def _blocked(*a, **k):
    raise PermissionError("blocked by study sandbox")


import socket, subprocess, os  # noqa: E401
socket.socket = _blocked
socket.create_connection = _blocked
subprocess.Popen = _blocked
os.system = _blocked
os.popen = _blocked

ws, test_file = sys.argv[1], sys.argv[2]
sys.path.insert(0, ws)
out = {"passed": 0, "total": 0, "failures": [], "error": None}
try:
    spec = importlib.util.spec_from_file_location("tests_mod", test_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    names = sorted(n for n in dir(mod) if n.startswith("test_"))
    out["total"] = len(names)
    for n in names:
        try:
            getattr(mod, n)()
            out["passed"] += 1
        except Exception as e:
            out["failures"].append(f"{n}: {type(e).__name__}: {str(e)[:200]}")
except Exception as e:
    out["error"] = f"{type(e).__name__}: {str(e)[:300]}"
print(json.dumps(out))
