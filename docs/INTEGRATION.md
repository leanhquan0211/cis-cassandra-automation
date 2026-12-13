# Hướng dẫn chuẩn bị và nghiệm thu bản audit tích hợp

Nhánh `integration/full-audit` được tạo từ `origin/main` và đã ghép phần việc của
cả bốn thành viên. Đây là bản chuẩn bị để kiểm chứng trên cloud. Việc ghép mã và
vượt qua kiểm thử bằng dữ liệu giả lập chưa chứng minh cụm cloud đạt yêu cầu bảo
mật. Chỉ đưa vào `main` sau khi rà soát và nghiệm thu trên môi trường thật.

## Phạm vi và mô hình hoạt động

Phạm vi `node/cluster` là cách dự án tổ chức báo cáo, không phải trường phân loại
do CIS quy định. Xem [ma trận đối chiếu CIS](CIS-CONTROLS.md) để phân biệt thủ tục
CIS với phần policy tăng cường; xem [luồng lab dùng chung](SHARED-LAB.md) để biết
cách kiểm thử riêng và chạy full. Phân công và quy tắc phối hợp nằm trong
[AGENTS.md](../AGENTS.md).

Máy điều khiển (controller) chạy công cụ dòng lệnh, Ansible và bộ xuất báo cáo.
Thư viện kết nối Cassandra chạy trong môi trường Python 3.10 riêng trên từng node.
Bộ thu thập dùng chung kết nối SSH theo inventory hoặc bí danh máy đã xác minh,
truyền thông tin đăng nhập qua đầu vào chuẩn (stdin) và lưu tạm kết quả để tránh
thu thập lặp lại. Công cụ luôn giữ xác minh khóa SSH và chứng chỉ TLS.

Lệnh audit chỉ thu thập và đánh giá. Lệnh này không cài phần mềm, sửa role hoặc
mật khẩu, khởi động lại dịch vụ hay bật logging/TLS.

Lab đã có lượt BEFORE → hardening → AFTER và thử lỗi thật; xem
[hồ sơ live và recipe áp dụng riêng](LIVE-VALIDATION-2026-12-13.md). Generic
apply vẫn tách biệt. Lượt cuối không FAIL/ERROR nhưng policy/Manual còn cần
nghiệm thu; không dùng kết quả này để tuyên bố toàn bộ CIS đã đạt.

Lab Azure dùng chung có [inventory riêng trong Git](../inventories/azure.yml).
Xem [hướng dẫn dựng cụm mới](CLUSTER-BOOTSTRAP.md) để dùng cùng inventory cho
Ansible và CLI. Các lệnh dưới dùng đường dẫn inventory ngoài Git làm ví dụ;
với lab Azure thay bằng `--inventory inventories/azure.yml`. Credential và khóa
riêng vẫn để ngoài Git.

Cấu hình nền tảng vẫn giữ Cassandra **4.0.19**, Temurin **8u472-b08** và Ubuntu
**22.04** trên các node Cassandra. Máy điều khiển dự kiến dùng Python **3.14** và
ansible-core **2.21.5**. Phiên bản Python dùng kiểm thử cục bộ được ghi riêng.

| Phạm vi | Tiêu chí | Cách thực hiện |
| --- | --- | --- |
| Từng node | 1.1–1.6, 2.1, 2.2, 3.1, 3.2, 3.4, 3.5, 4.1, 4.2, 5.2 | Đánh giá một lần trên mỗi node được chọn |
| Toàn cụm | 3.3, 3.6, 3.7, 3.8, 5.1 | Tổng hợp thành một kết luận từ các node được chọn |

Một lần audit ba node tạo **50 bản ghi, đại diện cho 20 mã tiêu chí**. Số bản ghi
không phải số tiêu chí. Kết quả tổng hợp giữ trạng thái nghiêm trọng nhất, tránh
kết luận cụm PASS khi một node có lỗi hoặc không đạt. Kiểm tra role cấp cụm yêu
cầu dữ liệu giữa các node khớp nhau và xác minh chúng thuộc cùng một cụm.

Tham số `--limit` thu hẹp phạm vi bằng chứng. Khi nghiệm thu toàn cụm, cần chọn
đủ các node. Các tiêu chí mang nhãn CIS Manual vẫn giữ nhãn này dù phần mềm hỗ
trợ thu thập và đối chiếu dữ liệu.

