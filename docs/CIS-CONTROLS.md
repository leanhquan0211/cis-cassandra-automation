# Ma trận 20 tiêu chí và cách kiểm chứng

## Nguồn và cách đọc

Đối chiếu với **CIS Apache Cassandra 4.0 Benchmark v1.3.0**, phát hành 29/01/2026,
bản PDF nhóm đã cung cấp. Các số trang dưới đây là số in trên trang tài liệu;
vị trí trang trong trình đọc PDF lớn hơn một đơn vị vì có trang bìa.

SHA256 của bản PDF được đối chiếu:
`749eda023522eda7854f36fba41cc5f6482b18eedf4ea23c2cccbb70d23299bf`.
Bản gốc không được đưa vào Git. Nguồn phát hành:
[CIS Apache Cassandra](https://www.cisecurity.org/benchmark/apache_cassandra).
Bảng này diễn giải ngắn phục vụ triển khai, không thay thế tài liệu gốc.

**CIS định nghĩa nội dung cần kiểm tra, thủ tục audit và nhãn Automated/Manual.**
Tài liệu không quy định trường JSON `scope`, 50 bản ghi, số lượng bốn VM hoặc
việc chia bốn thành viên. `node` và `cluster` dưới đây là thiết kế báo cáo của
dự án, dựa trên nơi cấu hình và dữ liệu thực sự tồn tại.

* **A — Automated:** có thể tự động đánh giá kiểm soát kỹ thuật thành PASS/FAIL.
* **M — Manual:** cần một phần hoặc toàn bộ bước xác nhận của con người, tùy môi
  trường. Có thể viết chương trình hỗ trợ thu thập; không được tự đổi nhãn M thành A.
* **Cấp node:** đánh giá riêng từng máy Cassandra. Muốn kết luận triển khai toàn
  cụm đáp ứng thì vẫn phải kiểm tra đủ các node, không chọn một máy đại diện.
* **Cấp cụm:** dự án gom dữ liệu về một kết luận. Vẫn phải kiểm tra các endpoint
  cần thiết; không mặc định một truy vấn tại một máy là đủ chứng minh toàn cụm.

## Bảng đối chiếu

| Mã · nhãn · trang CIS | Nội dung và cách audit theo CIS, diễn giải | Dự án thu thập và kiểm thử như thế nào? | Phạm vi báo cáo của dự án / phần bổ sung |
| --- | --- | --- | --- |
| **1.1 · M · 16** | Có user và group riêng cho Cassandra; kiểm tra chúng tồn tại và user thuộc group đó. | Đọc thông tin user/group trên từng node; đối chiếu UID/GID và policy. Người phụ trách xác nhận tài khoản thực sự dành cho dịch vụ. | **Node**. Điều kiện UID khác root và khớp policy là kiểm tra bổ sung của nhóm. |
| **1.2 · A · 18** | Kiểm tra phiên bản Java; phải là bản còn hỗ trợ, cập nhật và phù hợp nhu cầu vận hành/tương thích. | Xác định JVM thực sự chạy Cassandra, đọc phiên bản/vendor; đối chiếu bản nền tảng và thông tin rà soát cập nhật có nguồn, thời hạn, người duyệt. | **Node**. Temurin 8u472 là phiên bản nhóm khóa, không tự chứng minh yêu cầu cập nhật của CIS. Thiếu căn cứ thì NEEDS_REVIEW. |
| **1.3 · A · 20** | Kiểm tra phiên bản Python và việc sử dụng bản còn hỗ trợ, cập nhật, tương thích. | Đọc Python trên node, đối chiếu ngưỡng đã duyệt và thông tin rà soát cập nhật. Khi nghiệm thu Ubuntu, đối chiếu thêm bản sửa đổi gói distro vì cùng số phiên bản Python có thể có nhiều bản vá. | **Node**. Python controller không thay thế bằng chứng Python của node. Chỉ đạt ngưỡng tối thiểu chưa đủ để kết luận đáp ứng CIS. |
| **1.4 · A · 22** | Kiểm tra phiên bản Cassandra và tình trạng cập nhật/hỗ trợ; phần mềm phải có nguồn tin cậy. | Đọc phiên bản dịch vụ qua `nodetool version`, đối chiếu bản đã khóa và thông tin rà soát cập nhật. Đối chiếu nguồn/checksum khi dựng lab. | **Node**. Cassandra 4.0.19 là bản nền tảng nhóm dùng; không tự nâng phiên bản hoặc coi trùng số phiên bản là đã chứng minh cập nhật. |
| **1.5 · A · 24** | Tiến trình Cassandra chạy dưới user không phải root và không có quyền quá mức. | Đọc systemd, PID, JVM và UID thực tế trên từng node. Người kiểm tra bổ sung rà soát quyền OS nếu có dấu hiệu tài khoản được cấp quyền cao. | **Node**. Kiểm tra UID không phải root là một phần; chưa tự chứng minh mọi quyền sudo/capability của tài khoản đều tối thiểu. |
| **1.6 · M · 26** | Có NTP hoặc cơ chế tương đương và đồng hồ được đồng bộ trên mọi node. | Thu trạng thái Chrony/NTP và độ lệch trên từng node; người phụ trách đối chiếu cùng thời điểm và xác nhận nguồn thời gian phù hợp. | **Node**, phải kiểm tra đủ cụm. Ngưỡng 100 ms là policy nhóm, không phải con số bắt buộc trong thủ tục CIS này. |
| **2.1 · A · 29** | Đọc `authenticator`; xác thực không được bị vô hiệu hóa bởi `AllowAllAuthenticator`; cấu hình được hướng dẫn là `PasswordAuthenticator`. | Đọc YAML bằng parser, xác định cấu hình gắn với tiến trình đang chạy. Khi nghiệm thu thử thêm đăng nhập đúng/sai để kiểm chứng hành vi. | **Node**. Bằng chứng tiến trình và thử đăng nhập giúp tránh kết luận từ tệp chưa được nạp. |
| **2.2 · A · 31** | Đọc `authorizer`; không dùng `AllowAllAuthorizer`; cấu hình được hướng dẫn là `CassandraAuthorizer`. | Thu cấu hình trên từng node. Trong lab, xác nhận tài khoản thường chỉ thực hiện được các thao tác đã cấp quyền. | **Node**. Thử hành vi phân quyền là bằng chứng bổ sung; không chỉ nhìn tên khóa. |
| **3.1 · A · 34** | Liệt kê role có superuser; `cassandra` và role quản trị chưa được chấp thuận không được giữ quyền này. | Thu role và quyền hiệu lực qua CQL trên từng node; đối chiếu danh sách quản trị được duyệt, tài khoản quản trị thay thế và quyền kế thừa. | **Node** trong thiết kế hiện tại, dù dữ liệu role thuộc cụm. Kiểm tra trên các endpoint để tránh bỏ sót sự không nhất quán. |
| **3.2 · A · 36** | Thử kết nối bằng thông tin đăng nhập mặc định; đăng nhập thành công là không đạt. | Chứng minh dịch vụ sẵn sàng bằng tài khoản audit hợp lệ rồi thử thông tin mặc định trên từng endpoint, giữ xác minh TLS nếu đã bật. Timeout/lỗi mạng phải là ERROR. | **Node**. Một lần bị lỗi kết nối không chứng minh mật khẩu đã đổi. |
| **3.3 · M · 38** | Liệt kê role và quyền; xác nhận không có role thừa hoặc quyền quá nhu cầu công việc. | Thu đủ role/quyền, tính quyền kế thừa và phạm vi tài nguyên, so với policy được người có trách nhiệm duyệt. Thử sai lệch quyền có kiểm soát và kiểm tra lại sau khôi phục. | **Cụm**. Quyết định role/quyền nào cần cho công việc thuộc con người; không có policy thì NEEDS_REVIEW. |
| **3.4 · A · 40** | Cassandra chạy dưới tài khoản dịch vụ riêng, không có quyền cao. CIS còn nêu việc cân nhắc rà soát sudo/sudoers. | Đối chiếu user/group của unit và UID/GID tiến trình thật. Khi nghiệm thu, đọc quyền sudo/sudoers của tài khoản dịch vụ và lưu bằng chứng riêng. | **Node**. Bộ thu thập hiện chưa tự chứng minh đầy đủ các quyền sudo/capability. Cần hoàn tất phần rà soát này trước khi tuyên bố đạt toàn bộ nội dung. |
| **3.5 · M · 42** | Đối chiếu `listen_address` hoặc `listen_interface`; không dùng địa chỉ/interface chưa được chấp thuận, gồm địa chỉ wildcard nêu trong thủ tục. | So cấu hình với interface/socket đang chạy và dải mạng được duyệt. Người phụ trách xác nhận interface nào phù hợp mô hình lab. | **Node**. Nhóm kiểm tra thêm `rpc_address` và cổng CQL; đây là phần mở rộng so với thủ tục tập trung vào `listen_*`. |
| **3.6 · M · 44** | Đọc `network_authorizer`; cơ chế phân quyền DC phải dùng `CassandraNetworkAuthorizer`, không phải `AllowAllNetworkAuthorizer`. | Thu cấu hình từng node. Nhóm bổ sung role thử không có superuser và kiểm chứng truy cập được ở DC cho phép, bị từ chối ở DC hạn chế. | **Cụm**. Thử thật hai DC là điều kiện nghiệm thu nâng cao của nhóm, không phải số DC được thủ tục audit CIS này bắt buộc. |
| **3.7 · M · 46** | Liệt kê role, `can_login`, `member_of`; rà soát role đăng nhập và quan hệ cấp role. | Thu membership trực tiếp, tính chuỗi kế thừa và đối chiếu policy role. Người phụ trách xác nhận việc đăng nhập và quan hệ role có cần thiết hay không. | **Cụm**. Tính membership kế thừa giúp hỗ trợ rà soát, không thay quyết định nghiệp vụ. |
| **3.8 · M · 48** | Liệt kê role và `is_superuser`; rà soát các role có quyền quản trị cao nhất. | Thu superuser trực tiếp và hiệu lực, so với danh sách quản trị được duyệt; rà soát chủ sở hữu và lý do cấp quyền. | **Cụm**. Không tự phê duyệt một role chỉ vì đang nhìn thấy nó trong database. |
| **4.1 · A · 51** | Dùng `nodetool getlogginglevels`; logging ở mức OFF là không đạt. | Đọc mức log đang chạy, kiểm tra thêm cấu hình Logback lưu trên đĩa và các mức được policy cho phép. | **Node**. Kiểm tra bền vững qua cấu hình và danh sách mức log là phần bổ sung của nhóm. |
| **4.2 · M · 53** | Kiểm tra `audit_logging_options.enabled`; yêu cầu bật audit logging. | Đọc cấu hình; nhóm yêu cầu thêm `BinAuditLogger`, tùy chọn lưu log theo policy, và tìm một sự kiện `LIST ROLES` mới bằng `auditlogviewer`. Người phụ trách xem bộ lọc/phạm vi log. | **Node**. Logger cụ thể, dung lượng và sự kiện thử là yêu cầu/bằng chứng bổ sung của nhóm. Bật cờ đơn thuần chưa đủ nghiệm thu chính sách này. |
| **5.1 · A · 56** | Đọc `internode_encryption`; thủ tục CIS chấp nhận **`all`, `dc` hoặc `rack`**, không chấp nhận `none`. | Kiểm tra cấu hình từng node; policy nhóm yêu cầu **`all`**, không cho plaintext, xác minh peer và giới hạn TLS; thử bắt tay giữa các node được chọn. | **Cụm**. Đây là policy chặt hơn thủ tục CIS; `dc`/`rack` có thể đạt phần audit CIS nhưng FAIL theo policy nhóm. |
| **5.2 · A · 58–59** | Kiểm tra `client_encryption_options`. Phần Audit chấp nhận `enabled=true`, kể cả `optional=true`; phần Remediation hướng tới `optional=false`. | Nhóm chọn `enabled=true`, `optional=false`, xác minh chứng chỉ, giới hạn TLS và mTLS theo policy; thử CQL qua TLS và thử từ chối native transport không mã hóa. | **Node**. Phải nêu rõ điểm không thống nhất Audit/Remediation của PDF; không gọi yêu cầu tăng cường của nhóm là nguyên văn tiêu chí CIS. |

## Kết quả của công cụ đang biểu diễn điều gì?

`cis_status` là nhãn **A/M của CIS**, không phải kết luận đạt/không đạt. `scope`
là quy ước dự án. Trường `status` hiện kết luận theo **CIS được diễn giải cùng
policy của lab**, gồm một số điều kiện tăng cường ở bảng trên.

Schema hiện chưa có hai cột kết luận độc lập “CIS thuần” và “policy nhóm”. Vì
vậy, khi trình bày một FAIL như 5.1 ở chế độ `dc`, phải nói rõ đó là FAIL theo
policy yêu cầu `all`. Không được suy ra rằng PDF CIS cấm `dc`.

Tương tự, PASS từ đối chiếu kỹ thuật không tự thay thế việc nghiệm thu bằng
chứng, rà soát quyền OS và phần phán đoán con người ở các tiêu chí Manual.

## Kiểm thử một tiêu chí Manual

1. Thu dữ liệu thật bằng chương trình hoặc lệnh đọc độc lập.
2. Xác định điều kiện mong đợi và người có thẩm quyền xác nhận. Ví dụ, nhóm phải
   quyết định `app_reader` được đọc bảng nào, có cần quyền ghi hay không.
3. Đối chiếu với policy đã duyệt; chương trình có thể tính quyền kế thừa và chỉ
   ra sai lệch. Thiếu căn cứ thì giữ NEEDS_REVIEW; lỗi thu thập giữ ERROR.
4. Người phụ trách đọc bằng chứng, ghi nhận kết luận, lý do, người rà soát và các
   ngoại lệ vào phiếu nghiệm thu, gắn với đúng mã lần chạy.
5. Nếu cần sửa policy hoặc trạng thái lab, duyệt thay đổi trước và audit lại vào
   thư mục mới. Không sửa tay `results.json` để đổi NEEDS_REVIEW thành PASS.

Ví dụ **3.3**: policy được duyệt chỉ cấp SELECT cho `reader_role`. Dữ liệu thu
thập cho thấy role đó có thêm MODIFY, và `app_reader` thừa hưởng quyền này. Bộ
kiểm tra báo FAIL; người phụ trách giải thích vì sao quyền ghi không cần thiết.
Kịch bản tạo/khôi phục sai lệch trên lab phải có plan và approval riêng.

Nhóm có thể chuẩn bị phiếu rà soát gồm: `run_id`, mã CIS, node/cụm, đường dẫn
bằng chứng, trạng thái công cụ, nhận xét người rà soát, kết luận/ngoại lệ, người
rà soát và thời gian. Phiếu này bổ sung bằng chứng, không thay hoặc sửa dữ liệu
gốc của lần chạy.

Luồng dùng chung các máy và lệnh kiểm thử: [SHARED-LAB.md](SHARED-LAB.md).
Phân công người thực hiện và quy tắc phối hợp: [AGENTS.md](../AGENTS.md).
