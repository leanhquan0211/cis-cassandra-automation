# Đọc code CIS 3.3

## 1. CIS yêu cầu gì và cần làm gì

Rà soát role và quyền, quyết định quyền nào thực sự cần rồi loại bỏ quyền dư. Nhu cầu công việc phải do người có trách nhiệm xác định.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **cluster**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector dùng SELECT role inventory, LIST ROLES và LIST ALL PERMISSIONS, không đọc hash mật khẩu. Evaluator tính role tổ tiên, quyền kế thừa và tài nguyên bao phủ, so với access.approved_roles. Thiếu policy đủ căn cứ là NEEDS_REVIEW.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Thu thập đầy đủ role, membership và các quyền CQL trực tiếp. |
| `evaluate` | Tìm role và quyền thừa, gồm cả quyền nhận qua kế thừa. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan mô phỏng các thao tác thu hồi grant/membership, bỏ LOGIN/SUPERUSER và drop role không cần. Mô phỏng phải giải quyết phát hiện trước khi apply. Runtime kiểm hash role trước/sau, dùng CQL có cấu trúc và chặn role thành viên/owner cùng quyền kế thừa của họ.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Mô phỏng thu hồi quyền thừa trước khi đưa thao tác CQL vào plan. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Policy role/quyền đã duyệt, closed_world_permissions=true. Có thể cần administrator thay thế nếu danh tính đang dùng không phù hợp thao tác.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```sql
REVOKE MODIFY ON TABLE cis_demo.items FROM app_reader;
```

Ví dụ này bỏ quyền ghi trực tiếp của app_reader trên một bảng, không xóa bảng. Nếu quyền vẫn nhận từ role cha, chỉ thu hồi grant trực tiếp chưa chắc loại được quyền hiệu lực. Vì vậy code kiểm cả đồ thị membership.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `necessary_roles`: Mỗi role hiện có đều có nhu cầu được xác nhận?
- `least_privilege`: Quyền trực tiếp và kế thừa đều cần thiết cho công việc?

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

Không diễn giải 'không nằm trong policy' thành tự do xóa role. Plan bảo vệ truy cập thành viên và không cho nhập câu CQL tùy ý. Kỹ thuật phù hợp policy vẫn cần rà soát Manual về nhu cầu thực tế.

[fault.py](fault.py) tạo role thử dư thừa `cis_fault_<plan-id>_33`, LOGIN=false,
SUPERUSER=false, không membership hoặc quyền trực tiếp. Chỉ tạo role mới,
không sửa quyền tài khoản đang dùng hoặc thêm grant trên dữ liệu ứng dụng.
Audit nhận diện role không cần thiết theo policy. Remediation 3.3 lập DROP
đúng role thử, runtime kiểm kết quả và đóng journal của fault.

CQL fault có chữ ký, kiểm đủ endpoint, chạy một lần cấp cụm qua node điều phối
cố định. Không trộn với fault 4.1/4.2. Có thể làm 3.7 cùng FAIL vì xuất hiện
role không được duyệt, không che kết quả đó hoặc bật backend fault 3.7.
Xem [hướng dẫn CQL fault](../../docs/REMEDIATION.md#10-fault-cql-31-va-33).

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.3-XXXXXX")"
python -m demos.audit --control 3.3 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