## Chuẩn bị môi trường trước khi audit

1. Dùng mạng private trên cloud. Chỉ cho phép lưu lượng Cassandra trong mạng lab;
   không mở 7000/9042 cho `0.0.0.0/0`. Thiết lập đường quản trị đã được chấp thuận
   để vào controller và xác minh khóa SSH của các máy.
2. Dùng role Ansible của TV1 để cài nền tảng đã khóa phiên bản, sau khi rà soát các
   biến xác nhận triển khai. Hai script cài đặt shell cũ đã ngừng sử dụng vì có
   thể cài sai bản vá Java. Tệp `bootstrap/live-platform.yml` dùng để **kiểm tra
   một node biệt lập qua loopback**, không tự dựng cụm ba node.
3. Cấu hình và kiểm chứng cụm thật theo kế hoạch triển khai đã được rà soát. Với
   **3.6**, cần dựng lab mới có ít nhất hai datacenter Cassandra, cấu hình sao
   chép `system_auth` phù hợp và có role thử không mang quyền superuser. Policy
   phải cho phép role này vào một DC và từ chối ở DC còn lại. Một DC chưa đủ
   chứng minh khả năng phân tách truy cập giữa các datacenter.
4. Chuẩn bị `/opt/cis-lab/venv` trên từng node với `cassandra-driver==3.29.2` và
   `PyYAML==6.0.3`. Playbook [audit-runtime.yml](../ansible/audit-runtime.yml)
   thực hiện phần này khi người vận hành chủ động đặt
   `audit_runtime_install_confirmed=true`. Lệnh audit không tự cài gói.
5. Audit toàn bộ cần `--become` và cơ chế sudo không tương tác đã được rà soát.
   Bộ thu thập hiện chạy Python trên node với quyền root để đọc thông tin tiến
   trình và cấu hình. Đây là tài khoản kiểm thử có quyền cao trong lab; chưa phải
   bộ thu thập với quyền tối thiểu cho hệ thống thực tế. Cách nhập mật khẩu sudo
   tương tác chỉ hỗ trợ kiểm tra riêng phần platform, không dùng cho audit đầy đủ.

Trên controller Linux, chạy từ thư mục gốc repository:

```bash
sudo apt-get install -y fonts-dejavu-core
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ansible.txt
```

Gói font hệ thống phục vụ PDF tiếng Việt; không cài lên các node chỉ để chạy
audit. Thiếu font có thể làm xuất PDF lỗi dù results.json và HTML đã được tạo.

Lưu cấu hình vận hành ngoài Git, ví dụ tại `$HOME/.config/cis-lab/`:

* `inventory.yml`: IP thật của các node, tài khoản và khóa SSH, `cluster_name`;
  có thể đặt thêm `cql_port`, `storage_port`, `tls_server_name`, `audit_python`
  cho từng node. Inventory trong repository chỉ là mẫu phát triển; cần đối chiếu
  lại với các máy đã triển khai.
* `ssh_config`: bí danh máy và khóa máy chủ SSH đã xác minh, khớp với inventory.
  Khi truyền tệp này, SSH dùng cấu hình đó để xác định đường kết nối. Các module
  phải dùng cùng bộ bí danh.
* `policy.yml`: bản [lab.yml](../policies/lab.yml) đã được rà soát riêng cho lab.
  Ghi người duyệt thật, ngày duyệt và hạn rà soát. Mẫu trong repository vẫn chưa
  được duyệt. Ngưỡng Python và thông tin rà soát cập nhật phải có căn cứ; không
  chọn giá trị chỉ để máy hiện tại PASS. Java/Cassandra trùng phiên bản đã khóa
  chưa đủ chứng minh đang đáp ứng yêu cầu cập nhật bảo mật.
* `credentials.json`: quyền **0600**, có `username` và `password` không rỗng;
  có thể thêm `datacenter_probe`, `tls`, `internode_tls`. Không truyền mật khẩu
  trực tiếp qua tham số dòng lệnh.

Cấu trúc thông tin đăng nhập dưới đây chỉ là mẫu, không chứa mật khẩu thật:

