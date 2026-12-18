# Đọc code CIS 2.2

## 1. CIS yêu cầu gì và cần làm gì

Bật phân quyền để thao tác chỉ được thực hiện khi role có quyền phù hợp. `AllowAllAuthorizer` là không đạt, cơ chế hướng dẫn là `CassandraAuthorizer`.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

`collect` đọc authorizer. `evaluate` phân biệt AllowAll, CassandraAuthorizer và cơ chế tùy biến cần rà soát. Đọc YAML hợp lệ không thay thế bằng chứng phiên bản/source của lượt chạy.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc cơ chế phân quyền được khai báo trong cấu hình Cassandra. |
| `evaluate` | Phát hiện tắt phân quyền hoặc chuyển cơ chế tùy biến sang rà soát. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan đề xuất authorizer, prepare tạo thao tác YAML TV2. Runtime chặn nếu bật CassandraAuthorizer mà chưa có PasswordAuthenticator, cho phép bật cùng 2.1 khi đủ đầu vào. Sau restart kiểm lại cấu hình.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Đề xuất bật CassandraAuthorizer trong namespace TV2. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Credential hợp lệ và 2.1 đã bật hoặc được xử lý trong cùng giai đoạn phù hợp.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
authenticator: PasswordAuthenticator
authorizer: CassandraAuthorizer
```

Dòng đầu xác định ai đăng nhập. Dòng sau quyết định danh tính đó được làm gì. Không đặt nhầm khóa `authorization` theo lỗi diễn đạt được ghi trong PDF.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Bật authorizer không tự chứng minh các grant hiện có đúng nhu cầu. Kiểm tra quyền thừa thuộc 3.3/3.7/3.8. Backend không tự cấp quyền mới để né lỗi thu thập.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-2.2-XXXXXX")"
python -m demos.audit --control 2.2 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
