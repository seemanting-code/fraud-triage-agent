import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from data_source import find_paysim_csv


class DataSourceTests(unittest.TestCase):
    def test_prefers_full_dataset_when_present(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            data_dir.mkdir()
            paysim_path = data_dir / "paysim.csv"
            sample_path = data_dir / "sample_paysim.csv"
            paysim_path.touch()
            sample_path.touch()

            self.assertEqual(find_paysim_csv(Path(directory)), paysim_path)

    def test_falls_back_to_sample_and_prints_message(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            data_dir.mkdir()
            sample_path = data_dir / "sample_paysim.csv"
            sample_path.touch()
            output = io.StringIO()

            with redirect_stdout(output):
                result = find_paysim_csv(Path(directory))

            self.assertEqual(result, sample_path)
            self.assertIn(
                "data/paysim.csv not found; using data/sample_paysim.csv.",
                output.getvalue(),
            )

    def test_raises_when_neither_dataset_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                find_paysim_csv(Path(directory))


if __name__ == "__main__":
    unittest.main()
