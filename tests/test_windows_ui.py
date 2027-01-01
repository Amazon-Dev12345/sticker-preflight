import tempfile
import unittest
import unittest.mock
from pathlib import Path

import desktop


class DesktopTests(unittest.TestCase):
    def test_examples_are_real(self):
        selected = desktop.demo_paths()
        self.assertEqual(len(selected), len(desktop.FIELDS))
        for paths in selected:
            for path in paths if isinstance(paths, list) else [paths]:
                if path:
                    self.assertTrue(Path(path).exists(), path)

    def test_report_never_overwrites_an_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("keep")
            with unittest.mock.patch.object(desktop, "run_tool") as run:
                def fake(args):
                    target = Path(args[args.index("--html") + 1])
                    self.assertFalse(target.exists())
                    target.write_text("test")
                    return 0
                run.side_effect = fake
                first = desktop.generate(desktop.demo_paths(), root)[0]
                second = desktop.generate(desktop.demo_paths(), root)[0]
                self.assertNotEqual(first, second)
            self.assertEqual((root / "index.html").read_text(), "keep")
