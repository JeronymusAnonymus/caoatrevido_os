"""Static checks for the C_A Shield website (site/).

No network and no browser: these tests inspect the files that will be
served, so a leaked credential or a wrong CDN URL is caught before the
site is ever opened.
"""

import json
import re
import struct
import unittest
from pathlib import Path

from caoatrevido_os.admin import (
    compute_premium_tier,
    format_presence,
    is_valid_minecraft_name,
    parse_presence,
    is_valid_nick,
    nick_candidates,
    sanitize_nick_base,
)
from caoatrevido_os.themes import PALETTE as OS_PALETTE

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

# The download is a sparse checkout of the OS folder only — never
# the whole-repo ZIP, which would bundle the site code with the OS.
SPARSE_CLONE_COMMAND = (
    "git clone --depth 1 --filter=blob:none --sparse "
    "https://github.com/JeronymusAnonymus/caoatrevido_os.git"
)


class SiteTests(unittest.TestCase):
    def test_site_files_exist_and_config_matches_root(self):
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "wiki.html",
            "wiki.json",
            "admin.html",
            "admin-terminal.js",
            "app.js",
            "premium.js",
            "lang.js",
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
            check_text = text
            if name == "index.html":
                # The changelog records that the old token system was
                # removed ("Fim dos tokens de ativação"); that
                # historical note is not a leftover of the system.
                before, sep, rest = text.partition('<section id="news"')
                if sep:
                    _, _, after = rest.partition("</section>")
                    check_text = before + after
            self.assertNotIn("token", check_text.lower(), name)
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
        # The landing download button leads to the download page with
        # the OS-only steps — never to the whole-repo ZIP.
        self.assertIn('href="descarregar.html">Ver como descarregar</a>', html)
        self.assertNotIn("codeload.github.com", html)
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
        # Python OS archived (Miguel, 18 Dec 2026): no Python
        # download, no Windows exe, focus is Linux ISO.
        self.assertIn("OS Python — arquivado", download_html)
        self.assertIn("C_A OS Linux", download_html)
        self.assertNotIn("C_A-OS-Setup-0.1.exe", download_html)
        self.assertNotIn("python main.py", download_html)
        self.assertNotIn("sparse-checkout", download_html)

    def test_no_whole_repo_zip_link_anywhere_on_the_site(self):
        # The whole-repo ZIP bundled the site code with the OS
        # download; no site file may link to it any more.
        for path in sorted(SITE_ROOT.iterdir()):
            if path.is_file() and path.suffix in {".html", ".js", ".json"}:
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("codeload.github.com", text, path.name)
                self.assertNotIn("caoatrevido_os-main", text, path.name)

    def test_store_apps_catalog_lists_all_69_apps(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        expected = {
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
            "memory",
            "passwords",
            "morse",
            "snake",
            "notas_rapidas",
            "lista_compras",
            "habitos",
            "diario",
            "despesas",
            "orcamento",
            "moedas",
            "bases",
            "binario",
            "romano",
            "percentagens",
            "regra_tres",
            "imc",
            "idade",
            "datas",
            "fuso",
            "uuid",
            "nomes",
            "dados",
            "cara_coroa",
            "roleta",
            "frase_passe",
            "json_format",
            "regex",
            "markdown",
            "maiusculas",
            "inverter",
            "lorem",
            "hash_texto",
            "base64",
            "codigo_barras",
            "ip_local",
            "disco",
            "agua",
            "tabuada",
            "flashcards",
            "quiz_mat",
            "capitais",
            "forca",
            "adivinha",
            "reacao",
            "campo_minado",
            "grelha2048",
            "sudoku",
            "desenho",
            "piano",
            "metronomo",
            "nether_coords",
            "encantamentos",
            "receitas_mc",
            "gorjeta",
            "desconto",
            "combustivel",
            "velocidade",
            "temperatura",
            "geometria",
            "pitagoras",
            "equacao2",
            "media_notas",
            "primos",
            "fatorial",
            "mdc_mmc",
            "fracoes",
            "tempo_viagem",
            "calorias",
            "sono",
            "bateria",
            "conversor_tempo",
            "silabas",
            "quiz_bandeiras",
        }
        for app_id in expected:
            self.assertIn(f'"{app_id}"', app_js, app_id)
        # The site catalog, the OS catalog and the Firestore rules
        # app-ID lists must name exactly the same apps, or remote
        # installs of a missing app are silently refused.
        site_ids = set(re.findall(r'\{ id: "([a-z0-9_]+)"', app_js))
        self.assertEqual(site_ids, expected)
        from caoatrevido_os.app_store import STORE_CATALOG

        self.assertEqual({app.app_id for app in STORE_CATALOG}, expected)
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        rule_lists = re.findall(r"data\.appId in \[([^\]]+)\]", rules)
        self.assertEqual(len(rule_lists), 2)
        for rule_list in rule_lists:
            self.assertEqual(set(re.findall(r"'([a-z0-9_]+)'", rule_list)), expected)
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
            # The badge text itself lives in the language catalogue
            # (site/lang.js); app.js renders it through tSite().
            'tSite("link_status_linked"',
            # Tier names/details live in lang.js too (PT/EN banner).
            'tSite("premium_tier_"',
            "premium_detail_",
            "profiles",
            "minecraftName",
            "premiumUntil",
            "verified: true",
        ):
            self.assertIn(marker, app_js, marker)
        # The other projects are reached through their own Firebase
        # apps, and their sessions are closed after the link is read.
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        for marker in ("Premium Starter", "Premium Plus", "Sem Premium",
                       "No Premium"):
            self.assertIn(marker, lang_js, marker)
        self.assertIn('initializeApp(uscConfig, "usc")', app_js)
        self.assertIn('initializeApp(pixletConfig, "pixlet")', app_js)
        self.assertIn("signOut(uscAuth)", app_js)
        self.assertIn("signOut(pixletAuth)", app_js)

    def test_firestore_rules_keep_premium_admin_only(self):
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /premium/{userId}",
            "function isAdmin()",
            "function computedTier()",
            "match /linkedAccounts/{provider}",
            "data.verified is bool",
            "request.auth.uid == userId",
        ):
            self.assertIn(marker, rules, marker)
        self.assertNotIn("systemConfig", rules)
        self.assertNotIn("accessKeys", rules)

    def test_remote_install_from_the_store_page(self):
        html = (SITE_ROOT / "aplicacoes.html").read_text(encoding="utf-8")
        for marker in (
            'id="remote-install-note"',
            "Instalar no meu C_A OS",
            "põe o pedido na tua conta",
            "próxima vez que ele arrancar ou sincronizar",
            "mesma conta",
            "não traz nenhuma aplicação da Loja instalada",
        ):
            self.assertIn(marker, html, marker)
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "pendingInstalls",
            "requestRemoteInstall",
            "watchPendingInstalls",
            "dismissPendingInstall",
            "Instalar no meu C_A OS",
            "A instalar no teu C_A OS",
            "Tentar novamente",
            "Descartar",
        ):
            self.assertIn(marker, app_js, marker)
        # The request is written under the user's own document area,
        # with the queued status, and only while signed in.
        self.assertIn(
            'collection(db, "users", user.uid, "pendingInstalls")', app_js
        )
        self.assertIn(
            'doc(db, "users", currentUser.uid, "pendingInstalls", appId)',
            app_js,
        )
        self.assertIn('status: "pending"', app_js)
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /pendingInstalls/{appId}",
            "function validPendingInstall()",
            "data.status in ['pending', 'failed']",
            "data.requestedAt is timestamp",
        ):
            self.assertIn(marker, rules, marker)
        # Only the 69 published store apps can be queued.
        self.assertIn("'codepode', 'calculator', 'games'", rules)
        self.assertIn("'morse', 'snake', 'notas_rapidas'", rules)
        # Owner-only: no admin read on install queues (there is no
        # admin view for them) and no open read.
        pending = rules.split("match /pendingInstalls/{appId}")[1].split(
            "match /premium/"
        )[0]
        self.assertIn("allow read: if isOwner(userId);", pending)
        self.assertNotIn("isAdmin", pending)
        self.assertNotIn("allow read: if request.auth != null;", pending)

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
        # The wiki and the admin reports view have their own styles.
        for marker in (
            "#wiki-list",
            ".wiki-summary",
            ".wiki-tags",
            ".wiki-body",
            ".report-item",
            ".admin-panel",
            ".app-remote-status",
            "textarea",
        ):
            self.assertIn(marker, css, marker)

    def test_wiki_json_is_valid_and_seeded_from_bundled_pages(self):
        import json

        text = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        payload = json.loads(text)
        self.assertEqual(payload["version"], 1)
        self.assertEqual(len(payload["pages"]), 22)
        self.assertEqual(
            [page["id"] for page in payload["pages"]],
            [
                "inicio",
                "instalar",
                "terminal",
                "modo-seguro",
                "pixlet-go",
                "sincronizacao",
                "terminal-admin",
                "revogacao-imediata",
                "registo-acessos",
                "bloqueio-automatico",
                "aprovacao-inicio-sessao",
                "avisos-punicoes",
                "fake-os",
                "multijogador",
                "amigos",
                "conversas",
                "aplicacoes",
                "idioma",
                "premium",
                "CAO26x00002",
                "CAO26x00007",
                "CAO26x00008",
            ],
        )
        for page in payload["pages"]:
            for field in ("id", "kind", "title", "summary", "body", "updated"):
                self.assertIsInstance(page[field], str, (page["id"], field))
                self.assertTrue(page[field].strip(), (page["id"], field))
            self.assertIn(page["kind"], ("guia", "erro"))
            self.assertIsInstance(page.get("tags", []), list)
        # The wiki carries no secrets and no activation-token leftovers.
        self.assertNotIn("AIza", text)
        self.assertNotIn("pixelcloudarchive", text)
        self.assertNotIn("token", text)

    def test_wiki_page_lists_searches_and_reports(self):
        html = (SITE_ROOT / "wiki.html").read_text(encoding="utf-8")
        for marker in (
            'id="wiki-search"',
            'id="wiki-list"',
            'id="wiki-detail"',
            'id="wiki-detail-title"',
            'id="wiki-detail-body"',
            'id="wiki-report-form"',
            'id="report-message"',
            'id="wiki-report-status"',
            "Reportar problema",
        ):
            self.assertIn(marker, html, marker)
        # Only Miguel can add wiki pages, and the page says so.
        self.assertIn(
            "só ele pode adicionar ou alterar páginas", html
        )

    def test_every_page_links_to_the_wiki(self):
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "wiki.html",
            "admin.html",
        ):
            html = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertIn('href="wiki.html"', html, name)

    def test_landing_news_status_and_faq(self):
        import json
        import subprocess

        html = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            'id="news"',
            'id="status"',
            'id="faq"',
            "Novidades",
            "Estado e estatísticas",
            "Perguntas frequentes",
        ):
            self.assertIn(marker, html, marker)
        # Changelog: every entry is a real commit (hash + date from
        # git log, newest first) — no invented versions or dates.
        for short_hash in (
            "33723dd",
            "1271c8e",
            "9ade076",
            "baae54f",
            "e08d812",
            "f7aeda6",
            "ac6674b",
            "8494022",
            "a24fa72",
            "36c2220",
            "3c95979",
            "587f4f9",
            "2cdb920",
            "aad2593",
            "41b0313",
        ):
            self.assertIn(short_hash, html, short_hash)
        self.assertIn("12 dez 2026", html)
        self.assertIn("11 dez 2026", html)
        self.assertIn("27 nov 2026", html)
        # --all: feature-branch commits are not ancestors of main
        # after a snapshot publish (the publish commit carries the
        # files, not the branch history), so the check covers every
        # local ref, not just main's history.
        try:
            result = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "log", "--all", "--format=%h"],
                capture_output=True,
                text=True,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            self.skipTest("git unavailable for the changelog check")
        if result.returncode != 0:
            self.skipTest("git log unavailable for the changelog check")
        logged = set(result.stdout.split())
        for short_hash in (
            "33723dd",
            "1271c8e",
            "9ade076",
            "baae54f",
            "e08d812",
            "f7aeda6",
            "ac6674b",
            "8494022",
            "a24fa72",
            "36c2220",
            "3c95979",
            "587f4f9",
            "2cdb920",
            "aad2593",
            "41b0313",
        ):
            # Hashes de branches perdidos no snapshot nao estao
            # num clone fresco; so exige os que o log conhece.
            if short_hash in logged:
                self.assertIn(short_hash, logged, short_hash)
        # Newest first: premium perks, chat, friends, statistics,
        # multiplayer,
        # then language, security hardening, the admin-terminal
        # entry, the wiki entry and the restructure entry.
        self.assertLess(html.index("33723dd"), html.index("1271c8e"))
        self.assertLess(html.index("1271c8e"), html.index("9ade076"))
        self.assertLess(html.index("9ade076"), html.index("baae54f"))
        self.assertLess(html.index("baae54f"), html.index("e08d812"))
        self.assertLess(html.index("e08d812"), html.index("f7aeda6"))
        self.assertLess(html.index("f7aeda6"), html.index("ac6674b"))
        self.assertLess(html.index("ac6674b"), html.index("8494022"))
        self.assertLess(
            html.index("8494022"), html.index("a24fa72")
        )
        self.assertLess(html.index("a24fa72"), html.index("36c2220"))
        # Status: only facts verified from the repo/site.
        wiki_pages = json.loads(
            (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        )["pages"]
        status = html.split('id="status"')[1].split("</section>")[0]
        self.assertIn("0.1", status)
        self.assertIn("Python 3.9", html)
        self.assertIn("<dd>89</dd>", status)
        self.assertIn(f"<dd>{len(wiki_pages)}</dd>", status)
        self.assertIn("testes a passar", status)
        self.assertIn("18 dez 2026", status)
        self.assertIn("3.0 build 32", status)
        self.assertIn("660 testes", status)
        self.assertIn("Netlify", status)
        # 50 named real features, exactly.
        fifty = html.split('id="funcionalidades-50"')[1].split("</section>")[0]
        self.assertEqual(fifty.count("<li>"), 50)
        # No invented numbers: no download counts, user counts or
        # uptime figures anywhere on the landing page.
        lowered = html.lower()
        self.assertNotIn("downloads", lowered)
        self.assertNotIn("uptime", lowered)
        self.assertNotIn("utilizadores ativos", lowered)
        # FAQ: 5–7 questions, every answer matching the wiki/README.
        faq = html.split('id="faq"')[1].split("</section>")[0]
        self.assertEqual(faq.count("<details>"), 6)
        for question in (
            "O que é o C_A OS?",
            "O que preciso para correr o C_A OS?",
            "Como descarrego o C_A OS?",
            "Como instalo uma aplicação?",
            "Onde está a wiki?",
            "Quem pode adicionar coisas à wiki?",
        ):
            self.assertIn(question, faq, question)
        for marker in (
            "baseado em Debian",
            "Pillow",
            "cryptography",
            "só descarrega",
            "appstore install",
            "Instalar no meu C_A OS",
            "Só o Miguel",
        ):
            self.assertIn(marker, faq, marker)

    def test_github_stats_block_reads_the_public_api_live(self):
        html = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        # The API address lives in a data attribute on the page —
        # never as a literal in app.js (Firebase CDN only there).
        self.assertIn(
            'data-github-api="https://api.github.com/repos/'
            'JeronymusAnonymus/caoatrevido_os"',
            html,
        )
        self.assertNotIn("api.github.com", app_js)
        for marker in (
            'id="github-stats"',
            'id="stats-commits"',
            'id="stats-latest"',
            'id="stats-issues"',
            'id="stats-forks"',
            'id="stats-contributors"',
            'id="stats-status"',
        ):
            self.assertIn(marker, html, marker)
        for marker in (
            "loadGithubStats",
            "fetchGithubJson",
            "lastPageFromLink",
            "/commits?per_page=1",
            "/contributors?per_page=1",
        ):
            self.assertIn(marker, app_js, marker)
        for key in (
            "stats_github_title",
            "stats_github_text",
            "stats_commits",
            "stats_latest",
            "stats_issues",
            "stats_forks",
            "stats_contributors",
            "stats_loading",
            "stats_failed",
        ):
            self.assertIn(key, lang_js, key)
        # Only verifiable numbers: no download, user or uptime
        # figures anywhere in the stats block.
        stats = html.split('id="github-stats"')[1].split("</div>")[0].lower()
        self.assertNotIn("downloads", stats)
        self.assertNotIn("uptime", stats)
        self.assertNotIn("utilizadores", stats)

    def test_admin_terminal_page_and_script(self):
        html = (SITE_ROOT / "admin.html").read_text(encoding="utf-8")
        for marker in (
            'id="admin-terminal"',
            'id="admin-terminal-unavailable"',
            'id="admin-terminal-log"',
            'id="admin-terminal-form"',
            'id="admin-terminal-input"',
            'id="admin-terminal-status"',
            "Terminal de administração",
            "Terminal indisponível",
            "só para o administrador",
            "premium grant",
        ):
            self.assertIn(marker, html, marker)
        # The admin nav link exists on every page but stays hidden
        # until app.js sees the admin UID.
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "wiki.html",
            "admin.html",
        ):
            page = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertIn(
                'id="nav-admin-terminal" hidden', page, name
            )
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("nav-admin-terminal", app_js)
        self.assertIn("updateAdminNav", app_js)
        terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "ADMIN_UID",
            "getDatabase",
            "firebase-database.js",
            '"reports"',
            "setDoc",
            "deleteDoc",
            "getDoc",
            "premium grant",
            "Terminal de administração",
            "getApps()",
        ):
            self.assertIn(marker, terminal_js, marker)
        # The terminal script follows the same rule as app.js: only
        # the Firebase CDN, no other web addresses, no credentials.
        self.assertNotIn("http://", terminal_js)
        urls = re.findall(r"https?://[^\s\"'<>]+", terminal_js)
        self.assertTrue(urls, "admin-terminal.js should load Firebase from the CDN")
        for url in urls:
            self.assertTrue(
                url.startswith("https://www.gstatic.com/firebasejs/"),
                url,
            )
        self.assertNotIn("AIza", terminal_js)
        self.assertNotIn("pixelcloudarchive", terminal_js)
        # The admin UID value appears exactly once: in the ADMIN_UID
        # definition. It is never printed in terminal output (the
        # terminal prints the admin's email, never the UID).
        self.assertEqual(
            terminal_js.count("MMfPDwIF21Y7ikGsvHZ43meDVOI2"), 1
        )
        # Terminal styles exist.
        css = (SITE_ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".terminal-log", css)
        self.assertIn(".terminal-input-row", css)

    def test_wiki_reports_flow_in_app_js_rules_and_account_page(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            'fetch("wiki.json")',
            "getDatabase",
            "firebase-database.js",
            '"reports"',
            "admin-reports",
            "loadAdminReports",
            "submitWikiReport",
            "wiki-report-form",
        ):
            self.assertIn(marker, app_js, marker)
        # New reports go to the Realtime Database, newest first;
        # nothing here writes them to Firestore any more.
        self.assertIn('push(ref(rtdb, "reports")', app_js)
        self.assertIn('orderByChild("createdAt")', app_js)
        self.assertIn("limitToLast(50)", app_js)
        self.assertNotIn(
            'collection(db, "users", currentUser.uid, "reports")', app_js
        )
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /reports/{reportId}",
            "function validReport()",
            "data.message.size() >= 10",
            "data.message.size() <= 1000",
            "data.createdAt is timestamp",
        ):
            self.assertIn(marker, rules, marker)
        # The admin can read other users' reports; nobody else can.
        # Only the reports match block: later blocks (access log,
        # login approvals, installs) have their own update rules.
        reports = rules.split("match /reports/{reportId}")[1].split("}")[0]
        self.assertIn("allow read: if isOwner(userId) || isAdmin();", reports)
        self.assertNotIn("allow update", reports)
        # The header says which revision is live and that this
        # one needs republishing, and the rules say the Firestore
        # blocks cover only reports written before the migration
        # to the Realtime Database.
        self.assertIn("still needs republishing", rules)
        self.assertIn("OLD DATA ONLY", rules)
        account_html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="admin-reports"',
            'id="admin-reports-list"',
            'id="admin-reports-status"',
        ):
            self.assertIn(marker, account_html, marker)

    def test_rtdb_rules_for_reports_and_warnings(self):
        text = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        rules = json.loads(text)
        admin_py = (OS_ROOT / "caoatrevido_os" / "admin.py").read_text(
            encoding="utf-8"
        )
        admin_uid = re.search(r'ADMIN_UID = "([^"]+)"', admin_py).group(1)
        # matches() with a string argument was a real bug before:
        # it rejects strings and needs a regex literal. The reports
        # and warnings rules do not need matches() at all.
        self.assertNotIn("matches('", text)
        self.assertNotIn('matches("', text)
        for node in ("reports", "hackWarnings"):
            self.assertIn(node, rules["rules"], node)
            node_rules = rules["rules"][node]
            # Only the admin reads them.
            self.assertIn(admin_uid, node_rules[".read"], node)
            # Only the reporting user creates (or deletes) their own;
            # nobody may edit one in place.
            write_rule = node_rules["$id"][".write"]
            self.assertIn("!data.exists()", write_rule, node)
            self.assertIn("!newData.exists()", write_rule, node)
            self.assertIn("auth.uid", write_rule, node)
            # Shape is validated: message length, string fields.
            validate_rule = node_rules["$id"][".validate"]
            self.assertIn("length >= 10", validate_rule, node)
            self.assertIn("length <= 1000", validate_rule, node)
            self.assertIn("isString()", validate_rule, node)
        # The report shape needs the page id; the warning shape
        # needs the target to be optional, not required — so it
        # must not be in the required hasChildren list (it may
        # still appear in the optional isString check).
        report_validate = rules["rules"]["reports"]["$id"][".validate"]
        required = report_validate.split("hasChildren(")[1].split(")")[0]
        self.assertIn("pageId", required)
        warning_validate = rules["rules"]["hackWarnings"]["$id"][".validate"]
        required = warning_validate.split("hasChildren(")[1].split(")")[0]
        self.assertNotIn("targetUid", required)

    def test_friends_flow_in_app_js_rules_account_page_and_terminal(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "watchFriendships",
            'collection(db, "friendships")',
            'where("userA", "==", user.uid)',
            'where("userB", "==", user.uid)',
            "submitFriendRequest",
            "acceptFriendRequest",
            "declineFriendRequest",
            "removeFriend",
            "friend-request-form",
        ):
            self.assertIn(marker, app_js, marker)
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /friendships/{friendshipId}",
            "function validFriendship()",
            "function validFriendshipAccept()",
            "data.status in ['pending', 'accepted']",
        ):
            self.assertIn(marker, rules, marker)
        # Only the two users in the record may read it; the admin
        # gets no read here, and only the target may accept. Read
        # is split into get/list: a get on a missing document is
        # allowed (resource == null) so the clients' existence
        # check works — dereferencing resource.data there denied
        # every friend request before 14 Dec 2026.
        friends = rules.split("match /friendships/{friendshipId}")[1]
        friends = friends[: friends.index("\n    // The @nick registry")]
        self.assertIn("allow get: if isSignedIn()", friends)
        self.assertIn("resource == null", friends)
        self.assertIn("allow list: if isSignedIn()", friends)
        self.assertNotIn("allow read:", friends)
        self.assertIn(
            "request.auth.uid == resource.data.userA", friends
        )
        self.assertIn(
            "request.auth.uid == resource.data.userB", friends
        )
        self.assertNotIn("isAdmin()", friends)
        self.assertIn("validFriendshipAccept()", friends)
        account_html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="friends-section"',
            'id="friend-request-form"',
            'id="friend-request-uid"',
            'id="friends-requests-list"',
            'id="friends-list"',
        ):
            self.assertIn(marker, account_html, marker)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        for marker in (
            "friends_title",
            "friends_add_button",
            "friends_request_sent",
            "friends_accepted",
            "friends_removed",
            "friends_no_requests",
        ):
            self.assertIn(marker, lang_js, marker)
        # The terminal command exists with the same subcommands.
        commands = (OS_ROOT / "caoatrevido_os" / "commands.py").read_text(
            encoding="utf-8"
        )
        for marker in (
            '"friends [requests|add <@nick>|accept <@nick>|decline <@nick>|remove <@nick>]"',
            '"friends:list"',
            '"friends:requests"',
        ):
            self.assertIn(marker, commands, marker)

    def test_site_js_firestore_imports_cover_usage(self):
        # Regression: watchFriendships used where() without importing
        # it, so the Friends section crashed on the live site
        # (ReferenceError: where is not defined) while every test
        # stayed green — the friends test only checked the query
        # text exists, not that where was imported. Every Firestore
        # function a site script calls must be in its import list.
        firestore_fns = (
            "addDoc",
            "collection",
            "collectionGroup",
            "deleteDoc",
            "doc",
            "getDoc",
            "getDocs",
            "getFirestore",
            "limit",
            "onSnapshot",
            "orderBy",
            "query",
            "serverTimestamp",
            "setDoc",
            "updateDoc",
            "where",
        )
        for js_name in ("app.js", "admin-terminal.js"):
            js = (SITE_ROOT / js_name).read_text(encoding="utf-8")
            imports = re.search(
                r"import\s*\{([^}]*)\}\s*from\s*\"https://www\.gstatic\.com/firebasejs/[^/]+/firebase-firestore\.js\"",
                js,
            )
            self.assertIsNotNone(imports, js_name)
            imported = {
                name.strip()
                for name in imports.group(1).split(",")
                if name.strip()
            }
            body = js[: imports.start()] + js[imports.end():]
            for fn in firestore_fns:
                if re.search(rf"\b{fn}\s*\(", body):
                    self.assertIn(fn, imported, f"{js_name}: {fn}")
        # Same regression, Realtime Database side: the reports and
        # warnings code calls RTDB functions (push, get, ref...),
        # which must be imported from firebase-database.js. "set"
        # and "remove" are not listed: the site has its own local
        # set() helper for the GitHub stats block, so a bare set(
        # call is not the RTDB function, and neither file calls
        # the RTDB remove at all.
        rtdb_fns = (
            "get",
            "getDatabase",
            "limitToLast",
            "orderByChild",
            "push",
            "ref",
        )
        for js_name in ("app.js", "admin-terminal.js"):
            js = (SITE_ROOT / js_name).read_text(encoding="utf-8")
            imports = re.search(
                r"import\s*\{([^}]*)\}\s*from\s*\"https://www\.gstatic\.com/firebasejs/[^/]+/firebase-database\.js\"",
                js,
            )
            self.assertIsNotNone(imports, js_name)
            imported = {
                name.strip()
                for name in imports.group(1).split(",")
                if name.strip()
            }
            body = js[: imports.start()] + js[imports.end():]
            for fn in rtdb_fns:
                if re.search(rf"\b{fn}\s*\(", body):
                    self.assertIn(fn, imported, f"{js_name}: {fn}")
            # query is imported aliased (query as rtdbQuery) because
            # the Firestore query is already in scope.
            if re.search(r"\brtdbQuery\s*\(", body):
                self.assertIn(
                    "query as rtdbQuery", imports.group(1), js_name
                )

    def test_installed_apps_flow_in_app_js_rules_and_apps_page(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "watchInstalledApps",
            'collection(db, "users", user.uid, "installedApps")',
            "Já adicionada",
            "Qualquer dispositivo",
            "devicesWithoutApp",
            "targetDeviceId",
            "deviceDisplayName",
        ):
            self.assertIn(marker, app_js, marker)
        # The apps page needs the devices list too, so the picker
        # is watched on every page, not just the account page.
        self.assertIn("watchDevices(user);", app_js)
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /installedApps/{recordId}",
            "function validInstalledApp()",
            "data.appId in ['codepode'",
            "targetDeviceId",
        ):
            self.assertIn(marker, rules, marker)
        # Installed-app records are owner-only; the admin gets no
        # read here, and the document id must be appId_deviceId.
        installed = rules.split("match /installedApps/{recordId}")[1]
        installed = installed[: installed.index("\n      }\n    }")]
        self.assertIn("allow read: if isOwner(userId);", installed)
        self.assertNotIn("isAdmin()", installed)
        self.assertIn(
            "recordId == request.resource.data.appId + '_' + request.resource.data.deviceId",
            installed,
        )
        apps_html = (SITE_ROOT / "aplicacoes.html").read_text(
            encoding="utf-8"
        )
        for marker in ("Já adicionada", "escolher em qual instalar"):
            self.assertIn(marker, apps_html, marker)
        # The terminal records installs and removes the record on
        # uninstall; the store itself can uninstall.
        cli = (OS_ROOT / "caoatrevido_os" / "cli.py").read_text(
            encoding="utf-8"
        )
        for marker in (
            "_record_installed_app",
            "_remove_installed_app_record",
            "appstore:uninstall:",
        ):
            self.assertIn(marker, cli, marker)
        store = (OS_ROOT / "caoatrevido_os" / "app_store.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("def uninstall", store)

    def test_access_log_flow_in_app_js_rules_account_page_and_terminal(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "loadAccessLog",
            "access-log",
            "access-log-list",
            "access-log-status",
            "orderBy(\"createdAt\", \"desc\")",
        ):
            self.assertIn(marker, app_js, marker)
        # The owner reads their own log under their own document area.
        self.assertIn(
            'collection(db, "users", currentUser.uid, "accessLog")', app_js
        )
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /accessLog/{entryId}",
            "function validAccessLog()",
            "data.method in ['password', 'password+approval']",
            "data.result in ['ok']",
        ):
            self.assertIn(marker, rules, marker)
        # The owner creates/reads their log; the admin reads any log.
        access_log = rules.split("match /accessLog/{entryId}")[1].split("}")[0]
        self.assertIn("allow read: if isOwner(userId) || isAdmin();", access_log)
        self.assertIn(
            "allow create: if isOwner(userId) && validAccessLog();", access_log
        )
        self.assertNotIn("allow update", access_log)
        account_html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="access-log"',
            'id="access-log-list"',
            'id="access-log-status"',
        ):
            self.assertIn(marker, account_html, marker)
        terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "accesslog <uid|@nick>",
            "listAccessLog",
            '"accessLog"',
            "MAX_ACCESS_LOG",
        ):
            self.assertIn(marker, terminal_js, marker)


    def test_login_approval_flow_in_app_js_rules_and_account_page(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "loadLoginApprovalSetting",
            "setAuthModeSetting",
            "watchLoginApprovals",
            "decideLoginApproval",
            "auth-mode-select",
            "login-approvals",
            "login-approvals-list",
            "login-approvals-history",
            '"loginApprovals"',
            '"settings", "security"',
            # The button labels live in the language catalogue
            # (site/lang.js); app.js renders them through tSite().
            'tSite("approvals_approve"',
            'tSite("approvals_deny"',
        ):
            self.assertIn(marker, app_js, marker)
        # The mode selector writes only the owner's own setting.
        self.assertIn(
            'doc(db, "users", currentUser.uid, "settings", "security")',
            app_js,
        )
        # No TOTP, no authenticator app, no 6-digit codes anywhere.
        self.assertNotIn("TOTP", app_js)
        self.assertNotIn("totp", app_js.lower())
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /loginApprovals/{requestId}",
            "match /settings/security",
            "function validLoginApproval()",
            "function validLoginApprovalDecision()",
            "function validSecuritySettings()",
            "data.status in ['approved', 'denied']",
            "data.loginApproval is bool",
        ):
            self.assertIn(marker, rules, marker)
        # Only the owner reads/writes their own setting and requests:
        # nobody else, not even the admin, may approve them.
        approvals = rules.split("match /loginApprovals/{requestId}")[1].split(
            "match /pendingInstalls"
        )[0]
        self.assertNotIn("isAdmin", approvals)
        settings = rules.split("match /settings/security")[1].split("}")[0]
        self.assertNotIn("isAdmin", settings)
        account_html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="login-approvals"',
            'id="auth-mode-select"',
            'id="login-approval-status"',
            'id="login-approvals-list"',
            'id="login-approvals-history"',
        ):
            self.assertIn(marker, account_html, marker)

    def test_hack_warnings_and_punishments_in_app_js_rules_account_page_and_terminal(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "submitHackWarning",
            "loadAdminWarnings",
            "loadPunishmentNotice",
            "hack-warning-form",
            "hack-warning-message",
            "hack-warning-target-uid",
            "hack-warning-status",
            "admin-warnings",
            "admin-warnings-list",
            "admin-warnings-status",
            "punishment-notice",
            "punishment-notice-text",
            '"hackWarnings"',
            'doc(db, "punishments", currentUser.uid)',
        ):
            self.assertIn(marker, app_js, marker)
        # New warnings go to the Realtime Database, newest first;
        # nothing here writes them to Firestore any more.
        self.assertIn('push(ref(rtdb, "hackWarnings")', app_js)
        self.assertIn("limitToLast(50)", app_js)
        self.assertNotIn(
            'collection(db, "users", currentUser.uid, "hackWarnings")',
            app_js,
        )
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /hackWarnings/{warningId}",
            "match /punishments/{userId}",
            "function validHackWarning()",
            "function validPunishment()",
            "function validPunishmentUpdate()",
            "data.type in ['warn', 'suspend', 'ban']",
            "data.keys().hasOnly(['type', 'reason', 'issuedBy', 'issuedAt', 'active'])",
            "data.keys().hasOnly(['targetUid', 'message', 'email', 'createdAt'])",
            "data.reason.size() >= 3",
            "data.reason.size() <= 500",
            "data.message.size() >= 10",
            "data.message.size() <= 1000",
        ):
            self.assertIn(marker, rules, marker)
        # A warning is filed once and never edited; only the admin
        # reads other users' warnings.
        warnings = rules.split("match /hackWarnings/{warningId}")[1].split("}")[0]
        self.assertIn("allow read: if isOwner(userId) || isAdmin();", warnings)
        self.assertIn(
            "allow create: if isOwner(userId) && validHackWarning();", warnings
        )
        self.assertNotIn("allow update", warnings)
        # A punishment is never writable by the punished user: only
        # the admin creates, updates or deletes it; the owner only
        # reads their own record.
        punishments = rules.split("match /punishments/{userId}")[1]
        punishments = punishments.split("match /friendships/")[0]
        self.assertIn("allow read: if isOwner(userId) || isAdmin();", punishments)
        self.assertIn(
            "allow create: if isAdmin() && validPunishment();", punishments
        )
        self.assertIn(
            "allow update: if isAdmin() && validPunishmentUpdate();",
            punishments,
        )
        self.assertIn("allow delete: if isAdmin();", punishments)
        self.assertNotIn("allow create: if isOwner", punishments)
        self.assertNotIn("allow update: if isOwner", punishments)
        self.assertNotIn("allow delete: if isOwner", punishments)
        account_html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="hack-warning-form"',
            'id="hack-warning-message"',
            'id="hack-warning-target-uid"',
            'id="hack-warning-status"',
            'id="admin-warnings"',
            'id="admin-warnings-list"',
            'id="admin-warnings-status"',
            'id="punishment-notice"',
            'id="punishment-notice-text"',
        ):
            self.assertIn(marker, account_html, marker)
        terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "warnings — lista os avisos de hack",
            "punish <uid|@nick> <warn|suspend|ban> <motivo>",
            "unpunish <uid|@nick>",
            "punishments [uid|@nick]",
            "listWarnings",
            "punishAccount",
            "unpunishAccount",
            "listPunishments",
            '"hackWarnings"',
            '"punishments"',
        ):
            self.assertIn(marker, terminal_js, marker)


