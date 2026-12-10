import importlib
import os
import shutil
import sys
import tempfile
import unittest

# Add meridian_backend directory to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestConfig(unittest.TestCase):
    def setUp(self):
        self.original_data_dir = os.environ.get("MERIDIAN_DATA_DIR")

    def tearDown(self):
        if self.original_data_dir is not None:
            os.environ["MERIDIAN_DATA_DIR"] = self.original_data_dir
        elif "MERIDIAN_DATA_DIR" in os.environ:
            del os.environ["MERIDIAN_DATA_DIR"]
        if "src.core.config" in sys.modules:
            importlib.reload(sys.modules["src.core.config"])

    def test_data_dir_resolution(self):
        test_dir = tempfile.mkdtemp(prefix="meridian_test_config_")
        try:
            os.environ["MERIDIAN_DATA_DIR"] = test_dir
            import src.core.config as cfg
            importlib.reload(cfg)

            self.assertEqual(cfg.MERIDIAN_DATA_DIR, test_dir)
            self.assertTrue(os.path.exists(test_dir))
            self.assertTrue(os.path.exists(cfg.DB_DIR))
        finally:
            shutil.rmtree(test_dir, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
