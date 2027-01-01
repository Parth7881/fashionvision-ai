"""No real server is started. Preserve uncertain shutdown evidence."""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import test_database as db


class Lifecycle(unittest.TestCase):
    def test_safe_cleanup(self):
        with TemporaryDirectory() as root, patch.object(db, "ROOT", Path(root)):
            with db.disposable_directory() as work:
                (work / "server.log").touch()
            self.assertFalse(work.exists())

    def test_preserve_on_shutdown_error(self):
        with (
            TemporaryDirectory() as root,
            patch.object(db, "ROOT", Path(root)),
            redirect_stdout(io.StringIO()),
        ):
            for evidence in ("data/postmaster.pid", ".running"):
                with self.assertRaises(TimeoutError), db.disposable_directory() as work:
                    (work / "data").mkdir()
                    (work / evidence).touch()
                    (work / "initial_password").touch()
                    raise TimeoutError()
                self.assertTrue((work / evidence).exists())
                self.assertFalse((work / "initial_password").exists())


if __name__ == "__main__":
    unittest.main()
