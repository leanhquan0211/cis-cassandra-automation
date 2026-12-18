# Đọc code CIS 3.4

## 1. CIS yêu cầu gì và cần làm gì

Cassandra dùng tài khoản dịch vụ dành riêng, không có đặc quyền quản trị hệ điều hành.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc account và privileges. Evaluator dùng lại phép kiểm tra quyền của 1.5, sau đó so user/group được duyệt với UID tiến trình và User/Group trong systemd. Khác danh tính hoặc root/quyền quản trị là không đạt theo điều kiện tương ứng.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc tài khoản riêng cùng đặc quyền tiến trình Cassandra. |
| `evaluate` | Kiểm tra tài khoản riêng và đặc quyền OS theo phép kiểm tra 1.5. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Dùng lại plan/prepare của 1.5 để tránh hai cách sửa cùng một tài khoản. Helper tạo/kiểm user riêng, sửa drop-in và quyền dữ liệu, restart rồi xác minh. Không sửa quyền đăng nhập của người vận hành.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan`, `prepare` | Dùng lại backend tài khoản dịch vụ của [1.5](../cis_1_5/remediation.py). |

**Đầu vào cần chuẩn bị:** platform.dedicated_user/group và đầu vào tài khoản/sudoers giống 1.5.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```ini
[Service]
User=cassandra
Group=cassandra
```

Đây là danh tính mà systemd áp dụng khi khởi động dịch vụ. Sửa User= nhưng chưa restart chưa chứng minh PID đang chạy đã đổi user. Vì vậy audit đọc cả cấu hình và UID thật.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

1.1 kiểm sự tồn tại tài khoản, 1.5 kiểm đặc quyền tiến trình, 3.4 liên kết tiến trình với đúng danh tính dành riêng. Mã dùng lại không có nghĩa bỏ qua tiêu chí 3.4.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.4-XXXXXX")"
python -m demos.audit --control 3.4 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
