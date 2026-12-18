import importlib.machinery
import importlib.util
import pathlib
import unittest

P = (pathlib.Path(__file__).resolve().parents[2]
     / "os-image/config/rootfs-overlay/usr/local/bin/cao-apps10m")


def load():
    loader = importlib.machinery.SourceFileLoader("apps10m", str(P))
    spec = importlib.util.spec_from_loader("apps10m", loader)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Apps10mTest(unittest.TestCase):
    def test_total_exato(self):
        m = load()
        self.assertEqual(m.TOTAL, 10_000_000)
        self.assertEqual(len(m.TEMAS), 1000)
        self.assertEqual(len(m.TIPOS), 1000)
        self.assertEqual(len(m.VARIANTES), 10)

    def test_extremos_unicos(self):
        m = load()
        ids = {m.app_por_indice(i)["id"]
               for i in (0, 1, 9999, 123456, 9_999_999)}
        self.assertEqual(len(ids), 5)
        self.assertTrue(m.app_por_indice(0)["gerada"])


if __name__ == "__main__":
    unittest.main()
