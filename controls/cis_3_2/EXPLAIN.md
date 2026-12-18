# Đọc code CIS 3.2

## 1. CIS yêu cầu gì và cần làm gì

Mật khẩu mặc định của role cassandra phải được thay đổi để credential công khai cassandra/cassandra không còn dùng được.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đăng nhập bằng danh tính audit hợp lệ trước, ghim đúng endpoint, sau đó thử credential mặc định. Chỉ lỗi AuthenticationFailed được phân loại từ chối xác thực. Timeout, lỗi CA hay mạng là lỗi thu thập, không phải bằng chứng đã đổi password.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Thử credential mặc định sau khi chứng minh endpoint hoạt động. |
| `evaluate` | Chỉ đạt khi credential mặc định bị từ chối vì xác thực. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan yêu cầu quản trị thay thế đã duyệt và secret mới. Helper CQL xác minh quản trị trên mọi endpoint, đổi password role cassandra rồi kiểm đăng nhập bằng secret mới. Không sửa JSON audit hoặc giả coi timeout là đã vá.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn quản trị thay thế và tham chiếu mật khẩu mới của cassandra. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** administrator, administrator_password_secret và password_secret. File chứa giá trị secret phải ngoài Git và mode 0600.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```sql
ALTER ROLE cassandra WITH PASSWORD = '<mat_khau_moi>';
```

Đây chỉ là cú pháp minh họa, không nhập secret thật vào lệnh shell/ảnh. Backend nhận secret qua JSON riêng và giữ giá trị ra khỏi plan/evidence. Role CQL cassandra khác Linux user cassandra.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Giữ quản trị thay thế trước khi đổi password. Credential mặc định bị từ chối là bằng chứng kiểm tra kỹ thuật theo phép thử, không được đánh đồng với lỗi TLS hoặc dịch vụ không chạy.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.2-XXXXXX")"
python -m demos.audit --control 3.2 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
