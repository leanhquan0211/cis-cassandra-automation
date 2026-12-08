# Giới hạn tự động hóa — TV3

Người thực hiện: **Doan Van Tai**.

Module đối chiếu role, membership, quyền trực tiếp, địa chỉ bind và xác thực
theo DC với policy đã duyệt. Kết quả của 3.3, 3.5, 3.6, 3.7 và 3.8 vẫn mang
nhãn CIS Manual. Báo cáo đã lưu giữa kỳ chỉ bao gồm bằng chứng cho 3.3, 3.5
và 3.8.

Quyết định role/quyền có cần cho nghiệp vụ, ai được phép quản trị, mạng nào được
chấp thuận và ngoại lệ nào hợp lệ cần người có trách nhiệm xác nhận. Trường
`approved_by` trong YAML là metadata, không phải chữ ký xác thực danh tính.
Policy thiếu/hết hạn không biến thành PASS; lỗi thu thập không biến thành FAIL
cấu hình hoặc PASS. Dữ liệu giả lập phải được ghi nhãn riêng.

Collector dùng superuser tạm của lab để chứng minh khả năng liệt kê đủ
role/permission. Hai lần đọc liên tiếp bằng nhau không phải snapshot nguyên tử
toàn cluster; caches và thay đổi đồng thời có thể yêu cầu audit lại. Model tập
trung quyền khai báo, kế thừa và tài nguyên data/role; không hứa mô phỏng mọi
custom authorizer, quyền metadata hệ thống ngầm hoặc mọi loại resource mở rộng.

Kiểm tra 3.5 dùng config/process/socket thực tế để tăng bằng chứng cấu hình đã
được nạp. Không đồng nhất kết quả này với đánh giá đầy đủ firewall, topology,
runtime JMX overrides hoặc cấu hình TLS.

Luồng apply của TV3 hỗ trợ một grant SELECT hoặc MODIFY trực tiếp trên bảng
người dùng. Các thay đổi membership, login, superuser, network và TLS cần quy
trình riêng. Precondition và hậu điều kiện dựa trên hai lần đọc role/quyền và
ID của node. Nếu thao tác bị timeout, cần xác minh lại hiện trạng để biết
quyền đã được thu hồi hay chưa. Khóa apply trên node chỉ điều phối các lần gọi
backend TV3. Thao tác CQL từ người vận hành khác vẫn có thể thay đổi trạng
thái. Việc xác minh chữ ký phụ thuộc file `allowed_signers` do nhóm quản lý.

Ca kiểm thử cục bộ trên hai tiến trình Cassandra 4.0.19 xác nhận cho phép và
từ chối truy cập ở hai DC, quyền kế thừa 3.7 và hành vi thu hồi khi chạy lại.
Ca này gọi backend node trực tiếp. Quy trình SSH với chữ ký người duyệt thật,
TLS và lần audit tích hợp cả bốn thành viên còn cần chạy trên lab nhóm. Báo cáo
chung chỉ nên tổng hợp kết quả của cùng một lần audit và ghi rõ phạm vi node,
cụm và policy đang dùng.
