import importlib
import logging
import os
import shutil
import sys
import tempfile
import unittest

# Add meridian_backend directory to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestLogging(unittest.TestCase):
    def setUp(self):
        self._orig_data_dir = os.environ.get("MERIDIAN_DATA_DIR")
        self.test_dir = tempfile.mkdtemp(prefix="meridian_test_logging_")
        os.environ["MERIDIAN_DATA_DIR"] = self.test_dir

        for mod in ("src.core.config", "src.core.logging_config", "src.core.audit_logger"):
            if mod in sys.modules:
                importlib.reload(sys.modules[mod])

    def tearDown(self):
        # Shutdown logging to release handles first
        try:
            from src.core.logging_config import shutdown_logger
            shutdown_logger()
        except Exception:
            pass

        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

        if self._orig_data_dir is not None:
            os.environ["MERIDIAN_DATA_DIR"] = self._orig_data_dir
        elif "MERIDIAN_DATA_DIR" in os.environ:
            del os.environ["MERIDIAN_DATA_DIR"]

        for mod in ("src.core.config", "src.core.logging_config", "src.core.audit_logger"):
            if mod in sys.modules:
                importlib.reload(sys.modules[mod])

        root_logger = logging.getLogger()
        for handler in list(root_logger.handlers):
            root_logger.removeHandler(handler)

    def test_setup_logger_creates_file(self):
        from src.core.logging_config import setup_logger, shutdown_logger
        
        log_file = setup_logger()
        self.assertTrue(os.path.exists(log_file))
        self.assertIn(os.path.basename(self.test_dir), log_file)
        
        # Write log
        logging.info("Meridian-X logging test success message")
        
        # Check that file has content
        with open(log_file, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Meridian-X logging test success message", content)
        
        # Shutdown logger and delete file
        shutdown_logger()
        
        try:
            os.remove(log_file)
            deleted = True
        except PermissionError:
            deleted = False
            
        self.assertTrue(deleted, "Expected to be able to delete the log file after shutdown_logger")

    def test_audit_logger_uses_data_dir(self):
        from src.core.audit_logger import get_audit_log_path, log_sensitive_action
        
        audit_path = get_audit_log_path()
        self.assertIn(os.path.basename(self.test_dir), audit_path)
        
        # Log action
        log_sensitive_action(
            category="TEST_CATEGORY",
            action="test_action",
            details={"test_key": "test_value"},
            status="SUCCESS"
        )
        
        self.assertTrue(os.path.exists(audit_path))
        with open(audit_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        import json
        last_line = json.loads(lines[-1])
        self.assertEqual(last_line["category"], "TEST_CATEGORY")
        self.assertEqual(last_line["action"], "test_action")
        self.assertEqual(last_line["details"]["test_key"], "test_value")

if __name__ == "__main__":
    unittest.main()
