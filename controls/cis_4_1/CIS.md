# CIS 4.1 — Bảo đảm bật logging

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **51–52**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả

Cassandra dùng Logback. Có thể đổi mức bằng nodetool setlogginglevel nhưng sau restart mức sẽ trở về cấu hình trong logback.xml. Các mức cấu hình gồm OFF, TRACE, DEBUG, INFO (mặc định), WARN và ERROR.

## Lý do

Không ghi log khiến sự cố và xâm nhập khó được phát hiện kịp thời, đồng thời có thể không đủ bằng chứng đáp ứng yêu cầu an toàn/quy định.

## Audit

```bash
nodetool getlogginglevels
```

Ví dụ ROOT=INFO và org.cisecurity.workbench=WARN. Mức OFF là phát hiện không đạt.

## Remediation

1. Sửa logback-test.xml nếu có, nếu không sửa logback.xml. Ví dụ nguyên bản:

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

2. Restart Apache Cassandra.

## Giá trị mặc định

INFO.

## Tham khảo

http://cassandra.apache.org/doc/latest/troubleshooting/reading_logs.html?highlight=logging

https://logback.qos.ch/manual/configuration.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 8.5 — Thu thập audit log chi tiết** (IG 2, 3): Ghi nguồn sự kiện, ngày, user, timestamp, địa chỉ nguồn/đích và thông tin hữu ích phục vụ điều tra trên tài sản chứa dữ liệu nhạy cảm.
- **v7 6.3 — Bật logging chi tiết** (IG 2, 3): Ghi nguồn sự kiện, ngày, user, timestamp, địa chỉ nguồn/đích và thông tin hữu ích.

<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
4.1 Ensure that logging is enabled. (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
Apache Cassandra uses Logback for logging functionality. While this can be set using 
nodetool setlogginglevel changes made using this method will be reverted to the 
level specified in the logback.xml file the next time the process restarts. 
The configurable logging levels are: 
• OFF 
• TRACE 
• DEBUG 
• INFO (Default) 
• WARN 
• ERROR 
Rationale: 
If logging is not enabled, issues may go undiscovered, and compromises and other 
incidents may occur without being quickly detected. It may also not be possible to 
provide evidence of compliance with security laws, regulations, and other requirements. 
Audit: 
Execute the following command to confirm the setting is correct: 
$ nodetool getlogginglevels 
Logger Name                                        Log Level 
ROOT                                                    INFO 
org.cisecurity.workbench                                WARN 
If set to OFF then this is a finding. 
Remediation: 
To remediate this setting: 
1. Edit the logback-test.xml if present; otherwise, edit the logback.xml 
<configuration scan="true">
  <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
    <filter class="ch.qos.logback.classic.filter.ThresholdFilter">
      <level>INFO</level>
    </filter>
    <encoder>
      <pattern>%-5level [%thread] %date{ISO8601} %F:%L - 
%msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDOUT" />
  </root>
  <logger name="org.cisecurity.workbench" level="WARN" />
</configuration> 
2. Restart the Apache Cassandra 
Default Value: 
INFO 
References: 
1. http://cassandra.apache.org/doc/latest/troubleshooting/reading_logs.html?highlig
ht=logging 
2. https://logback.qos.ch/manual/configuration.html 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
8.5 Collect Detailed Audit Logs 
 Configure detailed audit logging for enterprise assets containing sensitive data. 
Include event source, date, username, timestamp, source addresses, destination 
addresses, and other useful elements that could assist in a forensic investigation. 
 ● ● 
v7 
6.3 Enable Detailed Logging 
 Enable system logging to include detailed information such as an event source, 
date, user, timestamp, source addresses, destination addresses, and other useful 
elements. 
 ● ●
```

</details>
