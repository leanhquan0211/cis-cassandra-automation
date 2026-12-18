# CIS 1.1 — Bảo đảm Cassandra có user và group riêng

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **16–17**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Tạo user ID và group riêng cho Cassandra.

## Lý do
Mọi tiến trình cần chạy dưới người dùng có quyền tối thiểu. Điều này giảm tác động của mã độc lên hệ thống.

## Audit
Đăng nhập máy cài Cassandra. Xác nhận group và user tồn tại:
```bash
getent group | grep cassandra
getent passwd | grep cassandra
```
Nếu thiếu user hoặc group, hoặc user không thuộc group, đây là phát hiện không đạt.

## Remediation
Tạo group nếu chưa có. Tạo user chỉ dùng chạy Cassandra và các tiến trình liên quan:
```bash
sudo groupadd cassandra
sudo useradd -m -d /home/cassandra -s /bin/bash -g cassandra -u <USERID_NUMBER> cassandra
```
Thay `<USERID_NUMBER>` bằng số chưa được dùng trên máy.

## Ánh xạ CIS Controls trong bản gốc

- **v8 3.3 — Cấu hình danh sách kiểm soát truy cập dữ liệu** (IG 1, 2, 3): Cấu hình ACL theo nhu cầu biết của người dùng, áp dụng cho filesystem, database và ứng dụng cục bộ/từ xa.
- **v8 5.4 — Giới hạn đặc quyền quản trị vào tài khoản quản trị riêng** (IG 1, 2, 3): Dùng tài khoản quản trị riêng cho tài sản doanh nghiệp. Duyệt web, email và tác vụ thông thường dùng tài khoản chính không đặc quyền.
- **v7 4.3 — Bảo đảm sử dụng tài khoản quản trị riêng** (IG 1, 2, 3): Người có quyền quản trị dùng tài khoản riêng/thứ hai cho tác vụ nâng quyền, không dùng tài khoản đó để duyệt web/email và tác vụ tương tự.
- **v7 14.6 — Bảo vệ thông tin bằng ACL** (IG 1, 2, 3): Bảo vệ dữ liệu trên filesystem, chia sẻ mạng, ứng dụng/database bằng ACL để chỉ người được phép có quyền theo nhu cầu công việc.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
1.1 Ensure a separate user and group exist for Cassandra 
(Manual) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Create separate userid and group for Cassandra. 
Rationale: 
All processes need to run as a user with least privilege. This mitigates the potential 
impact of malware to the system. 
Audit: 
Logon to the server where Cassandra is installed. 
To confirm existence of the group, execute the following command: 
$ getent group | grep cassandra 
To confirm existence of the user, execute the following command: 
$ getent passwd | grep cassandra 
If either the group or user do not exist, or if the user is not a member of the group, this is 
a finding. 
Remediation: 
Create a group for cassandra(if it does not already exist) 
sudo groupadd cassandra 
Create a user which is only used for running Cassandra and its related processes. 
sudo useradd -m -d /home/cassandra -s /bin/bash -g cassandra -u 
<USERID_NUMBER> cassandra 
Replacing <USERID_NUMBER> with a number not already used on the server 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
3.3 Configure Data Access Control Lists 
 Configure data access control lists based on a user’s need to know. Apply data 
access control lists, also known as access permissions, to local and remote file 
systems, databases, and applications. 
● ● ● 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
5.4 Restrict Administrator Privileges to Dedicated 
Administrator Accounts 
 Restrict administrator privileges to dedicated administrator accounts on 
enterprise assets. Conduct general computing activities, such as internet browsing, 
email, and productivity suite use, from the user’s primary, non-privileged account. 
● ● ● 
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
