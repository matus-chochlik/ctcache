"""Check that dependency file options don't change the digest."""

from __future__ import annotations

import logging
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ctcache.clang_tidy_cache import ClangTidyCacheOpts, hash_inputs


@unittest.skipUnless(shutil.which("clang-tidy"), "needs clang-tidy")
class DependencyFileNamesTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="ctcache dependencies ")
        self.addCleanup(directory.cleanup)
        # Like CMake's generators, name the files relative to the working directory.
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory.name)
        Path("main.cpp").write_text("int main() { return 0; }\n")

    def digest(self, compiler: str, *arguments: str) -> str:
        log = logging.getLogger(__name__)
        command = ["clang-tidy", "main.cpp", "--", compiler, *arguments, "-c", "main.cpp"]
        digest = hash_inputs(log, ClangTidyCacheOpts(log, command))
        self.assertIsNotNone(digest)
        return digest

    def gcc_digest(self, build: str, *arguments: str) -> str:
        Path(build).mkdir(exist_ok=True)
        target = f"{build}/main.o"
        return self.digest(
            "gcc", *arguments, "-MD", "-MT", target, "-MQ", target, "-MF", target + ".d", "-o", target
        )

    @unittest.skipUnless(shutil.which("gcc"), "needs gcc")
    def test_existing_object_file_keeps_digest(self) -> None:
        before = self.gcc_digest("build")
        Path("build/main.o").touch()
        self.assertEqual(before, self.gcc_digest("build"))

    @unittest.skipUnless(shutil.which("gcc"), "needs gcc")
    def test_other_build_directory_keeps_digest(self) -> None:
        self.assertEqual(self.gcc_digest("build1"), self.gcc_digest("build2"))

    @unittest.skipUnless(shutil.which("gcc"), "needs gcc")
    def test_other_arguments_change_digest(self) -> None:
        self.assertNotEqual(self.gcc_digest("build", "-DA=1"), self.gcc_digest("build", "-DA=2"))

    @unittest.skipUnless(shutil.which("clang-cl"), "needs clang-cl")
    def test_argument_after_clang_cl_runtime_option_changes_digest(self) -> None:
        # For clang-cl, -MT selects the runtime library and takes no value.
        self.assertNotEqual(
            self.digest("clang-cl", "-MT", "-W1"), self.digest("clang-cl", "-MT", "-W2")
        )


if __name__ == "__main__":
    unittest.main()
