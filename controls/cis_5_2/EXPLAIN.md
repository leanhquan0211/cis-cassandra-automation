# Đọc code CIS 5.2

## 1. CIS yêu cầu gì và cần làm gì

Mã hóa kết nối client-node. Cần phân biệt bản nguồn: Audit chấp nhận enabled=true kể cả optional=true, còn Remediation hướng tới enabled=true/optional=false để bắt buộc mã hóa.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc hai boolean enabled/optional. Evaluator kiểm kiểu dữ liệu và dùng đúng điều kiện enabled=true của phần Audit. Không tự thêm phép thử plaintext/TLS thành một điều kiện CIS khác. Credential CQL vẫn giữ CA/hostname verification khi được dùng để thu thập dữ liệu.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc enabled và optional của client_encryption_options. |
| `evaluate` | Theo Audit CIS, enabled=true đạt dù optional còn true. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan kiểm vật liệu TLS và chọn enabled=true/optional=false. Helper tạo store, ghép namespace TV4, restart và thử CQL login có xác minh CA/hostname. Credential phải được chuẩn bị vật liệu TLS cho trạng thái sau sửa.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Kiểm tra vật liệu TLS và đề xuất bắt buộc mã hóa client. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Cert/key/CA theo node và secret store. Credentials JSON cần ca_file và cert_file/key_file khi môi trường yêu cầu mTLS.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
client_encryption_options:
  enabled: true
  optional: false
  keystore: /duong/dan/node.keystore
```

`enabled` bật TLS client. `optional=false` không cho dùng kết nối plaintext trên cổng đó. Khi optional=true, cả hai kiểu có thể được chấp nhận. `require_client_auth` nếu bật còn yêu cầu chứng chỉ client, khác việc đăng nhập role bằng username/password.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Giữ nguyên khác biệt Audit/Remediation của PDF, không âm thầm sửa yêu cầu để đạt số đẹp. Audit cấu hình PASS chưa chứng minh mọi client ngoài hệ thống đã được cấu hình đúng hoặc mọi đường mạng đều được bảo vệ.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-5.2-XXXXXX")"
python -m demos.audit --control 5.2 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
