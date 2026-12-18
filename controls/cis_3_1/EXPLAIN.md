# Đọc code CIS 3.1

## 1. CIS yêu cầu gì và cần làm gì

Tách quản trị khỏi tài khoản mặc định: có quản trị thay thế hợp lệ và bỏ superuser mặc định/không được chấp thuận.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc role/is_superuser/can_login/member_of qua CQL đã xác thực, kiểm tính đầy đủ. Evaluator FAIL nếu cassandra còn superuser hoặc có superuser ngoài duyệt, đồng thời cần quản trị thay thế đăng nhập được. Thiếu danh sách duyệt thì NEEDS_REVIEW.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Lấy danh sách role và quyền đăng nhập qua CQL đã xác thực. |
| `evaluate` | Kiểm tra quản trị thay thế và superuser ngoài danh sách duyệt. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan chọn replacement_admin và secret reference. Runtime tạo admin nếu thiếu, xác minh đăng nhập mọi endpoint trước khi bỏ quyền superuser mặc định hoặc ngoài policy. Không reset password admin đã tồn tại. Bảo vệ role thành viên và thực hiện CQL một lần cho cả cụm.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chuẩn bị quản trị thay thế trước khi bỏ superuser không được duyệt. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Policy approved_superusers, replacement_admin và password_secret trong private inputs. Nếu chuyển khỏi credential mặc định, chuẩn bị next-credentials-file theo hướng dẫn remediation.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```sql
ALTER ROLE cassandra WITH SUPERUSER = false;
```

Đây là CQL quản trị để bỏ thuộc tính superuser, không xóa Linux user và không xóa dữ liệu. Backend dùng ALTER ROLE được Cassandra hỗ trợ thay cho cách sửa trực tiếp bảng hệ thống trong ví dụ PDF.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Không được bỏ quản trị cuối cùng hoặc thu hồi quyền của các role thành viên đang được bảo vệ. Thay đổi đi qua một endpoint nhưng tác động role dùng chung của cả cụm.

[fault.py](fault.py) có backend tạo một role thử `cis_fault_<plan-id>_31`,
SUPERUSER=true, LOGIN=false, không password, membership hoặc grant dữ liệu.
Không đổi role cassandra hoặc tài khoản của thành viên. Chỉ chạy sau audit
đủ inventory và approval ký, qua node điều phối cố định, không lặp trên ba node.

Role superuser ngoài policy có thể làm cả 3.3/3.7/3.8 FAIL khi audit toàn bộ,
đây là cùng sai lệch thực tế, không phải backend fault riêng của các mục đó.
Remediation 3.1 có thể bỏ superuser của role thử nhưng role dư vẫn cần xử lý.
Để dọn trọn lượt thử, remediation 3.3 xóa riêng các role thử rồi audit mới.
Journal chỉ đóng REMEDIATED khi mọi role thử đã được dọn. Watchdog/recover là
phục hồi khẩn cấp, không thay thao tác remediation. Xem [hướng dẫn CQL fault](../../docs/REMEDIATION.md#10-fault-cql-31-va-33).

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.1-XXXXXX")"
python -m demos.audit --control 3.1 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
