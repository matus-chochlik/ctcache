"""Check that CTCACHE_PREFIX runs clang-tidy on a cache miss."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

CLIENT = Path(__file__).resolve().parents[1] / "src/ctcache/clang_tidy_cache.py"
sys.path.insert(0, str(CLIENT.parents[1]))
from ctcache.clang_tidy_cache import ClangTidyCacheOpts


class PrefixTest(unittest.TestCase):
    def command(self, prefix: str, *args: str) -> list:
        with mock.patch.dict(os.environ, {"CTCACHE_PREFIX": prefix}):
            options = ClangTidyCacheOpts(logging.getLogger(__name__), ["clang-tidy", *args])
            return options.clang_tidy_command()

    def test_command(self) -> None:
        args = ["a.cpp", "--", "c++", "-fixed-form"]
        self.assertEqual(["clang-tidy", *args], self.command("", *args))
        self.assertEqual(["/my tools/run", "clang-tidy", *args], self.command("/my tools/run", *args))

    def test_no_prefix_for_fixes(self) -> None:
        for flag in ("-fix", "--fix-errors", "--fix-notes", "-export-fixes=f.yaml", "--export-fixes"):
            with self.subTest(flag):
                self.assertEqual(["clang-tidy", flag, "a.cpp"], self.command("run", flag, "a.cpp"))

    @unittest.skipIf(os.name == "nt", "Uses shell scripts")
    def test_same_cache_entry_with_and_without_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.cpp").write_text("int a;\n")
            for name, script in (("clang-tidy", 'case "$*" in *dump-config*) echo config ;; esac'),
                                 ("prefix", 'echo x >> "$0.log"; exec "$@"')):
                (root / name).write_text(f"#!/bin/sh\n{script}\n")
                (root / name).chmod(0o755)

            def run(**env: str) -> int:
                subprocess.run([sys.executable, str(CLIENT), str(root / "clang-tidy"), "a.cpp"], cwd=root, check=True,
                               env={"PATH": os.environ["PATH"], "CTCACHE_LOCAL": "1",
                                    "CTCACHE_DIR": str(root / "cache"), **env})
                log = root / "prefix.log"
                return len(log.read_text().splitlines()) if log.exists() else 0

            prefix = str(root / "prefix")
            self.assertEqual(1, run(CTCACHE_PREFIX=prefix), "miss")
            self.assertEqual(1, run(CTCACHE_PREFIX=prefix), "hit")
            entries = sorted(p.relative_to(root) for p in (root / "cache").rglob("*") if p.is_file())
            run()
            self.assertEqual(entries, sorted(p.relative_to(root) for p in (root / "cache").rglob("*") if p.is_file()))


if __name__ == "__main__":
    unittest.main()
