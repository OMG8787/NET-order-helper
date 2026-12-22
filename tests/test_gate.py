"""依賴循環閘門：循環組數只准降不准升（工具不在就略過）。"""
import subprocess
import sys
import unittest
from pathlib import Path

TOOL = Path.home() / ".claude/claude-dev-system/tools/project-scan.py"
ROOT = Path(__file__).resolve().parent.parent
MAX_CYCLES = 0


class TestGate(unittest.TestCase):
    def test_no_new_cycles(self):
        if not TOOL.exists():
            print("閘門工具不在，略過")
            self.skipTest("閘門工具不在")
        r = subprocess.run([sys.executable, str(TOOL), str(ROOT), "--max-cycles", str(MAX_CYCLES)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
