"""Zero-dependency test runner: python run_tests.py <dir>.
Runs every test_* function in <dir>/test_*.py. Tests also work under pytest."""
import importlib.util
import sys
import traceback
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
target = Path(sys.argv[1] if len(sys.argv) > 1 else "tests")
passed, failed = 0, []
for f in sorted(target.glob("test_*.py")):
    spec = importlib.util.spec_from_file_location(f.stem, f)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:
        failed.append((f.name, traceback.format_exc(limit=2)))
        continue
    for name in sorted(n for n in dir(mod) if n.startswith("test_")):
        try:
            getattr(mod, name)()
            passed += 1
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)[-1]
            failed.append((f"{f.name}::{name}", f"{type(e).__name__}: {e} (line {tb.lineno}: {tb.line})"))
for name, msg in failed:
    print(f"FAIL {name}\n     {msg.strip()}")
print(f"{passed} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
