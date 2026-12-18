# CIS 2.1 — Bảo đảm bật xác thực cho cơ sở dữ liệu Cassandra

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **29–30**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Xác thực Cassandra là cơ chế có thể thay thế, cấu hình bằng `authenticator` trong cassandra.yaml. Hai lựa chọn đi kèm là AllowAllAuthenticator và PasswordAuthenticator. AllowAllAuthenticator mặc định không kiểm tra thông tin đăng nhập, tức tắt xác thực. PasswordAuthenticator lưu thông tin xác thực mã hóa trong bảng hệ thống và cho phép xác thực username/password.

## Lý do
Xác thực là điều kiện của hệ thống phân quyền. Tắt xác thực cũng vô hiệu hóa phân quyền. Không xác thực client/user/server có thể cho phép truy cập trái phép và không truy được nguồn thao tác. Phải triển khai xác thực trước khi cho truy cập server.

## Audit
Đọc authenticator trong cấu hình, hướng dẫn là PasswordAuthenticator:
```bash
cat cassandra.yaml | grep -in "authenticator:"
```
AllowAllAuthenticator là phát hiện không đạt. Tệp cấu hình nằm trong conf của tarball hoặc /etc/cassandra với gói cài.

## Remediation
1. Dừng Cassandra.
2. Sửa/thêm `authenticator: PasswordAuthenticator` trong cassandra.yaml.
3. Khởi động Cassandra.

## Giá trị mặc định
`authenticator: AllowAllAuthenticator`.

## Tham khảo
http://cassandra.apache.org/doc/latest/getting_started/configuring.html

http://cassandra.apache.org/doc/latest/operating/security.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 16.11 — Dùng module/dịch vụ bảo mật ứng dụng đã được thẩm định** (IG 2, 3): Dùng thành phần chuẩn đã được rà soát cho định danh, xác thực, phân quyền, mã hóa và audit/log. Tận dụng chức năng nền tảng để giảm lỗi thiết kế/triển khai, chỉ dùng thuật toán mã hóa được chấp nhận và được rà soát rộng.
- **v7 14.7 — Cưỡng chế kiểm soát truy cập dữ liệu bằng công cụ tự động** (IG 3): Dùng công cụ tự động, ví dụ DLP trên host, để cưỡng chế kiểm soát kể cả khi dữ liệu được sao chép khỏi hệ thống.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
2.1 Ensure that authentication is enabled for Cassandra 
databases (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Authentication is pluggable in Cassandra and is configured using the authenticator 
setting in cassandra.yaml. Cassandra ships with two options included in the default 
distribution, AllowAllAuthenticator and PasswordAuthenticator. The default, 
AllowAllAuthenticator, performs no authentication checks and therefore requires no 
credentials. It is used to disable authentication completely. The second option, 
PasswordAuthenticator, stores encrypted credentials in a system table. This can be 
used to enable simple username/password authentication. 
Rationale: 
Authentication is a necessary condition of Cassandra’s permissions subsystem, so if 
authentication is disabled then so are permissions. Failure to authenticate clients, users, 
and/or servers can allow unauthorized access to the Cassandra database and can 
prevent tracing actions back to their sources. The authentication mechanism should be 
implemented before anyone accesses the Cassandra server. 
Audit: 
Run the following command to verify whether authentication is enabled (authenticator 
values set to PasswordAuthenticator) on the Cassandra server. 
The Cassandra configuration files can be found in the conf directory of tarballs. For 
packages, the configuration files will be located in /etc/cassandra. 
cat cassandra.yaml | grep -in "authenticator:" 
If authenticator is set to AllowAllAuthenticator, then this is a finding. 
Remediation: 
To enable the authentication mechanism: 
1. Stop the Cassandra database. 
2. Modify cassandra.yaml file to modify/add entry for authenticator: set it to 
PasswordAuthenticator 
3. Start the Cassandra database. 
Default Value: 
authenticator: AllowAllAuthenticator 
References: 
1. http://cassandra.apache.org/doc/latest/getting_started/configuring.html 
2. http://cassandra.apache.org/doc/latest/operating/security.html 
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
