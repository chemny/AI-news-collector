import os
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from collect import load_config, resolve_input_path


class RuntimePathTests(unittest.TestCase):
    def test_relative_config_is_found_from_skill_root_outside_repo(self):
        original_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                resolved = resolve_input_path("examples/sources.yaml")
                config = load_config("examples/sources.yaml")
            finally:
                os.chdir(original_cwd)

        self.assertEqual(resolved, SKILL_DIR / "examples/sources.yaml")
        self.assertEqual(Path(config["project"]["data_dir"]), SKILL_DIR / "data")
        self.assertEqual(
            Path(config["project"]["database_path"]),
            SKILL_DIR / "data/media_sources.sqlite",
        )

    def test_explicit_missing_config_fails_loudly(self):
        with self.assertRaises(FileNotFoundError):
            load_config("config/does-not-exist.yaml")

    def test_absolute_config_path_is_preserved(self):
        path = SKILL_DIR / "config/sources.yaml"
        self.assertEqual(resolve_input_path(path), path)


if __name__ == "__main__":
    unittest.main()
