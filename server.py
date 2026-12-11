"""Máy chủ HTTP cho sổ thu chi chạy trên máy cá nhân."""

import argparse
import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import store

ROOT = Path(__file__).resolve().parent
API = "/api/transactions"
BUDGETS = "/api/budgets"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
}
MAX_BODY = 16_384


class LedgerServer(ThreadingHTTPServer):
    db_path: Path


class Handler(BaseHTTPRequestHandler):
    server: LedgerServer
    timeout = 10

    def _respond(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", (
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'"
        ))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, value: dict) -> None:
        data = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._respond(status, "application/json; charset=utf-8", data)

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def log_request(self, code="-", size="-") -> None:
        # Không lưu đường dẫn, tham số hoặc ID giao dịch vào nhật ký truy cập.
        pass

    def send_error(self, code: int, message=None, explain=None) -> None:
        # Cả khi máy chủ từ chối trước khi định tuyến, API vẫn trả JSON.
        if code == 501:
            self._error(405, "Phương thức không được hỗ trợ.")
        else:
            self._error(code, "Yêu cầu HTTP không hợp lệ.")

    def _local_request(self) -> bool:
        port = self.server.server_port
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            allowed.update(("127.0.0.1", "localhost"))
        hosts = self.headers.get_all("Host", [])
        origins = self.headers.get_all("Origin", [])
        return (len(hosts) == 1 and hosts[0] in allowed
                and (not origins or origins == [f"http://{hosts[0]}"]))

    def _get(self, path: str, query: str) -> None:
        if path == API:
            self._json(200, {
                "transactions": store.list_transactions(self.server.db_path),
                "today": store.today().isoformat(),
            })
        elif path == BUDGETS:
            try:
                params = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=1)
            except ValueError:
                params = {}
            if set(params) != {"month"} or len(params["month"]) != 1:
                raise ValueError("Cần cung cấp đúng một tham số tháng YYYY-MM.")
            self._json(200, {"budgets": store.list_budgets(self.server.db_path, params["month"][0])})
        elif path in ASSETS:
            name, mime = ASSETS[path]
            try:
                content = (ROOT / "static" / name).read_bytes()
            except OSError:
                self._error(404, "Không tìm thấy tài nguyên.")
                return
            self._respond(200, mime, content)
        else:
            self._error(404, "Không tìm thấy địa chỉ.")

    def _write(self, path: str, query: str) -> None:
        item = re.fullmatch(r"/api/transactions/([1-9][0-9]{0,18})", path)
        if path == BUDGETS:
            if self.command != "PUT":
                self._error(405, "Phương thức không phù hợp với địa chỉ này.")
                return
            if query:
                raise ValueError("Gửi tháng trong phần dữ liệu ngân sách.")
        else:
            if path != API and not item:
                self._error(404, "Không tìm thấy địa chỉ.")
                return
            if (self.command == "POST") != (path == API):
                self._error(405, "Phương thức không phù hợp với địa chỉ này.")
                return
        if (len(self.headers.get_all("Content-Type", [])) != 1
                or self.headers.get_content_type() != "application/json"):
            self._error(415, "Cần gửi dữ liệu dưới dạng application/json.")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                or not re.fullmatch("[0-9]{1,10}", lengths[0])):
            self._error(400, "Độ dài dữ liệu không hợp lệ.")
            return
        size = int(lengths[0])
        if size > MAX_BODY:
            self._error(413, "Dữ liệu quá lớn.")
            return
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            self._error(400, "Dữ liệu JSON không hợp lệ.")
            return
        if path == BUDGETS:
            self._json(200, {"budget": store.set_budget(self.server.db_path, data)})
            return
        record_id = int(item[1]) if item else None
        if record_id is not None and record_id > 2**63 - 1:
            self._error(404, "Không tìm thấy giao dịch.")
            return
        if self.command == "DELETE":
            if data != {} or record_id is None:
                self._error(400, "Khi xóa, chỉ gửi một đối tượng JSON trống.")
                return
            store.delete(self.server.db_path, record_id)
            self._json(200, {"deleted": record_id})
        else:
            result = store.save(self.server.db_path, data, record_id)
            self._json(201 if record_id is None else 200, {"transaction": result})

    def _handle(self) -> None:
        try:
            if not self._local_request():
                self._error(403, "Chỉ chấp nhận yêu cầu từ ứng dụng trên máy này.")
                return
            path, _, query = self.path.partition("?")
            if self.command in ("GET", "HEAD"):
                self._get(path, query)
            else:
                self._write(path, query)
        except ValueError as exc:
            self._error(400, str(exc))
        except LookupError as exc:
            self._error(404, str(exc))
        except sqlite3.Error:
            self._error(503, "Không thể truy cập sổ thu chi. Vui lòng thử lại.")
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = _handle


def make_server(port: int, db_path: str | Path) -> LedgerServer:
    server = LedgerServer(("127.0.0.1", port), Handler)
    server.db_path = Path(db_path)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Cổng HTTP, mặc định 8765")
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "ledger.sqlite3",
                        help="Đường dẫn tệp SQLite")
    parser.add_argument("--empty", action="store_true",
                        help="Bỏ qua dữ liệu mẫu khi tạo sổ mới")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Cổng phải từ 0 đến 65535.")
    try:
        with make_server(args.port, args.db) as httpd:
            store.initialize(args.db, seed=not args.empty)
            print(f"Mở http://127.0.0.1:{httpd.server_port}/ để xem sổ thu chi.", flush=True)
            httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Không khởi động được ứng dụng. {exc}\n")


if __name__ == "__main__":
    main()
