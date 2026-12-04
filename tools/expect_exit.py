"""Run the CLI and fail unless the exit code matches.
Usage: python tools/expect_exit.py EXPECTED_CODE ARGS...
"""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
want = int(sys.argv[1])
got = subprocess.run([sys.executable, "-m", "color_code_reader", *sys.argv[2:]], cwd=root).returncode
print("exit code %d, expected %d" % (got, want))
sys.exit(0 if got == want else 1)
