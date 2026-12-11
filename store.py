"""Kho giao dịch cá nhân. Tiền được lưu bằng số đồng nguyên."""

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

CATEGORIES = {
    "expense": ("food", "transport", "shopping", "home", "health", "fun", "other"),
    "income": ("salary", "bonus", "other_income"),
}
FIELDS = {"kind", "amount", "date", "category", "title", "note"}
MAX_AMOUNT = 999_999_999_999
INSERT = """
    INSERT INTO transactions(kind, amount, date, category, title, note)
    VALUES (:kind, :amount, :date, :category, :title, :note)
"""


def today() -> date:
    return datetime.now(timezone(timedelta(hours=7))).date()


def validate(data: dict) -> dict:
    if not isinstance(data, dict) or data.keys() != FIELDS:
        raise ValueError("Giao dịch thiếu thông tin hoặc có trường không hợp lệ.")
    kind = data["kind"]
    if not isinstance(kind, str) or kind not in CATEGORIES:
        raise ValueError("Hãy chọn khoản thu hoặc khoản chi.")
    if data["category"] not in CATEGORIES[kind]:
        raise ValueError("Danh mục không phù hợp với loại giao dịch.")
    amount = data["amount"]
    if type(amount) is not int or not 1 <= amount <= MAX_AMOUNT:
        raise ValueError("Số tiền phải là số nguyên từ 1 đến 999.999.999.999 đồng.")
    day = data["date"]
    if not isinstance(day, str) or not re.fullmatch(r"(19|20)[0-9]{2}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("Ngày phải có dạng YYYY-MM-DD, trong khoảng năm 1900–2099.")
    try:
        date.fromisoformat(day)
    except ValueError:
        raise ValueError("Ngày giao dịch không tồn tại.") from None
    clean = data.copy()
    for field, maximum, name in (("title", 100, "Tên giao dịch"), ("note", 300, "Ghi chú")):
        text = data[field]
        if not isinstance(text, str) or "\x00" in text or re.search(r"[\ud800-\udfff]", text):
            raise ValueError(f"{name} phải là văn bản hợp lệ.")
        clean[field] = text.strip()
        if len(clean[field]) > maximum:
            raise ValueError(f"{name} không được quá {maximum} ký tự.")
    if not clean["title"]:
        raise ValueError("Hãy nhập tên giao dịch.")
    return clean


def _examples(current: date) -> Iterator[dict]:
    # Mỗi tháng có 16 khoản chi. Đơn vị trong bảng mẫu là nghìn đồng.
    expenses = [
        ("food", "Cà phê cùng bạn", 85, "Quán quen cuối phố"),
        ("food", "Đi siêu thị", 675, "Thực phẩm trong tuần"),
        ("transport", "Grab đến văn phòng", 92, ""),
        ("fun", "Vé xem phim", 210, "Hai vé"),
        ("food", "Bữa trưa", 65, ""),
        ("shopping", "Áo sơ mi", 485, ""),
        ("home", "Tiền điện", 620, ""),
        ("health", "Thẻ tập bơi", 540, ""),
        ("food", "Ăn tối cùng gia đình", 720, ""),
        ("transport", "Đổ xăng", 150, ""),
        ("shopping", "Giày chạy bộ", 835, ""),
        ("home", "Internet tại nhà", 265, ""),
        ("fun", "Sách cuối tuần", 315, ""),
        ("transport", "Bảo dưỡng xe", 465, "Thay dầu và kiểm tra phanh"),
        ("health", "Khám răng", 350, ""),
        ("home", "Đèn bàn làm việc", 410, ""),
    ]
    last = current
    for offset in range(6):
        first = last.replace(day=1)
        yield dict(kind="income", amount=18_000_000, date=first.isoformat(),
                   category="salary", title=f"Lương tháng {first.month}", note="")
        yield dict(kind="income", amount=(2200, 1350, 2600, 1700, 3200, 1500)[offset] * 1000,
                   date=last.replace(day=min(5, last.day)).isoformat(),
                   category="other_income", title="Thiết kế tự do", note="Dự án ngoài giờ")
        percent = (100, 127, 110, 143, 118, 99)[offset]
        for i in reversed(range(len(expenses))):
            category, title, thousands, note = expenses[i]
            day = last - timedelta(days=i * (last.day - 1) // (len(expenses) - 1))
            yield dict(kind="expense", amount=((thousands * percent + 50) // 100) * 1000,
                       date=day.isoformat(), category=category, title=title, note=note)
        last = first - timedelta(days=1)


def initialize(path: str | Path, *, seed: bool = True) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(path)) as db, db:
        # Tạo bảng, chỉ mục và dữ liệu mẫu cùng lúc. Sổ đã xóa hết vẫn là sổ cũ.
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='transactions'").fetchone():
            return
        db.execute("""
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK(typeof(amount) = 'integer'
                    AND amount BETWEEN 1 AND 999999999999),
                date TEXT NOT NULL CHECK(date BETWEEN '1900-01-01' AND '2099-12-31'),
                category TEXT NOT NULL,
                title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 100),
                note TEXT NOT NULL CHECK(length(note) <= 300),
                CHECK ((kind = 'income' AND category IN ('salary','bonus','other_income'))
                    OR (kind = 'expense' AND category IN
                        ('food','transport','shopping','home','health','fun','other')))
            )
        """)
        db.execute("CREATE INDEX transactions_by_date ON transactions(date DESC, id DESC)")
        if seed:
            db.executemany(INSERT, _examples(today()))


def list_transactions(path: str | Path) -> list[dict]:
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC")]


def save(path: str | Path, data: dict, transaction_id: int | None = None) -> dict:
    values = validate(data)
    with closing(sqlite3.connect(path)) as db, db:
        if transaction_id is None:
            transaction_id = db.execute(INSERT, values).lastrowid
        else:
            result = db.execute("""
                UPDATE transactions SET kind=:kind, amount=:amount, date=:date,
                    category=:category, title=:title, note=:note
                WHERE id=:id
            """, {**values, "id": transaction_id})
            if not result.rowcount:
                raise LookupError("Không tìm thấy giao dịch.")
    return {"id": transaction_id, **values}


def delete(path: str | Path, transaction_id: int) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        if not db.execute("DELETE FROM transactions WHERE id=?", (transaction_id,)).rowcount:
            raise LookupError("Không tìm thấy giao dịch.")
