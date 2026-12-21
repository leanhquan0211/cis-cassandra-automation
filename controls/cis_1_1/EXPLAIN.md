# Đọc code CIS 1.1

## 1. CIS yêu cầu gì và cần làm gì

Cassandra cần user và group dành riêng, user phải thuộc group đó. Tạo chúng nếu chưa tồn tại, dùng UID/GID chưa bị chiếm.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

`collect` đọc tài khoản qua thư viện `pwd`, `grp`, `os.getgrouplist`. `evaluate` kiểm sự tồn tại, danh tính và membership. Không tồn tại là FAIL. Chưa xác định tên dành riêng trong policy là NEEDS_REVIEW.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc user, group và quan hệ thành viên của tài khoản dịch vụ. |
| `evaluate` | Đối chiếu user/group dành riêng và quan hệ thành viên. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

`plan` dùng `identity_plan` kiểm user/group, UID/GID. `prepare` mô tả thao tác `identity`. Helper OS dùng `groupadd`, `useradd` hoặc `usermod` khi phù hợp, không đổi user thành viên. Đây chưa phải bước đổi tiến trình đang chạy sang user đó, việc này thuộc 1.5/3.4.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Kiểm tra UID/GID và lập thao tác tạo tài khoản dịch vụ riêng. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Tên user/group trong policy. Nếu thiếu tài khoản/nhóm, cung cấp UID/GID được chọn trong private inputs.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```bash
getent passwd cassandra
getent group cassandra
id cassandra
```

`passwd` cho biết UID/GID chính và home/shell. `group` cho biết GID và thành viên bổ sung. `id` cho thấy các nhóm hiệu lực. Tên dịch vụ lấy từ `platform.dedicated_user` và `dedicated_group`, không lấy từ user SSH.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `dedicated`: Tài khoản được dành riêng cho Cassandra và tiến trình liên quan?
- `membership`: User/group tồn tại và user thuộc group theo bằng chứng?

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

CIS minh họa lệnh useradd với home/shell cụ thể. Backend triển khai danh tính dịch vụ theo bố trí lab, không giả rằng mọi host đều dùng cùng UID/GID. Đọc metadata tài khoản thực tế trước khi quyết định.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-1.1-XXXXXX")"
python -m demos.audit --control 1.1 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
