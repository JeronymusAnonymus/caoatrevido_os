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


if __name__ == "__main__":
    unittest.main()
