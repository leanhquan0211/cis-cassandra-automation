# Đọc code CIS 1.4

## 1. CIS yêu cầu gì và cần làm gì

Dùng Cassandra có bản vá mới phù hợp, còn hỗ trợ và lấy từ nguồn được chấp thuận. Khi nâng, làm theo từng node, có drain, dừng, sao lưu, kiểm log/SSTable/trạng thái cụm.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector dùng `nodetool version` lấy phiên bản server. `version_review` đối chiếu hồ sơ cập nhật 1.4. CIS minh họa `cassandra -v`, code dùng thông tin server đang chạy để tránh chỉ đọc binary không hoạt động.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc phiên bản Cassandra từ nodetool. |
| `evaluate` | Đối chiếu Cassandra với hồ sơ phiên bản đã rà soát. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

Plan chọn artifact Cassandra 4.0 được duyệt. Runtime drain, stop, backup data/config có metadata, tải/kiểm SHA256, chuyển binary, start, chạy `upgradesstables`, kiểm log và sức khỏe cụm. Không đổi schema hoặc reset dữ liệu để làm đẹp kết quả.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Ràng buộc artifact Cassandra 4.0 với SHA256 và điều kiện nâng bản. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Hồ sơ phiên bản/tương thích và artifact URL/SHA256. Cần đủ đĩa backup, checkpoint và giai đoạn thay đổi được điều phối.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```bash
/opt/cassandra/bin/nodetool version
/opt/cassandra/bin/nodetool status
```

`version` trả phiên bản node đang hoạt động. `status` kiểm thành viên cụm. `drain` đẩy memtable xuống đĩa trước khi dừng, còn `upgradesstables` là thao tác thay đổi SSTable khi nâng bản.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Chỉ nâng trong họ Cassandra 4.0, không hạ bản. Sau khi bắt đầu đổi SSTable, không thể coi đổi symlink về binary cũ là rollback dữ liệu hoàn chỉnh. Java/Python phải đạt tương thích trước.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-1.4-XXXXXX")"
python -m demos.audit --control 1.4 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
