"""Static checks for the C_A Shield website (site/).

No network and no browser: these tests inspect the files that will be
served, so a leaked credential or a wrong CDN URL is caught before the
site is ever opened.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_ROOT = REPO_ROOT / "site"

# Values that must never appear in the site: a real Google API key starts
# with "AIza", and the project id / sender id come from firebase_config.json.
FORBIDDEN_SUBSTRINGS = ("AIza", "pixelcloudarchive", "587541372480")


class SiteTests(unittest.TestCase):
    def test_site_files_exist_and_config_matches_root(self):
        for name in (
            "index.html",
            "app.js",
            "styles.css",
            "README.md",
            "firestore.rules",
            "firebase-config.example.js",
            "firebase-config.js",
        ):
            self.assertTrue((SITE_ROOT / name).is_file(), name)
        # The site config is committed so Netlify can deploy it; it must
        # carry exactly the public values already published in the root
        # firebase_config.json (apiKey is a public web identifier, not a
        # secret — security is enforced by Auth + Firestore rules).
        import json

        root_config = json.loads(
            (REPO_ROOT / "firebase_config.json").read_text(encoding="utf-8")
        )
        site_config = (SITE_ROOT / "firebase-config.js").read_text(
            encoding="utf-8"
        )
        for key in (
            "apiKey",
            "authDomain",
            "projectId",
            "storageBucket",
            "messagingSenderId",
            "appId",
        ):
            self.assertIn(root_config[key], site_config, key)

    def test_app_js_uses_https_firebase_cdn_urls_only(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("http://", app_js)
        urls = re.findall(r"https?://[^\s\"'<>]+", app_js)
        self.assertTrue(urls, "app.js should load Firebase from the CDN")
        for url in urls:
            self.assertTrue(
                url.startswith("https://www.gstatic.com/firebasejs/"),
                url,
            )
        self.assertIn("firebase-auth.js", app_js)
        self.assertIn("firebase-firestore.js", app_js)

    def test_no_hardcoded_credentials_in_site(self):
        # firebase-config.js is the one place that may carry the public
        # Firebase web config (it mirrors firebase_config.json, already
        # published at the repo root); no other site file may contain it.
        for path in sorted(SITE_ROOT.iterdir()):
            if not path.is_file() or path.name == "firebase-config.js":
                continue
            text = path.read_text(encoding="utf-8", errors="strict")
            for forbidden in FORBIDDEN_SUBSTRINGS:
                self.assertNotIn(forbidden, text, f"{path.name}: {forbidden}")
        # The example config only carries placeholders, never real values.
        example = (SITE_ROOT / "firebase-config.example.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("YOUR_API_KEY", example)
        self.assertIn("YOUR_PROJECT_ID", example)

    def test_site_never_mentions_the_activation_tokens(self):
        for name in ("index.html", "app.js", "styles.css"):
            text = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("accessKeys", text, name)
            self.assertNotIn("systemConfig", text, name)
            self.assertNotIn("token", text.lower(), name)
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertNotIn("systemConfig", rules)
        self.assertNotIn("accessKeys", rules)

    def test_landing_view_exists_with_hero_apps_and_download(self):
        html = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            'id="landing"',
            'class="hero"',
            'id="features"',
            'id="apps"',
            'id="download"',
            'id="landing-apps-grid"',
            'id="auth-section"',
            'id="enter-button"',
            'class="site-footer"',
        ):
            self.assertIn(marker, html, marker)
        # The landing links out to the source repo and the README, and
        # states the real system requirements.
        self.assertIn("github.com/JeronymusAnonymus/caoatrevido_os", html)
        self.assertIn("Python 3.9", html)
        self.assertIn("python main.py", html)
        self.assertIn("caoos.netlify.app", html)
        # Sign-in stays reachable from the landing.
        self.assertIn('id="signin-form"', html)
        self.assertIn('id="signup-form"', html)

    def test_store_apps_catalog_lists_all_15_apps(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for app_id in (
            "codepode",
            "calculator",
            "games",
            "calendar",
            "tasks",
            "timer",
            "stopwatch",
            "converter",
            "colors",
            "text_stats",
            "random",
            "system",
            "images",
            "pomodoro",
            "paixel",
        ):
            self.assertIn(f'"{app_id}"', app_js, app_id)
        html = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="apps-list"', html)
        self.assertIn("ca-os-appstore", html)
        # The install command shown for every app is the real one.
        self.assertIn("appstore install", app_js)

    def test_device_filter_relative_time_and_revoked_badge(self):
        html = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="devices-filter"', html)
        self.assertIn('id="devices-no-match"', html)
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("formatRelativeTime", app_js)
        self.assertIn("há 1 hora", app_js)
        self.assertIn("agora mesmo", app_js)
        self.assertIn("badge-revoked", app_js)
        self.assertIn("Revogado", app_js)

    def test_shield_checklist_and_honest_security_wording(self):
        html = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="shield-checklist"', html)
        self.assertIn("SECURITY.md", html)
        self.assertIn("nenhum sistema é inviolável", html)
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("renderShieldChecklist", app_js)
        self.assertIn("12 caracteres", app_js)

    def test_styles_theme_cards_and_responsive_layout(self):
        css = (SITE_ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn("prefers-color-scheme", css)
        self.assertIn("--accent", css)
        self.assertIn(".cards-grid", css)
        self.assertIn(".apps-grid", css)
        self.assertIn("@media (max-width:", css)
        self.assertIn(".badge-revoked", css)


if __name__ == "__main__":
    unittest.main()
