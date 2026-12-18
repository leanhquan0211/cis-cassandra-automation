# CIS 3.5 — Bảo đảm Cassandra chỉ lắng nghe trên interface được chấp thuận

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **42–43**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Khi listen_address trống và listen_interface bị comment, InetAddress.getLocalHost() tự xác định địa chỉ. Nếu hostname/phân giải tên/node đúng, đây là địa chỉ gắn với hostname. listen_address không được đặt 0.0.0.0.

## Lý do
Địa chỉ/interface bind cho biết node khác kết nối tới đâu. Cần đổi mặc định để nhiều node giao tiếp.

## Audit
Đọc listen_address hoặc listen_interface. Wildcard 0.0.0.0 hoặc địa chỉ/interface chưa được chấp thuận là phát hiện không đạt:
```bash
cat cassandra.yaml | grep -in "listen_address:" | grep "0.0.0.0"
cat cassandra.yaml | grep -in "listen_address:"
cat cassandra.yaml | grep -in "listen_interface:"
```

## Remediation
Đặt listen_address hoặc listen_interface, không đồng thời cả hai, thành địa chỉ/interface được chấp thuận.

## Giá trị mặc định
`listen_address: localhost`. `listen_interface: eth0` nhưng mặc định bị comment.

## Tham khảo
http://cassandra.apache.org/doc/3.11/configuration/cassandra_config_file.html#listen-address

http://cassandra.apache.org/doc/3.11/configuration/cassandra_config_file.html#listen-interface

## Ánh xạ CIS Controls trong bản gốc



<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.5 Ensure that Cassandra only listens for network connections 
on authorized interfaces (Manual) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
When listen_address is blank and listen_interface is commented out, this will be 
set automatically by InetAddress.getLocalHost(). Presuming the node is configured 
correctly, e.g. hostname, name resolution, etc., this will configure the node to use the 
address associated with the hostname. The listen_address must not be set to 
0.0.0.0. 
Rationale: 
Setting the address or interface to bind to will tell other Cassandra nodes to which 
address or interface to connect. This must be changed from the default in order for 
multiple nodes to be able to communicate. 
Audit: 
Check the value of listen_address or listen_interface in the cassandra.yaml. If 
listen_address is set 0.0.0.0 or a non-authorized address or interface is specified, 
this is a finding. 
Run these command to assist: 
cat cassandra.yaml | grep -in "listen_address:" | grep "0.0.0.0" 
cat cassandra.yaml | grep -in "listen_address:" 
cat cassandra.yaml | grep -in "listen_interface:" 
Remediation: 
Set the listen_address or listen_interface, not both, in the cassandra.yaml to 
an authorized address or interface. 
Default Value: 
listen_address: localhost 
listen_interface: eth0, but is commented out by default. 
References: 
1. http://cassandra.apache.org/doc/3.11/configuration/cassandra_config_file.html#li
sten-address 
2. http://cassandra.apache.org/doc/3.11/configuration/cassandra_config_file.html#li
sten-interface 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
4.4 Implement and Manage a Firewall on Servers 
 Implement and manage a firewall on servers, where supported. Example 
implementations include a virtual firewall, operating system firewall, or a third-
party firewall agent. 
● ● ● 
v7 
9.2 Ensure Only Approved Ports, Protocols and Services 
Are Running 
 Ensure that only network ports, protocols, and services listening on a system 
with validated business needs, are running on each system. 
 ● ●
```

</details>
