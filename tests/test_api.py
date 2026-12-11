"""Kiểm tra API qua HTTP thật với một tệp SQLite tạm cho từng ca."""

import json
import unittest
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

import server
import store


API = "/api/transactions"
VN = timezone(timedelta(hours=7))
EXPENSE = {
    "kind": "expense", "amount": 35_000, "date": "2024-02-29",
    "category": "food", "title": "Bữa trưa", "note": "",
}
INCOME = {
    "kind": "income", "amount": 12_000_000, "date": "2026-12-01",
    "category": "salary", "title": "Lương tháng 12", "note": "Đã nhận",
}


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "test.sqlite3"

    @contextmanager
    def running(self, *, seed=False):
        store.initialize(self.db, seed=seed)
        with server.make_server(0, self.db) as httpd, patch.object(
            server.Handler, "log_request", lambda *_: None
        ):
            self.host, self.port = httpd.server_address
            self.assertEqual(self.host, "127.0.0.1")
            thread = Thread(target=httpd.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            try:
                yield
            finally:
                httpd.shutdown()
                thread.join()

    def request(self, method="GET", data=None, *, path=API, headers=None, status=None):
        host = f"{self.host}:{self.port}"
        fields = {"Host": host, "Origin": f"http://{host}", "Content-Type": "application/json"}
        fields.update(headers or {})
        body = data
        if data is not None and not isinstance(data, bytes):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        with closing(HTTPConnection(self.host, self.port, timeout=3)) as client:
            client.request(method, path, body=body, headers=fields)
            response = client.getresponse()
            self.assertEqual(response.headers.get_content_type(), "application/json")
            result = json.loads(response.read())
        self.assertIsInstance(result, dict)
        expected = status if status is not None else (201 if method == "POST" else 200)
        self.assertEqual(response.status, expected, result)
        if expected >= 400:
            self.assertIsInstance(result["error"], str)
            self.assertTrue(result["error"].strip())
        return result

    def rows(self):
        return self.request()["transactions"]

    def test_create_update_restart_and_delete(self):
        with self.running():
            before = datetime.now(VN).date().isoformat()
            page = self.request()
            self.assertIn(page["today"], {before, datetime.now(VN).date().isoformat()})
            self.assertEqual(page["transactions"], [])
            created = self.request("POST", EXPENSE)
            (row,) = self.rows()
            self.assertEqual(created["transaction"], row)
            self.assertIs(type(row["id"]), int)
            self.assertEqual(row, {**EXPENSE, "id": row["id"]})
            path = f"{API}/{row['id']}"
            updated = self.request("PUT", INCOME, path=path)
            self.assertEqual(updated["transaction"], {**INCOME, "id": row["id"]})
        with self.running():
            self.assertEqual(self.rows(), [{**INCOME, "id": row["id"]}])
            deleted = self.request("DELETE", {}, path=path)
            self.assertEqual(deleted["deleted"], row["id"])
            self.request("DELETE", {}, path=path, status=404)
            self.request("PUT", EXPENSE, path=path, status=404)
            self.assertEqual(self.rows(), [])

    def test_seed_once_even_after_deleting_all_examples(self):
        with self.running(seed=True):
            original = self.rows()
            self.assertEqual({r["kind"] for r in original}, {"income", "expense"})
        with self.running(seed=True):
            self.assertCountEqual(self.rows(), original)
            for row in original:
                self.request("DELETE", {}, path=f"{API}/{row['id']}")
        with self.running(seed=True):
            self.assertEqual(self.rows(), [])

    def test_valid_limits_and_literal_text(self):
        low = dict(EXPENSE, amount=1, date="1900-01-01", title="Ổ")
        high = dict(
            INCOME, amount=999_999_999_999, date="2099-12-31",
            title="Đ" * 100, note="ữ" * 300,
        )
        literal = dict(EXPENSE, title="Cà phê '); DROP TABLE transactions; --")
        with self.running():
            for item in (low, high, literal):
                self.request("POST", item)
            rows = self.rows()
            self.assertEqual(len({row.pop("id") for row in rows}), 3)
            self.assertCountEqual(rows, [low, high, literal])

    def test_categories_are_scoped_to_transaction_kind(self):
        categories = {
            "expense": ("food", "transport", "shopping", "home", "health", "fun", "other"),
            "income": ("salary", "bonus", "other_income"),
        }
        with self.running():
            for kind, choices in categories.items():
                for category in choices:
                    with self.subTest(kind=kind, category=category):
                        item = dict(EXPENSE, kind=kind, category=category)
                        self.request("POST", item)
                        wrong = "income" if kind == "expense" else "expense"
                        self.request("POST", dict(item, kind=wrong), status=400)
            self.assertCountEqual(
                [(r["kind"], r["category"]) for r in self.rows()],
                [(kind, name) for kind, choices in categories.items() for name in choices],
            )

    def test_invalid_inputs_leave_existing_data_untouched(self):
        invalid = {
            "amount": [True, 0, -1, 1.5, "1000", 1_000_000_000_000],
            "date": ["2023-02-29", "2024-04-31", "20240101", "1899-12-31", "2100-01-01"],
            "title": ["", "   ", "x" * 101, None],
            "note": ["x" * 301, 2],
            "category": ["salary", "invalid", []],
            "kind": ["income", "other", None],
        }
        with self.running():
            self.request("POST", EXPENSE)
            original = self.rows()
            path = f"{API}/{original[0]['id']}"
            for key, values in invalid.items():
                for value in values:
                    with self.subTest(key=key, value=value):
                        self.request("POST", {**EXPENSE, key: value}, status=400)
            self.request("PUT", dict(INCOME, amount=-1), path=path, status=400)
            for data in (b"{", b"\xff", [], {}, {**EXPENSE, "id": 999}):
                with self.subTest(data=data):
                    self.request("POST", data, status=400)
            self.assertEqual(self.rows(), original)

    def test_invalid_paths_and_delete_payload_do_not_remove_records(self):
        with self.running():
            self.request("POST", EXPENSE)
            original = self.rows()
            path = f"{API}/{original[0]['id']}"
            self.request("DELETE", {"all": True}, path=path, status=400)
            self.request("DELETE", {}, status=405)
            for value in ("0", "-1", "9223372036854775808", "1%20OR%201=1"):
                with self.subTest(value=value):
                    self.request("DELETE", {}, path=f"{API}/{value}", status=404)
            self.assertEqual(self.rows(), original)

    def test_wrong_host_origin_and_content_type(self):
        with self.running():
            self.request("POST", EXPENSE)
            original = self.rows()
            path = f"{API}/{original[0]['id']}"
            self.request(headers={"Host": "outside.invalid"}, status=403)
            for headers, status in (
                ({"Host": "outside.invalid"}, 403),
                ({"Origin": "https://outside.invalid"}, 403),
                ({"Origin": "null"}, 403),
                ({"Content-Type": "text/plain"}, 415),
            ):
                with self.subTest(headers=headers):
                    self.request("POST", EXPENSE, headers=headers, status=status)
                    self.request("PUT", INCOME, path=path, headers=headers, status=status)
                    self.request("DELETE", {}, path=path, headers=headers, status=status)
            self.assertEqual(self.rows(), original)


    def test_monthly_budgets_follow_transaction_changes(self):
        budgets = "/api/budgets"

        def rows(month):
            return {row["category"]: row for row in self.request(path=f"{budgets}?month={month}")["budgets"]}

        def item(month, category, limit, spent):
            self.assertEqual(rows(month)[category], {"category": category, "limit": limit, "spent": spent})

        with self.running():
            january = rows("2027-01")
            self.assertEqual(tuple(january), store.CATEGORIES["expense"])
            self.assertTrue(all(row["limit"] is None and row["spent"] == 0 for row in january.values()))
            self.request("PUT", {"month": "2027-01", "category": "food", "limit": 100}, path=budgets)
            self.request("PUT", {"month": "2027-02", "category": "food", "limit": 0}, path=budgets)
            x = self.request("POST", dict(EXPENSE, date="2027-01-30", amount=90))["transaction"]
            item("2027-01", "food", 100, 90)
            y = self.request("POST", dict(EXPENSE, date="2027-01-31", amount=10))["transaction"]
            item("2027-01", "food", 100, 100)
            self.request("PUT", dict(EXPENSE, date="2027-01-31", amount=11), path=f"{API}/{y['id']}")
            item("2027-01", "food", 100, 101)
            self.request("PUT", dict(EXPENSE, date="2027-02-01", amount=90), path=f"{API}/{x['id']}")
            item("2027-01", "food", 100, 11)
            item("2027-02", "food", 0, 90)
            self.request("PUT", dict(EXPENSE, date="2027-02-01", category="transport", amount=90),
                         path=f"{API}/{x['id']}")
            self.request("POST", dict(INCOME, date="2027-02-01"))
            item("2027-02", "food", 0, 0)
            item("2027-02", "transport", None, 90)
        with self.running():
            item("2027-01", "food", 100, 11)
            item("2027-02", "food", 0, 0)
            self.request("DELETE", {}, path=f"{API}/{x['id']}")
            item("2027-02", "transport", None, 0)
            self.request("PUT", {"month": "2027-01", "category": "food", "limit": None}, path=budgets)
            item("2027-01", "food", None, 11)

    def test_budget_request_validation_and_boundary_months(self):
        budgets = "/api/budgets"
        valid = {"month": "2099-12", "category": "food", "limit": 100}
        with self.running():
            self.request("PUT", valid, path=budgets)
            for query in ("", "?month=", "?month=2027-1", "?month=2027-13", "?month=2100-01",
                          "?month=2027-01&month=2027-02", "?month=2027-01&other=1"):
                self.request(path=budgets + query, status=400)
            for fields in ({"category": "salary"}, {"category": []}, {"month": None}, {"limit": -1},
                           {"limit": True}, {"limit": "1"}, {"limit": 1.5}, {"limit": 10**12}, {"spent": 99}):
                self.request("PUT", {**valid, **fields}, path=budgets, status=400)
            self.request("PUT", valid, path=budgets, headers={"Origin": "null"}, status=403)
            self.request("POST", valid, path=budgets, status=405)
            self.request("POST", dict(EXPENSE, date="2099-12-31"))
            result = self.request(path=budgets + "?month=2099-12")["budgets"]
            self.assertEqual(result[0], {"category": "food", "limit": 100, "spent": 35_000})
            self.assertEqual(self.request(path=budgets + "?month=1900-01")["budgets"][0]["spent"], 0)

    def test_existing_ledger_gets_budget_table_without_reseeding(self):
        import sqlite3

        with self.running():
            record = self.request("POST", EXPENSE)["transaction"]
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP TABLE IF EXISTS monthly_budgets")
        with self.running(seed=True):
            result = self.request(path="/api/budgets?month=2024-02")["budgets"]
            self.assertEqual(result[0], {"category": "food", "limit": None, "spent": EXPENSE["amount"]})
            self.assertEqual(self.rows(), [record])