```json
{
  "username": "lab_dba",
  "password": "<mật khẩu riêng, lưu ngoài Git>",
  "datacenter_probe": {
    "username": "app_reader",
    "password": "<mật khẩu riêng của tài khoản thử DC>"
  },
  "tls": {
    "ca_file": "/etc/cassandra/tls/ca.crt",
    "cert_file": "/etc/cassandra/tls/probe.crt",
    "key_file": "/etc/cassandra/tls/probe.key"
  },
  "internode_tls": {
    "ca_file": "/etc/cassandra/tls/ca.crt",
    "cert_file": "/etc/cassandra/tls/node.crt",
    "key_file": "/etc/cassandra/tls/node.key"
  }
}
```

Các đường dẫn TLS trên trỏ tới tệp **trên từng node**, không phải trên controller.
Mỗi node giữ khóa riêng của mình ngoài Git. Chứng chỉ cần có DNS/IP SAN phù hợp.
Script tạo chứng chỉ chỉ chuẩn bị tệp PEM/PKCS12; không cài truststore Java hay
bật TLS. Khi audit ban đầu trên môi trường chưa bật TLS, có thể bỏ phần thông tin
TLS. Các tiêu chí tương ứng sẽ FAIL hoặc cần rà soát, không được ép thành PASS.

Thông tin rà soát cập nhật cho **1.2/1.3/1.4** nằm trong `platform.update_review`,
gồm `baseline_version`, `source_url` chính thức, `reviewed_at` và `expires_at`
theo UTC, `approved_by` của người duyệt thật và `current`. Khi chưa rà soát, giữ
trống phần này để kết quả là NEEDS_REVIEW. Công cụ không tự nâng phiên bản.

## Chạy audit chung

```bash
python -m cis_lab preflight \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" --become

AUDIT_OUT="artifacts/run-$(date -u +%Y%m%dT%H%M%SZ)"
python -m cis_lab audit \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" \
  --credentials-file "$HOME/.config/cis-lab/credentials.json" \
  --become --out "$AUDIT_OUT"
```

Mỗi lần chạy phải chọn thư mục kết quả mới.

Audit mặc định in bảng kết quả từng tiêu chí/node trên terminal cùng tổng kết.
Màu trạng thái được dùng thống nhất trong terminal, HTML và PDF. Dùng
`--color auto|always|never` để điều khiển ANSI; auto tắt khi redirect, NO_COLOR
được đặt hoặc TERM=dumb. Script cần stdout JSON phải thêm `--format json`.
Exit code và dữ liệu JSON không đổi theo màu hoặc cách hiển thị.

Có thể xem kết quả đã lưu mà không kết nối lại các node:

```bash
python -m cis_lab report --input "$AUDIT_OUT/results.json" --terminal --color auto
```

Xem [kịch bản demo và khôi phục](DEMO.md) để phân biệt lượt full, module,
thử sai lệch và các điều kiện cần trước khi reset lab.

Kết quả gồm:

| Tệp/thư mục | Nội dung |
| --- | --- |
| `results.json` | Kết quả chi tiết theo từng tiêu chí và đối tượng kiểm tra |
| `run.json` | Thông tin lần chạy, các node được chọn và mã băm để truy vết nguồn |
| `summary.json` | Tổng hợp số lượng và trạng thái |
| `report.html` | Báo cáo để đọc bằng trình duyệt |
| `evidence/` | Dữ liệu thu thập thành công từ các node, đã che thông tin bí mật |

Mã thoát của chương trình: **0** nếu tất cả PASS; **1** nếu có FAIL; **2** nếu có
ERROR; **3** nếu chưa hoàn tất hoặc cần rà soát. Policy chưa duyệt không sinh
PASS. Lỗi kết nối vẫn được ghi là ERROR.

Tạo báo cáo để in hoặc kế hoạch đề xuất từ chính lần chạy đó:

```bash
python -m cis_lab report --input "$AUDIT_OUT/results.json" --out "$AUDIT_OUT/report.pdf"
python -m cis_lab plan --input "$AUDIT_OUT/results.json" --out "$AUDIT_OUT/plan.json"
```

Lệnh chung `cis_lab apply` vẫn từ chối thực thi vì chưa có bộ thực thi khắc phục
chung được duyệt. Chế độ `--dry-run` chỉ kiểm tra đầu vào phê duyệt và không thay
đổi node. Luồng thu hồi quyền trên bảng của TV3 có phạm vi hẹp, dùng chữ ký người
duyệt và vẫn chạy qua `python -m checks.access`. Luồng này yêu cầu **một lần audit
TV3 riêng trên môi trường thật**, có dữ liệu truy vết riêng; xem
[hướng dẫn TV3](../checks/access/README.md).

