# CIS 2.2 — Bảo đảm bật phân quyền cho cơ sở dữ liệu Cassandra

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **31–32**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Phân quyền là cơ chế có thể thay thế, cấu hình bằng `authorizer` trong cassandra.yaml. Bản PDF mô tả hai lựa chọn và có chỗ ghi AllowAllAuthenticator, trong khi tên khóa/default/Audit của chính mục là AllowAllAuthorizer. Cơ chế mặc định không kiểm tra và cấp mọi quyền cho các role. CassandraAuthorizer quản lý đầy đủ quyền, lưu dữ liệu trong bảng hệ thống.

## Lý do
Phân quyền bảo đảm chỉ truy cập được chấp thuận tới các bảng và hỗ trợ nguyên tắc quyền tối thiểu. Cần triển khai trước khi cho truy cập database.

## Audit
```bash
cat cassandra.yaml | grep -in "authorizer:"
```
Nếu authorizer là AllowAllAuthorizer thì không đạt. Cấu hình được hướng dẫn là CassandraAuthorizer. Tệp cấu hình nằm trong conf của tarball hoặc /etc/cassandra với gói cài.

## Remediation
1. Dừng Cassandra.
2. Sửa/thêm mục phân quyền thành CassandraAuthorizer. Bản gốc dùng chữ `authorization` ở câu hướng dẫn này, còn khóa thực tế được nêu ở Audit và Default là `authorizer`.
3. Khởi động Cassandra.

## Giá trị mặc định
`authorizer: AllowAllAuthorizer`.

## Thông tin bổ sung
Authorizer phải là AllowAllAuthorizer nếu authenticator được cấu hình AllowAllAuthenticator.

## Tham khảo
http://cassandra.apache.org/doc/latest/getting_started/configuring.html

http://cassandra.apache.org/doc/latest/operating/security.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 16.11 — Dùng module/dịch vụ bảo mật ứng dụng đã được thẩm định** (IG 2, 3): Dùng thành phần chuẩn đã được rà soát cho định danh, xác thực, phân quyền, mã hóa và audit/log. Tận dụng chức năng nền tảng để giảm lỗi thiết kế/triển khai, chỉ dùng thuật toán mã hóa được chấp nhận và được rà soát rộng.
- **v7 14.7 — Cưỡng chế kiểm soát truy cập dữ liệu bằng công cụ tự động** (IG 3): Dùng công cụ tự động, ví dụ DLP trên host, để cưỡng chế kiểm soát kể cả khi dữ liệu được sao chép khỏi hệ thống.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
2.2 Ensure that authorization is enabled for Cassandra databases 
(Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Authorization is pluggable in Cassandra and is configured using the authorizer setting 
in cassandra.yaml. Cassandra ships with two options included in the default 
distribution, AllowAllAuthenticator and CassandraAuthorizer. The default, 
AllowAllAuthenticator performs no checking which grants all permissions to all 
roles. The second option, CassandraAuthorizer, implements full permissions 
management functionality and stores its data in Cassandra system tables. 
Rationale: 
Authorizing roles is an important step towards ensuring only authorized access to the 
Cassandra database tables is permitted. It also provides the requisite means of 
implementing least privilege best practices. The authorization mechanism should be 
implemented before anyone accesses the Cassandra database. 
Audit: 
Run the following command to verify whether authorization is enabled (authorization 
values set to CassandraAuthorizer) on the Cassandra server. 
The Cassandra configuration files can be found in the conf directory of tarballs. For 
packages, the configuration files will be located in /etc/cassandra. 
cat cassandra.yaml | grep -in "authorizer:" 
If authorizer is set to AllowAllAuthorizer, then this is a finding. 
Remediation: 
To enable the authorization mechanism: 
1. Stop the Cassandra database. 
2. Modify cassandra.yaml file to modify/add entry for authorization: set it to 
CassandraAuthorizer 
3. Start the Cassandra database. 
Default Value: 
authorizer: AllowAllAuthorizer 
References: 
1. http://cassandra.apache.org/doc/latest/getting_started/configuring.html 
2. http://cassandra.apache.org/doc/latest/operating/security.html 
Additional Information: 
The authorizer must be configured to AllowAllAuthorizer if 
AllowAllAuthenticator is the configured authenticator. 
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
