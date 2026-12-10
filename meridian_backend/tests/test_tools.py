import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

# Add meridian_backend directory to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_data_dir = os.environ.get("MERIDIAN_DATA_DIR")
        cls.test_dir = tempfile.mkdtemp(prefix="meridian_test_tools_")
        os.environ["MERIDIAN_DATA_DIR"] = cls.test_dir

        if "src.core.config" in sys.modules:
            importlib.reload(sys.modules["src.core.config"])

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.test_dir):
            shutil.rmtree(cls.test_dir, ignore_errors=True)
        if cls._orig_data_dir is not None:
            os.environ["MERIDIAN_DATA_DIR"] = cls._orig_data_dir
        elif "MERIDIAN_DATA_DIR" in os.environ:
            del os.environ["MERIDIAN_DATA_DIR"]
        if "src.core.config" in sys.modules:
            importlib.reload(sys.modules["src.core.config"])

    def test_tool_registry(self):
        from src.tools.registry import TOOL_REGISTRY
        
        # Ensure standard tools are loaded
        self.assertIn("read_file", TOOL_REGISTRY)
        self.assertIn("write_file", TOOL_REGISTRY)
        self.assertIn("nl_run", TOOL_REGISTRY)

    def test_audit_logging_file_write(self):
        from src.tools.filesystem import write_file
        from src.core.audit_logger import get_audit_log_path
        
        target_path = os.path.join(self.test_dir, "test_audit.txt")
        write_file(target_path, "Audit test data")
        
        audit_path = get_audit_log_path()
        self.assertTrue(os.path.exists(audit_path))
        
        # Verify log entry structure
        with open(audit_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
        last_line = json.loads(lines[-1])
        self.assertEqual(last_line["category"], "FILE_WRITE")
        self.assertEqual(last_line["action"], "write_file")
        self.assertEqual(last_line["details"]["path"], target_path)
        self.assertEqual(last_line["status"], "SUCCESS")

    def test_audit_logging_shell_blocked(self):
        from src.tools.shell import nl_run
        from src.core.audit_logger import get_audit_log_path
        
        # Trigger blocked command pattern
        with patch("src.tools.shell.nl_to_shell", return_value="format C:"):
            res = nl_run("format C:")
        self.assertIn("Blocked execution", res)
        
        audit_path = get_audit_log_path()
        with open(audit_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
        # Parse last audit log line
        last_line = json.loads(lines[-1])
        self.assertEqual(last_line["category"], "SHELL_EXECUTION")
        self.assertEqual(last_line["status"], "BLOCKED")
        self.assertIn("Safety Gate", last_line["details"]["reason"])

    def test_send_whatsapp_message(self):
        from src.tools.communication import send_whatsapp_message
        
        # Test with contact parameter
        res1 = send_whatsapp_message(contact="Aryan", message="Hello\n* Item 1\n* Item 2")
        self.assertIn("Aryan", res1)
        
        # Test with phone_number parameter
        res2 = send_whatsapp_message(phone_number="+1234567890", message="Test msg")
        self.assertIn("+1234567890", res2)
        
        # Test empty input error handling
        res_empty = send_whatsapp_message()
        self.assertIn("Error", res_empty)

    def test_git_snapshot_and_rollback(self):
        from src.tools.developer import git_create_snapshot, git_rollback
        from src.tools.registry import TOOL_REGISTRY

        self.assertIn("git_create_snapshot", TOOL_REGISTRY)
        self.assertIn("git_rollback", TOOL_REGISTRY)

        with tempfile.TemporaryDirectory(prefix="meridian_git_snap_") as tmp_repo:
            subprocess.run(["git", "init"], cwd=tmp_repo, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "config", "user.email", "ci@meridian.local"], cwd=tmp_repo, check=True)
            subprocess.run(["git", "config", "user.name", "Meridian CI"], cwd=tmp_repo, check=True)
            readme = os.path.join(tmp_repo, "README.md")
            with open(readme, "w", encoding="utf-8") as f:
                f.write("init\n")
            subprocess.run(["git", "add", "README.md"], cwd=tmp_repo, check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_repo, check=True, stdout=subprocess.DEVNULL)

            res_clean = git_create_snapshot(tmp_repo)
            self.assertIn("clean", res_clean)

            with open(readme, "w", encoding="utf-8") as f:
                f.write("modified\n")
            res_dirty = git_create_snapshot(tmp_repo)
            self.assertIn("Snapshot", res_dirty)


if __name__ == "__main__":
    unittest.main()

