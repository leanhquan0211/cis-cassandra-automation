# CIS 3.2 — Bảo đảm thay password mặc định của role cassandra

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **36–37**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Role cassandra có password mặc định phải được thay đổi.

## Lý do
Giữ password mặc định có thể dẫn tới truy cập database trái phép.

## Audit
Thử đăng nhập bằng thông tin mặc định:
```bash
cqlsh -u cassandra -p cassandra
```
Kết nối thành công là phát hiện không đạt.

## Remediation
Kết nối rồi thay password như bản gốc:
```bash
cqlsh -u cassandra -p cassandra
```
```sql
alter role 'cassandra' with password '<NEWPASSWORD_HERE>';
```
Thay placeholder bằng password được chọn.

## Giá trị mặc định
Password mặc định: `cassandra`.

## Tham khảo
http://cassandra.apache.org/doc/latest/operating/security.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 5.2 — Dùng password duy nhất** (IG 1, 2, 3): Dùng password duy nhất trên mọi tài sản. Ví dụ thực hành tốt tối thiểu tám ký tự khi có MFA, mười bốn ký tự khi không có MFA.
- **v7 4.4 — Dùng password duy nhất** (IG 2, 3): Khi không hỗ trợ MFA, tài khoản quản trị/root/dịch vụ dùng password duy nhất cho từng hệ thống.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.2 Ensure that the default password is changed for the 
cassandra role (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
The cassandra role has a default password which must be changed. 
Rationale: 
Failure to change the default password for the cassandra role may pose a risk to the 
database in the form of unauthorized access. 
Audit: 
Connect to Cassandra database to verify whether the cassandra role has default 
password. 
cqlsh -u cassandra -p cassandra 
If the connection is successful this is a finding. 
Remediation: 
Change the password for the casssandra role by issuing the following command: 
cqlsh -u cassandra -p cassandra 
 
alter role 'cassandra' with password '<NEWPASSWORD_HERE>'; 
Where <NEWPASSWORD_HERE> is replaced with the password of your choosing. 
Default Value: 
cassandra 
References: 
1. http://cassandra.apache.org/doc/latest/operating/security.html 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
5.2 Use Unique Passwords 
 Use unique passwords for all enterprise assets. Best practice implementation 
includes, at a minimum, an 8-character password for accounts using MFA and a 
14-character password for accounts not using MFA.  
● ● ● 
v7 
4.4 Use Unique Passwords 
 Where multi-factor authentication is not supported (such as local administrator, 
root, or service accounts), accounts will use passwords that are unique to that 
system. 
 ● ●
```

</details>
