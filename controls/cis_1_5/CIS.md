# CIS 1.5 — Bảo đảm dịch vụ Cassandra chạy dưới user không phải root

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **24–25**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Dù Cassandra có thể chạy bằng root, dịch vụ nên chạy bằng một user khác không phải root.

## Lý do
Tạo user và group riêng, không có đặc quyền, giúp giảm bề mặt bị tấn công. Tiến trình cần chạy với quyền tối thiểu.

## Audit
Đăng nhập máy Cassandra và chạy:
```bash
ps -aef | grep cassandra | grep java | cut -d' ' -f1
```
Lệnh cho biết user đang chạy Cassandra. Nếu user là root hoặc có quyền quá mức thì không đạt.

## Remediation
Tạo group nếu chưa có:
```bash
sudo groupadd cassandra
```
Tạo user chỉ dùng chạy Cassandra và các tiến trình liên quan. PDF hướng dẫn thay `<DIRECTORY_WHERE_CASSANDRA_INSTALLED>` bằng đường dẫn cài Cassandra, thay `<USERID_NUMBER>` bằng UID chưa dùng. Bản PDF không in thêm một dòng useradd trong chính mục này, giữ nguyên tính chất đó khi đối chiếu.

## Ánh xạ CIS Controls trong bản gốc

- **v8 3.3 — Cấu hình danh sách kiểm soát truy cập dữ liệu** (IG 1, 2, 3): Cấu hình ACL theo nhu cầu biết của người dùng, áp dụng cho filesystem, database và ứng dụng cục bộ/từ xa.
- **v8 5.4 — Giới hạn đặc quyền quản trị vào tài khoản quản trị riêng** (IG 1, 2, 3): Dùng tài khoản quản trị riêng cho tài sản doanh nghiệp. Duyệt web, email và tác vụ thông thường dùng tài khoản chính không đặc quyền.
- **v7 4.3 — Bảo đảm sử dụng tài khoản quản trị riêng** (IG 1, 2, 3): Người có quyền quản trị dùng tài khoản riêng/thứ hai cho tác vụ nâng quyền, không dùng tài khoản đó để duyệt web/email và tác vụ tương tự.
- **v7 14.6 — Bảo vệ thông tin bằng ACL** (IG 1, 2, 3): Bảo vệ dữ liệu trên filesystem, chia sẻ mạng, ứng dụng/database bằng ACL để chỉ người được phép có quyền theo nhu cầu công việc.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
1.5 Ensure the Cassandra service is run as a non-root user 
(Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Though Cassandra database may be run as root, it should run as another non-root 
user. 
Rationale: 
One of the best ways to reduce your exposure to attack is to create a unique, 
unprivileged user and group for the server application. A best practice is to follow is 
ensuring processes run with a user with least privilege. 
Audit: 
Logon to the server where Cassandra is running and run the following command 
ps -aef | grep cassandra | grep java | cut -d' ' -f1 
This will show who is running the Cassandra binary. 
If the user is root or has excessive privileges then this is a finding. 
Remediation: 
Create a group for cassandra (if it does not already exist) 
sudo groupadd cassandra 
Create a user which is only used for running Cassandra and its related processes. 
Replacing <DIRECTORY_WHERE_CASSANDRA_INSTALLED> with the full path of where 
Cassandra binaries are installed. 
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
