"""Run many test files in ONE fresh interpreter. Usage: python -I batch_runner.py <funcs_dir> <file1> <file2> ...
Prints one JSON line: {"<file>": {"passed", "total"}}. Same guard as test_runner.py."""
import importlib.util, json, sys
sys.dont_write_bytecode = True
def _blocked(*a, **k):
    raise PermissionError("blocked by study sandbox")
import socket, subprocess, os  # noqa: E401
socket.socket = _blocked; socket.create_connection = _blocked
subprocess.Popen = _blocked; os.system = _blocked; os.popen = _blocked
funcs_dir, files = sys.argv[1], sys.argv[2:]
sys.path.insert(0, funcs_dir)
out = {}
for f in files:
    r = {"passed": 0, "total": 0}
    try:
        for m in [m for m in list(sys.modules) if m.startswith("f") and m[1:].isdigit()]:
            del sys.modules[m]   # fresh import of each function per test file
        spec = importlib.util.spec_from_file_location("t_" + str(abs(hash(f))), f)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        names = [n for n in dir(mod) if n.startswith("test_")]
        r["total"] = len(names)
        for n in names:
            try:
                getattr(mod, n)(); r["passed"] += 1
            except Exception:
                pass
    except Exception:
        pass
    out[f] = r
print(json.dumps(out))
