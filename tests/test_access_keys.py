import unittest

from caoatrevido_os.access_keys import hash_access_keys, verify_access_keys


class AccessKeyTests(unittest.TestCase):
    def test_hashes_verify_without_containing_plaintext(self):
        values = ["paper-secret-01", "paper-secret-02"]
        stored = hash_access_keys(values)

        self.assertTrue(verify_access_keys(values, stored))
        self.assertFalse(verify_access_keys([values[0], "wrong-secret-02"], stored))
        self.assertNotIn(values[0], str(stored))
        self.assertNotIn(values[1], str(stored))

    def test_access_key_count_and_length_are_bounded(self):
        with self.assertRaises(ValueError):
            hash_access_keys([])
        with self.assertRaises(ValueError):
            hash_access_keys(["short"])
        with self.assertRaises(ValueError):
            hash_access_keys(["long-enough"] * 11)

    def test_key_order_is_part_of_the_gate(self):
        values = ["first-secret", "second-secret"]
        stored = hash_access_keys(values)
        self.assertFalse(verify_access_keys(list(reversed(values)), stored))


if __name__ == "__main__":
    unittest.main()