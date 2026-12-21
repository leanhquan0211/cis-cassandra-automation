# Đọc code CIS 4.2

## 1. CIS yêu cầu gì và cần làm gì

Bật auditing bằng audit_logging_options.enabled=true. PDF gắn nhãn Manual nhưng phần Audit nêu rõ cờ true là điều kiện kỹ thuật đạt.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **M**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

`collect` parse YAML và đọc cờ enabled. `evaluate` chỉ PASS kỹ thuật khi giá trị đúng boolean true. Không bắt buộc BinAuditLogger hoặc một sự kiện mới như điều kiện thêm của nhóm. Runner giữ NEEDS_REVIEW cho mục M cho tới khi có xác nhận người rà soát.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc cờ enabled của audit_logging_options. |
| `evaluate` | Đạt kỹ thuật khi cờ audit enabled đúng bằng true. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

`plan` chỉ tạo phương án khi cờ chưa bật. `candidate`/`prepare` tạo nội dung YAML giữ các khóa audit khác. Trong engine hiện hành, nhánh 4.2 ghép trực tiếp dictionary TV4 để bật enabled, sau đó restart/kiểm. Hàm candidate còn được fault dùng để đặt false có kiểm soát.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chỉ lập thao tác bật audit nếu hiện chưa enabled. |
| `candidate` | Tạo nội dung YAML chỉ đổi cờ audit, không ghi file tại đây. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Không cần secret mới cho thao tác bật cờ. Cần quyền đọc/ghi cấu hình và lượt restart đã điều phối.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```yaml
audit_logging_options:
  enabled: true
```

`audit_logging_options` là nhóm tùy chọn auditing. `enabled` là boolean, không viết chuỗi 'true'. Logger implementation, đường dẫn và bộ lọc audit là các tùy chọn khác được giữ nguyên, không tự ép theo một mẫu không thuộc phép Audit của CIS.

## 5. Manual và điều kiện kết luận

Đây là Manual theo nhãn CIS. Kỹ thuật PASS ban đầu vẫn hiển thị NEEDS_REVIEW.
Người rà soát đọc bằng chứng và [review.yml](review.yml), trả lời thực tế:

- `enabled`: Đã xem bằng chứng audit_logging_options.enabled=true?
- `context`: Đã xác nhận cấu hình auditing phù hợp trạng thái được yêu cầu trong môi trường?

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

Collector còn lưu toàn bộ audit_logging_options vào audit_options để kiểm
ngữ cảnh kế thừa. Đổi bộ lọc/logger/đường dẫn audit cũng làm mất xác nhận cũ,
dù enabled vẫn true. Đây là điều kiện dùng lại nhận xét, không thêm điều kiện
PASS/FAIL kỹ thuật ngoài phép Audit CIS.

Technical PASS không thay xác nhận Manual. Người rà soát xem cờ đã bật trên đủ node và cấu hình phù hợp môi trường. Nếu muốn chứng minh có sự kiện audit thực tế, ghi đó là bằng chứng bổ sung, không giả đổi kết quả.

[fault.py](fault.py): Hỗ trợ đặt audit enabled=false thật, có backup và TTL/watchdog. Sau đó phải audit mới trước khi lập kế hoạch bật lại.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-4.2-XXXXXX")"
python -m demos.audit --control 4.2 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
