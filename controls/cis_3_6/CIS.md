# CIS 3.6 — Bảo đảm kích hoạt phân quyền datacenter

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **44–45**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Phân quyền DC là cơ chế có thể thay thế qua network_authorizer. AllowAllNetworkAuthorizer đi kèm cho phép mọi role vào mọi DC và vô hiệu hóa kiểm soát DC. Nên đặt CassandraNetworkAuthorizer để lưu quyền hạn chế role vào các DC cụ thể.

## Lý do
network_authorizer cho phép hạn chế truy cập của role theo DC. Để hoạt động đúng, authenticator phải là PasswordAuthenticator.

## Audit
```bash
cat cassandra.yaml | grep -in "network_authorizer:"
```
Hướng dẫn là CassandraNetworkAuthorizer. AllowAllNetworkAuthorizer là phát hiện không đạt. Tệp nằm trong conf của tarball hoặc /etc/cassandra với gói cài.

## Remediation
1. Dừng Cassandra trên từng node.
2. Đặt network_authorizer thành CassandraNetworkAuthorizer trong cassandra.yaml.
3. Khởi động Cassandra.

## Giá trị mặc định
`network_authorizer: AllowAllNetworkAuthorizer`.

## Ánh xạ CIS Controls trong bản gốc

- **v8 16.11 — Dùng module/dịch vụ bảo mật ứng dụng đã được thẩm định** (IG 2, 3): Dùng thành phần chuẩn đã được rà soát cho định danh, xác thực, phân quyền, mã hóa và audit/log. Tận dụng chức năng nền tảng để giảm lỗi thiết kế/triển khai, chỉ dùng thuật toán mã hóa được chấp nhận và được rà soát rộng.
- **v7 14.7 — Cưỡng chế kiểm soát truy cập dữ liệu bằng công cụ tự động** (IG 3): Dùng công cụ tự động, ví dụ DLP trên host, để cưỡng chế kiểm soát kể cả khi dữ liệu được sao chép khỏi hệ thống.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.6 Ensure that Data Center Authorizations is activated (Manual) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
Authorization at Data Center level is pluggable in Cassandra and is configured using the 
network_authorizer setting in cassandra.yaml. Cassandra ships with 
AllowAllNetworkAuthorizer which allows any role to access any datacenter 
effectively disabling datacenter authorization; which is the current behavior. 
It should be set to CassandraNetworkAuthorizer which allows the ability to store 
permissions which restrict role access to specific datacenters. 
Rationale: 
The network_authorizer parameter in the cassandra.yaml file allows an operator to 
restrict the access of a Cassandra role to specific datacenters. Keep in mind that for this 
to work correctly, the authenticator setting in cassandra.yaml file must be set to 
PasswordAuthenticator. 
Audit: 
Run the following command to verify whether network authorization is enabled 
(network_authorizer value set to CassandraNetworkAuthorizer) on the Cassandra 
server. 
The Cassandra configuration files can be found in the conf directory of tarballs. For 
packages, the configuration files will be located in /etc/cassandra. 
cat cassandra.yaml | grep -in "network_authorizer:" 
If network_authorizer is set to AllowAllNetworkAuthorizer, then this is a finding. 
Remediation: 
1. Stop the Cassandra database on each node. 
2. Modify the cassandra.yaml file to modify entry for network_authorizer: set it to 
CassandraNetworkAuthorizer 
3. Start the Cassandra database. 
Default Value: 
network_authorizer: AllowAllNetworkAuthorizer 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
16.11 Leverage Vetted Modules or Services for Application 
Security Components 
 Leverage vetted modules or services for application security components, such 
as identity management, encryption, and auditing and logging. Using platform 
features in critical security functions will reduce developers’ workload and minimize 
the likelihood of design or implementation errors. Modern operating systems provide 
effective mechanisms for identification, authentication, and authorization and make 
those mechanisms available to applications. Use only standardized, currently 
accepted, and extensively reviewed encryption algorithms. Operating systems also 
provide mechanisms to create and maintain secure audit logs. 
 ● ● 
v7 
14.7 Enforce Access Control to Data through Automated 
Tools 
 Use an automated tool, such as host-based Data Loss Prevention, to enforce 
access controls to data even when data is copied off a system. 
  ●
```

</details>
