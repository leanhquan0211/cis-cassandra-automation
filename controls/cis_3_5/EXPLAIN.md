# Đọc code CIS 3.5

## 1. CIS yêu cầu gì và cần làm gì

Cassandra chỉ bind địa chỉ/interface được chấp thuận. Không dùng listen_address=0.0.0.0 và không cấu hình đồng thời listen_address với listen_interface.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc YAML, `ss -H -lnt` và `ip -j address show`. Evaluator kiểm wildcard/xung đột và so địa chỉ với mạng được duyệt. Thiếu thông tin interface/mạng thì NEEDS_REVIEW. Không thêm điều kiện rpc_address/CQL vào phép đánh giá của tiêu chí này.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc cấu hình listen cùng socket và địa chỉ interface thực tế. |
| `evaluate` | Đối chiếu địa chỉ listen với interface/mạng được chấp thuận. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan lấy IP node từ inventory hoặc inputs, kiểm thuộc mạng đã duyệt. Prepare mô tả YAML TV3 đặt listen_address và bỏ listen_interface. Runtime ghép đúng namespace rồi restart/kiểm. Không đổi DC, xóa dữ liệu hoặc khởi tạo lại node.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn IP listen đã duyệt và bỏ listen_interface xung đột. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Inventory đúng IP từng node và policy allowed_node_networks. Chỉ định listen_address riêng nếu cần.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
listen_address: 192.168.56.11
# Không đồng thời khai báo listen_interface.
```

Đây là ví dụ node thứ nhất, không dùng cùng IP cho mọi node. listen_address phục vụ giao tiếp liên node. allowed_node_networks trong policy là căn cứ phê duyệt, không phải rule firewall tự được áp dụng.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `approved_endpoint`: Địa chỉ/interface thực tế được chấp thuận?
- `topology`: Địa chỉ/interface phù hợp topology triển khai?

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

Đổi địa chỉ trên cụm đang có dữ liệu có thể cần kế hoạch migration ngoài phạm vi backend. Không dùng thao tác sửa cấu hình này như lệnh đổi topology tùy ý.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-3.5-XXXXXX")"
python -m demos.audit --control 3.5 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
