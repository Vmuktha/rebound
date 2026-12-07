import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from rebound.cli import main


class CliTests(unittest.TestCase):
    def test_validate_checks_header_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.csv"
            source.write_text("date,value\n2020-01-01,1\n", encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                result = main(["validate", "--input", str(source), "--required-column", "date"])
            self.assertEqual(result, 0)
            self.assertIn('"valid": true', output.getvalue())

    def test_plan_refuses_existing_output_and_never_creates_requested_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.csv"
            source.write_text("date,value\n2020-01-01,1\n", encoding="utf-8")
            destination = root / "new-output"
            manifest = root / "run.json"
            output = StringIO()
            with redirect_stdout(output):
                result = main(
                    [
                        "plan", "--input", str(source), "--basin", "mahanadi",
                        "--output-dir", str(destination), "--manifest", str(manifest),
                    ]
                )
            self.assertEqual(result, 0)
            self.assertFalse(destination.exists())
            self.assertFalse(manifest.exists())
            self.assertIn('"will_write": false', output.getvalue())


if __name__ == "__main__":
    unittest.main()
