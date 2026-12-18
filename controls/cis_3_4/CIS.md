# CIS 3.4 — Bảo đảm Cassandra dùng tài khoản dịch vụ riêng không có đặc quyền

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **40–41**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Như dịch vụ khác trên host, Cassandra có thể dùng ngữ cảnh user riêng. Điều này cho phép giới hạn chính xác dịch vụ trong host.

## Lý do
Tài khoản không đặc quyền giảm tác động của lỗ hổng Cassandra, không được truy cập tài nguyên không liên quan như cấu hình hệ điều hành.

## Audit
```bash
ps -ef | egrep "^cassandra.*$"
```
Không có dòng trả về là phát hiện không đạt. PDF giả định user tên cassandra. Có thể cân nhắc chạy `sudo -l` dưới user đó hoặc kiểm tra sudoers.

## Remediation
Tạo user chỉ dùng chạy Cassandra và các tiến trình liên quan trực tiếp. User này không được có quyền quản trị hệ thống.

## Ánh xạ CIS Controls trong bản gốc

- **v8 3.3 — Cấu hình danh sách kiểm soát truy cập dữ liệu** (IG 1, 2, 3): Cấu hình ACL theo nhu cầu biết của người dùng, áp dụng cho filesystem, database và ứng dụng cục bộ/từ xa.
- **v8 5.4 — Giới hạn đặc quyền quản trị vào tài khoản quản trị riêng** (IG 1, 2, 3): Dùng tài khoản quản trị riêng cho tài sản doanh nghiệp. Duyệt web, email và tác vụ thông thường dùng tài khoản chính không đặc quyền.
- **v7 4.3 — Bảo đảm sử dụng tài khoản quản trị riêng** (IG 1, 2, 3): Người có quyền quản trị dùng tài khoản riêng/thứ hai cho tác vụ nâng quyền, không dùng tài khoản đó để duyệt web/email và tác vụ tương tự.
- **v7 14.6 — Bảo vệ thông tin bằng ACL** (IG 1, 2, 3): Bảo vệ dữ liệu trên filesystem, chia sẻ mạng, ứng dụng/database bằng ACL để chỉ người được phép có quyền theo nhu cầu công việc.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.4 Ensure that Cassandra is run using a non-privileged, 
dedicated service account (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
As with any service installed on a host, it can be provided with its own user context. 
Providing a dedicated user to the service provides the ability to precisely constrain the 
service within the larger host context. 
Rationale: 
Utilizing a non-privileged account for Cassandra to execute as may reduce the impact of 
a Cassandra-born vulnerability. A restricted account will be unable to access resources 
unrelated to Cassandra, such as operating system configurations. 
Audit: 
Execute the following command at a terminal prompt to assess this recommendation: 
ps -ef | egrep "^cassandra.*$" 
If no lines are returned, then this is a finding. 
NOTE: It is assumed that the Cassandra user is cassandra. Additionally, you may 
consider running sudo -l as the Cassandra user or to check the sudoers file. 
Remediation: 
Create a user which is only used for running Cassandra and directly related processes. 
This user must not have administrative rights to the system. 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
3.3 Configure Data Access Control Lists 
 Configure data access control lists based on a user’s need to know. Apply data 
access control lists, also known as access permissions, to local and remote file 
systems, databases, and applications. 
● ● ● 
v8 
5.4 Restrict Administrator Privileges to Dedicated 
Administrator Accounts 
 Restrict administrator privileges to dedicated administrator accounts on 
enterprise assets. Conduct general computing activities, such as internet browsing, 
email, and productivity suite use, from the user’s primary, non-privileged account. 
● ● ● 
Controls 
Version Control IG 1 IG 2 IG 3 
v7 
4.3 Ensure the Use of Dedicated Administrative Accounts 
 Ensure that all users with administrative account access use a dedicated or 
secondary account for elevated activities. This account should only be used for 
administrative activities and not internet browsing, email, or similar activities. 
● ● ● 
v7 
14.6 Protect Information through Access Control Lists 
 Protect all information stored on systems with file system, network share, claims, 
application, or database specific access control lists. These controls will enforce the 
principle that only authorized individuals should have access to the information 
based on their need to access the information as a part of their responsibilities. 
● ● ●
```

</details>
