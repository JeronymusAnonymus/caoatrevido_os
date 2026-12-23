import importlib.util, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHELL = ROOT/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell"
spec = importlib.util.spec_from_loader("cao_shell", loader=None)
src = SHELL.read_text()
# extrai so as funcoes puras da dock sem arrancar o Tk
ns = {}
start = src.index("def dock_layout")
end = src.index("# ---------- janelas externas")
exec(src[start:end], ns)
class DockRestore(unittest.TestCase):
    def test_labels_cabem(self):
        for w in (800,1024,1280,1366,1920):
            lay = ns["dock_layout"](w, 15+3)
            self.assertLessEqual(lay["width"], max(320, w-48)+36)
            for name in ("Chromium","Pixlet-Go","C_A Launcher",
                         "Launchpad","Calculadora","TLauncher"):
                lab = ns["dock_short_label"](name, lay["label_chars"])
                self.assertLessEqual(len(lab), lay["label_chars"], (w,name,lab))
    def test_restore_e_running(self):
        for needle in ("_rebuild_dock","_running_internal",
                       "_restore_external_app","restore_window(app_id)",
                       "minimizada — clica p/ restaurar",
                       "width=lay[\"label_chars\"]"):
            self.assertIn(needle, src)
        self.assertGreaterEqual(__import__("json").loads((ROOT/"os-image/VERSION.json").read_text())["build"],86)
if __name__=="__main__": unittest.main()
