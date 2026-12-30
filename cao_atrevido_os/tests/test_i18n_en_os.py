"""C_A OS desktop fully in English: catalogue coverage + wiring.

The shell (cao-shell) is written with Portuguese UI literals; when
the chosen language (~/.config/cao/idioma.json, via cao-idiomas /
Settings > Time & language) is English, every visible string passes
through tr() at widget creation/config/title/menu/canvas/listbox/
text/filedialog points, using usr/share/cao/i18n-en.json (exact
strings + {} templates for f-strings/concatenations).

These tests extract the human-readable literals/templates from
cao-shell programmatically and assert the catalogue covers them
(threshold below; currently 100%), plus locale wiring: en_US/en_GB
generated in the image build, .xinitrc LANG from idioma.json, and
LANG detection when no choice is saved (pt* -> pt, else en).
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OVERLAY = REPO / "os-image/config/rootfs-overlay"
SHELL = OVERLAY / "usr/local/bin/cao-shell"
IDIOMAS = OVERLAY / "usr/local/bin/cao-idiomas"
CATALOGUE = OVERLAY / "usr/share/cao/i18n-en.json"
XINITRC = OVERLAY / "home/cao/.xinitrc"
CHROOT_SETUP = REPO / "os-image/config/chroot-setup.sh"

# Stated coverage threshold for extracted shell UI strings.
COVERAGE_THRESHOLD = 0.98

PT_WORDS = {
    "de", "a", "o", "e", "em", "para", "com", "sem", "não", "nao",
    "os", "as", "um", "uma", "do", "da", "dos", "das", "no", "na",
    "nos", "nas", "por", "pelo", "pela", "que", "se", "ao", "à",
    "é", "são", "foi", "está", "mais", "muito", "já", "só",
    "também", "quando", "como", "mas", "ou", "este", "esta",
    "isso", "teu", "tua", "seu", "sua", "meu", "minha",
}


def _human(s):
    """Heuristic: literal looks like human UI text, not code/ids."""
    t = s.strip()
    if len(t) < 2 or not re.search(r"[A-Za-zÀ-ÿ]", t):
        return False
    if re.fullmatch(r"#[0-9a-fA-F]{3,8}", t):
        return False
    if "://" in t or t.startswith(("www.", "mailto:", "data:")):
        return False
    if re.fullmatch(r"<[A-Za-z0-9\-]+>", t):
        return False
    if t.startswith("*") and " " not in t:
        return False
    if re.fullmatch(r"\d+x\d+(\+\d+)*\+?", t):
        return False
    if re.search(r"\\[dwsb]|\[\^|\(\?[:=]", t):
        return False
    if re.search(r"<[a-z/][a-z0-9]*(\s[^>]*)?>", t):
        return False
    if "{" in t and ";" in t and ":" in t and "{}" not in t:
        return False
    if t.startswith(("/", "~/", "./", "../")) and " " not in t:
        return False
    if re.fullmatch(r"[A-Za-z0-9_.\-/]+", t) \
            and not re.search(r"[À-ÿ]", t):
        if re.fullmatch(r"[A-ZÀ-Þ][a-zà-ÿ]+", t):
            return True
        if re.fullmatch(r"[A-Z][A-Za-z]+([A-Z][a-z]+)+", t):
            return True
        return False
    if re.fullmatch(r"[A-Z0-9_ ]+", t) and len(t.split()) <= 3 \
            and not re.search(r"[À-ÿ]", t):
        return False
    if re.fullmatch(r"[%0-9a-zA-Z:./\- ]+", t) and "%" in t \
            and not re.search(r"[À-ÿ]", t) and len(re.sub(
                r"%[#0\- +]*\d*(?:\.\d+)?[a-zA-Z%]", "", t).strip()) < 4:
        return False
    if re.fullmatch(r"[a-z0-9_./\-]+( [a-z0-9_./\-]+)*", t) \
            and not (set(t.split()) & PT_WORDS):
        return False
    if t in ("DejaVu Sans", "DejaVu Sans Mono"):
        return False
    return True


def extract_shell_ui_strings():
    """Plain human literals + {} templates (f-string/concat/%/.format)."""
    tree = ast.parse(SHELL.read_text())
    parent = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[child] = node
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef)):
            if node.body and isinstance(node.body[0], ast.Expr) \
                    and isinstance(node.body[0].value, ast.Constant):
                docstrings.add(id(node.body[0].value))

    def const_str(node):
        if isinstance(node, ast.Constant) \
                and isinstance(node.value, str):
            return node.value
        return None

    def template_of(node):
        if isinstance(node, ast.JoinedStr):
            return "".join(
                str(v.value) if isinstance(v, ast.Constant) else "{}"
                for v in node.values)
        if isinstance(node, ast.BinOp) \
                and isinstance(node.op, ast.Add):
            flat = []

            def rec(x):
                if isinstance(x, ast.BinOp) \
                        and isinstance(x.op, ast.Add):
                    rec(x.left)
                    rec(x.right)
                else:
                    flat.append(x)
            rec(node)
            if not any(const_str(x) for x in flat):
                return None
            parts = []
            for x in flat:
                s = const_str(x)
                if s is not None:
                    parts.append(s)
                elif isinstance(x, ast.JoinedStr):
                    parts.append(template_of(x))
                else:
                    parts.append("{}")
            return "".join(parts)
        return const_str(node)

    templates = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            if isinstance(parent.get(node), ast.BinOp):
                continue
            templates.add(template_of(node))
        if isinstance(node, ast.BinOp) \
                and isinstance(node.op, ast.Add):
            p = parent.get(node)
            if isinstance(p, ast.BinOp) and isinstance(p.op, ast.Add):
                continue
            t = template_of(node)
            if t and "{}" in t:
                templates.add(t)
        if isinstance(node, ast.BinOp) \
                and isinstance(node.op, ast.Mod):
            s = const_str(node.left)
            if s and "%" in s:
                templates.add(re.sub(
                    r"%[#0\- +]*\d*(?:\.\d+)?[a-zA-Z%]", "{}",
                    s).replace("%%", "%"))
        if isinstance(node, ast.Call) \
                and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "format":
            s = const_str(node.func.value)
            if s:
                templates.add(re.sub(r"\{[^{}]*\}", "{}", s))

    plain = {n.value for n in ast.walk(tree)
             if isinstance(n, ast.Constant)
             and isinstance(n.value, str) and id(n) not in docstrings}
    keep_plain = {s for s in plain if _human(s)}
    keep_templates = {
        s for s in templates
        if _human(s.replace("{}", " "))
        and len(re.sub(r"[^A-Za-zÀ-ÿ]", "", s)) >= 3}
    return keep_plain, keep_templates


def catalogue():
    return json.loads(CATALOGUE.read_text())["strings"]


class CatalogueCoverageTests(unittest.TestCase):
    def test_catalogue_covers_extracted_shell_ui_strings(self):
        plain, templates = extract_shell_ui_strings()
        strings = catalogue()
        extracted = plain | templates
        missing = sorted(s for s in extracted if s not in strings)
        coverage = 1 - len(missing) / len(extracted)
        self.assertGreaterEqual(
            coverage, COVERAGE_THRESHOLD,
            f"coverage {coverage:.3f} < {COVERAGE_THRESHOLD}; "
            f"{len(missing)} missing, e.g. {missing[:10]!r}")

    def test_catalogue_entries_well_formed(self):
        strings = catalogue()
        self.assertGreater(len(strings), 2000)
        for key, value in strings.items():
            self.assertIsInstance(value, str, key)
            self.assertTrue(value.strip(), key)
            self.assertEqual(key.count("{}"), value.count("{}"), key)

    def test_core_ui_actually_translated_not_identity(self):
        strings = catalogue()
        expected = {
            "Definições": "Settings",
            "Hora e idioma": "Time & language",
            "Explorador": "Explorer",
            "Loja": "Store",
            "Guardar": "Save",
            "Cancelar": "Cancel",
            "Lixo": "Trash",
            "Bloquear ecrã": "Lock screen",
            "Desligar…": "Shut down…",
            "Como o Windows": "Like Windows",
            "Modo Fácil": "Easy Mode",
            "Olá": "Hello",
        }
        for pt, en in expected.items():
            self.assertEqual(strings.get(pt), en, pt)


class LocaleWiringTests(unittest.TestCase):
    def test_image_generates_pt_and_en_locales(self):
        setup = CHROOT_SETUP.read_text()
        for locale in ("pt_PT.UTF-8", "en_US.UTF-8", "en_GB.UTF-8"):
            self.assertIn(locale, setup)
        self.assertIn(
            "locale-gen pt_PT.UTF-8 en_US.UTF-8 en_GB.UTF-8", setup)

    def test_xinitrc_lang_from_idioma_json(self):
        xinitrc = XINITRC.read_text()
        self.assertIn(".config/cao/idioma.json", xinitrc)
        self.assertIn("export LANG=pt_PT.UTF-8", xinitrc)
        self.assertIn("export LANG=en_GB.UTF-8", xinitrc)

    def test_shell_reads_choice_and_detects_from_lang(self):
        shell = SHELL.read_text()
        self.assertIn('".config" / "cao" / "idioma.json"', shell)
        self.assertIn("def _cao_lang_code():", shell)
        self.assertIn('env.startswith("pt")', shell)
        self.assertIn("/usr/share/cao/i18n-en.json", shell)
        self.assertIn("def _install_i18n_hooks():", shell)
        # Dates follow the chosen language, not hardcoded PT.
        self.assertIn("DATE_FMT_LONG", shell)
        self.assertIn("EN_WEEKDAYS", shell)
        self.assertIn("EN_MONTHS", shell)
        # Settings selector writes via cao-idiomas and says a
        # desktop restart is needed (both languages).
        self.assertIn('"cao-idiomas", "definir", code', shell)
        self.assertIn("reiniciar o ambiente gráfico", shell)
        self.assertIn("Applies after restarting", shell)

    def test_cao_idiomas_bilingual_and_detects(self):
        idiomas = IDIOMAS.read_text()
        self.assertIn("Current language:", idiomas)
        self.assertIn("Idioma atual:", idiomas)
        self.assertIn("Unknown language:", idiomas)
        self.assertIn("Applies after restarting the desktop",
                      idiomas)
        self.assertIn("def _detected():", idiomas)

    def test_shell_compiles(self):
        compile(SHELL.read_text(), str(SHELL), "exec")
        compile(IDIOMAS.read_text(), str(IDIOMAS), "exec")


class TrBehaviourTests(unittest.TestCase):
    """Import the shell module (no GUI: __main__ guard) in a
    subprocess with a fake HOME and exercise tr()/dates."""

    def _run_shell(self, codigo, lang, code):
        with tempfile.TemporaryDirectory() as home:
            if codigo is not None:
                cfg = Path(home) / ".config/cao"
                cfg.mkdir(parents=True)
                (cfg / "idioma.json").write_text(
                    json.dumps({"codigo": codigo}))
            env = dict(os.environ, HOME=home, LANG=lang)
            env.pop("LC_ALL", None)
            script = (
                "import importlib.util, importlib.machinery\n"
                f"loader = importlib.machinery.SourceFileLoader("
                f"'cao_shell', {str(SHELL)!r})\n"
                "spec = importlib.util.spec_from_loader("
                "'cao_shell', loader)\n"
                "m = importlib.util.module_from_spec(spec)\n"
                "loader.exec_module(m)\n" + code)
            res = subprocess.run(
                [sys.executable, "-c", script],
                capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr)
            return res.stdout.strip().splitlines()

    def test_english_choice_translates_exact_and_templates(self):
        out = self._run_shell("en", "en_GB.UTF-8", (
            "print(m.LANG_CODE)\n"
            "print(m.tr('Definições'))\n"
            "print(m.tr('Não consegui mover para o Lixo: foto.png'))\n"
            "print(m.tr('🪟 Como o Windows  ✓'))\n"
            "print(m.tr('o-meu-ficheiro.txt'))\n"
            "print(m._pt_date(1767139200))\n"))
        self.assertEqual(out, [
            "en", "Settings",
            "Could not move to Trash: foto.png",
            "🪟 Like Windows  ✓",
            "o-meu-ficheiro.txt",
            "Wednesday, 31 December",
        ])

    def test_portuguese_choice_stays_portuguese(self):
        out = self._run_shell("pt", "en_GB.UTF-8", (
            "print(m.LANG_CODE)\n"
            "print(m.tr('Definições'))\n"
            "print(m._pt_date(1767139200))\n"))
        self.assertEqual(
            out, ["pt", "Definições", "quarta-feira, 31 de dezembro"])

    def test_no_choice_detects_from_lang(self):
        out = self._run_shell(None, "pt_PT.UTF-8",
                              "print(m.LANG_CODE)\n")
        self.assertEqual(out, ["pt"])
        out = self._run_shell(None, "en_US.UTF-8",
                              "print(m.LANG_CODE)\n")
        self.assertEqual(out, ["en"])
        # Unknown LANG falls back to English (documented choice).
        out = self._run_shell(None, "fr_FR.UTF-8",
                              "print(m.LANG_CODE)\n")
        self.assertEqual(out, ["en"])


if __name__ == "__main__":
    unittest.main()
