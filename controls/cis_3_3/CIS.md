# CIS 3.3 — Bảo đảm không có role không cần thiết hoặc quyền quá mức

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **38–39**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra và Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Xác nhận mỗi role đều cần thiết và chỉ có quyền cần để thực hiện công việc.

## Lý do
Role không cần thiết, superuser hoặc quyền quá mức có thể tạo đường truy cập hoặc sửa dữ liệu cho kẻ tấn công.

## Audit
Dùng superuser lấy tất cả role và quyền:
```sql
list roles;
select * from system_auth.role_permissions;
```
Có role không cần hoặc quyền quá mức là phát hiện không đạt.

## Remediation
Loại các role/quyền không cần thiết theo nhu cầu tổ chức.

## Tham khảo
http://cassandra.apache.org/doc/latest/cql/security.html

## Ánh xạ CIS Controls trong bản gốc

- **v8 6.8 — Thiết lập và duy trì kiểm soát truy cập theo role** (IG 2, 3): Xác định và lập hồ sơ quyền cần thiết cho từng role. Rà soát định kỳ ít nhất hằng năm hoặc thường xuyên hơn để xác nhận đặc quyền được phép.
- **v7 14.6 — Bảo vệ thông tin bằng ACL** (IG 1, 2, 3): Bảo vệ dữ liệu trên filesystem, chia sẻ mạng, ứng dụng/database bằng ACL để chỉ người được phép có quyền theo nhu cầu công việc.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
3.3 Ensure there are no unnecessary roles or excessive privileges 
(Manual) 
Profile Applicability: 
•  Level 1 - Cassandra 
•  Level 1 - Cassandra on Linux 
Description: 
Verify each role is require and has only the privileges needed to do its job. 
Rationale: 
Roles which are unneeded, have super user or other potentially excessive privileges 
may be an avenue for a hacker to gain access to or modify data in the database. 
Audit: 
As a superuser, retrieve all roles: 
list roles; 
Retrieve all permissions for all roles 
select * from system_auth.role_permissions; 
If there are any unnecessary roles or roles with excessive privileges this is a finding. 
Remediation: 
Remove any unnecessary roles and/or permissions in accordance with organizational 
needs. 
References: 
1. http://cassandra.apache.org/doc/latest/cql/security.html 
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
