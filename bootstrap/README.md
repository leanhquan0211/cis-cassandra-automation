# Template hạ tầng Azure

Thư mục này chỉ giữ công cụ sinh template hạ tầng cho lab. Recipe hardening
ban đầu và các installer/demo cũ đã được lưu ngoài dự án rồi xóa khỏi nhánh.

| Thành phần | Mục đích |
| --- | --- |
| [azure/build_template.py](azure/build_template.py) | Sinh ARM template cho VM/mạng, không tự gọi Azure để tạo tài nguyên |
| [azure/README.md](azure/README.md) | Đầu vào và cách dùng template |

Cài nền tảng và dựng cụm mới bằng [Ansible](../ansible/), theo
[dựng môi trường](../docs/DEPLOYMENT.md) và [dựng cụm mới](../docs/DEPLOYMENT.md).
Audit và khắc phục dùng [hướng dẫn nhanh](../docs/QUICKSTART.md) và
[REMEDIATION](../docs/REMEDIATION.md), không gọi code trong thư mục này.

Không chạy lại bước dựng cụm để sửa một phát hiện trên cụm đang có dữ liệu.
Giữ cấu hình truy cập và quyền của các thành viên theo hồ sơ bàn giao.
