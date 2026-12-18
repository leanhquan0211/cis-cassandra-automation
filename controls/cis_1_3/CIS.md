# CIS 1.3 — Bảo đảm cài phiên bản Python mới nhất phù hợp

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **20–21**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Python là điều kiện tiên quyết của Cassandra. Phiên bản Python phải mới nhất trong số những phiên bản tương thích với nhu cầu vận hành của tổ chức.

## Lý do
Python cập nhật giúp hạn chế lỗ hổng. Phiên bản áp dụng khi cài đặt được xác lập theo nhu cầu tổ chức. Phải dùng bản còn được hỗ trợ và cập nhật thường xuyên để xử lý lỗ hổng.

## Audit
```bash
python -V
python --version
```
Nếu Python cũ/không còn hỗ trợ thì không đạt. PDF ghi việc dùng cqlsh cần Python 3.6+ mới nhất hoặc Python 2.7, trong đó hỗ trợ Python 2.7 đã bị phản đối sử dụng.

## Remediation
1. Gỡ Python cũ/không còn hỗ trợ nếu có.
2. Tải bản Python mới nhất có tương thích từ https://www.python.org/downloads/.
3. Hoàn tất cài đặt theo hướng dẫn.

## Tham khảo trong bản gốc
- https://www.python.org/downloads/
- http://cassandra.apache.org/doc/latest/getting_started/installing.html#prerequisites

## Ánh xạ CIS Controls trong bản gốc

- **v8 16.5 — Dùng thành phần bên thứ ba cập nhật và tin cậy** (IG 2, 3): Chọn framework/thư viện đã được kiểm chứng nếu có thể, lấy từ nguồn tin cậy hoặc đánh giá lỗ hổng trước khi dùng.
- **v7 18.4 — Chỉ dùng thành phần bên thứ ba cập nhật và tin cậy** (IG 2, 3): Phần mềm của tổ chức chỉ dùng thành phần bên thứ ba cập nhật và được tin cậy.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
1.3 Ensure the latest version of Python is installed (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
A prerequisite to installing Cassandra is the installation of Python. The version of 
Python installed should be the most recent that is compatible with the organizations' 
operational needs. 
Rationale: 
Using the most recent Python can help limit the possibilities for vulnerabilities in the 
software, the installation version applied during setup should be established according 
to the needs of the organization. Ensure you are using a release that is covered by a 
level of support which includes regular updates to address vulnerabilities. 
Audit: 
To verify that you have the correct version of python installed: 
# python -V 
or 
# python --version 
If an old/unsupported version of Python is installed this is a finding. 
For using cqlsh, the latest version of Python 3.6+ or Python 2.7 (support deprecated) is 
required. 
Remediation: 
1. Uninstall the old/unsupported version of Python, if present. 
2. Download the latest compatible release of the Python: 
https://www.python.org/downloads/ 
3. Follow the provided installation instructions to complete the install. 
References: 
1. https://www.python.org/downloads/ 
2. http://cassandra.apache.org/doc/latest/getting_started/installing.html#prerequisite
s 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
16.5 Use Up-to-Date and Trusted Third-Party Software 
Components 
 Use up-to-date and trusted third-party software components. When possible, 
choose established and proven frameworks and libraries that provide adequate 
security. Acquire these components from trusted sources or evaluate the software 
for vulnerabilities before use. 
 ● ● 
v7 
18.4 Only Use Up-to-date And Trusted Third-Party 
Components 
 Only use up-to-date and trusted third-party components for the software 
developed by the organization. 
 ● ●
```

</details>
