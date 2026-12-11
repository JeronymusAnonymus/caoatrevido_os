"""Per-account language: catalogue completeness and fallbacks."""

import unittest

from caoatrevido_os.languages import (
    DEFAULT_LANGUAGE,
    LANGUAGE_NAMES,
    STRINGS,
    SUPPORTED_LANGUAGES,
    is_supported_language,
    normalize_language,
    translate,
)


class LanguageCatalogueTests(unittest.TestCase):
    def test_supported_languages_are_pt_and_en_with_pt_default(self):
        self.assertEqual(SUPPORTED_LANGUAGES, ("pt", "en"))
        self.assertEqual(DEFAULT_LANGUAGE, "pt")
        self.assertEqual(set(LANGUAGE_NAMES), {"pt", "en"})
        for code, name in LANGUAGE_NAMES.items():
            self.assertTrue(name.strip(), code)

    def test_every_key_exists_in_both_languages_and_is_not_empty(self):
        # A missing translation must fail the suite, never crash
        # the UI at runtime: translate() falls back, but the test
        # catches the gap first.
        self.assertTrue(STRINGS)
        for key, entry in STRINGS.items():
            self.assertIsInstance(entry, dict, key)
            self.assertEqual(set(entry), {"pt", "en"}, key)
            for code in ("pt", "en"):
                self.assertIsInstance(entry[code], str, (key, code))
                self.assertTrue(entry[code].strip(), (key, code))

    def test_placeholders_match_between_languages(self):
        # A placeholder present in Portuguese must exist in
        # English too, or the formatted string would show a raw
        # {name} to the user.
        import re

        for key, entry in STRINGS.items():
            pt_names = set(re.findall(r"\{(\w+)\}", entry["pt"]))
            en_names = set(re.findall(r"\{(\w+)\}", entry["en"]))
            self.assertEqual(pt_names, en_names, key)

    def test_normalize_falls_back_to_portuguese_for_anything_unknown(self):
        self.assertEqual(normalize_language("pt"), "pt")
        self.assertEqual(normalize_language("en"), "en")
        for unknown in (None, "", "fr", "PT", "EN", "pt-BR", 123, ["en"]):
            self.assertEqual(normalize_language(unknown), "pt", repr(unknown))

    def test_is_supported_language(self):
        self.assertTrue(is_supported_language("pt"))
        self.assertTrue(is_supported_language("en"))
        self.assertFalse(is_supported_language("fr"))
        self.assertFalse(is_supported_language(None))
        self.assertFalse(is_supported_language(123))

    def test_translate_falls_back_without_raising(self):
        self.assertEqual(translate("banner", "pt"), STRINGS["banner"]["pt"])
        self.assertEqual(translate("banner", "en"), STRINGS["banner"]["en"])
        # Unknown language code: Portuguese, never an error.
        self.assertEqual(translate("banner", "fr"), STRINGS["banner"]["pt"])
        self.assertEqual(translate("banner", None), STRINGS["banner"]["pt"])
        # Unknown key: the key itself, never a crash.
        self.assertEqual(translate("no_such_key", "en"), "no_such_key")
        # Placeholders format, and a bad placeholder never raises.
        self.assertEqual(
            translate("session_started", "en", email="a@example.com"),
            "Firebase session started for a@example.com.",
        )
        self.assertEqual(
            translate("session_started", "en", wrong="x"),
            STRINGS["session_started"]["en"],
        )


if __name__ == "__main__":
    unittest.main()
