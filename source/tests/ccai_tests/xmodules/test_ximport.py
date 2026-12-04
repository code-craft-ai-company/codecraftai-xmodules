
import os
import sys
import unittest
import tempfile

from ccai.xmodules.ximport import import_by_name, import_file

class TestXImport(unittest.TestCase):

    def test_import_by_name(self):
        mod1 = import_by_name('json')
        mod2 = import_by_name('json')
        self.assertIs(mod1, mod2)

    def test_import_file(self):
        with tempfile.TemporaryDirectory() as td:
            modfile = os.path.join(td, 'tempmod.py')
            with open(modfile, 'w') as mf:
                mf.write('VALUE = 42\n')
            mod = import_file('tempmod', modfile, by_file_only=True)
            self.assertEqual(mod.VALUE, 42)

    def test_import_file_unloadable_path_raises_import_error(self):
        """MYT-845: a path importlib has no loader for raises ImportError."""
        with tempfile.TemporaryDirectory() as td:
            modfile = os.path.join(td, 'script_without_suffix')
            with open(modfile, 'w') as mf:
                mf.write('VALUE = 1\n')
            try:
                with self.assertRaises(ImportError):
                    import_file('ccai_tests_myt845_module', modfile, by_file_only=True)
            finally:
                sys.modules.pop('ccai_tests_myt845_module', None)

if __name__ == '__main__':
    unittest.main()