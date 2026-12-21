# Đọc code CIS 3.7

## 1. CIS yêu cầu gì và cần làm gì

Rà soát can_login và member_of của role người dùng, xác định quan hệ cấp role nào thực sự cần và thu hồi phần không cần.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **cluster**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector lấy role inventory. Evaluator bỏ qua role mặc định trong phần rà soát user-defined, so LOGIN và membership hiện có với policy. Không coi việc thiếu một role trong mẫu policy là quyền thừa.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Lấy LOGIN và membership từ danh sách role đã xác minh. |
| `evaluate` | Tìm LOGIN và membership không còn nhu cầu được duyệt. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan chọn membership thừa và LOGIN không cần, yêu cầu xử lý role chưa duyệt qua 3.3 trước. Prepare tạo thao tác CQL. Runtime REVOKE membership hoặc ALTER ROLE LOGIN=false, giữ role thành viên và kiểm lại.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn membership và LOGIN thừa, giữ nguyên role thành viên. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Policy can_login/member_of cho role đã duyệt, tùy chọn administrator riêng khi cần.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```sql
REVOKE writer_role FROM app_reader;
ALTER ROLE app_reader WITH LOGIN = false;
```

Lệnh đầu bỏ quan hệ app_reader nhận writer_role, không xóa writer_role. Lệnh sau cấm role đăng nhập trực tiếp, không mặc nhiên xóa mọi quyền mà role khác đang kế thừa từ nó. Chỉ áp dụng các thao tác có nhu cầu được duyệt.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `login`: Các role có can_login=true đều cần khả năng đăng nhập?
- `memberships`: Các quan hệ member_of đều cần thiết?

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

Thay đổi có hiệu lực cấp cụm, không cần chạy cùng REVOKE ba lần vì có ba node. Manual xác nhận nhu cầu công việc vẫn bắt buộc.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.7-XXXXXX")"
python -m demos.audit --control 3.7 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
