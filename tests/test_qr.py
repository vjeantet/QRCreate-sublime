"""python3 -m unittest discover tests

La comparaison avec `qrencode` et la relecture par `zbarimg` sont ignorées si
ces outils, utiles aux tests seulement, sont absents.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import qr  # noqa: E402


class QrTest(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(len(qr.encode("a" * 14)), 21)
        self.assertEqual(len(qr.encode("a" * 15)), 25)
        self.assertEqual(len(qr.encode("a" * 2953)), 177)
        with self.assertRaises(ValueError):
            qr.encode("a" * 2954)

    @unittest.skipUnless(shutil.which("qrencode"), "qrencode absent")
    def test_same_modules_as_qrencode(self):
        """Tous les modules, pour chaque version et niveau, à un choix de masque près."""
        for level in "ML":
            for version in range(1, 41):
                with self.subTest(level=level, version=version):
                    size = qr.capacity(version, level)
                    data = bytes(33 + i * 7 % 90 for i in range(size))
                    out = subprocess.run(
                        ["qrencode", "-8", "-l", level, "-v", str(version), "-m", "0",
                         "-t", "ASCII", "-o", "-"],
                        input=data, stdout=subprocess.PIPE, check=True).stdout.decode()
                    expected = [[int(c == "#") for c in line[::2]] for line in out.splitlines()]
                    codewords = qr._codewords(data, version, level, False)
                    self.assertIn(expected, [
                        qr._matrix(codewords, version, level, mask) for mask in range(8)])

    @unittest.skipUnless(shutil.which("zbarimg"), "zbarimg absent")
    def test_read_back(self):
        texts = ("https://example.com/?a=1&b=2", "Été à Noël : 10 €", "日本語 🎉",
                 "ligne 1\nligne 2", "x" * 500, "é" * 1000)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "qr.png")
            for text in texts:
                with self.subTest(text=text[:20]):
                    with open(path, "wb") as f:
                        f.write(qr.to_png(qr.encode(text), 4))
                    out = subprocess.run(["zbarimg", "-q", "--raw", path],
                                         stdout=subprocess.PIPE, check=True).stdout
                    self.assertEqual(out.decode("utf-8"), text + "\n")


if __name__ == "__main__":
    unittest.main()
