# Đọc code CIS 3.6

## 1. CIS yêu cầu gì và cần làm gì

Bật cơ chế phân quyền truy cập datacenter bằng CassandraNetworkAuthorizer, với PasswordAuthenticator làm tiền điều kiện.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **cluster**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc network_authorizer/authenticator. Evaluator FAIL nếu một cơ chế còn AllowAll, PASS kỹ thuật với hai cơ chế hướng dẫn, còn lớp tùy biến cần rà soát. CIS không bắt buộc lab phải có hai DC để đọc cấu hình này.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc network_authorizer và tiền điều kiện authenticator. |
| `evaluate` | Kiểm tra phân quyền DC và xác thực theo cơ chế CIS hướng dẫn. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan kiểm 2.1 đã bật rồi chọn CassandraNetworkAuthorizer. Prepare tạo YAML TV3, runtime stop/ghép/start và kiểm lại. Backend không tự chuyển DC của node hoặc gán lại topology dữ liệu.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chỉ bật phân quyền DC sau khi đã có PasswordAuthenticator. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** 2.1 phải sẵn sàng, credential hợp lệ. Quyền DC cụ thể và nhu cầu truy cập cần người quản trị xác định.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
authenticator: PasswordAuthenticator
network_authorizer: CassandraNetworkAuthorizer
```

Khóa đầu xác thực danh tính. Khóa sau bật khả năng hạn chế role theo DC. Bật khả năng này không có nghĩa mọi role đã được gán một danh sách DC cụ thể phù hợp công việc.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `authorization`: Đã xác nhận cơ chế phân quyền DC được bật?
- `needs`: Quyết định quyền DC phù hợp nhu cầu truy cập?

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

Để kế thừa nhận xét về nhu cầu truy cập DC, collect bổ sung ảnh role/quyền
và đọc SELECT role, dcs FROM system_auth.network_permissions hai lần. Hai ảnh
phải giống nhau. Cấu trúc bảng đối chiếu với
[mã Cassandra 4.0.21](https://github.com/apache/cassandra/blob/cassandra-4.0.21/src/java/org/apache/cassandra/auth/CassandraNetworkAuthorizer.java).
Nếu không lấy đủ ngữ cảnh, không kế thừa PASS cũ. Phép evaluate CIS vẫn kiểm
network_authorizer/authenticator như trước, không đổi sang yêu cầu có hai DC.

Thử role vào DC1 được/đến DC2 bị từ chối là phép chứng minh bổ sung của lab, không phải điều kiện PASS tự thêm trong evaluator hiện tại. Mục M vẫn cần xác nhận người rà soát.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.6-XXXXXX")"
python -m demos.audit --control 3.6 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
