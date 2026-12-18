# CIS 3.7 — Rà soát role do người dùng định nghĩa

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **46–47**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Cột MEMBER_OF trong system_auth.roles thể hiện các role được cấp cho role.

## Lý do
Những role được cấp và quyền đi kèm cần được giới hạn. Hạn chế các tài khoản có các role này giảm khả năng bị khai thác.

## Audit
```sql
select role, can_login, member_of from system_auth.roles;
```
Xem can_login để biết role đăng nhập được, member_of để biết role được cấp role nào.

## Remediation
Với các dòng member_of không null, quyết định user đó có thực sự cần role được cấp không. Nếu không, thu hồi theo câu lệnh bản gốc:
```sql
revoke <is_member> from role;
```
Thay `<is_member>` bằng giá trị member_of trả về trong Audit.

## Ánh xạ CIS Controls trong bản gốc

- **v8 6.8 — Thiết lập và duy trì kiểm soát truy cập theo role** (IG 2, 3): Xác định và lập hồ sơ quyền cần thiết cho từng role. Rà soát định kỳ ít nhất hằng năm hoặc thường xuyên hơn để xác nhận đặc quyền được phép.
- **v7 14.6 — Bảo vệ thông tin bằng ACL** (IG 1, 2, 3): Bảo vệ dữ liệu trên filesystem, chia sẻ mạng, ứng dụng/database bằng ACL để chỉ người được phép có quyền theo nhu cầu công việc.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.7 Review User-Defined Roles (Manual) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
The MEMBER_OF column found in the system_auth.roles table shows roles granted to 
roles. 
Rationale: 
The MEMBER_OF column shows whoever has roles granted to roles and depending on 
the role and the privileges grant to the role should be limited . Limiting the accounts that 
have the certain roles reduces the chances that an attacker can exploit these 
capabilities. 
Audit: 
Execute the following SQL statement to audit this setting: 
select role, can_login, member_of from system_auth.roles; 
Looking for can_login which tells you that role can log into cassandra and member_of 
is when roles are granted to roles. 
Remediation: 
Looking at those users from the query that have member_of that is NOT null, decide if 
that user truly needs that role, if not, for each user, issue the following SQL statement 
(replace <is_member> with the value of member_of returned by the query in the audit 
procedure) 
revoke <is_member> from role; 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
6.8 Define and Maintain Role-Based Access Control 
 Define and maintain role-based access control, through determining and 
documenting the access rights necessary for each role within the enterprise to 
successfully carry out its assigned duties. Perform access control reviews of 
enterprise assets to validate that all privileges are authorized, on a recurring 
schedule at a minimum annually, or more frequently. 
  ● 
Controls 
Version Control IG 1 IG 2 IG 3 
v7 
14.6 Protect Information through Access Control Lists 
 Protect all information stored on systems with file system, network share, claims, 
application, or database specific access control lists. These controls will enforce the 
principle that only authorized individuals should have access to the information 
based on their need to access the information as a part of their responsibilities. 
● ● ●
```

</details>
