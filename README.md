# Công cụ đánh giá bảo mật Apache Cassandra 4.0

`cis_lab` hỗ trợ thu thập bằng chứng, đánh giá cấu hình Cassandra theo **CIS
Apache Cassandra 4.0 Benchmark v1.3.0** và policy của lab, lập kế hoạch khắc phục
để rà soát và xuất báo cáo JSON/HTML/PDF.

Nhánh `integration/full-audit` có bộ kiểm tra cho **20 mã tiêu chí**. Bản tích hợp
đã được kiểm thử bằng dữ liệu giả lập và chạy BEFORE/AFTER trên cụm Azure thật.
Còn phải hoàn thiện căn cứ phiên bản/ngưỡng cho 1.2, 1.3, 1.4 trước khi kết luận toàn bộ đạt;
xem [hồ sơ kiểm chứng live](docs/LIVE-VALIDATION-2026-12-13.md).
Một số điều kiện policy của dự án chặt hơn thủ tục audit CIS, được ghi riêng
trong [ma trận tiêu chí](docs/CIS-CONTROLS.md).

## Mô hình hoạt động

Môi trường mục tiêu gồm **một controller và một cụm Cassandra ba node**, có thể
triển khai trên bốn VM cloud dùng chung (AWS hoặc Azure):

```mermaid
flowchart LR
    L["Máy người vận hành"] -->|"Đăng nhập quản trị"| C["Controller: CLI và báo cáo"]
    C -->|"SSH: thu thập trên node"| N1["cass-dev1"]
    C -->|"SSH"| N2["cass-dev2"]
    C -->|"SSH"| N3["cass-int3"]
    N1 <-->|"Cassandra"| N2
    N2 <-->|"Cassandra"| N3
    N3 <-->|"Cassandra"| N1
```

Controller chạy chương trình điều phối; bộ thu thập CQL chạy trong môi trường
Python riêng trên node. Công cụ dùng kết nối private, giữ xác minh khóa SSH và
chứng chỉ TLS. Controller không phải node dữ liệu của cụm Cassandra.

## Chức năng

| Thành phần | Chức năng |
| --- | --- |
| `preflight` | Kiểm tra kết nối và điều kiện nền tảng trước audit |
| `audit` | Chạy toàn bộ hoặc một số module, thu thập và đánh giá, lưu kết quả và báo cáo HTML |
| `plan` | Tạo kế hoạch đề xuất từ các mục FAIL; không thay đổi hệ thống |
| `report` | Xuất lại báo cáo HTML hoặc PDF từ kết quả của cùng một lần audit |
| Renderer cấu hình | Ghép dictionary ứng viên có kiểm soát khóa; không tự ghi đè cấu hình đang dùng |
| Khắc phục quyền phạm vi hẹp | Module access có luồng riêng thu hồi quyền trên bảng với plan và chữ ký người duyệt |

Audit không sửa cấu hình/quyền/mật khẩu, không cài gói hoặc restart dịch vụ.
Lệnh `apply` chung hiện từ chối thực thi vì chưa có bộ thực thi khắc phục chung
được duyệt; `--dry-run` chỉ kiểm tra hồ sơ. Các role auth/access/TLS xuất cấu hình
ứng viên, không tự bật bảo mật trên hệ thống đang chạy.

Đợt thử lab có [recipe hardening riêng](docs/LIVE-VALIDATION-2026-12-13.md)
cho ba node và kế hoạch cụ thể; recipe đó tách biệt với lệnh apply chung.

## Phạm vi đánh giá

| Module | Nhóm kiểm tra |
| --- | --- |
| `platform` | Tài khoản Linux, phiên bản phần mềm, dịch vụ và đồng bộ thời gian |
| `auth` | Xác thực, phân quyền, tách quản trị mặc định và mật khẩu mặc định |
| `access` | Role/quyền, interface mạng, phân quyền datacenter và superuser |
| `observability_tls` | Logging, audit logging và mã hóa liên node/client |

Nhãn CIS **Automated/Manual** được giữ nguyên. Phạm vi báo cáo `node/cluster` là
thiết kế dự án, không phải nhãn phân loại chính thức của CIS. Khi kiểm tra đủ ba
node, lượt full tạo **50 bản ghi đại diện cho 20 tiêu chí**.

Xem [ma trận 20 tiêu chí](docs/CIS-CONTROLS.md) để biết yêu cầu CIS, cách kiểm tra,
phần policy tăng cường và giới hạn bằng chứng của từng mục.

## Môi trường

