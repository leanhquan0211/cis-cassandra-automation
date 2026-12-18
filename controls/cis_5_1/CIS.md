# CIS 5.1 — Mã hóa liên node

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **56–57**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Cassandra cho phép mã hóa dữ liệu truyền giữa các node. Mặc định mã hóa liên node bị tắt.

## Lý do
Dữ liệu trên đường truyền cần mã hóa để tránh nghe lén mạng, dù hợp lệ hay không.

## Audit
```bash
cat cassandra.yaml | grep -in "internode_encryption:"
```
Các giá trị chấp nhận là all, dc hoặc rack. none là phát hiện không đạt. Cấu hình nằm trong conf của tarball hoặc /etc/cassandra với gói cài.

## Remediation
Triển khai mã hóa trước khi cho bất kỳ ai truy cập server:
1. Dừng Cassandra.
2. Chuẩn bị keystore/truststore nếu chưa có.
3. Trong cassandra.yaml, đặt internode_encryption thành all.
4. Khởi động Cassandra.

## Giá trị mặc định
`internode_encryption: none`.

## Tham khảo
http://cassandra.apache.org/doc/latest/operating/security.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 3.10 — Mã hóa dữ liệu nhạy cảm trên đường truyền** (IG 2, 3): Mã hóa dữ liệu nhạy cảm khi truyền, ví dụ TLS và SSH.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
5.1 Inter-node Encryption (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Cassandra offers the option to encrypt data in transit between nodes on the cluster. By 
default, inter-node encryption is turned off. 
Rationale: 
Data being transferred on the wire should be encrypted to avoid network snooping, 
whether legitimate or not. 
Audit: 
Run the following command to verify whether inter-node encryption is enabled. 
cat cassandra.yaml | grep -in "internode_encryption:" 
Acceptable values are all, dc or rack. If the internode_encryption is set to none, 
this is a finding. 
Note: The Cassandra configuration files can be found in the conf directory of tarballs. 
For packages, the configuration files will be located in /etc/cassandra. 
Remediation: 
The inter-node encryption should be implemented before anyone accesses the 
Cassandra server. 
To enable the inter-node encryption mechanism: 
1. Stop the Cassandra database. 
2. If not done so already, build out your keystore and truststore. 
3. Modify cassandra.yaml file to modify/add entry for internode_encryption: 
set it to all 
4. Start the Cassandra database. 
Default Value: 
internode_encryption: none 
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
