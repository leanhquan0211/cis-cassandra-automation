# Đọc code CIS 1.5

## 1. CIS yêu cầu gì và cần làm gì

Dịch vụ Cassandra phải chạy dưới tài khoản không phải root và không giữ đặc quyền hệ điều hành quá mức.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

`collect` đọc PID/UID thật, nhóm, `sudo -l -U`, các trường Linux capability trong `/proc`. Root, sudo quản trị hoặc capability quản trị rõ ràng là FAIL. Quyền giới hạn chưa xác định nhu cầu hoặc evidence chưa đủ là NEEDS_REVIEW.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc danh tính tiến trình, nhóm, sudo và Linux capability. |
| `evaluate` | Phân biệt root, quyền quản trị và quyền cần người rà soát. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan xác định tài khoản dịch vụ và các file sudoers được rà soát. Helper tạo/kiểm danh tính, bỏ nhóm đặc quyền của riêng user dịch vụ, xử lý entry sudo đã chỉ định, ghi systemd drop-in, chỉnh ownership data/log, restart và kiểm lại tiến trình.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Lập thay đổi danh tính dịch vụ và loại bỏ đặc quyền không cần. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Tên dịch vụ trong policy, UID/GID khi cần tạo, danh sách `sudoers_files` chứa entry của đúng user dịch vụ.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```ini
[Service]
User=cassandra
Group=cassandra
CapabilityBoundingSet=
AmbientCapabilities=
```

Đây là các khóa chính của drop-in systemd. `User`/`Group` là danh tính chạy dịch vụ. Hai tập capability rỗng giới hạn quyền đặc biệt của tiến trình. Khác với việc user SSH được cấp sudo để thực hiện audit.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Không gỡ sudo/nhóm của labadmin hoặc TV1–TV3. Rule sudo phức tạp không được đoán là an toàn hay tự xóa rộng. Kiểm tra sau sửa chưa đạt thì giao dịch không được báo thành công.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-1.5-XXXXXX")"
python -m demos.audit --control 1.5 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
