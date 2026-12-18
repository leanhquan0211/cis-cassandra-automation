# CIS 1.6 — Bảo đảm đồng hồ đồng bộ trên tất cả node

Nguồn: **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, trang in **26–27**.
Phương pháp đánh giá: **Manual (M)**.
Profile áp dụng: **Level 1 — Cassandra trên Linux**.

Đây là bản dịch để đọc cùng PDF nhóm cung cấp, không phải ấn bản tiếng Việt chính thức của CIS.
Câu lệnh và khác biệt/thiếu sót của bản nguồn được giữ để đối chiếu. Việc hiện thực được giải thích tại [EXPLAIN.md](EXPLAIN.md).

## Mô tả
Bật NTP hoặc cơ chế tương đương để giữ đồng hồ tất cả node đồng bộ là việc quan trọng.

## Lý do
Cassandra quyết định dữ liệu nào mới nhất dựa vào timestamp giữa các node. Đồng hồ không đồng bộ có thể làm dữ liệu mới nhất không được trả về, hoặc tệ hơn bị đánh dấu xóa.

## Audit
Tùy Linux, chạy một trong các lệnh trên từng node:
```bash
ps -aef | grep ntp
ps -aef | grep chronyd
timedatectl status | grep NTP
```
Không cấu hình NTP hoặc đồng hồ không đồng bộ là phát hiện không đạt.

## Remediation
Cài và khởi động giao thức đồng bộ giờ trên mọi node Cassandra.

## Ánh xạ CIS Controls trong bản gốc

- **v8 8.4 — Chuẩn hóa đồng bộ thời gian** (IG 2, 3): Cấu hình ít nhất hai nguồn giờ được đồng bộ trên tài sản doanh nghiệp khi có hỗ trợ.
- **v7 6.1 — Sử dụng ba nguồn thời gian được đồng bộ** (IG 2, 3): Server và thiết bị mạng lấy giờ thường xuyên từ ít nhất ba nguồn đồng bộ để timestamp log nhất quán.


<details>
<summary>Đối chiếu toàn bộ đoạn gốc được trích từ hai trang PDF</summary>

```text
1.6 Ensure clocks are synchronized on all nodes (Manual) 
Profile Applicability: 
•  Level 1 - Cassandra on Linux 
Description: 
Enabling Network Time Protocol (NTP), or some equivalent way, to keep clocks on all 
nodes in sync is critical. 
Rationale: 
Cassandra decides which data is most current between all of the nodes in the cluster 
based on timestamps. It is paramount to ensure all clocks are in-sync, otherwise the 
most current data may not be returned or worse, marked for deletion. 
Audit: 
Depending on the Linux installation this may be checked by executing the following 
command on each node: 
ps -aef | grep ntp 
 
OR 
 
ps -aef | grep chronyd 
 
OR 
 
timedatectl status | grep NTP 
      
If NTP is not configured or clocks are out-of-sync then this is a finding. 
Remediation: 
Install and start the time protocol on every node in the Cassandra cluster. 
CIS Controls: 
Controls 
Version Control IG 1 IG 2 IG 3 
v8 
8.4 Standardize Time Synchronization 
 Standardize time synchronization. Configure at least two synchronized time 
sources across enterprise assets, where supported. 
 ● ● 
v7 
6.1 Utilize Three Synchronized Time Sources 
 Use at least three synchronized time sources from which all servers and 
network devices retrieve time information on a regular basis so that timestamps 
in logs are consistent. 
 ● ●
```

</details>
