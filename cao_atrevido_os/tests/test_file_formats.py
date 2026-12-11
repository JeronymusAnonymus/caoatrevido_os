import unittest

from caoatrevido_os.file_formats import (
    CONFIDENTIAL_MAGIC,
    ConfidentialFileError,
    decrypt_confidential_text,
    encrypt_confidential_text,
    parse_caourl,
)


class C_AUrlFileTests(unittest.TestCase):
    def test_accepts_single_http_or_https_url(self):
        self.assertEqual(
            parse_caourl("  https://example.com/path  "),
            "https://example.com/path",
        )

    def test_rejects_non_web_schemes_credentials_and_multiple_lines(self):
        for contents in (
            "javascript:alert(1)",
            "https://user:password@example.com",
            "https://example.com\nhttps://other.example",
            "https://example.com/path with spaces",
            "https://example.com:invalid",
        ):
            with self.subTest(contents=contents):
                with self.assertRaises(ValueError):
                    parse_caourl(contents)

    def test_rejects_empty_and_overlong_values(self):
        with self.assertRaises(ValueError):
            parse_caourl(" \n ")
        with self.assertRaises(ValueError):
            parse_caourl("https://example.com/" + ("a" * 2048))


class ConfidentialFileTests(unittest.TestCase):
    def test_password_protected_text_round_trips_without_plaintext_in_file(self):
        secret = "Nota privada: olá 🌙"
        password = "correct horse battery"

        encrypted = encrypt_confidential_text(secret, password)

        self.assertTrue(encrypted.startswith(CONFIDENTIAL_MAGIC))
        self.assertNotIn(secret.encode("utf-8"), encrypted)
        self.assertEqual(decrypt_confidential_text(encrypted, password), secret)

    def test_wrong_password_and_modified_ciphertext_are_rejected(self):
        encrypted = encrypt_confidential_text(
            "conteúdo privado", "correct horse battery"
        )
        modified = bytearray(encrypted)
        modified[-1] ^= 1

        for contents, password in (
            (encrypted, "incorrect horse battery"),
            (bytes(modified), "correct horse battery"),
        ):
            with self.subTest(password=password):
                with self.assertRaisesRegex(
                    ConfidentialFileError, "Palavra-passe incorreta"
                ):
                    decrypt_confidential_text(contents, password)

    def test_rejects_short_passwords_and_invalid_file_headers(self):
        with self.assertRaises(ConfidentialFileError):
            encrypt_confidential_text("texto", "short")
        for contents in (b"", b"UNKNOWN" + (b"x" * 64)):
            with self.subTest(contents=contents):
                with self.assertRaises(ConfidentialFileError):
                    decrypt_confidential_text(contents, "correct horse battery")


if __name__ == "__main__":
    unittest.main()
