# Đọc code CIS 2.1

## 1. CIS yêu cầu gì và cần làm gì

Bật xác thực Cassandra trước khi cho client sử dụng. `AllowAllAuthenticator` tắt kiểm tra danh tính, hướng dẫn đi kèm là `PasswordAuthenticator`.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

`collect` đọc khóa authenticator. `evaluate` chuẩn hóa tên lớp, FAIL với AllowAll, PASS kỹ thuật với PasswordAuthenticator, NEEDS_REVIEW với cơ chế tùy biến chưa xác minh.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc cơ chế xác thực được khai báo trong cấu hình Cassandra. |
| `evaluate` | Phát hiện tắt xác thực hoặc chuyển cơ chế tùy biến sang rà soát. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

`plan` đề xuất đúng khóa authenticator. `prepare` tạo thao tác YAML thuộc TV2. Runtime ghép khóa, stop/start và kiểm lại. Credential phải dùng được sau khi bật auth, không được bỏ xác minh TLS để nối lại.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Đề xuất bật PasswordAuthenticator trong namespace TV2. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Credential quản trị hợp lệ cho trạng thái sau bật auth và runtime CQL đã chuẩn bị.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
authenticator: PasswordAuthenticator
```

Khóa này chọn bộ xác thực. Nó không tự định nghĩa toàn bộ quyền truy cập, đó là vai trò của `authorizer` ở 2.2. Khi auth vừa bật, Cassandra có thể khởi tạo role mặc định, sau đó cần xử lý 3.1/3.2.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Cấu hình custom authenticator cần người có chuyên môn xác nhận, backend không tự thay cơ chế tùy biến trên hệ thống lạ. Khởi tạo auth chỉ chấp nhận trạng thái schema đã được kiểm chứng, không giả một role inventory rỗng.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-2.1-XXXXXX")"
python -m demos.audit --control 2.1 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
