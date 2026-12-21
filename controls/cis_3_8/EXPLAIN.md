# Đọc code CIS 3.8

## 1. CIS yêu cầu gì và cần làm gì

Rà soát từng role có is_superuser=true, chỉ giữ quyền quản trị khi thực sự cần.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **cluster**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc is_superuser trực tiếp từ role inventory. Evaluator so với approved_superusers, không dùng số lượng cứng 'chỉ được một superuser'. Thiếu căn cứ phê duyệt là NEEDS_REVIEW.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Lấy thuộc tính superuser trực tiếp của các role trên cụm. |
| `evaluate` | Đối chiếu các superuser trực tiếp với nhu cầu đã duyệt. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan tìm superuser không được duyệt, bảo đảm còn admin LOGIN hợp lệ và chặn role được bảo vệ. Runtime ALTER ROLE SUPERUSER=false trên role được phép rồi kiểm lại toàn cảnh role.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn superuser thừa và bảo đảm vẫn còn quản trị hợp lệ. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** auth.approved_superusers đã duyệt và còn hạn, có admin thay thế đủ quyền khi cần.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```sql
ALTER ROLE role_khong_can_admin WITH SUPERUSER = false;
```

Lệnh bỏ quyền quản trị đặc biệt, không DROP ROLE và không tự thu hồi các grant thông thường khác. Danh sách superuser được chấp thuận là quyết định theo nhu cầu, không phải tạo thêm quyền trên database bằng file policy.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `owners`: Từng superuser có người chịu trách nhiệm và được chấp thuận?
- `necessary`: Từng superuser thực sự cần quyền quản trị cao nhất?

Chỉ xác nhận PASS khi mọi câu bắt buộc đều true và technical_status=PASS.
Lệnh review/finalize trong [hướng dẫn nhanh](../../docs/QUICKSTART.md#manual)
ghi nhận xác nhận gắn đúng lượt chạy. Không tạo review giả, không sửa JSON gốc.
FAIL kỹ thuật phải được xử lý và audit mới, ERROR cần sửa vấn đề thu thập.

Xác nhận đã gửi qua audit --confirm-manual (hoặc review-manual riêng) có thể
được kế thừa ở audit mới nếu kỹ
thuật vẫn đạt, cùng máy/phạm vi, policy, source/checklist và ngữ cảnh đã thu
thập không đổi. Mặc định tối đa 24 giờ từ bằng chứng gốc, không tự gia hạn.
Thay đổi hoặc lỗi được audit phát hiện sẽ hủy xác nhận của mục liên quan.
Xem [cách kế thừa và thu hồi Manual](../../docs/QUICKSTART.md#88-audit-lại-có-giữ-pass-manual-không).


## 6. Giới hạn và tạo lỗi

Không dùng policy riêng dễ hơn để lấy PASS và không thu hồi role thành viên đang được bảo vệ. Mọi superuser được giữ cần có lý do mà người rà soát chấp thuận.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.8-XXXXXX")"
python -m demos.audit --control 3.8 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