Không đưa plan chung của bản tích hợp vào bộ thực thi TV3. Các role hiện chỉ xuất
dictionary cấu hình ứng viên, không tự thay YAML đang dùng, mật khẩu, logging
hoặc dịch vụ.

## Bằng chứng hoạt động và giới hạn

* **2.1/2.2:** kiểm tra cấu hình gắn với tiến trình đang chạy. **3.1:** kiểm tra
  superuser hiệu lực và tài khoản quản trị riêng được policy chấp thuận. **3.2:**
  xác nhận một kết nối đăng nhập độc lập thành công trước; chỉ coi thông tin mặc
  định bị từ chối khi có lỗi xác thực đúng loại.
* **4.1:** đọc mức log đang chạy và cấu hình Logback lưu trên đĩa. **4.2:** gửi
  lệnh chỉ đọc `LIST ROLES` có dấu nhận diện riêng rồi dùng `auditlogviewer`
  tìm sự kiện tương ứng. Bộ lọc log hoặc độ trễ ghi log có thể khiến kết quả cần
  rà soát. Truy vấn audit và thử đăng nhập có thể tạo log mới; không thực hiện DDL/DML.
* **5.1:** yêu cầu mã hóa `all`, không cho phép kết nối không mã hóa, giới hạn
  phiên bản TLS và xác minh bắt tay TLS từ từng node tới các node còn lại. Công
  cụ cũng kiểm tra `require_endpoint_verification` theo policy. **5.2:** yêu cầu
  đăng nhập CQL qua TLS có xác minh chứng chỉ và thử riêng việc từ chối kết nối
  native OPTIONS không mã hóa. Một lần bắt tay TLS 1.2 thành công chưa chứng
  minh máy chủ đã tắt các phiên bản TLS cũ.
* Policy được duyệt còn hiệu lực, lab đa DC hoạt động, chứng chỉ/khóa hợp lệ và
  một lần chạy cloud thật phải do nhóm chuẩn bị và kiểm chứng; dữ liệu giả lập
  không thay thế các điều kiện đó.
* Bằng chứng trong `bootstrap/evidence/`, `checks/access/evidence/` và
  `KetQuaKiemTraNhom/` thuộc các lần kiểm tra trước. Không gộp nhiều lần chạy thành
  một kết quả tuân thủ hoặc dùng chúng để nghiệm thu thay cho bản tích hợp này.

## Nghiệm thu trước khi đưa vào main

Chạy bộ kiểm thử hồi quy, rà soát thay đổi, rồi audit đủ các module trên cùng một
lab cloud. Lưu bằng chứng cho các trường hợp: đạt/không đạt có kiểm soát, thiếu
hoặc hết hạn policy, một node lỗi kết nối, chứng chỉ TLS không được tin cậy và
truy cập được/bị từ chối giữa hai DC.

Mọi thay đổi nhạy cảm có chủ đích phải có kế hoạch và phê duyệt riêng. Giữ riêng
các lần chạy trước/sau; kiểm tra không có mật khẩu, khóa riêng hoặc bí mật trong
Git và báo cáo.

Các lệnh kiểm thử:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q bootstrap/tests tests checks/access/tests
ansible-playbook -i inventories/dev.yml ansible/site.yml --syntax-check
ansible-playbook -i inventories/dev.yml ansible/audit-runtime.yml --syntax-check
```

Chạy bộ kiểm thử collector trên Linux/WSL. Windows thuần không có các thư viện
`grp` và `fcntl` mà bộ thu thập cần.

Chi tiết triển khai đã được đối chiếu với mã nguồn đúng bản Cassandra 4.0.19:
[AuditLogOptions](https://github.com/apache/cassandra/blob/cassandra-4.0.19/src/java/org/apache/cassandra/audit/AuditLogOptions.java)
và [EncryptionOptions](https://github.com/apache/cassandra/blob/cassandra-4.0.19/src/java/org/apache/cassandra/config/EncryptionOptions.java).
Trường `protocol` chỉ định một phiên bản cụ thể có thể được cộng vào
`accepted_protocols`; checker xét cả hai trường, không giả định danh sách ghi đè
giá trị đơn.
