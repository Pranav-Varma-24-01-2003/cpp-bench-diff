import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "cpp_bench_diff.py"
EXAMPLES = ROOT / "examples"


class TestCppBenchDiff(unittest.TestCase):
    def test_optimized_passes_and_is_faster(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            md_path = tmp_dir / "report.md"
            json_path = tmp_dir / "report.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(CLI),
                    "--baseline",
                    str(EXAMPLES / "subarray_brute.cpp"),
                    "--candidate",
                    str(EXAMPLES / "subarray_opt.cpp"),
                    "--generator",
                    str(EXAMPLES / "gen_subarray.py"),
                    "--cases",
                    "12",
                    "--warmup",
                    "1",
                    "--seed",
                    "7",
                    "--min-speedup",
                    "1.05",
                    "--markdown",
                    str(md_path),
                    "--json",
                    str(json_path),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertTrue(md_path.exists())
            self.assertTrue(json_path.exists())

            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "PASS")
            self.assertEqual(data["mismatches"], 0)
            self.assertGreater(data["speedup_p50"], 1.0)

    def test_buggy_candidate_fails_and_saves_counterexample(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            ce_path = tmp_dir / "ce.txt"
            json_path = tmp_dir / "report.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(CLI),
                    "--baseline",
                    str(EXAMPLES / "subarray_brute.cpp"),
                    "--candidate",
                    str(EXAMPLES / "subarray_buggy.cpp"),
                    "--generator",
                    str(EXAMPLES / "gen_subarray.py"),
                    "--cases",
                    "12",
                    "--warmup",
                    "1",
                    "--seed",
                    "7",
                    "--counterexample",
                    str(ce_path),
                    "--json",
                    str(json_path),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
            self.assertTrue(ce_path.exists())
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "FAIL")
            self.assertEqual(data["mismatches"], 1)
            self.assertIsNotNone(data["first_counterexample"])


if __name__ == "__main__":
    unittest.main()
