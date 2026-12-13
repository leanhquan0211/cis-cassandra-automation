# Kế hoạch hardening và nghiệm thu trên lab Azure

Trạng thái ban đầu: **đề xuất cụ thể để chủ repository duyệt**. Sau đó chủ
repository yêu cầu chạy đến AFTER và miễn approval riêng mục 5.4 cho lượt này;
đã thực thi bằng recipe riêng, xem [hồ sơ live](LIVE-VALIDATION-2026-12-13.md).
Plan JSON/hash gốc giữ nguyên, không tạo approval giả; policy vẫn chưa duyệt.
Phạm vi chỉ ba node trong `rg-cis-audit-20261213`; controller
giữ vai trò vận hành. Không đổi main, mạng public hoặc cấp account thành viên.

## Căn cứ và checkpoint

* BEFORE nguồn thật: `run-e51b3f895e9d46479fb5d702f6748d0a`, 50 bản ghi/20 mã,
  13 FAIL, 28 NEEDS_REVIEW, 9 ERROR; không có credential CQL, policy chưa duyệt.
* B0: `B0-20261213T101812Z`, snapshot ba disk sau drain/stop toàn bộ Cassandra.
  Kết quả kiểm chứng restore phải được ghi trong hồ sơ checkpoint trước apply.
* Các file mục tiêu và danh sách thao tác có trong
  [plan JSON](../plans/hardening-20261213/plan.json),
  [policy đề xuất](../plans/hardening-20261213/target-policy.yml) và
  [dictionary theo node](../plans/hardening-20261213/desired/).
* Chưa có mật khẩu/CA/private key thật trong các file này. `$SECRET:...` là
  tham chiếu đầu vào riêng, không được chép nguyên placeholder vào YAML live.

## 1. Những thay đổi xin duyệt

| Nhóm | Thay đổi dự kiến | Kiểm chứng |
| --- | --- | --- |
| Platform | Giữ nguyên Cassandra 4.0.19/Temurin 8u472-b08, user/path/DC/rack; sửa unit `SuccessExitStatus=143` | Java/service identity, dừng JVM không bị báo failed giả, thời gian/UID/GID |
| Auth | PasswordAuthenticator, CassandraAuthorizer, CassandraRoleManager trên cả ba node | 2.1/2.2; login admin mới trên cả ba endpoint |
| Role/quyền | Tạo lab_dba; tạo role/app demo đúng policy; đổi mật khẩu, tắt LOGIN và SUPERUSER của cassandra sau khi xác nhận admin thay thế | 3.1/3.2; role/permission đầy đủ/khớp giữa các node |
| Phân tách DC | Bật CassandraNetworkAuthorizer; app_reader chỉ vào DC1 | 3.6: DC1 cho phép, DC2 từ chối với lý do datacenter |
| Audit log | Bật BinAuditLogger và các options trong policy, thư mục Cassandra ghi được | 4.2: sự kiện LIST ROLES có marker thật được auditlogviewer đọc lại |
| TLS | CA riêng của lab, cert riêng cho từng node và probe; strict mTLS client/inter-node, hostname verification, TLS 1.2 | 5.1/5.2: handshake/đăng nhập đã xác minh CA/SAN, plaintext bị từ chối |

Giữ log ROOT INFO; không tự nới logger/policy để kết quả xanh. Cấu hình được
ghép theo namespace TV1/TV2/TV3/TV4 qua renderer, không chèn YAML bằng sed/grep.

### Role và tài nguyên demo

* `lab_dba`: LOGIN/SUPERUSER, admin/audit đầy đủ của lab; mật khẩu ngẫu nhiên
  riêng, chỉ lưu file 0600 ngoài Git. Không chia mặc định cho cả nhóm.
* `reader_role`, `writer_role`: NOLOGIN/NOSUPERUSER.
* `app_reader`: LOGIN, thành viên reader_role, chỉ SELECT bảng `cis_demo.items`,
  được vào DC1 và bị từ chối ở DC2; dùng làm datacenter probe.
* `app_writer`: LOGIN, thành viên writer_role, SELECT/MODIFY bảng trên.
* `cassandra`: đổi mật khẩu sang giá trị ngẫu nhiên, NOLOGIN/NOSUPERUSER; thu hồi
  các quyền rõ ràng có thể được cấp khi bootstrap admin. Không xóa role hệ thống.
* `cis_demo`: keyspace NetworkTopologyStrategy DC1=2/DC2=1; bảng items phục vụ
  kiểm thử. Không tác động keyspace ứng dụng khác.

`system_auth` chuyển sang NetworkTopologyStrategy DC1=2/DC2=1 khi baseline còn
cho phép thao tác; repair và kiểm tra trước khi đổi auth. Đây là RF phù hợp số
node lab, không đáp ứng khuyến nghị HA nhiều replica trong từng DC của production.

## 2. Thứ tự thực hiện sau khi đã duyệt

1. Chốt code/input hash; xác nhận B0 restore và ba node ổn định. Đọc roles và
   keyspace hiện tại; nếu khác baseline dự kiến thì dừng, không ghi đè tài khoản.
2. Sinh CA/cert và mật khẩu trong thư mục private ngoài Git; kiểm tra chain,
   SAN/IP và thời hạn trước khi deploy. Private CA chỉ ở controller; mỗi node
   nhận keystore, truststore, cert/probe riêng, không nhận private CA key.
3. Chuẩn bị replication `system_auth` và dữ liệu demo được duyệt. Xuất các
   dictionary và render candidate; kiểm tra khác biệt, ownership và cấu hình.
