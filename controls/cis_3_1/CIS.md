# CIS 3.1 — Bảo đảm role cassandra và superuser được tách biệt

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **34–35**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Cài đặt Cassandra mặc định có role superuser tên cassandra. Cần tạo role riêng làm superuser.

## Lý do
Superuser có thể tạo/xóa và quản lý quyền user khác. Role cassandra đã được biết rộng rãi, không nên là superuser hoặc dùng cho tác vụ quản trị.

## Tác động
Nếu chưa tạo và kiểm chứng tài khoản superuser thay thế mà đã bỏ superuser của cassandra, sẽ mất khả năng thực hiện một số thao tác như tạo role superuser và DROP/CREATE USER.

## Audit
```sql
select role from system_auth.roles where is_superuser= True;
```
Nếu gặp lỗi 2200 INVALID QUERY do WHERE, thêm ALLOW FILTERING:
```sql
select role from system_auth.roles where is_superuser= True ALLOW FILTERING;
```
Kiểm tra các role có is_superuser=True. Nếu có cassandra hoặc role chưa được chấp thuận thì không đạt.

## Remediation
1. Tạo role thay thế theo câu lệnh được in trong bản gốc:
```sql
create role '<NEW_ROLE_HERE>' with password='<NEW_PASSWORD_HERE>' and login=TRUE and superuser=TRUE;
grant all permissions on all keyspaces to <NEW_ROLE_HERE>;
```
Thay tên role và password bằng giá trị thích hợp.
2. Kiểm chứng role mới hoạt động.
3. Loại superuser khỏi cassandra. Câu lệnh nguyên bản là:
```sql
UPDATE system_auth.roles SET is_superuser=null WHERE role='cassandra';
```
Đây là bản chép hướng dẫn, không phải lệnh được công cụ tự chạy. Khả năng thực thi và bảo vệ tài khoản quản trị được giải thích riêng trong EXPLAIN.md.

## Ánh xạ CIS Controls trong bản gốc

- **v8 5.4 — Giới hạn đặc quyền quản trị vào tài khoản quản trị riêng** (IG 1, 2, 3): Dùng tài khoản quản trị riêng cho tài sản doanh nghiệp. Duyệt web, email và tác vụ thông thường dùng tài khoản chính không đặc quyền.
- **v7 4.3 — Bảo đảm sử dụng tài khoản quản trị riêng** (IG 1, 2, 3): Người có quyền quản trị dùng tài khoản riêng/thứ hai cho tác vụ nâng quyền, không dùng tài khoản đó để duyệt web/email và tác vụ tương tự.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.1 Ensure the cassandra and superuser roles are separate 
(Automated) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
The default installation of Cassandra includes a superuser role named cassandra. This 
necessitates the creation of a separate role to be the superuser role. 
Rationale: 
Superuser permissions allow for the creation, deletion, and permission management of 
other users. Considering the cassandra role is well known it should not be a superuser 
or one which is used for any administrative tasks. 
Impact: 
If a separate superuser account is not created and tested for correct functionality prior 
to removing the superuser role from the cassandra account you will no longer be able 
to perform certain actions, including: 
• Create a role with super user status. 
• Perform DROP or CREATE USER queries. 
Audit: 
To verify the configuration, run the following query: 
select role from system_auth.roles where is_superuser= True; 
If you get an error 2200 [ INVALID QUERY] due to where clause, add "ALLOW 
FILTERING to end of query so it looks like this: 
select role from system_auth.roles where is_superuser= True ALLOW FILTERING;   
Looking at the role, verify any show up with is_superuser = True and make sure it is not 
cassandra or any unapproved role. If any are found then, this is a finding. 
Remediation: 
To remediate a misconfiguration, perform the following steps: 
1. Execute the following command: 
create role '<NEW_ROLE_HERE>' with password='<NEW_PASSWORD_HERE>' and 
login=TRUE and superuser=TRUE ; 
 
grant all permissions on all keyspaces to <NEW_ROLE_HERE>; 
Note: Replace <NEW_ROLE_HERE> with the desired role and 
<NEW_PASSWORD_HERE> with a password.  
2. Verify the new role is working. 
3. Remove the superuser role from the cassandra account by executing the 
following command: 
UPDATE system_auth.roles SET is_superuser=null WHERE role='cassandra'; 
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
v7 
4.3 Ensure the Use of Dedicated Administrative Accounts 
 Ensure that all users with administrative account access use a dedicated or 
secondary account for elevated activities. This account should only be used for 
administrative activities and not internet browsing, email, or similar activities. 
● ● ●
```

</details>
