"""Console startup declarations retain packaged-resource boundaries."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "meta-onekvm/lib"))
from onekvm.extension import onekvm_extension_console_errors as check


class ConsoleTests(unittest.TestCase):
    def test_declaration_and_paths(self):
        self.assertEqual(check({"entrypoint":"web/console.js"}), [])
        for value in [None, {}, {"entrypoint":"web/console.js","code":"alert(1)"},
                      {"entrypoint":"../console.js"}, {"entrypoint":"/web/console.js"},
                      {"entrypoint":"web/../console.js"}, {"entrypoint":"web/console.html"},
                      {"entrypoint":"web\\console.js"}, {"entrypoint":"web//console.js"}]:
            self.assertTrue(check(value), value)

    def test_payload_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            value = {"entrypoint":"web/console.js"}
            self.assertTrue(check(value, root))
            (root / 'web').mkdir()
            file = root / 'web/console.js'
            file.write_text('/* bundled hook */')
            self.assertEqual(check(value, root), [])
            file.unlink()
            file.symlink_to('../other.js')
            (root / 'other.js').write_text('/* not a packaged regular entrypoint */')
            self.assertTrue(check(value, root))

if __name__ == '__main__':
    unittest.main()
