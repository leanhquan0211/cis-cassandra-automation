# Danh mục 20 tiêu chí

Mỗi hàng dẫn tới yêu cầu, audit, khắc phục và giải thích của đúng một tiêu chí.
Audit và remediation có backend cho đủ **20 mã** trong phạm vi lab Ubuntu
22.04/Cassandra 4.0/Java 8. Remediation yêu cầu đầu vào theo môi trường, kiểm
nguồn và kế hoạch được duyệt. Không đồng nghĩa đã thử apply đủ 20 mã trên VM.
Fault hỗ trợ **3.1, 3.3, 4.1, 4.2**, chưa có backend cho 3.7/3.8. Nhóm CQL
3.1/3.3 chạy một lần cấp cụm, có chữ ký và tách lượt với logging/audit.
Mục M có review.yml trong cùng thư mục, cần người
xác nhận trước PASS cuối. Đọc [hướng dẫn remediation](../docs/REMEDIATION.md).

Các giá trị phụ thuộc môi trường dùng policy của lượt chạy. Yêu cầu kỹ thuật
được đối chiếu phần Audit của CIS, không giữ các điều kiện tăng cường cũ làm
điều kiện PASS/FAIL. Xem [luồng vận hành](../docs/QUICKSTART.md).

| Mã | A/M | Module | Yêu cầu CIS | Code | Giải thích |
| --- | --- | --- | --- | --- | --- |
| 1.1 | M | platform | [CIS](cis_1_1/CIS.md) | [Audit](cis_1_1/audit.py), [Remediation](cis_1_1/remediation.py), [Fault](cis_1_1/fault.py) | [EXPLAIN](cis_1_1/EXPLAIN.md) |
| 1.2 | A | platform | [CIS](cis_1_2/CIS.md) | [Audit](cis_1_2/audit.py), [Remediation](cis_1_2/remediation.py), [Fault](cis_1_2/fault.py) | [EXPLAIN](cis_1_2/EXPLAIN.md) |
| 1.3 | A | platform | [CIS](cis_1_3/CIS.md) | [Audit](cis_1_3/audit.py), [Remediation](cis_1_3/remediation.py), [Fault](cis_1_3/fault.py) | [EXPLAIN](cis_1_3/EXPLAIN.md) |
| 1.4 | A | platform | [CIS](cis_1_4/CIS.md) | [Audit](cis_1_4/audit.py), [Remediation](cis_1_4/remediation.py), [Fault](cis_1_4/fault.py) | [EXPLAIN](cis_1_4/EXPLAIN.md) |
| 1.5 | A | platform | [CIS](cis_1_5/CIS.md) | [Audit](cis_1_5/audit.py), [Remediation](cis_1_5/remediation.py), [Fault](cis_1_5/fault.py) | [EXPLAIN](cis_1_5/EXPLAIN.md) |
| 1.6 | M | platform | [CIS](cis_1_6/CIS.md) | [Audit](cis_1_6/audit.py), [Remediation](cis_1_6/remediation.py), [Fault](cis_1_6/fault.py) | [EXPLAIN](cis_1_6/EXPLAIN.md) |
| 3.4 | A | platform | [CIS](cis_3_4/CIS.md) | [Audit](cis_3_4/audit.py), [Remediation](cis_3_4/remediation.py), [Fault](cis_3_4/fault.py) | [EXPLAIN](cis_3_4/EXPLAIN.md) |
| 2.1 | A | auth | [CIS](cis_2_1/CIS.md) | [Audit](cis_2_1/audit.py), [Remediation](cis_2_1/remediation.py), [Fault](cis_2_1/fault.py) | [EXPLAIN](cis_2_1/EXPLAIN.md) |
| 2.2 | A | auth | [CIS](cis_2_2/CIS.md) | [Audit](cis_2_2/audit.py), [Remediation](cis_2_2/remediation.py), [Fault](cis_2_2/fault.py) | [EXPLAIN](cis_2_2/EXPLAIN.md) |
| 3.1 | A | auth | [CIS](cis_3_1/CIS.md) | [Audit](cis_3_1/audit.py), [Remediation](cis_3_1/remediation.py), [Fault](cis_3_1/fault.py) | [EXPLAIN](cis_3_1/EXPLAIN.md) |
| 3.2 | A | auth | [CIS](cis_3_2/CIS.md) | [Audit](cis_3_2/audit.py), [Remediation](cis_3_2/remediation.py), [Fault](cis_3_2/fault.py) | [EXPLAIN](cis_3_2/EXPLAIN.md) |
| 3.3 | M | access | [CIS](cis_3_3/CIS.md) | [Audit](cis_3_3/audit.py), [Remediation](cis_3_3/remediation.py), [Fault](cis_3_3/fault.py) | [EXPLAIN](cis_3_3/EXPLAIN.md) |
| 3.5 | M | access | [CIS](cis_3_5/CIS.md) | [Audit](cis_3_5/audit.py), [Remediation](cis_3_5/remediation.py), [Fault](cis_3_5/fault.py) | [EXPLAIN](cis_3_5/EXPLAIN.md) |
| 3.6 | M | access | [CIS](cis_3_6/CIS.md) | [Audit](cis_3_6/audit.py), [Remediation](cis_3_6/remediation.py), [Fault](cis_3_6/fault.py) | [EXPLAIN](cis_3_6/EXPLAIN.md) |
| 3.7 | M | access | [CIS](cis_3_7/CIS.md) | [Audit](cis_3_7/audit.py), [Remediation](cis_3_7/remediation.py), [Fault](cis_3_7/fault.py) | [EXPLAIN](cis_3_7/EXPLAIN.md) |
| 3.8 | M | access | [CIS](cis_3_8/CIS.md) | [Audit](cis_3_8/audit.py), [Remediation](cis_3_8/remediation.py), [Fault](cis_3_8/fault.py) | [EXPLAIN](cis_3_8/EXPLAIN.md) |
| 4.1 | A | observability_tls | [CIS](cis_4_1/CIS.md) | [Audit](cis_4_1/audit.py), [Remediation](cis_4_1/remediation.py), [Fault](cis_4_1/fault.py) | [EXPLAIN](cis_4_1/EXPLAIN.md) |
| 4.2 | M | observability_tls | [CIS](cis_4_2/CIS.md) | [Audit](cis_4_2/audit.py), [Remediation](cis_4_2/remediation.py), [Fault](cis_4_2/fault.py) | [EXPLAIN](cis_4_2/EXPLAIN.md) |
| 5.1 | A | observability_tls | [CIS](cis_5_1/CIS.md) | [Audit](cis_5_1/audit.py), [Remediation](cis_5_1/remediation.py), [Fault](cis_5_1/fault.py) | [EXPLAIN](cis_5_1/EXPLAIN.md) |
| 5.2 | A | observability_tls | [CIS](cis_5_2/CIS.md) | [Audit](cis_5_2/audit.py), [Remediation](cis_5_2/remediation.py), [Fault](cis_5_2/fault.py) | [EXPLAIN](cis_5_2/EXPLAIN.md) |
