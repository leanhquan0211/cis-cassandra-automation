# CIS 1.4 — Bảo đảm cài phiên bản Cassandra mới nhất phù hợp

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **22–23**.
Phương pháp đánh giá: **Automated (A)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Phiên bản Cassandra cùng bản vá phải mới nhất trong số những phiên bản tương thích nhu cầu vận hành. Gói phần mềm, mã nguồn và tarball chỉ được lấy từ kho hợp lệ, được chấp thuận. Ví dụ nguồn hợp lệ là Apache Cassandra (http://cassandra.apache.org/) hoặc DataStax Enterprise (https://www.datastax.com/).

## Lý do
Phiên bản cập nhật hạn chế lỗ hổng. Bản cài được xác lập theo nhu cầu tổ chức và phải còn được hỗ trợ, có cập nhật xử lý lỗ hổng thường xuyên.

## Audit
```bash
cassandra -v
```
PDF minh họa `4.0.3 (a/o 2022-03-29)`, phát hành 2022-02-17 và được duy trì đến bản 4.3.0 (May-July 2024). Các mốc này thuộc ví dụ gốc, không phải tuyên bố hỗ trợ hiện tại. Phiên bản cũ/không còn hỗ trợ là phát hiện không đạt.

## Remediation
Nâng Cassandra theo từng node:
1. Chạy `nodetool drain` để đẩy memtable xuống SSTable.
2. Dừng dịch vụ Cassandra.
3. Sao lưu dữ liệu và toàn bộ cấu hình.
4. Tải/cập nhật Java nếu cần.
5. Tải/cập nhật Python nếu cần.
6. Tải binary của bản Cassandra mới nhất từ trang download Cassandra.
7. Cài phiên bản Cassandra mới.
8. Cấu hình bản mới, giữ các thiết lập cũ trong các tệp cấu hình. Bản gốc nêu `cassandra.yml`, `cassandrea-env.sh`.
9. Khởi động dịch vụ.
10. Kiểm tra log để tìm lỗi/cảnh báo.
11. Dùng nodetool để nâng cấp SSTable.
12. Dùng nodetool để kiểm tra trạng thái cụm.

## Tham khảo trong bản gốc
http://cassandra.apache.org/doc/latest/getting_started/installing.html#prerequisites

## Ánh xạ CIS Controls trong bản gốc

- **v8 16.5 — Dùng thành phần bên thứ ba cập nhật và tin cậy** (IG 2, 3): Chọn framework/thư viện đã được kiểm chứng nếu có thể, lấy từ nguồn tin cậy hoặc đánh giá lỗ hổng trước khi dùng.
- **v7 18.4 — Chỉ dùng thành phần bên thứ ba cập nhật và tin cậy** (IG 2, 3): Phần mềm của tổ chức chỉ dùng thành phần bên thứ ba cập nhật và được tin cậy.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
1.4 Ensure latest version of Cassandra is installed (Automated) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
The Cassandra installation version, along with the patches, should be the most recent 
that is compatible with organization's operational needs. When obtaining and installing 
software packages (typically via apt-get or you can compile the source code), it's 
imperative that packages (or the source code, tarball) are sourced only from valid and 
authorized repositories. 
For Cassandra, a short list of valid repositories may include: 
• The official apache cassandra website: http://cassandra.apache.org/ 
• DataStax Enterprise: https://www.datastax.com/ 
Rationale: 
Using the most recent version of Cassandra can help limit the possibilities for 
vulnerabilities in the software, the installation version applied during setup should be 
established according to the needs of the organization. Ensure you are using a release 
that is covered by a level of support which includes regular updates to address 
vulnerabilities. 
Audit: 
To verify the version of Cassandra you have installed: 
cassandra -v 
 
4.0.3 (a/o 2022-03-29) 
Released on 2022-02-17 Maintained until 4.3.0 release (May-July 2024) 
If an old/unsupported version of Cassandra is installed this is a finding. 
Remediation: 
Upgrade to the latest version of the Cassandra software: 
For each node in the cluster: 
1. Using the nodetool drain command to push all memtables data to SSTables. 
2. Stop Cassandra services. 
3. Backup the data set and all of your Cassandra configuration files. 
4. Download/Update Java if needed. 
5. Download/Update Python if needed. 
6. Download the binaries for the latest Cassandra revision from the Cassandra 
Download Page. 
7. Install new version of Cassandra. 
8. Configure new version of Cassandra, taking into account all of your previous 
settings in your config files(cassandra.yml, cassandrea-env.sh, etc). 
9. Start Cassandra services. 
10. Check logs for warnings, errors. 
11. Using the nodetool to upgrade your SSTables. 
12. Using the nodetool command to check status of cluster. 
References: 
1. http://cassandra.apache.org/doc/latest/getting_started/installing.html#prerequisite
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
