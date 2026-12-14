from __future__ import annotations

import unittest
from decimal import Decimal

from core.formula_engine import (
    FormulaError,
    apply_rounding,
    evaluate_formula,
    evaluate_rounded,
    validate_formula,
)


class FormulaEngineTests(unittest.TestCase):
    def test_default_style_formulas(self) -> None:
        context = {
            "wholesale_price": Decimal("201.4"),
            "market_circulation_price": Decimal("170"),
            "spread": Decimal("-31.4"),
            "margin_rate": Decimal("0.025"),
            "is_inversion": 1,
        }
        self.assertEqual(
            evaluate_rounded("max(-spread, 0)", context, "ceil"), 32
        )
        self.assertEqual(
            evaluate_rounded(
                "wholesale_price * margin_rate * is_inversion",
                context,
                "ceil",
            ),
            6,
        )
        self.assertEqual(
            evaluate_rounded(
                "spread", {"spread": Decimal("482")}, "half_up"
            ),
            482,
        )

    def test_rounding_modes(self) -> None:
        self.assertEqual(apply_rounding(Decimal("1.1"), "ceil"), 2)
        self.assertEqual(apply_rounding(Decimal("1.9"), "floor"), 1)
        self.assertEqual(apply_rounding(Decimal("1.5"), "half_up"), 2)
        self.assertEqual(apply_rounding(Decimal("1.9"), "trunc"), 1)

    def test_validation_rejects_unknown_names_and_functions(self) -> None:
        with self.assertRaises(FormulaError):
            validate_formula("unknown_field + 1")
        with self.assertRaises(FormulaError):
            validate_formula("pow(spread, 2)")
        with self.assertRaises(FormulaError):
            validate_formula("spread ** 2")

    def test_division_by_zero(self) -> None:
        with self.assertRaises(FormulaError):
            evaluate_formula("spread / 0", {"spread": Decimal("1")})


if __name__ == "__main__":
    unittest.main()
