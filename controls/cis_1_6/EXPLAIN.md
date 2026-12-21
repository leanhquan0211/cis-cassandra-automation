# Đọc code CIS 1.6

## 1. CIS yêu cầu gì và cần làm gì

Cài và chạy NTP hoặc cơ chế tương đương để đồng hồ trên tất cả node được đồng bộ.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector đọc `chronyc tracking` hoặc `timedatectl`, lấy trạng thái synchronized. `evaluate` yêu cầu boolean hợp lệ và xét đã đồng bộ hay chưa. Không dùng ngưỡng 100 ms riêng của bản lab cũ làm điều kiện PASS/FAIL.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc trạng thái đồng bộ giờ từ Chrony hoặc timedatectl. |
| `evaluate` | Kiểm tra đã đồng bộ giờ, không thêm ngưỡng lệch giờ của lab. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan chọn `chrony` hoặc `systemd-timesyncd` và các nguồn giờ được chỉ định. Helper cài/bật dịch vụ, sửa cấu hình nguồn nếu có, rồi đợi trạng thái đồng bộ thực tế. Không gọi date để giả làm đồng hồ đã đồng bộ.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn dịch vụ và nguồn đồng bộ giờ được chỉ định. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** `time_service`, tùy chọn `servers` trong private inputs và khả năng kết nối nguồn giờ.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```text
server ntp.example.org iburst
```

Đây là ví dụ cú pháp nguồn Chrony, cần thay bằng server thật được chấp thuận. `iburst` giúp lấy mẫu ban đầu nhanh hơn. Với timesyncd, backend dùng drop-in và khóa `NTP=` thay cho cú pháp Chrony.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `all_nodes`: Đã xem bằng chứng đồng bộ trên đủ các node thuộc phạm vi?
- `sources`: NTP hoặc cơ chế tương đương và nguồn giờ phù hợp?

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

Khi xét kế thừa nhận xét, collect bổ sung hash các file Chrony/NTP/timesyncd
trong lab. Probe Chrony ghi reference_id. Đổi nguồn giờ/cấu hình cần rà soát
lại, còn offset_ms dao động khi vẫn synchronized không tự làm mất xác nhận.
Không đưa ngưỡng độ lệch giờ mới vào điều kiện đánh giá CIS.

Nguồn không truy cập được thì bật dịch vụ chưa đủ để đạt. Phải kiểm mọi node trong phạm vi. Tên nguồn trong ví dụ không phải server có thể dùng nguyên xi.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-1.6-XXXXXX")"
python -m demos.audit --control 1.6 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
