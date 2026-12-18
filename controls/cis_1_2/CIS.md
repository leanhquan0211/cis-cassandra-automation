# CIS 1.2 — Bảo đảm cài phiên bản Java mới nhất phù hợp

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **18–19**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Java là điều kiện tiên quyết để cài Cassandra. Phiên bản Java phải mới nhất trong số những phiên bản tương thích với nhu cầu vận hành của tổ chức.

## Lý do
Java SDK cập nhật giúp giảm khả năng tồn tại lỗ hổng. Phiên bản cài đặt phải được xác lập theo nhu cầu tổ chức và thuộc mức hỗ trợ có cập nhật thường xuyên để xử lý lỗ hổng.

## Audit
```bash
java -version
```
Ví dụ trong PDF là `java version "1.8.0_172"`, `Java(TM) SE Runtime Environment (build 1.8.0_172-b11)`. Đây là dữ liệu minh họa trong bản gốc.
Nếu Java đã cũ hoặc không còn hỗ trợ thì không đạt. Cassandra mong đợi Java 1.8. PDF ghi Java 11 trong Cassandra 4.0 là hỗ trợ thử nghiệm qua CASSANDRA-9608 và người sử dụng tự chịu rủi ro.

## Remediation
1. Gỡ Java cũ/không còn hỗ trợ nếu có.
2. Tải bản Java JDK hoặc OpenJDK mới nhất có tương thích.
3. Hoàn tất cài theo hướng dẫn được cung cấp.

## Tham khảo trong bản gốc
- http://www.oracle.com/technetwork/java/javase/downloads/index-jsp-138363.html#javasejdk
- http://openjdk.java.net/
- http://openjdk.java.net/install/index.html
- http://cassandra.apache.org/doc/latest/getting_started/installing.html#prerequisites
- https://www.java.com/en/download/help/index_installing.xml?os=All+Platforms&j=8&n=20

## Ánh xạ CIS Controls trong bản gốc

- **v8 16.5 — Dùng thành phần bên thứ ba cập nhật và tin cậy** (IG 2, 3): Chọn framework/thư viện đã được kiểm chứng nếu có thể, lấy từ nguồn tin cậy hoặc đánh giá lỗ hổng trước khi dùng.
- **v7 18.4 — Chỉ dùng thành phần bên thứ ba cập nhật và tin cậy** (IG 2, 3): Phần mềm của tổ chức chỉ dùng thành phần bên thứ ba cập nhật và được tin cậy.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
1.2 Ensure the latest version of Java is installed (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
A prerequisite to installing Cassandra is the installation of Java. The version of Java 
installed should be the most recent that is compatible with the organization's operational 
needs. 
Rationale: 
Using the most recent Java SDK version can help limit the possibilities for vulnerabilities 
in the software, the installation version applied during setup should be established 
according to the needs of the organization. Ensure you are using a release that is 
covered by a level of support which includes regular updates to address vulnerabilities. 
Audit: 
To verify that you have the correct version of java installed: 
# java -version 
java version "1.8.0_172" 
Java(TM) SE Runtime Environment (build 1.8.0_172-b11) 
If an old/unsupported version of Java is installed this is a finding. 
Apache Cassandra expects a version of 1.8. 
NOTE: Experimental support for Java 11 was added in Cassandra 4.0 (CASSANDRA-
9608). Running Cassandra on Java 11 is experimental. Do so at your own risk. 
Remediation: 
1. Uninstall the old/unsupported version of Java, if present. 
2. Download the latest compatible release of the Java JDK, or OpenJDK. 
3. Follow the provided installation instructions to complete the install. 
References: 
1. http://www.oracle.com/technetwork/java/javase/downloads/index-jsp-
138363.html#javasejdk 
2. http://openjdk.java.net/ 
3. http://openjdk.java.net/install/index.html 
4. http://cassandra.apache.org/doc/latest/getting_started/installing.html#prerequisite
s 
5. https://www.java.com/en/download/help/index_installing.xml?os=All+Platforms&j
=8&n=20 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
16.5 Use Up-to-Date and Trusted Third-Party Software 
Components 
 Use up-to-date and trusted third-party software components. When possible, 
choose established and proven frameworks and libraries that provide adequate 
security. Acquire these components from trusted sources or evaluate the software 
for vulnerabilities before use. 
 ● ● 
v7 
18.4 Only Use Up-to-date And Trusted Third-Party 
Components 
 Only use up-to-date and trusted third-party components for the software 
developed by the organization. 
 ● ●
```

</details>