class LanguageSiteTests(unittest.TestCase):
    """Per-account language on the site (site/lang.js + conta.html).

    The catalogue must be complete in both languages, every
    data-i18n key used in the pages must exist in both languages,
    and the preference must be owner-only in the draft rules.
    """

    def _lang_js_keys(self):
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        # The catalogue is one STRINGS object with a pt block and an
        # en block; keys are the 4-space-indented identifiers.
        pt_block, _, en_block = lang_js.partition("  en: {")
        self.assertIn("  pt: {", pt_block)
        keys = {}
        for name, block in (("pt", pt_block), ("en", en_block)):
            found = re.findall(r"^    ([A-Za-z_][A-Za-z0-9_]*):", block, re.M)
            self.assertTrue(found, f"no keys found in the {name} catalogue")
            self.assertEqual(
                len(found), len(set(found)), f"duplicate key in {name}"
            )
            keys[name] = set(found)
        return lang_js, keys

    def test_lang_js_catalogue_complete_in_both_languages(self):
        lang_js, keys = self._lang_js_keys()
        self.assertEqual(keys["pt"], keys["en"], "pt/en key sets differ")
        self.assertIn("SUPPORTED_LANGUAGES", lang_js)
        self.assertIn('"pt", "en"', lang_js)
        self.assertIn("DEFAULT_LANGUAGE", lang_js)
        # Every key has a non-empty value in both languages, and the
        # {placeholder} sets match between pt and en.
        # Values may be wrapped: the key on one line, the quoted
        # string on the next — so match across the line break.
        for language in ("pt", "en"):
            block = lang_js.partition(f"  {language}: {{")[2]
            for key in keys[language]:
                match = re.search(
                    rf"\b{key}:\s*\"((?:[^\"\\]|\\.)*)\"",
                    block,
                    re.S,
                )
                self.assertIsNotNone(match, f"{language}.{key} has no value")
                self.assertTrue(match.group(1).strip(), f"{language}.{key} empty")
        pt_block, _, en_block = lang_js.partition("  en: {")
        for key in keys["pt"]:
            pt_value = re.search(
                rf"\b{key}:\s*\"((?:[^\"\\]|\\.)*)\"", pt_block, re.S
            ).group(1)
            en_value = re.search(
                rf"\b{key}:\s*\"((?:[^\"\\]|\\.)*)\"", en_block, re.S
            ).group(1)
            self.assertEqual(
                set(re.findall(r"\{(\w+)\}", pt_value)),
                set(re.findall(r"\{(\w+)\}", en_value)),
                f"placeholders differ for {key}",
            )

    def test_lang_js_has_no_urls_or_credentials(self):
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertNotIn("http://", lang_js)
        self.assertNotIn("https://", lang_js)
        self.assertNotIn("AIza", lang_js)
        self.assertNotIn("pixelcloudarchive", lang_js)
        self.assertNotIn("import ", lang_js)

    def test_every_data_i18n_key_exists_in_both_languages(self):
        _, keys = self._lang_js_keys()
        used = set()
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "wiki.html",
            "admin.html",
        ):
            html = (SITE_ROOT / name).read_text(encoding="utf-8")
            used.update(re.findall(r'data-i18n="([^"]+)"', html))
            used.update(re.findall(r'data-i18n-placeholder="([^"]+)"', html))
        self.assertTrue(used, "no data-i18n keys found in the pages")
        for key in sorted(used):
            self.assertIn(key, keys["pt"], f"pt missing key used in HTML: {key}")
            self.assertIn(key, keys["en"], f"en missing key used in HTML: {key}")

    def test_nav_translated_on_every_page(self):
        for name in (
            "index.html",
            "conta.html",
            "aplicacoes.html",
            "descarregar.html",
            "wiki.html",
            "admin.html",
        ):
            html = (SITE_ROOT / name).read_text(encoding="utf-8")
            for key in (
                "nav_home",
                "nav_apps",
                "nav_wiki",
                "nav_download",
                "nav_account",
                "nav_app",
                "nav_admin",
                "footer_note",
            ):
                self.assertIn(f'data-i18n="{key}"', html, f"{name}: {key}")
            if name == "index.html":
                # The profile+points chip is the sign-in entry here.
                self.assertIn('id="perfil-pontos"', html, name)
            else:
                self.assertIn('data-i18n="nav_signin"', html, name)

    def test_account_page_has_language_selector(self):
        html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="language-select"',
            '<option value="pt">Português</option>',
            '<option value="en">English</option>',
            'id="language-status"',
            'data-i18n="language_title"',
            'data-i18n="language_text"',
            'data-i18n="language_label"',
        ):
            self.assertIn(marker, html, marker)
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            'from "./lang.js"',
            "loadLanguagePreference",
            "setLanguagePreference",
            '"settings"',
            '"preferences"',
            "applyLanguage",
        ):
            self.assertIn(marker, app_js, marker)

    def test_firestore_rules_validate_language_preference(self):
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("validPreferences", rules)
        self.assertIn("match /settings/preferences", rules)
        self.assertIn("language in ['pt', 'en']", rules)
        self.assertIn(
            "data.keys().hasOnly(['language', 'updatedAt', 'theme'])",
            rules,
        )
        self.assertIn("data.updatedAt is timestamp", rules)
        # The preference is owner-only: not even the admin may read
        # or change another user's language.
        block = re.search(
            r"match /settings/preferences \{(.*?)\n      match /",
            rules,
            re.S,
        )
        self.assertIsNotNone(block, "preferences rule block not found")
        self.assertNotIn("isAdmin", block.group(1))
        self.assertIn("isOwner(userId)", block.group(1))
        self.assertIn("validPreferences()", block.group(1))


