import math
import unittest

from caoatrevido_os.calculator import evaluate_expression


class CalculatorTests(unittest.TestCase):
    def test_scientific_expression_and_power_button_syntax(self):
        self.assertAlmostEqual(
            evaluate_expression("sqrt(81) + 2^3 + sin(pi/2)"),
            18,
        )

    def test_rejects_code_execution_and_unknown_names(self):
        with self.assertRaises(ValueError):
            evaluate_expression("__import__('os').system('echo unsafe')")
        with self.assertRaises(ValueError):
            evaluate_expression("unknown + 1")

    def test_rejects_unbounded_inputs_and_non_finite_results(self):
        with self.assertRaises(ValueError):
            evaluate_expression("2 ** 101")
        with self.assertRaises(ValueError):
            evaluate_expression("exp(1000)")
        with self.assertRaises(ValueError):
            evaluate_expression("1" * 257)

    def test_supports_trigonometry_and_constants(self):
        self.assertTrue(math.isclose(evaluate_expression("cos(0) + e/e"), 2))


if __name__ == "__main__":
    unittest.main()
