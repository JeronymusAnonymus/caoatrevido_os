"""Static checks for the C_A Shield website (site/).

No network and no browser: these tests inspect the files that will be
served, so a leaked credential or a wrong CDN URL is caught before the
site is ever opened.
"""

import re
import unittest
from pathlib import Path

# Tests live in cao_atrevido_os/tests/, so the OS folder is parents[1]
# and the repo root (site/, netlify.toml) is parents[2].
OS_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_ROOT = REPO_ROOT / "site"

# Values that must never appear in the site: a real Google API key starts
# with "AIza", and the project id / sender id come from firebase_config.json.
FORBIDDEN_SUBSTRINGS = ("AIza", "pixelcloudarchive", "587541372480")

# The three *-config.js files are the only places that may carry a
# Firebase web config (public identifiers, mirroring values already
# published by their own sites).
CONFIG_FILES = {"firebase-config.js", "usc-config.js", "pixlet-config.js"}

DOWNLOAD_URL = (
    "https://codeload.github.com/JeronymusAnonymus/caoatrevido_os"
    "/zip/refs/heads/main"
)


class SiteTests(unittest.TestCase):
    def test_site_files_exist_and_config_matches_root(self):
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "app.js",
            "styles.css",
            "README.md",
            "firestore.rules",
            "firebase-config.example.js",
            "firebase-config.js",
            "usc-config.js",
            "pixlet-config.js",
        ):
            self.assertTrue((SITE_ROOT / name).is_file(), name)
        # The site config is committed so Netlify can deploy it; it must
        # carry exactly the public values already published in the OS
        # firebase_config.json (apiKey is a public web identifier, not a
        # secret — security is enforced by Auth + Firestore rules).
        import json

        root_config = json.loads(
            (OS_ROOT / "firebase_config.json").read_text(encoding="utf-8")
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
        # The USC and Pixlet configs name their own projects.
        usc_config = (SITE_ROOT / "usc-config.js").read_text(encoding="utf-8")
        self.assertIn("usc-site-2026", usc_config)
        self.assertIn("usc-site-2026.firebaseapp.com", usc_config)
        pixlet_config = (SITE_ROOT / "pixlet-config.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("pixlet-333b1", pixlet_config)
        self.assertIn("pixlet-333b1.firebaseapp.com", pixlet_config)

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
        # The linked-account configs are separate modules, not URLs.
        self.assertIn('from "./usc-config.js"', app_js)
        self.assertIn('from "./pixlet-config.js"', app_js)

    def test_no_hardcoded_credentials_in_site(self):
        # The *-config.js files are the only places that may carry a
        # public Firebase web config; no other site file may contain it.
        for path in sorted(SITE_ROOT.iterdir()):
            if not path.is_file() or path.name in CONFIG_FILES:
                continue
            text = path.read_text(encoding="utf-8", errors="strict")
            for forbidden in FORBIDDEN_SUBSTRINGS:
                self.assertNotIn(forbidden, text, f"{path.name}: {forbidden}")
        # The USC/Pixlet configs must not mix in the C_A project.
        for name in ("usc-config.js", "pixlet-config.js"):
            text = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("pixelcloudarchive", text, name)
        # The example config only carries placeholders, never real values.
        example = (SITE_ROOT / "firebase-config.example.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("YOUR_API_KEY", example)
        self.assertIn("YOUR_PROJECT_ID", example)

    def test_site_never_mentions_the_activation_tokens(self):
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "app.js",
            "styles.css",
        ):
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
            'class="hero"',
            'id="features"',
            'id="apps"',
            'id="download"',
            'id="landing-apps-grid"',
            'id="linked-info"',
            'class="site-footer"',
            'href="conta.html"',
            'href="aplicacoes.html"',
            'href="descarregar.html"',
        ):
            self.assertIn(marker, html, marker)
        # The landing links out to the source repo and the README, and
        # states the real system requirements.
        self.assertIn("github.com/JeronymusAnonymus/caoatrevido_os", html)
        self.assertIn("Python 3.9", html)
        self.assertIn("caoos.netlify.app", html)
        # The download button points at the repo ZIP.
        self.assertIn(DOWNLOAD_URL, html)
        # Sign-in lives on the account page now, not on the landing.
        self.assertNotIn('id="auth-section"', html)
        self.assertNotIn('id="signin-form"', html)

    def test_account_page_has_auth_dashboard_and_linked_accounts(self):
        html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="auth-section"',
            'id="signin-form"',
            'id="signup-form"',
            'id="app"',
            'id="tab-account"',
            'id="tab-devices"',
            'id="tab-shield"',
            'id="premium-banner"',
            'id="premium-level"',
            'id="linked-accounts"',
            'id="usc-link-form"',
            'id="usc-unlink-button"',
            'id="pixlet-link-form"',
            'id="pixlet-unlink-button"',
            'data-mojang-api=',
            'data-avatar-base=',
        ):
            self.assertIn(marker, html, marker)
        self.assertIn("Contas ligadas", html)
        self.assertIn("Ligar conta USC", html)
        self.assertIn("Ligar conta Pixlet", html)
        # Honest wording: a verified link proves the account, not the
        # Minecraft name itself.
        self.assertIn("nunca prova, sozinha, que o nome", html)

    def test_store_page_and_download_page_exist(self):
        apps_html = (SITE_ROOT / "aplicacoes.html").read_text(encoding="utf-8")
        self.assertIn('id="apps-list"', apps_html)
        self.assertIn("ca-os-appstore", apps_html)
        self.assertIn("appstore install", apps_html)
        download_html = (SITE_ROOT / "descarregar.html").read_text(
            encoding="utf-8"
        )
        self.assertIn('id="download-button"', download_html)
        self.assertIn(DOWNLOAD_URL, download_html)
        # The instructions match the new layout: the OS folder first.
        self.assertIn("cd cao_atrevido_os", download_html)
        self.assertIn("python main.py", download_html)
        self.assertIn("caoatrevido_os-main", download_html)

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
        html = (SITE_ROOT / "aplicacoes.html").read_text(encoding="utf-8")
        self.assertIn('id="apps-list"', html)
        self.assertIn("ca-os-appstore", html)
        # The install command shown for every app is the real one.
        self.assertIn("appstore install", app_js)

    def test_device_filter_relative_time_and_revoked_badge(self):
        html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="devices-filter"', html)
        self.assertIn('id="devices-no-match"', html)
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("formatRelativeTime", app_js)
        self.assertIn("há 1 hora", app_js)
        self.assertIn("agora mesmo", app_js)
        self.assertIn("badge-revoked", app_js)
        self.assertIn("Revogado", app_js)

    def test_shield_checklist_and_honest_security_wording(self):
        html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="shield-checklist"', html)
        self.assertIn("SECURITY.md", html)
        self.assertIn("cao_atrevido_os/SECURITY.md", html)
        self.assertIn("nenhum sistema é inviolável", html)
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("renderShieldChecklist", app_js)
        self.assertIn("12 caracteres", app_js)

    def test_linked_accounts_and_premium_in_app_js(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "linkAccount",
            "unlinkAccount",
            "renderLinkedAccounts",
            "renderPremium",
            "currentPremiumTier",
            "ADMIN_UID",
            "linkedAccounts",
            "Ligado — verificado",
            "Premium Starter",
            "Premium Plus",
            "profiles",
            "minecraftName",
            "premiumUntil",
            "verified: true",
        ):
            self.assertIn(marker, app_js, marker)
        # The other projects are reached through their own Firebase
        # apps, and their sessions are closed after the link is read.
        self.assertIn('initializeApp(uscConfig, "usc")', app_js)
        self.assertIn('initializeApp(pixletConfig, "pixlet")', app_js)
        self.assertIn("signOut(uscAuth)", app_js)
        self.assertIn("signOut(pixletAuth)", app_js)

    def test_firestore_rules_keep_premium_admin_only(self):
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /premium/{userId}",
            "function isAdmin()",
            "function isPremiumPlus(userId)",
            "match /linkedAccounts/{provider}",
            "data.verified is bool",
            "request.auth.uid == userId",
        ):
            self.assertIn(marker, rules, marker)
        self.assertNotIn("systemConfig", rules)
        self.assertNotIn("accessKeys", rules)

    def test_styles_theme_cards_and_responsive_layout(self):
        css = (SITE_ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn("prefers-color-scheme", css)
        self.assertIn("--accent", css)
        self.assertIn(".cards-grid", css)
        self.assertIn(".apps-grid", css)
        self.assertIn("@media (max-width:", css)
        self.assertIn(".badge-revoked", css)
        self.assertIn(".badge-verified", css)
        self.assertIn(".badge-premium", css)
        self.assertIn(".linked-account", css)
        self.assertIn(".premium-banner", css)


if __name__ == "__main__":
    unittest.main()
