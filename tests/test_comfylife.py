"""Regression tests for opt-in local ComfyUI lifecycle settings."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pccomfy import comfylife as life


class LifecycleTests(unittest.TestCase):
    def test_idle(self):
        timer = life.IdleTimer()
        self.assertFalse(timer.update(0, False, None))
        self.assertFalse(timer.update(400, False, None))
        self.assertFalse(timer.update(401, True, None))
        self.assertFalse(timer.update(900, True, None))
        self.assertFalse(timer.update(901, False, "first"))
        self.assertFalse(timer.update(1200, False, "first"))
        self.assertFalse(timer.update(1201, False, "second"))
        self.assertFalse(timer.update(1500, False, "second"))
        self.assertTrue(timer.update(1501, False, "second"))

    def test_remote_and_disabled(self):
        with patch.object(life.subprocess, "Popen") as spawn, patch.object(life.config, "get_setting") as setting:
            setting.return_value = False
            life.launch(Mock(), "http://localhost")
            setting.return_value = True
            life.launch(Mock(), "http://example.org")
            spawn.assert_not_called()

    def test_only_verified_child_stops(self):
        owner = Mock()
        owner.is_running.return_value = False
        child = Mock()
        with patch.object(life, "photo_owner", return_value=owner), patch.object(
            life, "find_server", return_value=child
        ), patch.object(life, "listens") as check:
            check.return_value = False
            life.monitor(Mock(), "localhost", 80, True, True)
            child.terminate.assert_not_called()
            check.return_value = True
            life.monitor(Mock(), "localhost", 80, True, True)
            child.terminate.assert_called_once_with()

    def test_missing_owner(self):
        with patch.object(life, "photo_owner", return_value=None), patch.object(life, "find_server") as find:
            life.monitor(Mock(), "localhost", 80, False, True)
            find.assert_not_called()

    def test_free_once_then_rearm(self):
        child = Mock()
        child.is_running.side_effect = [True] * 5 + [False]
        jobs = iter(["a", "a", "a", "b", "b"])
        frees = []

        def api(host, port, path, body=None):
            if path.startswith("/history"):
                return {next(jobs): {}}
            if path == "/prompt":
                return {"exec_info": {"queue_remaining": 0}}
            frees.append(path)

        with patch.object(life, "find_server", return_value=child), patch.object(
            life, "listens", return_value=True
        ), patch.object(life, "request", side_effect=api), patch.object(
            life.time, "monotonic", side_effect=[0, 300, 600, 601, 901]
        ), patch.object(life.time, "sleep"):
            life.monitor(Mock(), "localhost", 80, True, False)
        self.assertEqual(frees, ["/free", "/free"])


if __name__ == "__main__":
    unittest.main()
