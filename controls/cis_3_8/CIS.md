# CIS 3.8 — Rà soát role superuser/quản trị

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **48–49**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
IS_SUPERUSER trong system_auth.roles quyết định ai có thể kiểm soát toàn bộ database và dữ liệu Cassandra.

## Lý do
Quyền này cho phép mọi thao tác dữ liệu và quản trị, gồm đổi password, tạo/xóa role. Giới hạn tài khoản giữ quyền này giúp giảm khả năng bị khai thác.

## Audit
```sql
select role, is_superuser from system_auth.roles;
```
Xem các dòng is_superuser=True.

## Remediation
Quyết định từng tài khoản đó có thực sự cần superuser không. Nếu không, thay tên role trong:
```sql
alter role <role> with superuser=false;
```

## Ánh xạ CIS Controls trong bản gốc

- **v8 5.4 — Giới hạn đặc quyền quản trị vào tài khoản quản trị riêng** (IG 1, 2, 3): Dùng tài khoản quản trị riêng cho tài sản doanh nghiệp. Duyệt web, email và tác vụ thông thường dùng tài khoản chính không đặc quyền.
- **v7 4.3 — Bảo đảm sử dụng tài khoản quản trị riêng** (IG 1, 2, 3): Người có quyền quản trị dùng tài khoản riêng/thứ hai cho tác vụ nâng quyền, không dùng tài khoản đó để duyệt web/email và tác vụ tương tự.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.8 Review Superuser/Admin Roles (Manual) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
The IS_SUPERUSER privilege found in the system_auth.roles table governs who can 
control the entire Cassandra database and all of its data contained within. 
Rationale: 
The IS_SUPERUSER privilege allows whoever has it to do anything to the data and full 
administrator rights to the database, including changing passwords, creating, dropping 
roles. Limiting the accounts that have the IS_SUPERUSER role reduces the chances that 
an attacker can exploit these capabilities. 
Audit: 
Execute the following SQL statement to audit this setting: 
select role, is_superuser from system_auth.roles; 
Looking for is_superuser = True 
Remediation: 
Perform the following steps to remediate this setting: 
Looking at those users from the query that have is_superuser = True, decide if that 
user truly needs that role, if not, for each user, issue the following SQL statement 
(replace <role> with the role name from the query): 
alter role <role> with superuser=false; 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
5.4 Restrict Administrator Privileges to Dedicated 
Administrator Accounts 
 Restrict administrator privileges to dedicated administrator accounts on 
enterprise assets. Conduct general computing activities, such as internet 
browsing, email, and productivity suite use, from the user’s primary, non-privileged 
account. 
● ● ● 
Controls 
Version Control IG 1 IG 2 IG 3 
v7 
4.3 Ensure the Use of Dedicated Administrative Accounts 
 Ensure that all users with administrative account access use a dedicated or 
secondary account for elevated activities. This account should only be used for 
administrative activities and not internet browsing, email, or similar activities. 
● ● ●
```

</details>
