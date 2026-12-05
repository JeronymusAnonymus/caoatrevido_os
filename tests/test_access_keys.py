import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.access_keys import (
    load_access_keys_file,
    parse_access_keys,
    serialize_access_keys,
    verify_access_keys,
)


TOKENS = ["paper-secret-{0:02d}".format(index) for index in range(1, 13)]


class AccessKeyTests(unittest.TestCase):
    def test_tokens_serialize_as_a_string_and_compare_in_order(self):
        stored = parse_access_keys(serialize_access_keys(TOKENS))

        self.assertTrue(verify_access_keys(TOKENS, stored))
        self.assertFalse(verify_access_keys(TOKENS[:-1] + ["wrong-secret"], stored))
        self.assertEqual(stored, TOKENS)
        self.assertEqual(serialize_access_keys(TOKENS), "\n".join(TOKENS))

    def test_exactly_twelve_tokens_and_minimum_length_are_required(self):
        with self.assertRaises(ValueError):
            serialize_access_keys([])
        with self.assertRaises(ValueError):
            serialize_access_keys(TOKENS[:-1])
        with self.assertRaises(ValueError):
            serialize_access_keys(TOKENS + ["paper-secret-13"])
        with self.assertRaises(ValueError):
            serialize_access_keys(TOKENS[:-1] + ["short"])
        with self.assertRaises(ValueError):
            parse_access_keys("\n".join(TOKENS[:-1]))

    def test_key_order_is_part_of_the_gate(self):
        stored = TOKENS
        self.assertFalse(verify_access_keys(list(reversed(TOKENS)), stored))

    def test_loads_numbered_token_file_in_order(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "tokens.txt"
            path.write_text(
                "\n".join(
                    "%02d: %s" % (index, value)
                    for index, value in enumerate(TOKENS, start=1)
                ),
                encoding="utf-8",
            )

            self.assertEqual(load_access_keys_file(path), TOKENS)

    def test_token_file_rejects_wrong_count_and_order(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "tokens.txt"
            path.write_text("\n".join(TOKENS[:-1]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_access_keys_file(path)

            path.write_text(
                "\n".join(
                    "%02d: %s" % (13 - index, value)
                    for index, value in enumerate(reversed(TOKENS), start=1)
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_access_keys_file(path)


if __name__ == "__main__":
    unittest.main()