* Node Cassandra: Ubuntu **22.04**, Cassandra **4.0.19**, Temurin **8u472-b08**,
  Python **3.10**; driver CQL chạy trong venv riêng trên node.
* Controller dự kiến: Linux, Python **3.14**, ansible-core **2.21.5**.
* Inventory, policy được duyệt, credential và chứng chỉ phải phù hợp lab thật.
  Các mẫu trong repository không xác nhận trạng thái triển khai.

Trên controller, từ thư mục gốc repository:

```bash
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ansible.txt
```

## Chạy audit

Sau khi chuẩn bị cấu hình riêng ngoài Git theo [hướng dẫn tích hợp](docs/INTEGRATION.md):

```bash
# Bỏ --modules để chạy mặc định cả bốn module.
python -m cis_lab audit \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" \
  --credentials-file "$HOME/.config/cis-lab/credentials.json" \
  --become --out artifacts/run-full-01

# Xuất thêm PDF từ cùng lần chạy.
python -m cis_lab report \
  --input artifacts/run-full-01/results.json \
  --out artifacts/run-full-01/report.pdf
```

Thêm `--modules auth` để chỉ kiểm tra auth; có thể chọn module khác hoặc danh
sách phân cách bằng dấu phẩy. Mỗi lần chạy phải chọn thư mục kết quả mới.
Hướng dẫn kiểm thử riêng và nghiệm thu chung: [lab dùng chung](docs/SHARED-LAB.md).

## Đọc kết quả

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PASS` | Đủ bằng chứng đáp ứng điều kiện đánh giá và policy đang dùng |
| `FAIL` | Phát hiện không đáp ứng điều kiện |
| `NEEDS_REVIEW` | Chưa đủ căn cứ/policy hoặc cần rà soát con người |
| `ERROR` | Không thu thập/đánh giá được do lỗi kỹ thuật |
| `NOT_IMPLEMENTED` | Chưa có triển khai hoặc dữ liệu giả lập cũ không chứa phần kiểm tra đó |
| `NOT_APPLICABLE` | Không áp dụng trong phạm vi đã xác định |

Kết quả gồm `results.json`, `summary.json`, `run.json`, `report.html` và bằng
chứng đã che bí mật trong `evidence/`. Mã thoát: **0** nếu tất cả PASS; **1** nếu
có FAIL; **2** nếu có ERROR; **3** nếu chưa hoàn tất hoặc cần rà soát.

Kết quả đối chiếu policy không phải chứng nhận CIS. Không gộp các lần chạy khác
nhau thành một báo cáo tuân thủ và không coi dữ liệu giả lập là bằng chứng VM thật.

## Cấu trúc mã nguồn

| Đường dẫn | Nội dung |
| --- | --- |
| [cis_lab/](cis_lab/) | CLI, điều phối, contract và báo cáo |
| [checks/](checks/) | Thu thập dữ liệu và đánh giá các module |
| [config/](config/) | Bộ ghép cấu hình ứng viên |
| [ansible/](ansible/) | Chuẩn bị nền tảng/môi trường audit và xuất cấu hình ứng viên |
| [policies/](policies/) | Mẫu chính sách đánh giá |
| [schemas/](schemas/) | Định dạng kết quả |
| [inventories/](inventories/) | Inventory mẫu |
| [tests/](tests/) | Kiểm thử tích hợp và hồi quy |
| [docs/](docs/) | Hướng dẫn kỹ thuật và nhật ký |

## Tài liệu

* [Ma trận yêu cầu CIS và cách kiểm chứng](docs/CIS-CONTROLS.md).
* [Mô hình cloud dùng chung và luồng kiểm thử](docs/SHARED-LAB.md).
* [Lab Azure đã tạo và lộ trình audit trước/sau](docs/AZURE-LAB.md).
* [Kịch bản demo, khôi phục lab và màu trạng thái](docs/DEMO.md).
* [Hướng dẫn nhận bàn giao lab dùng chung](docs/TEAM-HANDOVER.md).
* [Checkpoint B0 đã kiểm chứng](docs/CHECKPOINT-B0-2026-12-13.md).
* [Kế hoạch hardening và hồ sơ triển khai](docs/HARDENING-PLAN.md).
* [Hồ sơ kiểm chứng BEFORE/AFTER và owner duyệt](docs/LIVE-VALIDATION-2026-12-13.md).
* [Chuẩn bị môi trường, credential và lệnh chạy](docs/INTEGRATION.md).
* [Phân công, giao task và quy tắc cộng tác](AGENTS.md).
