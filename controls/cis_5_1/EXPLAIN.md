# Đọc code CIS 5.1

## 1. CIS yêu cầu gì và cần làm gì

Bảo vệ dữ liệu truyền giữa các node. Phần Audit chấp nhận all, dc hoặc rack, phần Remediation hướng dẫn đặt all và chuẩn bị keystore/truststore.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **cluster**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc server_encryption_options.internode_encryption. Evaluator PASS kỹ thuật với all/dc/rack, FAIL với none hoặc giá trị không thuộc lựa chọn được chấp nhận. Scope cluster tổng hợp dữ liệu các node, không lấy một node đại diện cho cả cụm. Phép Audit hiện tại đánh giá cấu hình, không tuyên bố đã tự kiểm mọi phiên dữ liệu thực tế.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc chế độ mã hóa liên node trong server_encryption_options. |
| `evaluate` | Chấp nhận all/dc/rack theo phần Audit CIS, từ chối none. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan kiểm cert/key/CA có SHA256 và secret reference, tạo rollout accept/encrypt/enforce. Helper xác minh key khớp cert, CA/SAN/IP, tạo JKS mới, rolling đủ node theo từng pha và kiểm TLS handshake. Giữ trust/cert/quyền truy cập hiện có, không bỏ xác minh SSL.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Kiểm tra vật liệu TLS và mô tả ba pha mã hóa liên node. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** PEM cert/key/CA theo từng node, SHA256 và store_password_secret. Phải chọn full inventory, cùng CA bundle và trạng thái đầu none thống nhất.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
server_encryption_options:
  internode_encryption: all
  optional: false
  keystore: /duong/dan/node.keystore
  truststore: /duong/dan/node.truststore
```

`all` mã hóa mọi kết nối liên node. `dc` chỉ mã hóa khác DC, `rack` khác rack. `optional` cho phép giai đoạn chuyển tiếp khi true. Keystore giữ danh tính/khóa dịch vụ, truststore giữ chứng chỉ được tin. Đường dẫn trong ví dụ là placeholder, mật khẩu store ở private inputs.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Không dùng pha accept để hạ một cụm đã mã hóa. Trạng thái mixed TLS hoặc rotation trên cụm đã bật cần kế hoạch migration khác. Audit chấp nhận dc/rack không đồng nghĩa backend sẽ đổi mọi cấu hình đó sang all tự động. Tạo store/component test không chứng minh rollout đã được thử live toàn bộ.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-5.1-XXXXXX")"
python -m demos.audit --control 5.1 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
