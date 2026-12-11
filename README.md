# Sổ Nhỏ

Ứng dụng quản lý thu chi bằng đồng Việt Nam cho một người dùng trên máy cá nhân. Python phục vụ giao diện web và API trên địa chỉ loopback. SQLite lưu giao dịch. Mọi tài nguyên giao diện đều nằm trong dự án.

![Tổng quan Sổ Nhỏ với dữ liệu mẫu](preview.png)

## Chạy trên Linux

Cần Bash, uv và Python 3.10 trở lên có sẵn trên máy. Mở terminal trong thư mục này và chạy

```bash
./run.sh
```

Mở [Sổ Nhỏ](http://127.0.0.1:8765/) trong trình duyệt. Nhấn Ctrl+C tại terminal để dừng. Lần chạy đầu, lệnh tạo môi trường riêng `.venv` rồi khởi tạo `data/ledger.sqlite3` với 108 giao dịch mẫu trải đều 6 tháng. Lần sau mở lại đúng sổ đã lưu. Không cần tải gói hay gọi dịch vụ ngoài.

Để thử một sổ trống riêng, giữ nguyên dữ liệu demo và chạy

```bash
./run.sh --empty --db data/ca-nhan.sqlite3 --port 8766
```

Mở [sổ riêng](http://127.0.0.1:8766/). Cờ `--empty` chỉ có hiệu lực lúc tạo sổ, không xóa giao dịch cũ. Khi muốn mở lại, dùng đúng đường dẫn `--db`.

## Dùng thử

1. Chọn **Thêm giao dịch**, nhập một khoản chi 45.000 đồng cho **Bữa trưa** và lưu. Số còn lại trong tháng giảm đúng 45.000 đồng. Đây là thu trừ chi trong tháng đã chọn, không cộng số dư tháng trước.
2. Chọn **Ăn uống** trong chú giải biểu đồ tròn. Tìm `bua trua`, nhấn vào giao dịch để chỉnh sửa hoặc xóa có xác nhận. Gõ số tiền bằng chữ số, ứng dụng tự thêm dấu phân cách hàng nghìn.
3. Mở **Báo cáo** để so sánh từng danh mục với tháng liền trước. Dùng bộ chọn tháng hoặc nhấn cột trên biểu đồ. Hai biểu đồ nhỏ trên thẻ thu và chi thể hiện tổng từng tháng trong 6 tháng gần nhất tính đến tháng đang xem.
4. Chọn **Xuất CSV** để tải giao dịch của tháng đang xem. Tại trang Giao dịch, tệp gồm toàn bộ kết quả sau khi lọc, bao gồm các trang chưa mở. Ngày trong tệp dùng định dạng ISO và số tiền là số đồng nguyên.

Ứng dụng dành cho máy cá nhân tin cậy. Không có đăng nhập, mã hóa cơ sở dữ liệu, đồng bộ hoặc sao lưu tự động. Các tiến trình khác trên cùng máy có thể truy cập dịch vụ khi đang chạy. Tránh công khai cổng HTTP, dữ liệu SQLite hoặc tệp CSV. Dừng máy chủ trước khi sao chép sổ để sao lưu. Khi sử dụng nhiều tab, tải lại trang để thấy thay đổi từ tab khác.

## Kiểm tra

```bash
./run.sh test
```

Không cần bước biên dịch hay đóng gói frontend. Các bài kiểm tra dùng HTTP trên cổng tạm và SQLite riêng, không ghi vào sổ cá nhân. Phần lưu trữ và kiểm tra đầu vào ở [store.py](store.py), API ở [server.py](server.py), giao diện ở [static](static/), kiểm tra ở [tests](tests/).

## Tính năng có thể giao cho My AI Office

Gợi ý cho một yêu cầu tiếp theo là đặt ngân sách theo danh mục cho từng tháng và xem số còn lại sau khi thêm, sửa hoặc xóa giao dịch. Tính năng này chưa có trong bản demo và chưa được chốt làm ca nghiệm thu.
