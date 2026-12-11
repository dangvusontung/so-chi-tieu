"""Independent HTTP acceptance for the sequential Sổ Nhỏ DEV budget cases."""

import unittest

import test_api


BUDGET = "/api/budgets"
JAN = "2027-01"
FEB = "2027-02"
CATEGORIES = {"food", "transport", "shopping", "home", "health", "fun", "other"}


class BudgetAcceptance(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    running = test_api.ApiTests.running
    request = test_api.ApiTests.request
    rows = test_api.ApiTests.rows

    def limit(self, month, category, limit):
        self.request("PUT", {"month": month, "category": category, "limit": limit}, path=BUDGET)

    def budgets(self, month):
        envelope = self.request(path=f"{BUDGET}?month={month}")
        rows = envelope["budgets"]
        self.assertEqual(len(rows), len(CATEGORIES))
        self.assertEqual({row["category"] for row in rows}, CATEGORIES)
        for row in rows:
            self.assertEqual(set(row), {"category", "limit", "spent"})
            self.assertIs(type(row["spent"]), int)
            if row["limit"] is not None:
                self.assertIs(type(row["limit"]), int)
        return {row["category"]: (row["limit"], row["spent"]) for row in rows}

    @staticmethod
    def expense(title, amount, day, category="food"):
        return dict(kind="expense", title=title, amount=amount, date=day, category=category, note="")

    def add(self, *args):
        return self.request("POST", self.expense(*args))["transaction"]["id"]

    def edit(self, transaction, *args):
        self.request("PUT", self.expense(*args), path=f"{test_api.API}/{transaction}")

    def delete(self, transaction):
        self.request("DELETE", {}, path=f"{test_api.API}/{transaction}")

    def assert_totals(self, case, jan_food, jan_transport, feb_food):
        with self.subTest(case=case):
            jan, feb = self.budgets(JAN), self.budgets(FEB)
            self.assertEqual(jan["food"], (100, jan_food))
            self.assertEqual(jan["transport"], (60, jan_transport))
            self.assertEqual(feb["food"], (80, feb_food))
            self.assertTrue(all(jan[c] == (None, 0) for c in CATEGORIES - {"food", "transport"}))
            self.assertTrue(all(feb[c] == (None, 0) for c in CATEGORIES - {"food"}))
            for month, observed in ((JAN, jan), (FEB, feb)):
                rows = self.rows()
                self.assertEqual(
                    {category: sum(r["amount"] for r in rows if r["kind"] == "expense"
                                   and r["category"] == category and r["date"][:7] == month)
                     for category in CATEGORIES},
                    {category: values[1] for category, values in observed.items()},
                )

    def test_B01_to_B10_sequential_totals_and_restart(self):
        with self.running():
            food_jan = self.add("Ăn đầu kỳ tháng 01", 60, "2027-01-05")
            transport = self.add("Đi lại đầu kỳ", 20, "2027-01-07", "transport")
            food_feb = self.add("Ăn đầu kỳ tháng 02", 30, "2027-02-05")
            self.request("POST", dict(test_api.INCOME, amount=900, date="2027-01-31"))
            self.limit(JAN, "food", 100)
            self.limit(JAN, "transport", 60)
            self.limit(FEB, "food", 80)
            self.assert_totals("B01", 60, 20, 30)
            x = self.add("X", 30, "2027-01-30")
            self.assert_totals("B02", 90, 20, 30)
            y = self.add("Y", 10, "2027-01-31")
            self.assert_totals("B03", 100, 20, 30)
            z = self.add("Z", 1, "2027-01-31")
            self.assert_totals("B04", 101, 20, 30)
            self.edit(z, "Z", 6, "2027-01-31")
            self.assert_totals("B05", 106, 20, 30)
            self.delete(y)
            self.assert_totals("B06", 96, 20, 30)
            self.edit(x, "X", 30, "2027-02-01")
            self.assert_totals("B07", 66, 20, 60)
            self.edit(x, "X", 50, "2027-02-01")
            self.assert_totals("B08", 66, 20, 80)
            self.edit(z, "Z", 6, "2027-01-31", "transport")
            self.assert_totals("B09", 60, 26, 80)
            self.delete(x)
        with self.running():
            self.assert_totals("B10", 60, 26, 30)
            expenses = {r["id"]: r for r in self.rows() if r["kind"] == "expense"}
            self.assertEqual(expenses, {
                food_jan: dict(self.expense("Ăn đầu kỳ tháng 01", 60, "2027-01-05"), id=food_jan),
                transport: dict(self.expense("Đi lại đầu kỳ", 20, "2027-01-07", "transport"), id=transport),
                food_feb: dict(self.expense("Ăn đầu kỳ tháng 02", 30, "2027-02-05"), id=food_feb),
                z: dict(self.expense("Z", 6, "2027-01-31", "transport"), id=z),
            })

    def test_unset_zero_and_remove_limits(self):
        with self.running():
            self.add("Khoản chi", 1, "2027-01-07")
            self.assertEqual(self.budgets(JAN)["food"], (None, 1))
            self.limit(JAN, "food", 0)
            self.assertEqual(self.budgets(JAN)["food"], (0, 1))
            self.assertEqual(self.budgets(FEB)["food"], (None, 0))
        with self.running():
            self.assertEqual(self.budgets(JAN)["food"], (0, 1))
            self.limit(JAN, "food", None)
            self.assertEqual(self.budgets(JAN)["food"], (None, 1))
        with self.running():
            self.assertEqual(self.budgets(JAN)["food"], (None, 1))
