# Hạ tầng Azure cho lab audit

`build_template.py` chỉ tạo ARM template, không đăng nhập hoặc gọi Azure và không
đọc credential. Template nhận tham số từ tệp riêng để dựng đúng hai VNet có
peering, hai NSG và bốn VM Ubuntu với NIC, IP và đĩa riêng. Khóa SSH truyền vào
là **public key**; private key nằm ngoài Git.

```powershell
python bootstrap/azure/build_template.py --out DUONG_DAN_RIENG/template.json
```

Tệp parameters theo định dạng deployment parameters của Azure gồm:

| Tham số | Nội dung |
| --- | --- |
| `adminUsername` | Tài khoản Linux quản trị ban đầu |
| `adminPublicKey` | Khóa SSH công khai, không phải private key |
| `networks` | Đúng hai phần tử: `name`, `nsgName`, `location`, `cidr`, `securityRules` |
| `machines` | Đúng bốn phần tử: `name`, `location`, `size`, `vnet`, `privateIP`, `image` |
| `tags` | Thẻ nhận diện dự án và giai đoạn triển khai |

`image` gồm publisher/offer/sku/version đã xác minh. `securityRules` phải được
rà soát để chỉ cho phép SSH/Cassandra trong phạm vi private được duyệt và có
quy tắc từ chối các luồng vào còn lại. Không mở SSH hoặc Cassandra ra Internet.

Template sử dụng Trusted Launch với Secure Boot/vTPM, xác thực SSH bằng khóa,
đĩa hệ điều hành Standard SSD 32 GiB. Public IP Standard trên NIC phục vụ đường
ra Internet tường minh cho cài gói/tải phần mềm; có public IP không đồng nghĩa
được phép truy cập vào khi NSG đã chặn. Không tạo NAT Gateway hoặc Bastion trả phí.

Trước mỗi lần triển khai cần kiểm tra lại allowed regions, quota vùng, quota
family, hạn chế SKU, image, quota public IP và giá. Có quota/SKU trong danh sách
không bảo đảm dung lượng thực tế cho đến khi Azure cấp máy thành công.

Lệnh validate và create cần **subscription ID, resource group mới và tệp tham
số đã rà soát**. Không dùng template này để ghi đè hoặc dọn tài nguyên lab khác.
Trạng thái lab đã tạo và các bước tiếp theo: [AZURE-LAB.md](../../docs/AZURE-LAB.md).
