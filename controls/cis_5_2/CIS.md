# CIS 5.2 — Mã hóa client

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **58–59**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Cassandra cho phép mã hóa dữ liệu truyền giữa client và node. Mặc định mã hóa client bị tắt.

## Lý do
Dữ liệu truyền giữa client và node cần mã hóa để tránh nghe lén mạng, dù hợp lệ hay không.

## Audit
Cấu hình nằm trong conf của tarball hoặc /etc/cassandra với gói cài. Đọc client_encryption_options, xem enabled và optional:
```yaml
enabled: true
optional: false
```
- Cả hai false: mọi kết nối client không mã hóa, không đạt.
- enabled=true, optional=false: bắt buộc mã hóa, không có phát hiện.
- enabled=false, optional=true: enabled chi phối, vẫn không mã hóa, không đạt.
- Cả hai true: cho phép mã hóa lẫn không mã hóa trên cùng cổng, phần Audit của PDF ghi không có phát hiện.
Có thể dùng một trong hai lệnh:
```bash
cat cassandra.yaml | grep -A7 -in "client_encryption_options:"
cat cassandra.yaml | grep -A2 -in "client_encryption_options:"
```
Phần Audit kết luận enabled=true là đạt, khác đi là phát hiện.

## Remediation
Triển khai trước khi cho truy cập server:
1. Dừng Cassandra.
2. Chuẩn bị keystore/truststore nếu chưa có.
3. Đặt enabled=true và optional=false dưới client_encryption_options trong cassandra.yaml để bắt buộc mã hóa toàn bộ kết nối client-node.
4. Khởi động Cassandra.

## Giá trị mặc định
enabled=false, optional=false.

## Tham khảo
http://cassandra.apache.org/doc/latest/operating/security.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 3.10 — Mã hóa dữ liệu nhạy cảm trên đường truyền** (IG 2, 3): Mã hóa dữ liệu nhạy cảm khi truyền, ví dụ TLS và SSH.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
5.2 Client Encryption (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Cassandra offers the option to encrypt data in transit between the client and nodes on 
the cluster. By default client encryption is turned off. 
Rationale: 
Data in transit between the client and node on the cluster should be encrypted to avoid 
network snooping, whether legitimate or not. 
Audit: 
The Cassandra configuration files can be found in the conf directory of tarballs. For 
packages, the configuration files will be located in /etc/cassandra. 
Open up the cassandra.yaml file, look for client_encryption_options section. 
Look for enabled: and optional: 
enabled: true 
 
optional: false 
If neither is true, then all client connections are unencrypted which makes this a finding. 
If enabled is true and optional is false, then all client connections must be encrypted 
which makes this not a finding. 
If enabled is false and optional is true, then enabled wins and all client connections are 
unencrypted which makes this a finding. 
If both are set to true, then both unencrypted and encrypted connections are allowed on 
the same port which makes this not a finding. 
You can also excuse this command 
cat cassandra.yaml | grep -A7 -in "client_encryption_options:" 
or 
cat cassandra.yaml | grep -A2 -in "client_encryption_options:" 
If enabled is set to true, then success. Anything else is a finding. 
Remediation: 
The client encryption should be implemented before anyone accesses the Cassandra 
server. 
To enable the client encryption mechanism: 
1. Stop the Cassandra database. 
2. If not done so already, build out your keystore and truststore. 
3. Modify cassandra.yaml file to modify/add entries under 
client_encryption_options: 
set enabled: true 
 
set optional: false 
This will force all connections to be encrypted between client and node on the 
cluster.  
4. Start the Cassandra database. 
Default Value: 
enabled: false 
 
optional: false 
References: 
1. http://cassandra.apache.org/doc/latest/operating/security.html 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
3.10 Encrypt Sensitive Data in Transit 
 Encrypt sensitive data in transit. Example implementations can include: 
Transport Layer Security (TLS) and Open Secure Shell (OpenSSH). 
 ● ● 
v7 14.4 Encrypt All Sensitive Information in Transit  Encrypt all sensitive information in transit.  ● ●
```

</details>
