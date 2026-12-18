# Đọc code CIS 1.2

## 1. CIS yêu cầu gì và cần làm gì

Dùng Java còn được hỗ trợ, có bản vá phù hợp và tương thích nhu cầu Cassandra. Không hiểu 'mới nhất' là tự nâng sang bất kỳ major Java nào.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector tìm executable của JVM đang chạy Cassandra từ systemd và `/proc`, rồi chạy `java -version`. `version_review` đối chiếu phiên bản với hồ sơ `platform.update_review['1.2']`, thời hạn và căn cứ tương thích. Chỉ đọc Java có trong PATH của user SSH có thể nhầm JVM.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc phiên bản và nhà cung cấp JVM đang chạy Cassandra. |
| `evaluate` | Đối chiếu JVM với hồ sơ cập nhật và tương thích được duyệt. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

`plan` ràng buộc bản Java 8 và artifact HTTPS/SHA256. Runtime tải, kiểm hash, giải nén an toàn, drain/stop khi cần đổi runtime, chuyển bản được duyệt, start và kiểm JVM thật. Giữ bản cũ để phục hồi có kiểm soát.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Ràng buộc artifact Java 8 với SHA256 và hồ sơ phiên bản. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Hồ sơ phiên bản còn hạn trong policy và URL/SHA256 artifact đã rà soát trong private inputs.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```bash
/opt/temurin8/bin/java -version
systemctl show cassandra --property=MainPID --value
```

`/opt/temurin8` là đường dẫn runtime trong lab. PID cho phép xác định executable thật trong `/proc/<PID>/exe`. Đây là cấu hình vận hành, không phải con số phiên bản bắt buộc do CIS ấn định.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Backend chỉ triển khai họ Java 8 trong phạm vi lab. Không tự gỡ JVM mà hệ thống khác còn dùng. Việc giữ bản cũ phục vụ rollback không được hiểu là đã rà soát mọi cài đặt Java trên máy.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-1.2-XXXXXX")"
python -m demos.audit --control 1.2 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
