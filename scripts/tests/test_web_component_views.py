"""Exercise the real OE toolbox validator for native view resources."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "meta-onekvm/lib"))
from onekvm.extension import onekvm_extension_toolbox_errors as check


class WebComponentViewTests(unittest.TestCase):
    def test_renderer_and_packaged_resource_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'web').mkdir()
            (root / 'web/view.js').write_text('/* native view */')
            item = {'id': 'native', 'title': 'Native', 'presentation': 'window', 'view': {'renderer': 'web-component', 'entrypoint': 'web/view.js'}}
            self.assertEqual(check({'items': [item]}, root), [])
            item['view']['renderer'] = 'html'
            self.assertTrue(check({'items': [item]}, root))
            item['view']['renderer'] = 'web-component'
            item['view']['entrypoint'] = 'web/../view.js'
            self.assertTrue(check({'items': [item]}, root))
            item['view']['entrypoint'] = 'web/missing.js'
            self.assertTrue(check({'items': [item]}, root))


if __name__ == '__main__':
    unittest.main()
