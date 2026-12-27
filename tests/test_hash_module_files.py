"""Check that the cache key follows changes to imported C++20 modules."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ctcache.clang_tidy_cache import ClangTidyCacheOpts, hash_inputs


@unittest.skipUnless(shutil.which("clang++") and shutil.which("clang-tidy"), "needs clang++ and clang-tidy")
class HashModuleFilesTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="ctcache-modules-")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.source = self.directory / "main.cpp"
        self.source.write_text("import m;\nvoid f() { g(); }\n")
        self.module = self.directory / "m.pcm"
        self.build_module("export int g();")

    def build_module(self, declaration: str) -> None:
        interface = self.directory / "m.cppm"
        interface.write_text(f"export module m;\n{declaration}\n")
        subprocess.run(["clang++", "-std=c++20", "--precompile", str(interface), "-o", str(self.module)], check=True)

    def digest(self, flag: str) -> str:
        log = logging.getLogger(__name__)
        source = str(self.source)
        args = ["clang-tidy", source, "--", "clang++", "-std=c++20", flag, "-c", source]
        return hash_inputs(log, ClangTidyCacheOpts(log, args))

    def assert_follows_module(self, flag: str) -> None:
        before = self.digest(flag)
        self.assertIsNotNone(before)
        self.assertEqual(before, self.digest(flag))
        self.build_module("export [[nodiscard]] int g();")
        self.assertNotEqual(before, self.digest(flag))

    def test_module_file(self) -> None:
        self.assert_follows_module(f"-fmodule-file=m={self.module}")

    def test_module_file_in_response_file(self) -> None:
        modmap = self.directory / "main.cpp.o.modmap"
        modmap.write_text(f"-fmodule-file=m={self.module}\n")
        self.assert_follows_module(f"@{modmap}")

    def test_prebuilt_module_path(self) -> None:
        self.assert_follows_module(f"-fprebuilt-module-path={self.directory}")


if __name__ == "__main__":
    unittest.main()
