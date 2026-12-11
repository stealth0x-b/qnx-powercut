import ast
import pathlib
import unittest

from powercut import replay, security
from powercut.model import crash_states, durability_coverage, parse_log
from powercut.report import markdown

ROOT = pathlib.Path(__file__).resolve().parents[1]
FORBIDDEN = {"socket", "http", "urllib", "ftplib", "smtplib", "xmlrpc", "requests", "pickle"}


def run(log_name, target="odometer.csv"):
    ops = parse_log((ROOT / "fixtures" / log_name).read_text())
    import tempfile
    first = None
    total = 0
    with tempfile.TemporaryDirectory(dir=str(ROOT)) as tmp:
        for i, (cp, _d, keep) in enumerate(crash_states(ops, 2)):
            total += 1
            d = pathlib.Path(tmp) / f"s{i}"
            d.mkdir()
            replay.materialize(keep, d)
            r = replay.check_monotonic_csv(d, target)
            if r and first is None:
                first = (cp, r)
    return first, total, durability_coverage(ops, target)


class EndToEnd(unittest.TestCase):
    def test_bad_corrupts_and_no_durability(self):
        first, total, cover = run("odometer_bad.log")
        self.assertIsNotNone(first)
        self.assertEqual(cover, (0, 3))

    def test_good_survives_and_full_durability(self):
        first, total, cover = run("odometer_good.log")
        self.assertIsNone(first)
        self.assertEqual(cover, (3, 3))
        self.assertGreater(total, 1)


class Checkers(unittest.TestCase):
    def test_monotonic_catches_regression(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            p = pathlib.Path(t) / "o.csv"
            p.write_text("1000\n900\n")
            self.assertIsNotNone(replay.check_monotonic_csv(pathlib.Path(t), "o.csv"))
            p.write_text("1000\n1500\n")
            self.assertIsNone(replay.check_monotonic_csv(pathlib.Path(t), "o.csv"))

    def test_missing_is_ok_empty_is_not(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            self.assertIsNone(replay.check_monotonic_csv(pathlib.Path(t), "none.csv"))
            (pathlib.Path(t) / "e.csv").write_text("")
            self.assertIsNotNone(replay.check_monotonic_csv(pathlib.Path(t), "e.csv"))


class Sandbox(unittest.TestCase):
    def test_external_checker_rejects_bad_arg(self):
        with self.assertRaises(security.SecurityError):
            replay.run_external(["x\x00y"], ROOT)

    def test_report_redacts(self):
        md = markdown((1, "x"), 5, 5, "a@b.co", "/home/alice/x", (0, 3))
        self.assertNotIn("a@b.co", md)
        self.assertNotIn("/home/alice", md)

    def test_parse_log_tolerant(self):
        ops = parse_log('{"op":"write","path":"a","length":1,"data":"00"}\ngarbage\n#c\n')
        self.assertEqual(len(ops), 1)


class NoDangerousCode(unittest.TestCase):
    def test_imports_and_calls(self):
        for py in ROOT.rglob("*.py"):
            if "__pycache__" in py.parts:
                continue
            tree = ast.parse(py.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for n in node.names:
                        self.assertNotIn(n.name.split(".")[0], FORBIDDEN, f"{py}:{n.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], FORBIDDEN, f"{py}:{node.module}")
                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        self.assertNotIn(node.func.id, {"eval", "exec"}, f"{py}")
                    # subprocess must never use shell=True
                    for kw in getattr(node, "keywords", []):
                        if kw.arg == "shell":
                            self.assertFalse(getattr(kw.value, "value", False), f"{py}: shell=True")


if __name__ == "__main__":
    unittest.main()
