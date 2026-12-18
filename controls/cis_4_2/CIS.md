# CIS 4.2 — Bảo đảm bật auditing

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **53–54**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Audit logging ghi yêu cầu lệnh CQL đến node và việc xác thực, gồm đăng nhập thành công/thất bại. PDF nêu hai cách triển khai có sẵn và khả năng đưa logger tùy biến qua class name trong cassandra.yaml.

## Lý do
Cần quan tâm nỗ lực trái phép tạo, xóa hoặc sửa user/dữ liệu.

## Audit
PDF mô tả ghi qua Logback ra filesystem hoặc bảng Cassandra, mặc định khi bật sẽ ghi filesystem qua Logback. Kiểm tra:
```bash
cat cassandra.yaml | grep -A1 "audit_logging_options"
```
enabled=true là đạt, mọi giá trị khác là phát hiện không đạt.

## Remediation
Mở cassandra.yaml trong trình soạn thảo. Trong audit_logging_options, đặt enabled=true:
```yaml
audit_logging_options:
    enabled: true
```

## Tham khảo
https://docs.datastax.com/en/datastax_enterprise/4.8/datastax_enterprise/sec/secAudit.html#secAudit

## Ánh xạ CIS Controls trong bản gốc

- **v8 8.2 — Thu thập audit log** (IG 1, 2, 3): Bật logging trên tài sản doanh nghiệp theo quy trình quản lý audit log.
- **v7 6.2 — Kích hoạt audit logging** (IG 1, 2, 3): Bật logging cục bộ trên mọi hệ thống và thiết bị mạng.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
4.2 Ensure that auditing is enabled (Manual) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Audit logging in Cassandra logs every incoming CQL command request, Authentication 
(successful as well as unsuccessful login) to C* node. Currently, there are two 
implementations provided, the custom logger can be implemented and injected with the 
class name as a parameter in cassandra.yaml. 
Rationale: 
Unauthorized attempts to create, drop or alter users or data should be a concern. 
Audit: 
Allows logging to filesystem log files using logback or to a Cassandra table. When you 
turn on audit logging, the default is to write to logback filesystem log files. You can verify 
auditing is turned on: 
cat cassandra.yaml | grep -A1 "audit_logging_options"  
If enabled is set to true, then success. Anything else is a finding. 
Remediation: 
Open the cassandra.yaml file in a text editor 
In the audit_logging_options section, set enabled to true. 
# Audit logging options 
audit_logging_options: 
    enabled: true 
References: 
1. https://docs.datastax.com/en/datastax_enterprise/4.8/datastax_enterprise/sec/se
cAudit.html#secAudit 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
8.2 Collect Audit Logs 
 Collect audit logs. Ensure that logging, per the enterprise’s audit log 
management process, has been enabled across enterprise assets. ● ● ● 
Controls 
Version Control IG 1 IG 2 IG 3 
v7 
6.2 Activate audit logging 
 Ensure that local logging has been enabled on all systems and networking 
devices. 
● ● ●
```

</details>
