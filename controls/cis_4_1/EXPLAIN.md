# Đọc code CIS 4.1

## 1. CIS yêu cầu gì và cần làm gì

Bật logging của Cassandra. Audit dùng nodetool getlogginglevels, mức OFF là phát hiện. Khi sửa, lưu Logback để giữ cấu hình sau restart, không chỉ đổi mức tạm thời.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

`collect` chạy nodetool, tách từng dòng thành logger/mức và bỏ tiêu đề. Thiếu ROOT hoặc lệnh thất bại là ERROR. `evaluate` kiểm định dạng rồi duyệt từng mức, có OFF là FAIL. INFO/WARN/DEBUG/TRACE không bị loại chỉ vì khác lựa chọn của lab. Đường dẫn Logback được ghi làm ngữ cảnh, không dùng ROOT trong XML làm điều kiện Audit bổ sung.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Chạy nodetool và tách từng hàng logger thành dữ liệu có cấu trúc. |
| `evaluate` | Kiểm tra dữ liệu hợp lệ rồi kết luận có logger OFF hay không. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

`plan` liệt kê đúng logger OFF và chọn INFO. `render` parse XML, tìm đúng root/logger, tạo logger nếu chưa có, giữ appender/phần tử khác và đổi thuộc tính level. `prepare` đọc file, trả nội dung mới cùng runtime_levels. Runtime sao lưu/ghi có kiểm soát, stop/start, chạy nodetool setlogginglevel cho mức cần sửa rồi gọi lại audit để hậu kiểm.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn đúng logger OFF và đề xuất bật lại ở mức INFO. |
| `render` | Sửa đúng mức logger trong cây XML, giữ các phần tử còn lại. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** Không cần secret bổ sung. Lượt sửa chỉ chọn logger OFF trong bằng chứng còn mới và đúng node.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```xml
<configuration scan="true">
  <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
    <filter class="ch.qos.logback.classic.filter.ThresholdFilter">
      <level>INFO</level>
    </filter>
    <encoder>
      <pattern>%-5level [%thread] %date{ISO8601} %F:%L - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDOUT" />
  </root>
  <logger name="org.cisecurity.workbench" level="WARN" />
</configuration>
```

| Thành phần | Ý nghĩa |
| --- | --- |
| configuration scan=true | Theo dõi và nạp lại cấu hình Logback, không phải mọi cấu hình Cassandra |
| appender STDOUT / ConsoleAppender | Đặt tên đầu ra và chọn xuất console, không tự khai báo file log |
| ThresholdFilter INFO | Bỏ sự kiện dưới INFO ở appender, khác mức của logger |
| encoder / pattern | Định dạng văn bản của sự kiện được xuất |
| %-5level | Mức log căn trái, chiều rộng tối thiểu 5 ký tự |
| %thread / %date{ISO8601} | Tên luồng và thời điểm sự kiện |
| %F:%L | File và dòng mã nguồn gọi ghi log, có chi phí tính vị trí |
| %msg / %n | Nội dung thông báo và xuống dòng |
| root INFO | Logger gốc và mức mặc định cho logger kế thừa, không phải Linux root |
| appender-ref STDOUT | Nối logger tới đầu ra đã khai báo |
| logger ... WARN | Ngưỡng riêng cho tên logger minh họa và logger con kế thừa |

Một sự kiện đi qua ngưỡng logger trước, rồi tới filter của appender và encoder.
Ví dụ logger riêng WARN bỏ INFO nhưng nhận ERROR. Không sao chép cả ví dụ để
ghi đè cấu hình Cassandra đang có vì có thể mất appender ghi file.


## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Hàm render được fault dùng lại với OFF, nhưng prepare remediation chỉ nhận INFO. XML có DOCTYPE/ENTITY, root trùng hoặc logger trùng bị từ chối. Xuất lại XML có thể đổi khoảng trắng, không bảo đảm giữ nguyên từng ký tự. Đây là logging hệ thống, khác audit logging của 4.2.

[fault.py](fault.py): Hỗ trợ đặt ROOT OFF thật trong Logback/runtime, có backup và TTL/watchdog. Remediation bật lại logger từ yêu cầu CIS, recovery chỉ dùng để phục hồi khẩn cấp có ghi nhận.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-4.1-XXXXXX")"
python -m demos.audit --control 4.1 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