4. Dừng đồng bộ cả cụm trong lượt CHANGE. Cài cấu hình và certificate đã kiểm
   tra, sửa unit, reload systemd rồi khởi động lại. Lab cho phép downtime; không
   đưa một cụm chạy lẫn strict TLS và plaintext vào trạng thái nghiệm thu.
5. Dùng default bootstrap login qua **TLS đã xác minh**, tạo lab_dba rồi kiểm
   chứng lab_dba trên cả ba endpoint. Chỉ sau đó tạo role/quyền/app theo policy,
   áp giới hạn DC và vô hiệu login/superuser mặc định. Không tắt xác thực để sửa.
6. Repair/đợi metadata/quyền hội tụ, kiểm tra thông tin role trên cả ba node.
   Cập nhật credential/CA của audit riêng ngoài Git, không đưa password lên argv.
7. Audit module để tìm lỗi triển khai rồi chạy full AFTER riêng, cùng phạm vi
   ba node và policy đã chốt. Giữ kết quả FAIL/ERROR/REVIEW đúng nguyên nhân.

Nguồn hướng dẫn kỹ thuật:
[Cassandra 4.0 security](https://cassandra.apache.org/doc/4.0/cassandra/operating/security.html),
[Cassandra YAML](https://cassandra.apache.org/doc/4.0/cassandra/configuration/cass_yaml_file.html).

## 3. Kịch bản kiểm thử cần duyệt cùng lượt này

* Positive: admin mới truy cập ba endpoint, default login bị từ chối, quyền app
  đúng policy, DC1 allow/DC2 deny, sự kiện audit thật, TLS strict và plaintext
  rejection. Các mục Manual có người rà soát và căn cứ riêng.
* Negative có thay đổi thật: log ROOT của riêng cass-dev1 sang OFF trong tối đa
  30 giây khi thử 4.1, lưu FAIL đúng node rồi khôi phục đúng giá trị trước đó.
* Error không đổi server: một inventory thử trỏ sai SSH port trên một node;
  collector phải ERROR, kết quả gốc không bị ghi đè. Có thể thử CA sai qua probe
  riêng để chứng minh không bypass xác minh TLS.
* Full RESTORED sau khi khôi phục lỗi thử; lưu AFTER/DRIFT/RESTORED thành các
  lượt khác nhau. Không ghép bốn kết quả module làm một lượt full.

## 4. Điều kiện chấp nhận và giới hạn phiên bản

Không được cam kết 20/20 PASS trong khi baseline bị khóa và dữ liệu policy còn
thiếu. Kiểm tra nguồn chính thức ngày 13/12/2026 cho thấy:

* [Apache download](https://cassandra.apache.org/_/download.html) liệt kê dòng
  4.0 mới hơn là **4.0.21**, trong khi lab bị khóa **4.0.19**.
* [Temurin roadmap](https://adoptium.net/support/) liệt kê Java 8 mới hơn là
  **8u514-b01**, trong khi lab bị khóa **8u472-b08**.

Theo AGENTS hiện tại không tự nâng bản. Vì vậy không điền `current=true` cho
1.2/1.4 để ép PASS. Nếu giữ baseline, các mục cập nhật phải giữ kết luận trung
thực theo hồ sơ rà soát/ngoại lệ; phê duyệt ngoại lệ không tự biến tiêu chí thành
PASS. 1.3 còn cần ngưỡng và căn cứ cập nhật Python do người có thẩm quyền duyệt.

Policy đề xuất vẫn để approved_by/approved_at/review_due trống. Không dùng ngày
hoặc tên giả. Sau khi chủ repository duyệt đúng nội dung và thời hạn, ghi nhận
phê duyệt thực rồi mới chạy lượt nghiệm thu. Nếu policy thay so với BEFORE đầu
tiên, chạy BEFORE mới trên B0 với policy đã chốt để so sánh AFTER công bằng.

Đề xuất vòng rà soát policy cho lượt lab này: chủ repository/TV4 là người duyệt,
thời điểm duyệt ghi theo xác nhận thật và hạn rà soát 12/01/2027 (30 ngày từ
ngày lập kế hoạch). Đây chỉ là đề xuất để xác nhận, không phải phê duyệt đã có
hoặc mốc nộp của đồ án. Các mục cập nhật còn thiếu căn cứ vẫn NEEDS_REVIEW.

## 5. Rollback và điểm dừng

Nếu admin thay thế chưa vào được đủ ba endpoint, không tắt login mặc định.
Nếu TLS/quorum hoặc schema không ổn, không tiếp tục thao tác thu hồi quyền.
Lưu bằng chứng, dừng toàn cụm và khôi phục **đủ ba disk B0** theo manifest;
không sửa auth về AllowAll trên từng node để vượt lỗi. Giữ controller/code và
báo cáo ngoài phần restore; chọn lại input BEFORE tương ứng rồi kiểm tra cụm.

Sau AFTER tốt và kiểm thử lỗi đã khôi phục, mới tạo B1 trong lượt checkpoint
riêng. Disk gốc và snapshot không tự xóa; việc dọn tài nguyên có quyết định riêng.

## 6. Phê duyệt

Chủ repository cần duyệt nội dung policy, các thay đổi role/password/TLS,
downtime cả cụm và kịch bản lỗi thử nêu trên. Approval phải gắn với SHA256 của
plan JSON, người duyệt và thời điểm thật. Không có approval thật trong repository.
Generic `cis_lab apply` vẫn không được gọi như một backend đã hỗ trợ; việc thực
thi cần dùng recipe/backend được chuẩn bị và review đúng phạm vi kế hoạch này.