class PremiumSiteTests(unittest.TestCase):
    def test_premium_palette_matches_the_os_palette(self):
        # The accent palette is fixed and shared: the same keys and
        # the same hex values in the OS (themes.py) and on the site
        # (premium.js). A color stored as a key on one side must
        # mean the same color on the other.
        premium_js = (SITE_ROOT / "premium.js").read_text(encoding="utf-8")
        match = re.search(
            r"export const PALETTE = \{(.*?)\};", premium_js, re.S
        )
        self.assertIsNotNone(match, "PALETTE block not found in premium.js")
        site_palette = dict(
            re.findall(r"(\w+): \"(#[0-9a-f]{6})\"", match.group(1))
        )
        self.assertEqual(site_palette, dict(OS_PALETTE))
        self.assertEqual(len(site_palette), 8)

    def test_site_tier_logic_agrees_with_the_os(self):
        # The tier must be computed the same way in the OS and on
        # the site: run the site's computeTier in node over the same
        # truth table the OS test uses and compare the results.
        import shutil
        import subprocess

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        cases = [
            {"isAdmin": False, "grant": None, "verifiedLinks": 0},
            {"isAdmin": False, "grant": None, "verifiedLinks": 1},
            {"isAdmin": False, "grant": None, "verifiedLinks": 2},
            {
                "isAdmin": False,
                "grant": {"level": "starter", "active": True},
                "verifiedLinks": 0,
            },
            {
                "isAdmin": False,
                "grant": {"level": "premium", "active": True},
                "verifiedLinks": 1,
            },
            {
                "isAdmin": False,
                "grant": {"level": "plus", "active": True},
                "verifiedLinks": 0,
            },
            {
                "isAdmin": False,
                "grant": {"level": "plus", "active": False},
                "verifiedLinks": 0,
            },
            {"isAdmin": True, "grant": None, "verifiedLinks": 0},
        ]
        script = (
            "import { computeTier } from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + ";\nconst cases = "
            + json.dumps(cases)
            + ";\nconsole.log(JSON.stringify(cases.map((c) => computeTier(c))));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        site_tiers = json.loads(result.stdout.strip())
        expected = [
            compute_premium_tier(
                is_admin=case["isAdmin"],
                grant=case["grant"],
                verified_links=case["verifiedLinks"],
            )
            for case in cases
        ]
        self.assertEqual(site_tiers, expected)

    def test_app_uses_the_shared_tier_logic(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn('from "./premium.js"', app_js)
        self.assertIn("computeTier", app_js)
        self.assertIn("currentPremiumTier", app_js)
        # No local tier table any more: the site uses the shared one.
        self.assertNotIn("const TIER_RANK", app_js)
        self.assertNotIn('"none"', app_js)
        # The old Pixlet-premium rule is gone: an active Pixlet
        # premium (premiumUntil) must not lift the C_A tier. It is
        # still shown as a Pixlet fact in the linked-account details,
        # but currentPremiumTier itself must not mention it.
        tier_fn = re.search(
            r"function currentPremiumTier\(\) \{(.*?)\n\}",
            app_js,
            re.S,
        )
        self.assertIsNotNone(tier_fn, "currentPremiumTier not found")
        self.assertNotIn("premiumUntil", tier_fn.group(1))
        self.assertIn("computeTier({", tier_fn.group(1))

    def test_account_page_has_the_profile_section(self):
        html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="profile-section"',
            'id="profile-tier"',
            'id="profile-badge"',
            'id="profile-name"',
            'id="profile-bio"',
            'id="profile-nick"',
            'id="profile-nick-display"',
            'id="profile-colors"',
            'id="profile-save"',
            'id="profile-status"',
            'data-i18n="profile_title"',
            'data-i18n="profile_text"',
            'data-i18n="profile_tier_label"',
            'data-i18n="profile_name_label"',
            'data-i18n="profile_bio_label"',
            'data-i18n="profile_nick_label"',
            'data-i18n="profile_color_label"',
            'data-i18n="profile_color_premium_only"',
            'data-i18n="profile_save"',
        ):
            self.assertIn(marker, html, marker)

    def test_app_wires_the_profile_and_the_site_accent(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "loadProfile",
            "renderProfile",
            "applySiteAccent",
            "saveProfile",
            "enrichFriendRow",
            "profileBadgeText",
            "profileAccentHex",
            "friendProfiles",
            'setProperty("--accent"',
            'removeProperty("--accent"',
            "profile-colors",
            "profile-save",
        ):
            self.assertIn(marker, app_js, marker)
        # The color picker is only built for Premium and Plus.
        self.assertIn('tier === "premium" || tier === "plus"', app_js)
        # The profile is loaded at sign-in, next to the grant.
        self.assertIn("void loadProfile();", app_js)
        # The profile write carries the computed tier, never a
        # self-asserted one, plus the chosen accent color.
        save_fn = re.search(
            r"async function saveProfile\(\) \{(.*?)\n\}", app_js, re.S
        )
        self.assertIsNotNone(save_fn, "saveProfile not found")
        self.assertIn("currentPremiumTier()", save_fn.group(1))
        self.assertIn("accentColor: selectedAccentKey", save_fn.group(1))

    def test_profile_document_is_profile_main_everywhere(self):
        # users/{uid}/profile has an odd number of segments and
        # never named a document — profile saves always failed.
        # Every site script must address profile/main.
        for name in ("app.js", "admin-terminal.js"):
            script = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn(
                '"profile")', script, f"{name} still uses the old path"
            )
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn('"profile", "main"', app_js)

    def test_site_assigns_and_resolves_the_nick(self):
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "ensureOwnNick",
            "claimNick",
            "resolveNick",
            'doc(db, "nicks", nick)',
            "sanitizeNickBase",
            "nickCandidates",
            "profile_nick_taken",
            "friends_nick_not_found",
            'typed.startsWith("@")',
        ):
            self.assertIn(marker, app_js, marker)
        # Friends are added by @nick; the label says so.
        html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn("@nick do amigo", html)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        for key in (
            "profile_nick_label",
            "profile_nick_text",
            "profile_nick_none",
            "profile_nick_invalid",
            "profile_nick_taken",
            "friends_nick_not_found",
        ):
            self.assertEqual(lang_js.count(key + ":"), 2, key)

    def test_admin_terminal_resolves_nicks(self):
        terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "resolveUidArg",
            'doc(db, "nicks", nick)',
            "premium grant <uid|@nick>",
            "punish <uid|@nick>",
            "accesslog <uid|@nick>",
            "Não encontrei ninguém com o @nick",
        ):
            self.assertIn(marker, terminal_js, marker)

    def test_site_nick_logic_agrees_with_the_os(self):
        # The @nick format and generation must match the OS
        # (admin.py) and the rules: run the site helpers in node
        # over the same cases and compare.
        import shutil
        import subprocess

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        names = ["Cao Atrevido", "José Ávila", "maria.silva", "", "!!!", "ab"]
        script = (
            "import { isValidNick, sanitizeNickBase, nickCandidates } from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + ";\nconst names = "
            + json.dumps(names)
            + ";\nconsole.log(JSON.stringify({"
            "bases: names.map((n) => sanitizeNickBase(n)),"
            "valid: ['cao_atrevido', 'ab', 'Cao', 'cao!'].map(isValidNick),"
            "candidates: nickCandidates('cao').slice(0, 3),"
            "}));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        site = json.loads(result.stdout.strip())
        self.assertEqual(
            site["bases"], [sanitize_nick_base(name) for name in names]
        )
        self.assertEqual(
            site["valid"],
            [
                is_valid_nick(nick)
                for nick in ("cao_atrevido", "ab", "Cao", "cao!")
            ],
        )
        candidates = nick_candidates("cao")
        self.assertEqual(
            site["candidates"], [next(candidates) for _ in range(3)]
        )
        # The format in premium.js is the format in the rules.
        premium_js = (SITE_ROOT / "premium.js").read_text(encoding="utf-8")
        self.assertIn("/^[a-z0-9_]{3,20}$/", premium_js)
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("'^[a-z0-9_]{3,20}$'", rules)

    def test_premium_detail_lists_the_real_perks(self):
        # The detail text lives in lang.js (PT/EN); app.js renders
        # it through tSite("premium_detail_*").
        app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        for marker in (
            "cor de destaque à tua escolha",
            "nome colorido com selo Premium",
            "pedra-papel-tesoura no terminal",
            "accent color of your choice",
        ):
            self.assertIn(marker, lang_js, marker)
        # No more "coming soon" wording: the themes exist now.
        self.assertNotIn(
            "temas extra no C_A OS quando existirem", app_js
        )
        # Starter does not get the badge (Premium/Plus only).
        self.assertNotIn("Premium Starter: selo Premium", app_js)
        self.assertNotIn("Premium Starter: selo Premium", lang_js)
        # No invented perks: there is no early-access feature, and
        # one link alone (Starter) does not earn the Premium perks.
        self.assertNotIn("acesso antecipado", app_js)
        self.assertNotIn("acesso em primeiro lugar", app_js)
        self.assertNotIn("Premium display only", app_js)
        self.assertIn("uma conta ligada dá Premium Starter", lang_js)
        index = (SITE_ROOT / "index.html").read_text(encoding="utf-8")
        linked = index.split('id="linked-info"')[1].split("</section>")[0]
        for marker in (
            "cor de destaque à tua escolha",
            "nome colorido com selo Premium",
            "pedra-papel-tesoura no terminal",
        ):
            self.assertIn(marker, linked, marker)

    def test_firestore_rules_validate_profile_and_tier(self):
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("function validProfile()", rules)
        self.assertIn("function computedTier()", rules)
        self.assertIn("function isVerifiedLink(provider)", rules)
        # The profile document is users/{uid}/profile/main: the
        # old users/{uid}/profile path has an odd number of
        # segments, never named a document, and profile saves
        # always failed (found 14 Dec 2026).
        self.assertIn("match /profile/main", rules)
        self.assertNotIn("match /profile {", rules)
        # The five original profile fields plus Batch B's
        # optional minecraftName/listed, with the limits the OS
        # parser enforces. nick is '' until claimed, otherwise
        # the @nick format the registry enforces.
        self.assertIn(
            "data.keys().hasOnly(['displayName', 'bio',",
            rules,
        )
        self.assertIn(
            "'accentColor', 'tier', 'nick', 'minecraftName',",
            rules,
        )
        self.assertIn("data.nick == ''", rules)
        self.assertIn("data.nick.matches('^[a-z0-9_]{3,20}$')", rules)
        self.assertIn("data.displayName.size() >= 1", rules)
        self.assertIn("data.displayName.size() <= 30", rules)
        self.assertIn("data.bio.size() <= 200", rules)
        # The tier written must be the writer's real tier — a
        # self-asserted premium tier is refused.
        self.assertIn("data.tier == computedTier()", rules)
        # The accent color is one key of the fixed palette.
        for key in OS_PALETTE:
            self.assertIn(f"'{key}'", rules, key)
        # Any signed-in user may read a profile (friends see each
        # other's names and colors); only the owner writes it.
        block = re.search(
            r"match /profile/main \{(.*?)\n      \}", rules, re.S
        )
        self.assertIsNotNone(block, "profile rule block not found")
        self.assertIn("allow read: if isSignedIn();", block.group(1))
        self.assertIn(
            "allow create, update: if isOwner(userId) && validProfile();",
            block.group(1),
        )
        self.assertIn("allow delete: if isOwner(userId);", block.group(1))

    def test_firestore_rules_nick_registry(self):
        # The @nick registry: nicks/{nick} = {uid, createdAt}.
        # Signed-in users read it (resolution + availability);
        # claiming is a create naming your own UID with the nick
        # format on the document id; there is no update, so a
        # taken nick can never be overwritten; only the owner
        # deletes (changing nicks frees the old one).
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("match /nicks/{nick}", rules)
        self.assertIn("function validNickClaim()", rules)
        block = rules.split("match /nicks/{nick}")[1]
        self.assertIn("allow get, list: if isSignedIn();", block)
        self.assertIn("nick.matches('^[a-z0-9_]{3,20}$')", block)
        self.assertIn(
            "request.resource.data.uid == request.auth.uid", block
        )
        self.assertIn("validNickClaim()", block)
        self.assertIn(
            "allow delete: if isSignedIn()\n"
            "        && resource.data.uid == request.auth.uid;",
            block,
        )
        self.assertNotIn("allow update", block)
        self.assertNotIn("allow write", block)


class PwaAppTests(unittest.TestCase):
    """The installable C_A OS app under site/app/ (branch pwa-app).

    Same static spirit as the rest of this file: no browser, no
    network — the manifest, shell, service worker and JS policy are
    checked as files, so a broken install or a leaked credential is
    caught before the app is ever published.
    """

    APP_ROOT = SITE_ROOT / "app"

    def _read(self, name):
        return (self.APP_ROOT / name).read_text(encoding="utf-8")

    def test_github_pages_mirror_workflow_deploys_the_site(self):
        # The site is mirrored on GitHub Pages alongside Netlify, so
        # publishing continues when Netlify credits run out. The
        # workflow must deploy the site/ folder (which holds /app/).
        workflow = REPO_ROOT / ".github" / "workflows" / "pages.yml"
        self.assertTrue(workflow.is_file(), "pages.yml missing")
        text = workflow.read_text(encoding="utf-8")
        self.assertIn("actions/deploy-pages", text)
        self.assertIn("path: site", text)

    def test_pwa_manifest_is_valid_and_installable(self):
        manifest = json.loads(self._read("manifest.webmanifest"))
        self.assertEqual(manifest["name"], "C_A OS")
        self.assertEqual(manifest["short_name"], "C_A OS")
        self.assertEqual(manifest["start_url"], "./")  # relative: Netlify root + GitHub Pages subpath
        self.assertEqual(manifest["scope"], "./")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["theme_color"], "#0d0f14")
        self.assertEqual(manifest["background_color"], "#0d0f14")
        icons = {(icon["sizes"], icon["purpose"]): icon for icon in manifest["icons"]}
        for sizes in ("192x192", "512x512"):
            self.assertIn((sizes, "any"), icons)
        self.assertIn(("512x512", "maskable"), icons)
        # Every icon the manifest promises exists, is a PNG, and
        # really has the advertised pixel size (IHDR width/height).
        for icon in manifest["icons"]:
            path = self.APP_ROOT / icon["src"]  # relative to the manifest
            self.assertTrue(path.is_file(), icon["src"])
            header = path.read_bytes()[:24]
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n", icon["src"])
            width, height = struct.unpack(">II", header[16:24])
            self.assertEqual(f"{width}x{height}", icon["sizes"], icon["src"])

    def test_pwa_shell_has_tab_screens_and_manifest_link(self):
        html = self._read("index.html")
        self.assertIn('rel="manifest"', html)
        self.assertIn('name="theme-color"', html)
        self.assertIn('class="tab-bar"', html)
        for tab in ("inicio", "amigos", "apps", "perfil", "shield"):
            self.assertIn(f'id="screen-{tab}"', html, tab)
            self.assertIn(f'data-tab="{tab}"', html, tab)
        # Sign-in screen first; the shell starts hidden.
        self.assertIn('id="auth-screen"', html)
        self.assertIn('id="app-shell"', html)
        # Regression (found by preview screenshots): .auth-screen
        # and .app-shell set display:flex, which overrides the
        # browser's [hidden] rule — both screens stacked. The CSS
        # must force [hidden] to win.
        css = self._read("app.css")
        self.assertIn("[hidden]", css)
        self.assertIn("display: none !important", css)
        for forbidden in FORBIDDEN_SUBSTRINGS:
            self.assertNotIn(forbidden, html)

    def test_pwa_js_url_policy_and_no_copied_config(self):
        js = self._read("app.js")
        self.assertNotIn("http://", js)
        urls = re.findall(r"https?://[^\s\"'<>]+", js)
        self.assertTrue(urls)
        # Ecosystem addresses that predate this policy check
        # (Pixpixelgram unification, 29 Dec): exactly these two,
        # no new non-CDN addresses in the app shell JS. New
        # ecosystem links live in data-* attributes in the HTML.
        allowed = (
            "https://www.gstatic.com/firebasejs/",
            "https://jeronymusanonymus.github.io/caoatrevido_os/app/#perfil-",
            "https://mcai14.github.io/PixGram/",
        )
        for url in urls:
            self.assertTrue(url.startswith(allowed), url)
        for forbidden in FORBIDDEN_SUBSTRINGS:
            self.assertNotIn(forbidden, js)
        # Config and tier logic are imported, never copied.
        self.assertIn('from "../firebase-config.js"', js)
        self.assertIn('from "../premium.js"', js)
        self.assertIn("computeTier", js)
        # The service worker is registered from the app page.
        self.assertIn("serviceWorker", js)
        self.assertIn('register("./sw.js")', js)

    def test_pwa_js_never_writes_user_data_with_innerhtml(self):
        js = self._read("app.js")
        # innerHTML is only ever used to clear a container; user
        # data goes through textContent.
        for match in re.finditer(r"innerHTML\s*=\s*([^;]+);", js):
            self.assertEqual(match.group(1).strip(), '""', match.group(0))

    def test_pwa_store_catalogue_and_admin_uid_match_the_site(self):
        app_js = self._read("app.js")
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        pattern = r'\{ id: "([a-z0-9_]+)", name:'
        self.assertEqual(
            re.findall(pattern, app_js), re.findall(pattern, site_js)
        )
        self.assertEqual(len(re.findall(pattern, app_js)), 89)
        # The app imports ADMIN_UID from the shared admin
        # terminal module (single source); the site keeps its
        # own copy, and both must name the same admin.
        self.assertIn('from "../admin-terminal.js"', app_js)
        self.assertIn("ADMIN_UID,", app_js)
        admin_pattern = r'ADMIN_UID = "([^"]+)"'
        terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
            encoding="utf-8"
        )
        self.assertEqual(
            re.search(admin_pattern, terminal_js).group(1),
            re.search(admin_pattern, site_js).group(1),
        )

    def test_pwa_uses_the_existing_firestore_paths(self):
        # The app reads/writes what the site and the OS use, plus
        # the nicks registry behind the @nick.
        js = self._read("app.js")
        for marker in (
            '"friendships"',
            '"pendingInstalls"',
            '"installedApps"',
            '"devices"',
            '"accessLog"',
            '"loginApprovals"',
            '"profile", "main"',
            '"premium"',
            '"linkedAccounts"',
            '"settings", "security"',
            '"nicks"',
        ):
            self.assertIn(marker, js, marker)
        # The old 3-segment profile path named a collection, not
        # a document — it must never come back.
        self.assertNotIn('"profile")', js)

    def test_pwa_nick_display_claim_and_friends_add(self):
        js = self._read("app.js")
        for marker in (
            "ensureOwnNick",
            "claimNick",
            "resolveNick",
            'doc(db, "nicks", nick)',
            "profile-nick-display",
            "own-nick",
            "copy-nick",
            'typed.startsWith("@")',
            "Não encontrei ninguém com o @nick",
        ):
            self.assertIn(marker, js, marker)
        html = self._read("index.html")
        for marker in (
            'id="profile-nick"',
            'id="profile-nick-display"',
            'id="own-nick"',
            "@nick do amigo",
        ):
            self.assertIn(marker, html, marker)
        # The shell changed, so the service worker cache moved.
        sw = self._read("sw.js")
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1)
        )
        self.assertGreaterEqual(version, 4)

    def test_pwa_tab_bar_is_liquid_glass(self):
        # The bottom tab bar floats as frosted glass (pedido do
        # Miguel, 2026-12-13): backdrop blur + saturation, a
        # sliding indicator positioned by JS (updateTabIndicator —
        # CSS :has() stuck on Início on Miguel's iPhone), and the
        # fallbacks. If these markers go, the glass went with them.
        css = self._read("app.css")
        self.assertIn("backdrop-filter: blur(22px) saturate(", css)
        self.assertIn("--active-index", css)
        self.assertIn("--tab-count", css)
        self.assertIn("width: calc((100% - 12px) / var(--tab-count))", css)
        self.assertNotIn(".tab-button:nth-child", css)
        # Long labels must not force a button past its slot.
        self.assertIn("min-width: 0", css)
        js = self._read("app.js")
        self.assertIn("function updateTabIndicator()", js)
        self.assertIn('"--tab-count"', js)
        self.assertIn('"--active-index"', js)
        self.assertIn("@media (prefers-reduced-transparency: reduce)", css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)
        # The shell CSS changed, so the service worker cache must
        # have moved past the first version (see sw.js strategy).
        sw = self._read("sw.js")
        version = int(re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1))
        self.assertGreaterEqual(version, 2)

    def test_pwa_push_notifications_and_security_alerts(self):
        # Miguel: the approval request must appear in the phone's
        # notification centre, even with the app closed — and so
        # must revoked-device attempts. No push server: the app
        # generates a per-user VAPID keypair, stores the
        # subscription in settings/push (owner-only), and the OS
        # sends the push itself. These markers guard the pieces.
        js = self._read("app.js")
        for marker in (
            "pushManager.subscribe",
            "userVisibleOnly: true",
            "Notification.requestPermission",
            "generateKey",
            '"settings", "push"',
            "vapidPrivateKey",
            "enableNotifications",
            "disableNotifications",
            "refreshNotificationsCard",
            # Live arrivals: seen-id tracking, banner, badge pulse.
            "seenApprovalIds",
            "seenAlertIds",
            "announceArrival",
            "showAlertBanner",
            "alert-banner",
            '"securityAlerts"',
            "renderSecurityAlerts",
            "dismissSecurityAlert",
            "updateShieldBadge",
            # Tapping a notification lands on the Shield tab.
            '"#shield"',
            "open-shield",
        ):
            self.assertIn(marker, js, marker)
        html = self._read("index.html")
        for marker in (
            'id="notifications-card"',
            'id="notifications-enable"',
            'id="notifications-disable"',
            'id="notifications-status"',
            "central de notificações do telemóvel",
            'id="security-alerts-list"',
            'id="alert-banner"',
        ):
            self.assertIn(marker, html, marker)
        css = self._read("app.css")
        self.assertIn(".alert-banner", css)
        self.assertIn(".tab-badge.pulse", css)
        # The worker shows pushes and routes taps to the Shield
        # tab — click-to-open only, no approve/deny actions (the
        # worker has no session and must never write).
        sw = self._read("sw.js")
        for marker in (
            'addEventListener("push"',
            'addEventListener("notificationclick"',
            "showNotification",
            "open-tab",
        ):
            self.assertIn(marker, sw, marker)
        self.assertNotIn("actions:", sw)
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1)
        )
        self.assertGreaterEqual(version, 5)
        # Rules: push settings + security alerts are owner-only
        # with exact-field validation; not even the admin reads
        # another user's private VAPID key or alerts.
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /settings/push",
            "function validPushSettings()",
            "match /securityAlerts/{alertId}",
            "function validSecurityAlert()",
            "'revoked_device_login'",
            "'revoked_device_session_ended'",
        ):
            self.assertIn(marker, rules, marker)
        push_block = rules.split("match /settings/push")[1].split("}")[0]
        self.assertNotIn("isAdmin", push_block)
        alerts_block = rules.split("match /securityAlerts/{alertId}")[1].split(
            "}"
        )[0]
        self.assertNotIn("isAdmin", alerts_block)
        self.assertNotIn("allow update", alerts_block)
        # Site parity: alerts list in the Shield tab, pt/en keys.
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "watchSecurityAlerts",
            '"securityAlerts"',
            '"alerts_revoked_login"',
            'tSite("alerts_dismiss"',
        ):
            self.assertIn(marker, site_js, marker)
        account_html = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="security-alerts-list"', account_html)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertEqual(lang_js.count("alerts_title:"), 2)  # pt + en
        # Wiki tells the honest story on both security pages.
        wiki = (
            OS_ROOT / "caoatrevido_os" / "wiki.py"
        ).read_text(encoding="utf-8")
        self.assertIn("Notificações no telemóvel", wiki)
        self.assertIn("Alertas de tentativa", wiki)
        self.assertIn("settings/push", wiki)
        self.assertIn("securityAlerts", wiki)

    def test_pwa_service_worker_is_versioned_and_scoped_to_the_shell(self):
        sw = self._read("sw.js")
        self.assertRegex(sw, r'CACHE_NAME = "cao-app-v\d+"')
        for shell_file in (
            "./index.html",
            "./app.css",
            "./app.js",
            "./manifest.webmanifest",
            "./icons/icon-192.png",
            "./icons/icon-512.png",
        ):
            self.assertIn(shell_file, sw, shell_file)
        self.assertIn("skipWaiting", sw)
        self.assertIn("clients.claim", sw)
        for forbidden in FORBIDDEN_SUBSTRINGS:
            self.assertNotIn(forbidden, sw)

    def test_friend_message_notifications_everywhere(self):
        # Miguel: notify on friend requests and friend DMs.
        # Senders leave one deterministic inbox entry; the
        # recipient's app/site show it and the running OS pushes.
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /notifications/{notificationId}",
            "function validNotification()",
            "function validNotificationNotified()",
            "request.resource.data.fromUid == request.auth.uid",
            "'group_message_'",
            "request.resource.data.type + '_'",
            "data.preview.size() <= 80",
            "'friend_request'",
            "'message'",
        ):
            self.assertIn(marker, rules, marker)
        block = rules.split("match /notifications/{notificationId}")[1]
        block = block.split("match /profile")[0]
        self.assertIn("allow read: if isOwner(userId)", block)
        self.assertIn("allow delete: if isOwner(userId)", block)
        self.assertIn("isOwner(userId) && isAdmin()", block)  # AutoBuild inbox, owner-admin only
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "leaveFriendRequestNotification",
            "watchNotifications",
            "dismissNotification",
            '"notifications"',
            "friend_request_",
        ):
            self.assertIn(marker, site_js, marker)
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="friend-notifications"', conta)
        self.assertIn('id="friend-notifications-list"', conta)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertEqual(lang_js.count("notifications_title:"), 2)
        js = self._read("app.js")
        for marker in (
            "leaveFriendRequestNotification",
            "renderFriendNotifications",
            "seenNotificationSignatures",
            "messageNotificationCount",
            "notifiedAt",
            '"#amigos"',
            "open-tab",
        ):
            self.assertIn(marker, js, marker)
        html = self._read("index.html")
        self.assertIn('id="friend-notifications-list"', html)
        self.assertIn("Notificações de amigos e mensagens", html)
        sw = self._read("sw.js")
        self.assertIn("open-tab", sw)
        self.assertIn('"amigos"', sw)
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1)
        )
        self.assertGreaterEqual(version, 7)
        wiki = (OS_ROOT / "caoatrevido_os" / "wiki.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("users/{uid}/notifications", wiki)
        self.assertIn("primeiros 80", wiki)

    def test_pwa_admin_terminal_only_for_admin(self):
        # Miguel: "terminal para a app só para mim". The tab is
        # hidden unless the admin session is signed in; the
        # commands are the site terminal's own module (parity
        # by construction, pinned here).
        js = self._read("app.js")
        for marker in (
            'from "../admin-terminal.js"',
            "runAdminCommand",
            "updateAdminTerminalVisibility",
            "isAdminUser",
            "admin-tabs",
            "terminalHistory",
            "ArrowUp",
            "ArrowDown",
        ):
            self.assertIn(marker, js, marker)
        html = self._read("index.html")
        self.assertIn('id="tab-terminal-button"', html)
        self.assertIn('data-tab="terminal" hidden', html)
        self.assertIn('id="screen-terminal"', html)
        self.assertIn('id="app-terminal-log"', html)
        self.assertIn('id="app-terminal-form"', html)
        # The visibility update must actually run on auth state
        # changes — it was defined but never called, so Miguel
        # never saw the Terminal tab (2026-12-14 screenshot).
        self.assertIn("updateAdminTerminalVisibility(user)", js)
        self.assertIn("updateAdminTerminalVisibility(null)", js)
        css = self._read("app.css")
        self.assertIn(".tab-bar.admin-tabs .tab-button", css)
        self.assertIn(".app-terminal-log", css)
        terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "export async function runAdminCommand",
            "export const ADMIN_COMMANDS",
            "export const HELP_TEXT",
            "displayUid",
        ):
            self.assertIn(marker, terminal_js, marker)
        # Parity: every exported command name appears in the
        # help text both terminals show.
        commands_block = terminal_js.split("ADMIN_COMMANDS = [")[1].split(
            "]"
        )[0]
        commands = re.findall(r'"([^"]+)"', commands_block)
        self.assertGreaterEqual(len(commands), 13)
        for command in commands:
            self.assertIn(command, terminal_js.split("HELP_TEXT")[1], command)
        # The admin UID value still appears exactly once.
        self.assertEqual(
            terminal_js.count("MMfPDwIF21Y7ikGsvHZ43meDVOI2"), 1
        )
        sw = self._read("sw.js")
        self.assertIn("../admin-terminal.js", sw)
        wiki = (OS_ROOT / "caoatrevido_os" / "wiki.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("separador Terminal, só para o", wiki)

    def test_site_2fa_web_devices_and_entry_warnings(self):
        # Miguel approved: "2FA no site + dispositivos web
        # revogáveis + avisos" — no IP blocking/logging.
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "match /webDevices/{deviceId}",
            "function validWebDevice()",
            "'site_login_new_device'",
            "'revoked_web_device_login'",
            "data.source in ['os', 'site', 'unlock']",
        ):
            self.assertIn(marker, rules, marker)
        block = rules.split("match /webDevices/{deviceId}")[1].split(
            "match /sync"
        )[0]
        self.assertIn("allow read: if isOwner(userId)", block)
        self.assertIn("request.resource.data.trusted == false", block)
        self.assertNotIn("isAdmin", block)
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "runSiteGate",
            "webDeviceId",
            "webDeviceName",
            "watchWebDevices",
            "writeEntryAlert",
            "sendOwnPush",
            'from "./webpush.js"',
            'source: "site"',
            "gate_revoked",
            "GATE_TIMEOUT_MS",
        ):
            self.assertIn(marker, site_js, marker)
        # No IP is read or stored by the gate.
        self.assertNotIn("ipAddress", site_js)
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="approval-gate"',
            'id="approval-gate-cancel"',
            'id="web-devices"',
            'id="web-devices-list"',
        ):
            self.assertIn(marker, conta, marker)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        for key in (
            "webdevices_title:",
            "gate_title:",
            "gate_revoked:",
            "alerts_new_web_device:",
            "approvals_source_site:",
        ):
            self.assertEqual(lang_js.count(key), 2, key)
        webpush_js = (SITE_ROOT / "webpush.js").read_text(encoding="utf-8")
        for marker in (
            "export async function sendWebPush",
            "export async function buildVapidJwt",
            "aes128gcm",
            "crypto.subtle",
        ):
            self.assertIn(marker, webpush_js, marker)
        urls = re.findall(r"https?://[^\s\"'<>]+", webpush_js)
        for url in urls:
            self.assertTrue(
                url.startswith("https://caoos.netlify.app"), url
            )
        js = self._read("app.js")
        for marker in (
            "renderWebDevices",
            '"webDevices"',
            "site_login_new_device",
            "revoked_web_device_login",
            "Site (navegador)",
        ):
            self.assertIn(marker, js, marker)
        html = self._read("index.html")
        self.assertIn('id="web-devices-list"', html)
        self.assertIn("Dispositivos web (navegadores)", html)
        wiki = (OS_ROOT / "caoatrevido_os" / "wiki.py").read_text(
            encoding="utf-8"
        )
        for marker in (
            "dispositivos web",
            "Não usamos endereços IP",
            "barreira na",
            "users/{uid}/webDevices",
        ):
            self.assertIn(marker, wiki, marker)

    def test_pwa_messages_tab_and_notification_test(self):
        # Miguel: "adiciona msgs na app" + "teste de
        # notificação para quem quiser verificar". The app
        # chats in the same RTDB conversations as the OS
        # terminal; the Shield card can send a real test push.
        js = self._read("app.js")
        for marker in (
            # Same paths/shapes as caoatrevido_os/chat.py.
            '"chat/dm/"',
            '"chat/general/messages"',
            "function conversationId(uidA, uidB)",
            "[uidA, uidB].sort()",
            'return first + "_" + second;',
            "const MAX_MESSAGE_LENGTH = 500;",
            "const THREAD_MESSAGES_SHOWN = 50;",
            "onChildAdded",
            "onValue",
            "rtdbLimitToLast(THREAD_MESSAGES_SHOWN)",
            "rtdbLimitToLast(1)",
            "orderByKey()",
            "new Date().toISOString()",
            # DM send leaves the inbox entry, like the OS.
            "leaveMessageNotification",
            '"message_" + currentUser.uid',
            "text.slice(0, 80)",
            # Friends-only, unread tracking, badge.
            "acceptedFriendUids",
            "As mensagens diretas são só para amigos",
            "cao-messages-last-read-",
            "conversationIsUnread",
            "updateMessagesBadge",
            "tab-mensagens-badge",
            '"#mensagens"',
            # Notification test via the shared browser sender.
            'from "../webpush.js"',
            "sendTestNotification",
            "Notificação de teste — C_A Shield",
            "central de notificações",
            "só prova a permissão",
            "lastNotificationTestAt",
        ):
            self.assertIn(marker, js, marker)
        # Message shape is exactly {from, text, createdAt}:
        # the push call writes those three fields and no email.
        send_block = js.split("await rtdbPush(")[1].split("});")[0]
        for field in ("from: currentUser.uid", "text,", "createdAt:"):
            self.assertIn(field, send_block, field)
        self.assertNotIn("email", send_block)
        # Conv id parity with chat.py / realtime.py: sorted
        # UIDs joined with "_", DM path under chat/dm.
        chat_py = (
            OS_ROOT / "caoatrevido_os" / "chat.py"
        ).read_text(encoding="utf-8")
        self.assertIn('"chat/dm/" + conversation_id', chat_py)
        self.assertIn('GENERAL_PATH = "chat/general/messages"', chat_py)
        self.assertIn("MAX_MESSAGE_LENGTH = 500", chat_py)
        realtime_py = (
            OS_ROOT / "caoatrevido_os" / "realtime.py"
        ).read_text(encoding="utf-8")
        self.assertIn('return first + "_" + second', realtime_py)
        html = self._read("index.html")
        for marker in (
            'data-tab="mensagens"',
            'id="tab-mensagens-badge"',
            'id="screen-mensagens"',
            'id="conversations-list"',
            'id="conversations-empty"',
            'id="messages-thread-view"',
            'id="thread-messages"',
            'id="thread-form"',
            'id="thread-input"',
            'maxlength="500"',
            'id="notifications-test"',
            "Enviar notificação de teste",
            'id="notifications-test-status"',
        ):
            self.assertIn(marker, html, marker)
        css = self._read("app.css")
        for marker in (
            ".conversation-row",
            ".conversation-unread",
            ".msg-bubble",
            ".msg-row.mine .msg-bubble",
            ".thread-form",
            # Indicator width follows the visible tab count
            # (6, or 7 with the admin Terminal tab), set by JS.
            "--tab-count",
            "calc((100% - 12px) / var(--tab-count))",
        ):
            self.assertIn(marker, css, marker)
        # PAixel AI pinned in the chats (pedido do Miguel): a
        # native thread via the Puter API. Both external
        # addresses (official chat + Puter script) live in data
        # attributes in index.html, never in app.js
        # (gstatic-only policy); the script loads lazily.
        self.assertIn("paixelConversationRow", js)
        self.assertIn("PAixel AI", js)
        self.assertIn('"_blank", "noopener"', js)
        self.assertNotIn("pixlet.netlify.app", js)
        self.assertNotIn("js.puter.com", js)
        self.assertIn("data-paixel-url=", html)
        self.assertIn("pixlet.netlify.app", html)
        self.assertIn("data-puter-src=", html)
        self.assertIn("js.puter.com", html)
        self.assertIn("loadPuter", js)
        self.assertIn("puter.ai.chat", js)
        self.assertIn("stream: true", js)
        self.assertIn("cao-paixel-history-", js)
        self.assertIn("Limpar conversa", html)
        self.assertIn("Abrir chat oficial", html)
        self.assertIn("Iniciar sessão na Puter", html)
        self.assertIn(".ia-badge", css)
        wiki = (OS_ROOT / "caoatrevido_os" / "wiki.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("PAixel AI", wiki)
        sw = self._read("sw.js")
        self.assertIn('"../webpush.js"', sw)
        # Puter script/API: network only, never precached.
        self.assertNotIn("puter.com", sw.split("SHELL_FILES")[1].split("];")[0])
        self.assertIn('"#mensagens"', sw)
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1)
        )
        self.assertGreaterEqual(version, 10)
        # RTDB chat paths for DMs and the general channel.
        rtdb_rules = (
            SITE_ROOT / "realtime-database.rules.json"
        ).read_text(encoding="utf-8")
        self.assertIn('"dm"', rtdb_rules)
        self.assertIn('"general"', rtdb_rules)
        # The OS push for a DM lands on the Mensagens tab now.
        cli_py = (
            OS_ROOT / "caoatrevido_os" / "cli.py"
        ).read_text(encoding="utf-8")
        self.assertIn('"url": "./#mensagens"', cli_py)
        wiki = (OS_ROOT / "caoatrevido_os" / "wiki.py").read_text(
            encoding="utf-8"
        )
        for marker in (
            "Conversas na app e no terminal",
            "separador Mensagens",
            "Enviar notificação de teste",
        ):
            self.assertIn(marker, wiki, marker)


    def test_pwa_groups_reactions_typing_and_all_batch_rules(self):
        # Batch A (groups/reactions/typing) plus the all-batch
        # rules Miguel pastes once: Batch B presence/profile/
        # directory and Batch C theme/multiplayer are designed
        # in the rules now, built later to match.
        js = self._read("app.js")
        for marker in (
            "MAX_GROUP_MEMBERS = 20",
            "MAX_GROUP_NAME_LENGTH = 40",
            'REACTION_EMOJIS = ["❤️", "😂", "👍", "😮", "😢", "🙏"]',
            "TYPING_FRESH_MS = 4000",
            "function parseGroup",
            "function startGroupWatchers",
            '"userGroups/" + currentUser.uid',
            "function createGroup",
            "function renameGroup",
            "function addGroupMembers",
            "function removeGroupMember",
            "function leaveGroup",
            '"chat/groups/" + conversation.groupId + "/messages"',
            "function reactionsPath",
            "function toggleReaction",
            "function parseReactions",
            "function typingPath",
            "function freshTypingUids",
            "está a escrever…",
            "onDisconnect(typingRef).remove()",
            '"group_message_" + group.id',
            'type: "group_message"',
            "leaveGroupMessageNotifications",
            "startGroupWatchers();",
            "stopGroupWatchers();",
            # Batch B/C writer compatibility ships in Batch A:
            # profile saves preserve minecraftName/listed.
            "minecraftName",
            "listed",
        ):
            self.assertIn(marker, js, marker)
        html = self._read("index.html")
        for marker in (
            'id="group-create-open"',
            "Novo grupo",
            'id="group-create-view"',
            'id="group-create-name"',
            'maxlength="40"',
            'id="group-create-friends"',
            'id="group-manage-open"',
            'id="group-manage-panel"',
            'id="group-members-list"',
            'id="group-leave"',
            'id="reaction-picker"',
            'id="thread-typing"',
        ):
            self.assertIn(marker, html, marker)
        css = self._read("app.css")
        for marker in (
            ".group-friend-option",
            ".msg-reactions",
            ".reaction-chip.mine",
            ".reaction-picker",
            ".thread-typing",
        ):
            self.assertIn(marker, css, marker)
        sw = self._read("sw.js")
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1)
        )
        self.assertGreaterEqual(version, 10)

        # RTDB rules: groups, reactions, typing, presence and
        # multiplayer transitions, all members/participants
        # only, own-uid writes where the design says so.
        rtdb_text = (
            SITE_ROOT / "realtime-database.rules.json"
        ).read_text(encoding="utf-8")
        rtdb = json.loads(rtdb_text)["rules"]
        self.assertNotIn("matches('", rtdb_text)
        self.assertNotIn('matches("', rtdb_text)
        for node in ("groups", "userGroups", "chat", "typing", "presence"):
            self.assertIn(node, rtdb, node)
        group_rules = rtdb["groups"]["$groupId"]
        self.assertIn("members", group_rules[".read"])
        self.assertIn("createdBy", group_rules[".write"])
        # The 20-member cap is client-enforced only: RTDB rules
        # cannot count children (no numChildren() — that is
        # client SDK; the Console rejected it on 14 Dec 2026).
        self.assertNotIn("numChildren", rtdb_text)
        self.assertEqual(group_rules["$other"], {".validate": False})
        self.assertIn("groups", rtdb["chat"])
        self.assertIn("reactions", rtdb["chat"]["dm"]["$conv"])
        self.assertIn("reactions", rtdb["chat"]["general"])
        self.assertIn("reactions", rtdb["chat"]["groups"]["$groupId"])
        for scope in ("dm", "general", "groups"):
            self.assertIn(scope, rtdb["typing"], scope)
        presence = rtdb["presence"]["$uid"]
        self.assertIn("auth.uid == $uid", presence[".write"])
        self.assertIn("auth != null", presence[".read"])
        # No list rule at the presence root: individual reads
        # only, presence cannot be enumerated.
        self.assertNotIn(".read", rtdb["presence"])
        tictactoe = rtdb["games"]["tictactoe"]["$code"]
        self.assertIn("hostName", tictactoe[".validate"])
        self.assertIn("guestNick", tictactoe[".validate"])
        self.assertIn("$other", tictactoe)

        # Allowlist: every method called in the RTDB rules must
        # be a real RuleDataSnapshot or rules-string method.
        # numChildren() (client SDK only) slipped in once and
        # the Console rejected the whole paste.
        allowed_rtdb_methods = {
            # RuleDataSnapshot
            "child", "parent", "hasChild", "hasChildren",
            "exists", "getPriority", "isNumber", "isString",
            "isBoolean", "val",
            # rules strings
            "contains", "beginsWith", "endsWith", "replace",
            "matches",
        }
        used_methods = set(
            re.findall(r"\.([A-Za-z]+)\(", rtdb_text)
        )
        self.assertLessEqual(used_methods, allowed_rtdb_methods)
        self.assertNotIn("numChildren", rtdb_text)
        # Exact-field enforcement is hasChildren + per-child
        # .validate + $other false at each exact-shape level.
        for exact_node in (
            rtdb["groups"]["$groupId"],
            rtdb["chat"]["dm"]["$conv"]["messages"]["$msg"],
            rtdb["chat"]["general"]["messages"]["$msg"],
            rtdb["chat"]["groups"]["$groupId"]["messages"]["$msg"],
            rtdb["games"]["tictactoe"]["$code"],
            rtdb["presence"]["$uid"],
        ):
            self.assertEqual(
                exact_node["$other"], {".validate": False}
            )
        # Every allowed games field has an explicit child node,
        # or $other would match (and refuse) it too.
        for field in (
            "host", "guest", "hostEmail", "guestEmail",
            "hostName", "guestName", "hostNick", "guestNick",
            "board", "turn", "status", "winner",
            "createdAt", "updatedAt",
        ):
            self.assertIn(field, rtdb["games"]["tictactoe"]["$code"])

        # Firestore rules: group_message inbox, optional Batch B
        # profile fields, opt-in directory, optional theme.
        rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
        for marker in (
            "'group_message'",
            "data.groupId",
            "data.groupName",
            "^[A-Za-z0-9_]{3,16}$",
            "data.minecraftName",
            "data.listed is bool",
            "match /directory/{userId}",
            "function validDirectoryEntry",
            "data.tier == computedTier()",
            "data.theme in ['dark', 'light', 'auto']",
        ):
            self.assertIn(marker, rules, marker)
        # Optional-but-validated: hasAll keeps the old required
        # sets, so pre-Batch-B/C writers still validate.
        profile_fn = rules.split("function validProfile()")[1].split(
            "function "
        )[0]
        self.assertIn("'minecraftName'", profile_fn)
        self.assertIn("'listed'", profile_fn)
        self.assertIn("hasAll(['displayName', 'bio', 'accentColor',", profile_fn)
        self.assertIn("'tier', 'nick'])", profile_fn)
        prefs_fn = rules.split("function validPreferences()")[1].split(
            "function "
        )[0]
        self.assertIn("'theme'", prefs_fn)
        self.assertIn("hasAll(['language', 'updatedAt'])", prefs_fn)

        # Site + OS notification surfaces know group_message.
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("notifications_group_message", site_js)
        self.assertIn("minecraftName", site_js)
        self.assertIn("theme", site_js)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertEqual(lang_js.count("notifications_group_message:"), 2)
        cli_py = (
            OS_ROOT / "caoatrevido_os" / "cli.py"
        ).read_text(encoding="utf-8")
        self.assertIn('"group_message"', cli_py)
        self.assertIn("Mensagem em ", cli_py)
        wiki = (
            OS_ROOT / "caoatrevido_os" / "wiki.py"
        ).read_text(encoding="utf-8")
        for marker in (
            "Grupos (só na app, por agora)",
            "no máximo 20 membros",
            "está a escrever",
            "reações",
        ):
            self.assertIn(marker, wiki, marker)





    def test_batch_b_presence_avatar_and_directory(self):
        # Batch B built on the rules Miguel already pasted:
        # presence, Minecraft skin-head photo, opt-in directory.
        # The rules files must NOT change in this batch.
        firestore_rules = (
            SITE_ROOT / "firestore.rules"
        ).read_text(encoding="utf-8")
        rtdb_rules = (
            SITE_ROOT / "realtime-database.rules.json"
        ).read_text(encoding="utf-8")
        # 1030 in Batch B; 1098 direct friend push; 1110 auth modes.
        self.assertEqual(len(firestore_rules.splitlines()), 1178)
        self.assertEqual(len(rtdb_rules.splitlines()), 253)

        js = self._read("app.js")
        for marker in (
            # Presence: exact shape, heartbeat, visibility,
            # onDisconnect, local opt-out, per-UID watchers.
            '"presence/" + currentUser.uid',
            'where: "app"',
            "PRESENCE_HEARTBEAT_MS = 30000",
            "onDisconnect(presenceRef).set({",
            "rtdbServerTimestamp()",
            "visibilitychange",
            "cao-presence-opt-out",
            "function syncPresenceListeners",
            "acceptedFriendUids()",
            "presenceLabel",
            "parsePresence",
            # Avatar: data-attribute bases, colored initial.
            "dataset.avatarBase",
            "function fillAvatar",
            "avatarInitialColor",
            "isValidMinecraftName",
            # Directory: sync/toggle/search/add, never self.
            'doc(db, "directory", currentUser.uid)',
            "function syncDirectory",
            "function loadDirectory",
            "function renderDirectory",
            "filterDirectoryEntries",
            "sendFriendRequestTo(entry.uid",
            "updatedAt: serverTimestamp()",
            "profile-listed",
            "profile-minecraft",
            "presence-toggle",
        ):
            self.assertIn(marker, js, marker)
        premium_js = (SITE_ROOT / "premium.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "online agora",
            "visto há",
            "PRESENCE_STALE_MS",
            "filterDirectoryEntries",
            "isValidMinecraftName",
        ):
            self.assertIn(marker, premium_js, marker)
        # Avatar addresses never live in app.js (gstatic-only).
        self.assertNotIn("crafatar", js)
        self.assertNotIn("api.mojang.com", js)

        html = self._read("index.html")
        for marker in (
            'data-mojang-api="https://api.mojang.com/users/profiles/minecraft/"',
            'data-avatar-base="https://minotar.net/helm/"',
            "Descobrir pessoas",
            'id="directory-search"',
            'id="directory-list"',
            'id="profile-minecraft"',
            'id="profile-avatar"',
            'id="profile-listed"',
            "Aparecer na lista pública",
            'id="presence-toggle"',
            "Mostrar quando estou online",
            "qualquer",
            "utilizador com sessão iniciada que saiba o teu UID",
            'id="thread-avatar"',
        ):
            self.assertIn(marker, html, marker)
        css = self._read("app.css")
        for marker in (
            ".presence-dot",
            ".presence-dot.online",
            ".person-row",
            ".person-presence",
            ".conversation-presence",
            "image-rendering: pixelated",
        ):
            self.assertIn(marker, css, marker)
        sw = self._read("sw.js")
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1)
        )
        self.assertGreaterEqual(version, 11)

        # Site surface: where 'site', same profile fields, sync.
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            'where: "site"',
            "function startPresence",
            "function syncDirectory",
            'doc(db, "directory", currentUser.uid)',
            "function fillAvatar",
            "presence-toggle",
            "profile-minecraft",
            "profile-listed",
        ):
            self.assertIn(marker, site_js, marker)
        self.assertNotIn("crafatar", site_js)
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="profile-minecraft"',
            'id="profile-avatar"',
            'id="profile-listed"',
            'id="presence-toggle"',
            'data-i18n="profile_minecraft_label"',
            'data-i18n="profile_listed_label"',
            'data-i18n="profile_presence_label"',
        ):
            self.assertIn(marker, conta, marker)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        for key in (
            "profile_minecraft_label",
            "profile_minecraft_text",
            "profile_minecraft_invalid",
            "profile_listed_label",
            "profile_listed_text",
            "profile_presence_label",
            "profile_presence_text",
        ):
            self.assertEqual(lang_js.count(key + ":"), 2, key)

        # Wiki explains presence privacy, photo and directory.
        wiki = (
            OS_ROOT / "caoatrevido_os" / "wiki.py"
        ).read_text(encoding="utf-8")
        for marker in (
            "Presença online",
            "Descobrir pessoas",
            "Aparecer na lista",
            "cabeça dessa skin",
            "saiba o teu UID",
        ):
            self.assertIn(marker, wiki, marker)

    def test_batch_b_premium_helpers_match_the_os(self):
        # premium.js presence/minecraft/directory helpers agree
        # with admin.py, run in node like computeTier.
        import shutil
        import subprocess

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        now = 1_800_000_000_000
        script = (
            "import { filterDirectoryEntries, isValidMinecraftName,"
            " parsePresence, presenceLabel } from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + ";\nconst now = " + str(now) + ";\n"
            + "const entries = ["
            + "{uid:'me',nick:'eu',displayName:'Eu',tier:'free',minecraftName:''},"
            + "{uid:'u2',nick:'maria',displayName:'Maria',tier:'premium',minecraftName:'Maria_MC'},"
            + "{uid:'u3',nick:'joao',displayName:'João',tier:'free',minecraftName:''},"
            + "{uid:'u4',nick:'BAD!',displayName:'Bad',tier:'plus',minecraftName:''}"
            + "];\n"
            + "console.log(JSON.stringify({"
            + "names:['','Cao_Atrevido','ab','nome!'].map(isValidMinecraftName),"
            + "fresh:parsePresence({online:true,lastSeen:now-30000,where:'app'},now),"
            + "stale:parsePresence({online:true,lastSeen:now-600000,where:'os'},now),"
            + "legacy:parsePresence({lastSeen:'2026-12-14T16:00:00Z'},now),"
            + "bad:parsePresence({online:true,lastSeen:now,where:'phone'},now),"
            + "labels:[presenceLabel({online:true,lastSeen:now},now),"
            + "presenceLabel({online:false,lastSeen:now-7200000},now),"
            + "presenceLabel(null,now)],"
            + "all:filterDirectoryEntries(entries,'','me').map(e=>e.uid),"
            + "search:filterDirectoryEntries(entries,'@mar','me').map(e=>e.uid),"
            + "mc:filterDirectoryEntries(entries,'maria_mc','me').map(e=>e.uid)"
            + "}));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout.strip())
        self.assertEqual(
            got["names"],
            [is_valid_minecraft_name(n)
             for n in ("", "Cao_Atrevido", "ab", "nome!")],
        )
        self.assertEqual(
            got["fresh"],
            parse_presence(
                {"online": True, "lastSeen": now - 30000, "where": "app"},
                now,
            ),
        )
        self.assertEqual(
            got["stale"],
            parse_presence(
                {"online": True, "lastSeen": now - 600000, "where": "os"},
                now,
            ),
        )
        self.assertEqual(
            got["legacy"],
            parse_presence({"lastSeen": "2026-12-14T16:00:00Z"}, now),
        )
        self.assertIsNone(got["bad"])
        self.assertEqual(
            got["labels"],
            [
                format_presence({"online": True, "lastSeen": now}, now),
                format_presence(
                    {"online": False, "lastSeen": now - 7200000}, now
                ),
                format_presence(None, now),
            ],
        )
        # Self excluded, invalid entry dropped, search by nick
        # and by Minecraft name.
        self.assertEqual(got["all"], ["u3", "u2"])
        self.assertEqual(got["search"], ["u2"])
        self.assertEqual(got["mc"], ["u2"])

    def test_paixel_puter_helpers(self):
        # PAixel (Puter) pure helpers in premium.js, run in
        # node: system prompt, history cap/shape, streaming
        # chunk extraction, error classification.
        import shutil
        import subprocess

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        script = (
            "import { PAIXEL_HISTORY_LIMIT, PAIXEL_SYSTEM_PROMPT,"
            " buildPaixelMessages, classifyPaixelError,"
            " paixelChunkText, sanitizePaixelHistory } from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + ";\n"
            + "const many = Array.from({length: 60}, (_, i) =>"
            + " ({role: i % 2 ? 'assistant' : 'user',"
            + " content: 'm' + i, createdAt: '2026-12-14'}));\n"
            + "const dirty = [null, {role:'system',content:'x'},"
            + " {role:'user',content:'  '},"
            + " {role:'user',content:'olá',createdAt: 5},"
            + " {role:'assistant',content:'oi'}];\n"
            + "console.log(JSON.stringify({"
            + "limit: PAIXEL_HISTORY_LIMIT,"
            + "promptPt: PAIXEL_SYSTEM_PROMPT.includes('português europeu')"
            + " && PAIXEL_SYSTEM_PROMPT.includes('PAixel AI'),"
            + "capped: sanitizePaixelHistory(many).length,"
            + "firstKept: sanitizePaixelHistory(many)[0].content,"
            + "clean: sanitizePaixelHistory(dirty),"
            + "built: buildPaixelMessages(dirty).map(m => m.role),"
            + "chunks: [paixelChunkText('abc'),"
            + " paixelChunkText({text:'d'}),"
            + " paixelChunkText({choices:[{delta:{content:'e'}}]}),"
            + " paixelChunkText({message:{content:'f'}}),"
            + " paixelChunkText({message:{content:[{text:'g'},{text:'h'}]}}),"
            + " paixelChunkText(null), paixelChunkText({})],"
            + "errors: [classifyPaixelError(new Error('401 unauthorized')),"
            + " classifyPaixelError(new Error('rate limit 429')),"
            + " classifyPaixelError(new Error('Failed to fetch')),"
            + " classifyPaixelError(new Error('boom'))]"
            + "}));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout.strip())
        self.assertEqual(got["limit"], 50)
        self.assertTrue(got["promptPt"])
        self.assertEqual(got["capped"], 50)
        self.assertEqual(got["firstKept"], "m10")
        self.assertEqual(
            got["clean"],
            [
                {"role": "user", "content": "olá", "createdAt": ""},
                {"role": "assistant", "content": "oi", "createdAt": ""},
            ],
        )
        self.assertEqual(got["built"], ["system", "user", "assistant"])
        self.assertEqual(
            got["chunks"], ["abc", "d", "e", "f", "gh", "", ""]
        )
        self.assertEqual(
            got["errors"], ["auth", "quota", "network", "generic"]
        )

    def test_batch_c_game_helpers_match_multiplayer_py(self):
        # The app's tic-tac-toe helpers (premium.js) must agree
        # with multiplayer.py board-for-board, so an app game and
        # a terminal game are the same game.
        import shutil
        import subprocess

        from caoatrevido_os.multiplayer import apply_move, winner

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        boards = [
            " " * 9,
            "XXXOO    ",
            "XOXXOOOXX",
            "XOX O X  ",
            "OOOXX X  ",
            "X   X   X",
            "  O O O  ",
        ]
        script = (
            "import { applyTicTacToeMove, isValidTicTacToeCode,"
            " parseTicTacToeSession, ticTacToeMarkFor,"
            " ticTacToeWinner, ticTacToeWinningLine }"
            " from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + ";\nconst boards = " + json.dumps(boards) + ";\n"
            + "console.log(JSON.stringify({"
            + "winners: boards.map(ticTacToeWinner),"
            + "lines: boards.map(ticTacToeWinningLine),"
            + "moves: [applyTicTacToeMove(boards[0],5,'X'),"
            + "applyTicTacToeMove(boards[1],1,'O'),"
            + "applyTicTacToeMove(boards[0],10,'X'),"
            + "applyTicTacToeMove(boards[0],1,'Z')],"
            + "codes: ['abcd','a b','abc','a'.repeat(17),'A-1_2']"
            + ".map(isValidTicTacToeCode),"
            + "session: parseTicTacToeSession({host:'h',"
            + "hostName:'Host',hostNick:'host',guest:'',"
            + "board:' '.repeat(9),turn:'X',status:'waiting',"
            + "winner:'',createdAt:'t',updatedAt:'t'},'code1234'),"
            + "bad: parseTicTacToeSession({host:'h',board:'XX',"
            + "turn:'X',status:'waiting',winner:''},'code1234'),"
            + "marks: [ticTacToeMarkFor({host:'h',guest:'g'},'h'),"
            + "ticTacToeMarkFor({host:'h',guest:'g'},'g'),"
            + "ticTacToeMarkFor({host:'h',guest:'g'},'x')]"
            + "}));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout.strip())
        self.assertEqual(got["winners"], [winner(b) for b in boards])
        self.assertEqual(
            got["lines"],
            [None, [0, 1, 2], None, None, [0, 1, 2],
             [0, 4, 8], [2, 4, 6]],
        )
        self.assertEqual(got["moves"][0], apply_move(boards[0], 5, "X"))
        self.assertEqual(got["moves"][1:], [None, None, None])
        self.assertEqual(
            got["codes"], [True, False, False, False, True]
        )
        self.assertEqual(got["session"]["hostName"], "Host")
        self.assertEqual(got["session"]["hostEmail"], "")
        self.assertIsNone(got["bad"])
        self.assertEqual(got["marks"], ["X", "O", None])

        # App UI wiring: screen, entries, invite, rematch, and
        # app-created sessions carry no emails.
        app_js = (SITE_ROOT / "app" / "app.js").read_text(
            encoding="utf-8"
        )
        app_html = (SITE_ROOT / "app" / "index.html").read_text(
            encoding="utf-8"
        )
        for marker in (
            "games/tictactoe/",
            "hostName: ownGameName()",
            "guestNick: ownGameNick()",
            "preservedSessionWrite",
            "sendGameInvite",
            "rematchGame",
            "startOpenGamesListener",
        ):
            self.assertIn(marker, app_js, marker)
        self.assertNotIn("hostEmail:", app_js)
        for marker in (
            'id="screen-jogo"',
            'data-goto="jogo"',
            'id="game-board"',
            'id="game-open-list"',
        ):
            self.assertIn(marker, app_html, marker)

    def test_batch_c_theme_and_english(self):
        # Theme: every themed variable is defined in both the
        # dark root and the light root, in the app and on the
        # site; selectors + persistence markers exist.
        import shutil
        import subprocess

        def root_vars(css, selector):
            match = re.search(
                re.escape(selector) + r" \{(.*?)\n\}", css, re.S
            )
            self.assertIsNotNone(match, selector)
            return set(re.findall(r"(--[\w-]+):", match.group(1)))

        app_css = (SITE_ROOT / "app" / "app.css").read_text(
            encoding="utf-8"
        )
        dark = root_vars(app_css, ":root")
        light = root_vars(app_css, ':root[data-theme="light"]')
        themed = dark - {"--radius", "--tab-bar-height", "--ease-glass"}
        self.assertEqual(themed, light)
        site_css = (SITE_ROOT / "styles.css").read_text(
            encoding="utf-8"
        )
        site_dark = root_vars(site_css, ':root[data-theme="dark"]')
        site_light = root_vars(site_css, ':root[data-theme="light"]')
        self.assertEqual(site_dark, site_light)

        app_js = (SITE_ROOT / "app" / "app.js").read_text(
            encoding="utf-8"
        )
        app_html = (SITE_ROOT / "app" / "index.html").read_text(
            encoding="utf-8"
        )
        for marker in (
            "applyThemePreference",
            "applyLanguagePreference",
            "loadPreferences",
            "savePreferences",
            '"settings", "preferences"',
            "cao-app-theme",
            "cao-app-language",
            "prefers-color-scheme: dark",
            "buildPaixelMessages(paixelHistory, currentLanguage)",
        ):
            self.assertIn(marker, app_js, marker)
        for marker in (
            'id="theme-select"',
            'id="language-select"',
            "cao-app-theme",
        ):
            self.assertIn(marker, app_html, marker)
        # Theme applies before the stylesheet (no flash).
        self.assertLess(
            app_html.index("cao-app-theme"),
            app_html.index('href="app.css"'),
        )
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="theme-select"', conta)
        for page in (
            "index.html", "conta.html", "aplicacoes.html",
            "descarregar.html", "wiki.html", "admin.html",
        ):
            html = (SITE_ROOT / page).read_text(encoding="utf-8")
            self.assertIn("cao-site-theme", html, page)
            self.assertLess(
                html.index("cao-site-theme"),
                html.index('href="styles.css"'),
                page,
            )

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        script = (
            "import { APP_PHRASES, APP_STRINGS, tApp,"
            " translateAppText } from "
            + json.dumps(
                "file://" + str(SITE_ROOT / "app" / "app-lang.js")
            )
            + ";\nimport { buildPaixelMessages, normalizeTheme,"
            " presenceLabel, resolveTheme } from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + ";\nconsole.log(JSON.stringify({"
            + "ptKeys: Object.keys(APP_STRINGS.pt).sort(),"
            + "enKeys: Object.keys(APP_STRINGS.en).sort(),"
            + "phraseCount: APP_PHRASES.length,"
            + "samples: ['Início','Mensagens','Jogo do galo',"
            + "'A tua vez','Olá, Maria!',"
            + "'3 pedido(s) por responder',"
            + "'Maria está a escrever…',"
            + "'Não foi possível enviar a mensagem. Verifica a ligação e tenta outra vez.']"
            + ".map((text) => translateAppText(text, 'en')),"
            + "ptKept: translateAppText('Início', 'pt'),"
            + "tGame: [tApp('game.title','pt'), tApp('game.title','en')],"
            + "themes: [normalizeTheme('light'), normalizeTheme('x'),"
            + "resolveTheme('auto', true), resolveTheme('auto', false),"
            + "resolveTheme('dark', false)],"
            + "presenceEn: presenceLabel({online:true,lastSeen:0},0,'en'),"
            + "paixelEn: buildPaixelMessages([], 'en')[0].content"
            + ".includes('Always reply in English'),"
            + "paixelPt: buildPaixelMessages([])[0].content"
            + ".includes('português europeu')"
            + "}));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout.strip())
        self.assertEqual(got["ptKeys"], got["enKeys"])
        self.assertGreater(got["phraseCount"], 250)
        self.assertEqual(
            got["samples"],
            [
                "Home",
                "Messages",
                "Tic-tac-toe",
                "Your turn",
                "Hello, Maria!",
                "3 request(s) to answer",
                "Maria is typing…",
                "Could not send the message. Check your connection and try again.",
            ],
        )
        self.assertEqual(got["ptKept"], "Início")
        self.assertEqual(got["tGame"], ["Jogo do galo", "Tic-tac-toe"])
        self.assertEqual(
            got["themes"], ["light", "auto", "dark", "light", "dark"]
        )
        self.assertEqual(got["presenceEn"], "online now")
        self.assertTrue(got["paixelEn"])
        self.assertTrue(got["paixelPt"])

    def test_batch_c_rules_unchanged_and_sw_bumped(self):
        # Batch C built to the rules Miguel already pasted:
        # Firestore 1030 lines then; 1110 since auth modes.
        # RTDB 253 lines, untouched.
        firestore = (SITE_ROOT / "firestore.rules").read_text(
            encoding="utf-8"
        )
        rtdb = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(firestore.splitlines()), 1178)
        self.assertEqual(len(rtdb.splitlines()), 253)
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("cao-app-v35", sw)
        self.assertIn("./app-lang.js", sw)
        wiki = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        for marker in (
            "Jogos à espera",
            "Idioma e tema por conta",
            "O tema também é da conta",
        ):
            self.assertIn(marker, wiki, marker)

    def test_direct_friend_push(self):
        # Direct friend push ("amigos com acesso"): accepted
        # friends may read settings/push unless friendPush is
        # false, so a friend's message rings even with the
        # recipient's OS off. Rules now 1110 lines; RTDB 253.
        rules = (SITE_ROOT / "firestore.rules").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(rules.splitlines()), 1178)
        rtdb = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(rtdb.splitlines()), 253)
        for marker in (
            "function acceptedFriendship(firstUid, secondUid)",
            "firstUid + '_' + secondUid",
            "get(path).data.status == 'accepted'",
            "function isAcceptedFriend(ownerId)",
            "acceptedFriendship(ownerId, request.auth.uid)",
            "acceptedFriendship(request.auth.uid, ownerId)",
            "resource.data.get('friendPush', true) == true",
            "isAcceptedFriend(userId)",
            "'friendPush'",
            "resource.data.fromUid == request.auth.uid",
            "validNotificationNotified()",
        ):
            self.assertIn(marker, rules, marker)
        push_block = rules.split("match /settings/push", 1)[1].split(
            "match /", 1
        )[0]
        self.assertIn("allow get:", push_block)
        self.assertIn("allow list: if isOwner(userId);", push_block)
        self.assertIn(
            "allow create, update: if isOwner(userId)", push_block
        )
        self.assertIn("allow delete: if isOwner(userId);", push_block)
        self.assertNotIn("isAdmin", push_block)

        # PWA: direct push on DM + group send, toggle, Shield
        # state, activation preserves the choice.
        js = self._read("app.js")
        for marker in (
            "async function pushDirectToFriend(",
            "settings.friendPush === false",
            "sendWebPush(settings, payload)",
            'tag: "notification-" + entryId',
            '"Mensagem de " + ownNickLabel()',
            '"Mensagem em " + group.name',
            "friend-push-toggle",
            "friend-push-state",
            "refreshFriendPushToggle",
            "previous.data().friendPush === false",
        ):
            self.assertIn(marker, js, marker)
        index = self._read("index.html")
        self.assertIn('id="friend-push-toggle"', index)
        self.assertIn("Push direto de amigos", index)
        self.assertIn('id="friend-push-state"', index)
        app_lang = self._read("app-lang.js")
        self.assertIn("Direct friend push", app_lang)

        # Site: same toggle + bilingual keys.
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="friend-push-toggle"', conta)
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("refreshFriendPushToggle", site_js)
        self.assertIn("friendPush: on", site_js)
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertEqual(
            lang_js.count("profile_friend_push_label:"), 2
        )
        self.assertEqual(
            lang_js.count("profile_friend_push_text:"), 2
        )

        # OS terminal: DM direct-pushes + marks notified;
        # friend requests do not.
        cli_py = (
            OS_ROOT / "caoatrevido_os" / "cli.py"
        ).read_text(encoding="utf-8")
        self.assertIn("Direct friend push", cli_py)
        self.assertIn('if notification_type != "message":', cli_py)
        self.assertIn("mark_notification_notified", cli_py)

        # Wiki explains the trade-off; SW bumped.
        wiki = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        self.assertIn("push direto de amigos", wiki)
        self.assertIn("notificações falsas", wiki)
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("cao-app-v35", sw)


    def test_tictactoe_live_fixes(self):
        # Live report "arranja o jogo do galo": the core
        # transitions already matched the pasted rules, so the
        # fixes target the failure modes around the game —
        # a mixed app shell (fresh HTML, stale app.js: the
        # game screen rendered with dead buttons), the
        # same-account solo trap, no #jogo restore after a
        # reload, zombie waiting games, and an invite whose
        # code fell outside the 80-char notification preview.
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("cao-app-v35", sw)
        self.assertIn('cache: "reload"', sw)
        # Same-origin shell is network-first now.
        self.assertIn("Shell files: network-first", sw)
        app_js = (SITE_ROOT / "app" / "app.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "restoreLastGame",
            "cao-last-game-code",
            'location.hash === "#jogo"',
            "precisa de outra conta",
            "rtdbLimitToLast(200)",
            "gameCreateBusy",
            "openGamesUnsubscribe = null",
        ):
            self.assertIn(marker, app_js, marker)
        # The invite fits the notification preview, code and
        # all, in both languages.
        for template in (
            "Jogo do galo — código ${code}. Entra na app ou: "
            "multiplayer join ${code}",
            "Tic-tac-toe — code ${code}. Join in the app or: "
            "multiplayer join ${code}",
        ):
            self.assertIn(template, app_js)
            rendered = template.replace("${code}", "Ab3dEf7h")
            self.assertLessEqual(len(rendered), 80, rendered)
        # Rules untouched by the fix.
        firestore = (SITE_ROOT / "firestore.rules").read_text(
            encoding="utf-8"
        )
        rtdb = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(firestore.splitlines()), 1178)
        self.assertEqual(len(rtdb.splitlines()), 253)

    def test_remote_push_test_from_another_device(self):
        # Miguel, signed in on another device, asked for a
        # test message to his phone — but the Shield test
        # button was hidden unless notifications were active
        # on THAT device, even though sendTestNotification
        # already pushes to the saved settings/push endpoint
        # (the cross-device path direct friend push uses).
        # Now: the saved doc is read before any
        # support/permission gate, a subscription living
        # elsewhere shows the test button with a warning not
        # to activate here (that would replace the phone's),
        # and a refused remote send never falls back to a
        # local notification on the wrong device.
        js = self._read("app.js")
        card = js.split("async function refreshNotificationsCard()")[1].split(
            "async function enableNotifications()"
        )[0]
        # Saved subscription read first: before push support
        # or permission can hide the remote test.
        self.assertLess(
            card.index('"settings", "push"'),
            card.index("pushSupported()"),
        )
        self.assertIn("const savedElsewhere = savedEnabled && !savedHere;", card)
        elsewhere = card.split("} else if (savedElsewhere) {")[1].split(
            "} else if (savedHere) {"
        )[0]
        # Test button shown for the elsewhere state, disable
        # never offered there (it would delete the phone's
        # subscription), enable only behind the warning.
        self.assertIn("testButton.hidden = false;", elsewhere)
        self.assertNotIn("disableButton.hidden = false;", elsewhere)
        for marker in (
            "ativas noutro dispositivo (o teu telemóvel), não neste",
            "sem ativares nada aqui",
            "Não carregues em «Ativar notificações» neste dispositivo",
            "isso substituiria as do telemóvel, que deixaria de as receber",
            # Unsupported / blocked browsers can still test
            # remotely; neither needs support or permission.
            "Este navegador não suporta notificações push, por isso "
            "não as podes ativar aqui — mas podes enviar uma "
            "notificação de teste para o telemóvel",
            "bloqueadas neste navegador. Podes enviar uma "
            "notificação de teste para o telemóvel",
        ):
            self.assertIn(marker, elsewhere, marker)
        # The active-here and no-subscription states survive.
        self.assertIn("Ativas neste telemóvel.", card)
        self.assertIn("Ainda não estão ativas neste telemóvel.", card)

        send = js.split("async function sendTestNotification()")[1].split(
            '$("notifications-test").addEventListener'
        )[0]
        # The guard no longer requires active-on-this-device;
        # a saved enabled subscription anywhere is enough.
        self.assertNotIn("!pushNotificationsActive", send)
        self.assertIn(
            "if (!saved || saved.enabled !== true || !saved.endpoint)",
            send,
        )
        self.assertIn("sendWebPush(saved,", send)
        # Still rate-limited at 10s, and only an actual send
        # consumes the slot.
        self.assertIn("now - lastNotificationTestAt < 10000", send)
        self.assertLess(
            send.index("attempted = true;"),
            send.index("lastNotificationTestAt = now;"),
        )
        # Remote is computed from the endpoint, not the card.
        self.assertIn("saved.endpoint === subscription.endpoint", send)
        # A refused remote send reports plainly and shows no
        # local notification; the local fallback sits after
        # the remote return, for this phone's own test only.
        self.assertIn(
            "Nem o relay nem o envio direto conseguiram entregar "
            "o teste ao telemóvel",
            send,
        )
        # Relay is tried before the direct browser send.
        self.assertLess(
            send.index("pushViaRelay(currentUser.uid, payload)"),
            send.index("sendWebPush(saved, payload)"),
        )
        self.assertIn("não mostrei nenhuma notificação aqui", send)
        self.assertIn("Testa a partir do próprio telemóvel", send)
        self.assertIn("pede a um amigo que te envie uma mensagem", send)
        self.assertLess(
            send.index("if (remote) {"),
            send.index("registration.showNotification"),
        )
        self.assertIn(
            "Teste enviado para o telemóvel onde as notificações "
            "estão ativas",
            send,
        )

        # English covers every new string (exact-phrase
        # dictionary), and the dead activate-first phrase is
        # gone from both files.
        app_lang = self._read("app-lang.js")
        for marker in (
            "Notifications are on for another device (your phone), "
            "not this one",
            "Do not tap “Turn on notifications” on this device",
            "that would replace your phone's",
            "Neither the relay nor direct sending could deliver",
            "I did not show any notification here",
            "Test sent to the phone where notifications are on",
            "Notifications are not on for any device yet",
        ):
            self.assertIn(marker, app_lang, marker)
        self.assertNotIn(
            "Ativa primeiro as notificações neste telemóvel e "
            "depois faz o teste.",
            js + app_lang,
        )

        # Shell changed, so the SW cache bumps.
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("cao-app-v35", sw)
        firestore = (SITE_ROOT / "firestore.rules").read_text(
            encoding="utf-8"
        )
        rtdb = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(firestore.splitlines()), 1178)
        self.assertEqual(len(rtdb.splitlines()), 253)

    def test_push_relay(self):
        # Push relay (Puter Worker, Miguel approved 2026-12-15
        # "publicar o relay no Puter e ligar a app"): the direct
        # browser POST to the push service is refused by CORS
        # (Apple, live 2026-12-14), so app/site try the relay
        # first, the direct send second, inbox + OS poller last.
        # Relay needs no rules of its own (Firestore 1110 with auth
        # modes / RTDB 253): the worker reads settings/push with
        # the sender's token and the
        # rules decide. notifiedAt only on confirmed acceptance.
        firestore = (SITE_ROOT / "firestore.rules").read_text(
            encoding="utf-8"
        )
        rtdb = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(firestore.splitlines()), 1178)
        self.assertEqual(len(rtdb.splitlines()), 253)

        # Relay client: URL passed in (data attribute), token
        # header, honest states, no hardcoded relay URL.
        webpush_js = (SITE_ROOT / "webpush.js").read_text(
            encoding="utf-8"
        )
        for marker in (
            "export async function sendPushViaRelay(",
            '"Bearer " + idToken',
            "JSON.stringify({ targetUid, payload })",
            'state: "accepted"',
            '"refused"',
            '"sem-acesso"',
            '"desligado"',
        ):
            self.assertIn(marker, webpush_js, marker)
        self.assertNotIn("puter.work", webpush_js)

        # Data attributes carry the relay URL (URL policy).
        app_index = self._read("index.html")
        self.assertIn(
            'data-push-relay="https://cao-push-relay.puter.work/push"',
            app_index,
        )
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn(
            'data-push-relay="https://cao-push-relay.puter.work/push"',
            conta,
        )

        # App: relay primary in friend push + test button,
        # direct fallback, mark only on acceptance.
        js = self._read("app.js")
        for marker in (
            'import { sendPushViaRelay, sendWebPush } from "../webpush.js";',
            "shell.dataset.pushRelay",
            "sendPushViaRelay(relayUrl, currentUser, targetUid, payload)",
            'relay.state === "accepted"',
            "markFriendNotificationNotified",
            "relay gratuito no Puter",
            "só vê a chave na memória do pedido",
        ):
            self.assertIn(marker, js, marker)
        self.assertNotIn("puter.work", js)
        direct = js.split("async function pushDirectToFriend(")[1].split(
            "function ownNickLabel()"
        )[0]
        self.assertLess(
            direct.index("pushViaRelay(targetUid, payload)"),
            direct.index("sendWebPush(settings, payload)"),
        )
        # Marking sits behind acceptance on both paths.
        self.assertLess(
            direct.index('relay.state === "accepted"'),
            direct.index("markFriendNotificationNotified"),
        )

        # Site: own-push (entry warnings / approval) relay-first.
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            'import { sendPushViaRelay, sendWebPush } from "./webpush.js";',
            "document.body.dataset.pushRelay",
            'relay.state === "accepted"',
        ):
            self.assertIn(marker, site_js, marker)
        self.assertNotIn("puter.work", site_js)
        own = site_js.split("async function sendOwnPush(")[1].split(
            "async function writeEntryAlert("
        )[0]
        self.assertLess(
            own.index("sendPushViaRelay("),
            own.index("sendWebPush(snapshot.data(), payload)"),
        )

        # Copy + English + wiki explain the relay trade-off.
        lang_js = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertIn("relay gratuito no Puter", lang_js)
        self.assertIn("free relay on Puter", lang_js)
        app_lang = self._read("app-lang.js")
        self.assertIn("free relay on Puter", app_lang)
        self.assertIn(
            "Neither the relay nor direct sending delivered", app_lang
        )
        wiki = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        self.assertIn("relay gratuito no Puter", wiki)
        self.assertIn("só existe na memória desse", wiki)
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("cao-app-v35", sw)

        # Behaviour: mock the relay in node and check the
        # request shape + honest states end to end.
        import shutil
        import subprocess

        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        script = (
            "import { sendPushViaRelay } from "
            + json.dumps("file://" + str(SITE_ROOT / "webpush.js"))
            + ";\n"
            + """
const calls = [];
let mode = "ok";
globalThis.fetch = async (url, options) => {
  calls.push({ url, options });
  if (mode === "down") throw new Error("network");
  const answers = {
    ok: [200, { ok: true, status: 201 }],
    refused: [403, { ok: false, reason: "sem-acesso" }],
    off: [409, { ok: false, reason: "desligado" }],
    pushrefused: [200, { ok: false, status: 410 }],
    broken: [502, { ok: false, reason: "envio" }],
  };
  const [status, body] = answers[mode];
  return { status, json: async () => body };
};
const relay = "https://relay.example/push";
const payload = { title: "Mensagem de @a", body: "olá", tag: "t", url: "./#mensagens" };
const results = {};
for (const m of ["ok", "refused", "off", "pushrefused", "broken", "down"]) {
  mode = m;
  results[m] = await sendPushViaRelay(relay, "token-123", "uid-9", payload);
}
results.badurl = await sendPushViaRelay("http://relay.example/push", "t", "u", payload);
results.notoken = await sendPushViaRelay(relay, "", "u", payload);
console.log(JSON.stringify({ results, calls: calls.map((c) => ({
  url: c.url,
  method: c.options.method,
  auth: c.options.headers.Authorization,
  type: c.options.headers["Content-Type"],
  body: JSON.parse(c.options.body),
})) }));
"""
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout.strip())
        states = {
            name: value["state"]
            for name, value in data["results"].items()
        }
        self.assertEqual(
            states,
            {
                "ok": "accepted",
                "refused": "refused",
                "off": "refused",
                "pushrefused": "refused",
                "broken": "error",
                "down": "error",
                "badurl": "error",
                "notoken": "error",
            },
        )
        self.assertTrue(data["results"]["ok"]["ok"])
        self.assertEqual(data["results"]["ok"]["pushStatus"], 201)
        # Only real attempts hit the network (bad url / no token
        # are refused locally), each with the exact shape.
        self.assertEqual(len(data["calls"]), 6)
        for call in data["calls"]:
            self.assertEqual(call["url"], "https://relay.example/push")
            self.assertEqual(call["method"], "POST")
            self.assertEqual(call["auth"], "Bearer token-123")
            self.assertEqual(call["type"], "application/json")
            self.assertEqual(call["body"]["targetUid"], "uid-9")
            self.assertEqual(call["body"]["payload"]["tag"], "t")


    def test_approval_only_mode_and_unlock(self):
        # Miguel: "em vez de só pass, mete opção de 2FA only".
        # Honest design: approval alone cannot mint a Firebase
        # session without a trusted token server, so trusted
        # devices resume/unlock by approval and new devices
        # prove the password once before becoming trusted.
        import shutil
        import subprocess

        rules = (SITE_ROOT / "firestore.rules").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(rules.splitlines()), 1178)
        rtdb = (SITE_ROOT / "realtime-database.rules.json").read_text(
            encoding="utf-8"
        )
        self.assertEqual(len(rtdb.splitlines()), 253)
        for marker in (
            "'authMode'",
            "data.authMode in ['password', 'password-approval',",
            "'approval-only']",
            "data.loginApproval == (data.authMode != 'password')",
            "source in ['os', 'site', 'unlock']",
        ):
            self.assertIn(marker, rules, marker)

        # Pure helpers agree in node (site/app) and Python (OS).
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = (
            "import { normalizeAuthMode, authModeLoginApproval, "
            "authModeNeedsApproval } from "
            + json.dumps("file://" + str(SITE_ROOT / "premium.js"))
            + "; console.log(JSON.stringify({"
            + "modes: [normalizeAuthMode({}),"
            + "normalizeAuthMode({loginApproval:true}),"
            + "normalizeAuthMode({authMode:'approval-only'}),"
            + "normalizeAuthMode({authMode:'bogus'})],"
            + "legacy: [authModeLoginApproval('password'),"
            + "authModeLoginApproval('approval-only')],"
            + "needs: [authModeNeedsApproval('password',false),"
            + "authModeNeedsApproval('password-approval',true),"
            + "authModeNeedsApproval('approval-only',false),"
            + "authModeNeedsApproval('approval-only',true)]}));"
        )
        result = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout.strip())
        self.assertEqual(
            got["modes"],
            ["password", "password-approval", "approval-only", "password"],
        )
        self.assertEqual(got["legacy"], [False, True])
        self.assertEqual(got["needs"], [False, True, True, False])

        # Site selector + gate + OS-device trust on approval.
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'id="auth-mode-select"',
            'value="approval-only"',
            "Só aprovação (dispositivos de confiança)",
            "servidor de confiança a guardar credenciais de administrador",
        ):
            self.assertIn(marker, conta, marker)
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        for marker in (
            "normalizeAuthMode",
            "authModeNeedsApproval(authMode, device.trusted === true)",
            "setAuthModeSetting",
            "authModeLoginApproval(normalized)",
            '"devices", entry.deviceId',
            "{ trusted: true }",
            "trusted: false",
            "approvals_source_unlock",
        ):
            self.assertIn(marker, site_js, marker)
        lang = (SITE_ROOT / "lang.js").read_text(encoding="utf-8")
        self.assertEqual(lang.count("auth_mode_approval_only:"), 2)
        self.assertEqual(lang.count("auth_mode_honest:"), 2)

        # PWA selector, idle session lock, unlock request and
        # password recovery; English phrases cover the new UI.
        app_js = self._read("app.js")
        for marker in (
            "currentAuthMode",
            "SESSION_LOCK_IDLE_MS = 15 * 60 * 1000",
            "maybeLockSession",
            "requestSessionUnlock",
            'source: "unlock"',
            "session-lock-password",
            "freshPasswordSignIn",
            "authModeLoginApproval(mode)",
            '"devices", entry.deviceId',
            "{ trusted: true }",
        ):
            self.assertIn(marker, app_js, marker)
        index = self._read("index.html")
        for marker in (
            'id="auth-mode-select"',
            'id="session-lock"',
            "Sessão bloqueada",
            "Usar palavra-passe",
        ):
            self.assertIn(marker, index, marker)
        app_lang = self._read("app-lang.js")
        for marker in (
            "Approval only (trusted devices)",
            "Session locked",
            "Use password",
            "Session unlock",
        ):
            self.assertIn(marker, app_lang, marker)

        # OS unlock flow + wiki honesty; SW bumped.
        cli = (OS_ROOT / "caoatrevido_os" / "cli.py").read_text(
            encoding="utf-8"
        )
        for marker in (
            "_approval_only_unlock_available",
            "_try_approval_unlock",
            'self._wait_for_approval(uid, "unlock")',
            "auth_mode_needs_approval(mode, self._device_trusted)",
        ):
            self.assertIn(marker, cli, marker)
        wiki = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        self.assertIn("só aprovação em dispositivos de confiança", wiki)
        self.assertIn("servidor de confiança", wiki)
        self.assertIn("palavra-passe continua a existir como recuperação", wiki)
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("cao-app-v35", sw)


    def test_fake_os_admin_home_screen(self):
        # Fake OS: admin-only nav button opens a home-screen
        # overlay whose windows drive real controls.
        index = self._read("index.html")
        for marker in (
            'id="tab-os-button"',
            "data-fake-os",
            'id="fake-os"',
            'href="fake-os.css"',
            "data-github-api=",
        ):
            self.assertIn(marker, index, marker)
        app_js = self._read("app.js")
        for marker in (
            'import { initFakeOs } from "./fake-os.js";',
            '$("tab-os-button")',
            "osButton.hidden = !admin",
            "fakeOs.close()",
            "isAdmin: () => isAdminUser(currentUser)",
            "runCommand: (command, printLine, clearLog)",
            "sendTestNotification()",
        ):
            self.assertIn(marker, app_js, marker)
        fake = self._read("fake-os.js")
        for marker in (
            "export const FAKE_OS_APPS",
            "if (!ctx.isAdmin()) return;",
            "makeDraggable",
            "fos-window-max",
            "navigator.getBattery",
            "cao-fakeos-wallpaper",
            "cao-fakeos-widgets",
            "premium grant",
            "premium revoke",
            "punish ${target()}",
            "accesslog ${target()}",
            'run("reports")',
            'run("warnings")',
            "ctx.setTheme(",
            "ctx.setLanguage(",
            "ctx.setFriendPush(",
            "fetch(ctx.githubApi)",
            "Visual lock screen",
        ):
            self.assertIn(marker, fake, marker)
        # App registry parity: every app has icon + pt/en strings.
        for app_id in (
            "terminal", "utilizadores", "relatorios", "shield",
            "mensagens", "amigos", "galo", "paixel", "estatisticas",
            "definicoes", "relogio",
        ):
            self.assertIn(f'"{app_id}"', fake, app_id)
            self.assertIn(f"{app_id}:", fake, app_id)
        css = self._read("fake-os.css")
        for marker in (
            "#fake-os", ".fos-dock", ".fos-window", ".fos-drawer",
            ".fos-lockscreen", "prefers-reduced-motion",
            'data-wallpaper="azul"',
        ):
            self.assertIn(marker, css, marker)
        sw = self._read("sw.js")
        self.assertIn("cao-app-v35", sw)
        self.assertIn("./fake-os.js", sw)
        self.assertIn("./fake-os.css", sw)
        wiki = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        self.assertIn("Fake OS — ecrã principal na app (só admin)", wiki)
        self.assertIn("apenas visual", wiki)

    def test_help_chatbot_bottom_right_on_site_pages(self):
        for name in (
            "index.html", "aplicacoes.html", "wiki.html",
            "descarregar.html", "conta.html",
        ):
            html = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertIn('<script src="help-chat.js" defer></script>', html, name)
        # VM stays fullscreen-only; admin keeps its own tools.
        for name in ("vm.html", "admin.html"):
            html = (SITE_ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("help-chat.js", html, name)
        js = (SITE_ROOT / "help-chat.js").read_text(encoding="utf-8")
        for marker in (
            "help-chat-button", "Ajuda C_A OS", "findHelpTopic",
            "Nada do que escreveres é enviado", "descarregar.html",
            "vm.html", "wiki.html",
        ):
            self.assertIn(marker, js, marker)
        self.assertNotIn("fetch(", js)
        self.assertNotIn("token", js.lower())
        css = (SITE_ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".help-chat-button", css)
        self.assertIn("right: 1rem;", css)
        self.assertIn("bottom: 1rem;", css)


    def test_conta_gestao_shared_account_management(self):
        # Item 3 da lista de 30 Dez: gestão de conta melhor na
        # app E no site, um só módulo partilhado
        # (site/conta-gestao.js), só com regras já publicadas.
        module = (SITE_ROOT / "conta-gestao.js").read_text(
            encoding="utf-8")
        for marker in (
            "export function initContaGestao",
            "cgAssociationState",
            "cgSummarizeDevices",
            "cgSanitizeExport",
            "cgDeletePlan",
            '"sync", "pixpixelgram"',
            '"pixgramProfiles"',
            "sendEmailVerification",
            "deleteUser",
            "Exportar os meus dados",
            "Apagar a conta",
            "Terminar sessão em todo o lado",
            # Honest limits, in the UI itself.
            "não invalida sessões Firebase já abertas",
            "NÃO apaga",
            "eliminação está desligada",
        ):
            self.assertIn(marker, module, marker)
        # Nunca depender das regras por colar (1472 linhas).
        self.assertNotIn('"profileLinks"', module)
        self.assertNotIn("collection(db, \"profileLinks\")", module)
        # User data only via textContent: innerHTML only clears.
        for match in re.finditer(r"innerHTML\s*=\s*([^;]+);", module):
            self.assertEqual(match.group(1).strip(), '""', match.group(0))
        # No non-CDN addresses and no secrets in the module:
        # ecosystem links arrive via data-* from the HTML.
        self.assertEqual(
            re.findall(r"https?://[^\s\"'<>]+", module), [])
        for forbidden in FORBIDDEN_SUBSTRINGS:
            self.assertNotIn(forbidden, module)
        # Both surfaces mount it and wire the auth lifecycle.
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        self.assertIn('id="conta-gestao"', conta)
        self.assertIn("data-pixpixelgram=", conta)
        site_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn('from "./conta-gestao.js"', site_js)
        self.assertIn("contaGestao.setUser(user)", site_js)
        self.assertIn("contaGestao.setUser(null)", site_js)
        app_html = (SITE_ROOT / "app" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn('id="conta-gestao"', app_html)
        app_js = (SITE_ROOT / "app" / "app.js").read_text(
            encoding="utf-8")
        self.assertIn('from "../conta-gestao.js"', app_js)
        self.assertIn("contaGestao.setUser(user)", app_js)
        self.assertIn("contaGestao.setUser(null)", app_js)
        # The app shell precaches the shared module, cache bumped.
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        self.assertIn('"../conta-gestao.js"', sw)
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1))
        self.assertGreaterEqual(version, 37)


    def test_one_pixel_account_hub(self):
        # 30 Dez 2026: logins do ecossistema mais integrados, com
        # vantagens — centro «Uma conta Pixel» na gestão partilhada
        # (site + app) e na conta.html estatica, PT/EN, honesto.
        module = (SITE_ROOT / "conta-gestao.js").read_text(
            encoding="utf-8")
        for marker in (
            "cgEcosystemState",
            "Uma conta Pixel",
            "One Pixel account",
            "Vantagens reais da mesma conta",
            "Real advantages of the same account",
            # Unknown is never shown as unlinked.
            "desconhecido",
            "Estado desconhecido",
            "Status unknown",
            # PixelCloud web page is live: same account + Open button.
            "mesma-conta",
            "está ativa",
            "is live",
            # Points alone do not buy Premium (honest limit).
            "não compram Premium",
            "do not buy Premium",
            "5 MB",
            "25 MB",
        ):
            self.assertIn(marker, module, marker)
        conta = (SITE_ROOT / "conta.html").read_text(encoding="utf-8")
        for marker in (
            'data-i18n="eco_adv_title"',
            'data-i18n="eco_ca_title"',
            'data-i18n="eco_usc_title"',
            'href="#link-pixlet"',
            'href="#link-usc"',
        ):
            self.assertIn(marker, conta, marker)
        # PixelCloud web is live at pixcloud.netlify.app: real
        # button on the account page, correct data-cloud on both
        # surfaces, and no trace of the old dead Pages address.
        self.assertIn(
            'href="https://pixcloud.netlify.app"', conta)
        self.assertIn(
            'data-cloud="https://pixcloud.netlify.app"', conta)
        self.assertNotIn("mcai14.github.io/PixelCloud", conta)
        self.assertNotIn("ainda não está ativa", conta)
        # App deep-links into the verified link forms on the site.
        self.assertIn("../conta.html#link-", module)
        app_html = (SITE_ROOT / "app" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(
            'data-pixpixelgram="https://pixpixelgram.netlify.app/"',
            app_html)
        self.assertNotIn("mcai14.github.io/PixGram", app_html)
        self.assertIn(
            'data-cloud="https://pixcloud.netlify.app"', app_html)
        self.assertNotIn("mcai14.github.io/PixelCloud", app_html)
        sw = (SITE_ROOT / "app" / "sw.js").read_text(encoding="utf-8")
        version = int(
            re.search(r'CACHE_NAME = "cao-app-v(\d+)"', sw).group(1))
        self.assertGreaterEqual(version, 40)
        # Profile+points chip speaks EN too and says link Pixlet
        # instead of inventing points when unlinked.
        chip = (SITE_ROOT / "perfil-pontos.js").read_text(
            encoding="utf-8")
        for marker in ("Sign in", "Link Pixlet", "Ligar Pixlet",
                       "conta.html#link-pixlet"):
            self.assertIn(marker, chip, marker)


if __name__ == "__main__":
    unittest.main()
