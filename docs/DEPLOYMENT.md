# Chuẩn bị môi trường và dựng cụm mới

Chỉ dùng phần provisioning cho VM mới, dịch vụ chưa chạy và dữ liệu còn trống.
Lab đang hoạt động không cần dựng lại để audit hoặc sửa một phát hiện. Trạng
thái lab hiện có ở [LAB](LAB.md), lệnh audit ở [QUICKSTART](QUICKSTART.md).

Mã trên laptop/controller không tự đồng bộ. Dùng user, checkout và venv riêng.
Tạo VM/mạng bằng template trong [bootstrap/azure](../bootstrap/azure/), sau đó
chuẩn bị SSH/sudo được cấp và inventory cá nhân theo topology thực tế. Giữ
xác minh host key/TLS, không tự mở quyền hoặc thay cấu hình cloud.

Các lệnh Ansible bên dưới cần INV là inventory đã kiểm tra:

```bash
INV="$HOME/.config/cis-lab/inventory.yml"
```

## 1. Chuẩn bị controller

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Nếu cần provisioning đã được điều phối, cài thêm Ansible:

```bash
python -m pip install -r requirements-ansible.txt
ansible-inventory -i "$INV" --graph
ansible cassandra_nodes -i "$INV" -m ping
```

Collector CQL chạy trên node, không cần cài cassandra-driver trong Python 3.14
của controller chỉ để audit.

## 2. Cài nền tảng VM mới

[ansible/site.yml](../ansible/site.yml) gọi role platform cho VM mới. Phiên bản
và checksum được chốt trong [defaults](../ansible/roles/platform/defaults/main.yml).
Chỉ chạy trong lượt dựng môi trường mới được phép, không tự đổi phiên bản hoặc
chạy lại trên cụm đang vận hành:

```bash
ansible-playbook -i "$INV" ansible/site.yml \
  -e platform_bootstrap_confirmed=true
```

Sau đó làm phần cấu hình/khởi động cụm mới bên dưới. Playbook có chốt dịch vụ
còn dừng, dữ liệu còn trống và topology phù hợp.
Không dùng quy trình này để reset hoặc đổi DC của cụm có dữ liệu.

## 3. Cài runtime thu thập trên node

[ansible/audit-runtime.yml](../ansible/audit-runtime.yml) cài Python venv và
thư viện CQL/YAML riêng trên các node đã được phép:

```bash
ansible-playbook -i "$INV" ansible/audit-runtime.yml \
  -e audit_runtime_install_confirmed=true
```

Runtime này giữ riêng với Java/Cassandra và Python hệ thống. Khóa SSH dùng từ
controller, credential CQL JSON riêng, các CA/cert/key được tham chiếu phải
đúng nơi probe trên node sử dụng. Giữ xác minh host key và TLS.

Lab hiện có đã chuẩn bị runtime, không cần chạy lại các lệnh provisioning
để audit. Quyền Linux/CQL của thành viên tiếp tục theo các hồ sơ cấp truy cập,
không tự đổi hay sao chép credential của owner.

## 4. Chọn source và topology

Sau khi hoàn tất phần 1–3, tiếp tục trong cùng checkout và venv. Dùng commit
đã chốt, không chép đè một vài file vào checkout người khác.

Inventory Azure mẫu mô tả ba node, cluster_name, seed hosts, datacenter và rack.
Private key nằm ngoài Git, SSH identity phải thuộc người vận hành. Kiểm host key,
quyền sudo và toàn bộ phạm vi trước khi chạy lệnh thay đổi.

## 5. Cấu hình topology khi dữ liệu trống

```bash
ansible-playbook -i "$INV" ansible/cluster-configure.yml \
  -e cluster_operation_confirmed=true
```

Playbook kiểm đủ node, phiên bản đã pin, địa chỉ, dịch vụ còn dừng và thư mục
dữ liệu trống trước khi ghi. Nó ghép các khóa TV1/TV3 qua renderer theo namespace:

- Cluster name, seeds, đường dẫn dữ liệu và GossipingPropertyFileSnitch.
- listen_address/rpc_address là private IP của đúng node.
- DC/rack đặt trong cassandra-rackdc.properties.
- Giữ ranh giới auth/audit/TLS, không tắt bảo vệ của một cụm đã hardening.

Lab có hai node DC1 và một node DC2. Hai DC là lựa chọn thực nghiệm, không phải
số lượng CIS bắt buộc. `allocate_tokens_for_local_replication_factor` là gợi ý
cho bộ cấp phát token, không phải lệnh cấu hình replication của keyspace.

Không dùng `--limit` để dựng thiếu một phần cụm, không xóa dữ liệu để vượt guard.
`cluster_operation_confirmed=true` chỉ xác nhận dựng mới, không thay approval
cho đổi password/role/TLS hoặc restore.

## 6. Đọc cấu hình và khởi động

Đọc manifest đã lọc bí mật và DC/rack trên từng node:

```bash
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.command \
  -a 'cat /etc/cis-lab/cluster-bootstrap.json'
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.command \
  -a 'cat /etc/cassandra/cassandra-rackdc.properties'
```

Đối chiếu IP, seed, tên cụm và DC/rack. Không in cassandra.yaml thô có thể chứa
mật khẩu keystore. Khi đã xem đúng cấu hình:

```bash
ansible-playbook -i "$INV" ansible/cluster-start.yml \
  -e cluster_operation_confirmed=true
```

Start kiểm lại hash manifest, khởi động nối tiếp, kiểm UN và đọc system.local/
peers từ đúng endpoint. Verifier hiện pin Cassandra 4.0.21 theo baseline lab.
Đạt bước này nghĩa là cụm chạy đúng topology, chưa phải đạt 20 tiêu chí CIS.

Nếu khởi động dở rồi lỗi, giữ dữ liệu và điều tra systemd/journal. Không chạy
lại configure/start như một cách reset. Việc tiếp tục khởi động sau sửa cần
xác định trạng thái từng node và có lượt vận hành phù hợp.

## 7. Xác minh và audit

Trước khi bật auth/TLS, verifier baseline có thể dùng:

```bash
ansible-playbook -i "$INV" ansible/cluster-verify.yml
```

Verifier ghim truy vấn vào đúng endpoint bằng WhiteListRoundRobinPolicy và
đối chiếu danh tính local/peers. Với cụm đã bật auth/TLS, dùng audit/credential
phù hợp, không tắt bảo vệ chỉ để verifier baseline chạy được.

Lưu một lượt audit BEFORE riêng theo [hướng dẫn nhanh](QUICKSTART.md), rồi mới
lập kế hoạch khắc phục. Một số tiêu chí đã đạt nhờ bước cài nền tảng, một số
chưa đạt vì cấu hình mặc định. Khi auth chưa bật, phần thu thập role có thể
ERROR do chưa đủ điều kiện. Giữ kết quả thật, xử lý theo giai đoạn trong
[REMEDIATION](REMEDIATION.md), không giả mọi tiêu chí đều FAIL hoặc PASS.
