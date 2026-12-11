import unittest

from caoatrevido_os.multiplayer import (
    EMPTY_BOARD,
    apply_move,
    describe_session,
    is_valid_session_code,
    mark_for,
    new_board,
    new_session_code,
    new_session_fields,
    parse_session,
    render_board,
    session_summary,
    winner,
)


class TicTacToeLogicTests(unittest.TestCase):
    def test_empty_board_has_no_winner(self):
        self.assertIsNone(winner(new_board()))
        self.assertEqual(new_board(), EMPTY_BOARD)

    def test_rows_columns_and_diagonals_win(self):
        self.assertEqual(winner("XXX      "), "X")
        self.assertEqual(winner("   OOO   "), "O")
        self.assertEqual(winner("X  X  X  "), "X")
        self.assertEqual(winner("  O  O  O"), "O")
        self.assertEqual(winner("X   X   X"), "X")
        self.assertEqual(winner("  O O O  "), "O")

    def test_full_board_without_a_line_is_a_draw(self):
        self.assertEqual(winner("XOXXOOOXO"), "draw")

    def test_apply_move_places_the_mark_and_rejects_bad_moves(self):
        board = apply_move(EMPTY_BOARD, 5, "X")
        self.assertEqual(board, "    X    ")
        with self.assertRaises(ValueError):
            apply_move(board, 5, "O")
        with self.assertRaises(ValueError):
            apply_move(board, 0, "O")
        with self.assertRaises(ValueError):
            apply_move(board, 10, "O")
        with self.assertRaises(ValueError):
            apply_move(board, 1, "Z")

    def test_render_board_shows_marks_and_cell_numbers(self):
        rendered = render_board("X O      ")
        self.assertIn("X", rendered)
        self.assertIn("O", rendered)
        self.assertIn("2", rendered)
        self.assertIn("9", rendered)
        self.assertIn("---", rendered)

    def test_session_codes_are_short_url_safe_and_valid(self):
        code = new_session_code()
        self.assertTrue(is_valid_session_code(code))
        self.assertTrue(is_valid_session_code("k7Qw-2xZ"))
        self.assertFalse(is_valid_session_code("a b"))
        self.assertFalse(is_valid_session_code("abc"))
        self.assertFalse(is_valid_session_code("a" * 17))
        self.assertFalse(is_valid_session_code(None))

    def test_new_session_starts_waiting_with_x_to_move(self):
        fields = new_session_fields("host-uid", "host@example.com", "code-1")
        self.assertEqual(fields["host"], "host-uid")
        self.assertEqual(fields["board"], EMPTY_BOARD)
        self.assertEqual(fields["turn"], "X")
        self.assertEqual(fields["status"], "waiting")
        self.assertEqual(fields["winner"], "")

    def test_parse_session_accepts_a_good_session_and_rejects_bad_ones(self):
        data = new_session_fields("host-uid", "host@example.com", "code-1")
        parsed = parse_session(data, "code-1")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["code"], "code-1")
        self.assertIsNone(parse_session(None, "code-1"))
        self.assertIsNone(parse_session({"board": "short"}, "code-1"))
        self.assertIsNone(
            parse_session({**data, "board": "ZZZZZZZZZ"}, "code-1")
        )
        self.assertIsNone(parse_session({**data, "status": "nope"}, "code-1"))
        self.assertIsNone(parse_session({**data, "turn": "Q"}, "code-1"))

    def test_mark_for_gives_x_to_the_host_and_o_to_the_guest(self):
        session = parse_session(
            {
                **new_session_fields("host-uid", "", "c"),
                "guest": "guest-uid",
            },
            "c",
        )
        self.assertEqual(mark_for(session, "host-uid"), "X")
        self.assertEqual(mark_for(session, "guest-uid"), "O")
        self.assertIsNone(mark_for(session, "someone-else"))

    def test_describe_and_summary_lines(self):
        session = parse_session(
            new_session_fields("host-uid", "host@example.com", "code-9"), "code-9"
        )
        self.assertIn("code-9", describe_session(session))
        self.assertIn("à espera", describe_session(session))
        lines = session_summary(session, "host-uid")
        self.assertTrue(any("À espera" in line for line in lines))
        finished = {**session, "status": "finished", "winner": "X"}
        lines = session_summary(finished, "host-uid")
        self.assertTrue(any("Ganhaste" in line for line in lines))
        lines = session_summary(finished, "guest-uid")
        self.assertTrue(any("adversário ganhou" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
