# Dựng cụm Azure ba node trước audit BEFORE

Chạy từ controller, với nền tảng và audit runtime đã cài theo
[INTEGRATION.md](INTEGRATION.md). Đây là thao tác cấu hình/khởi động cụm mới,
không phải lệnh audit hoặc bộ thực thi hardening CIS.

## Inventory dùng chung

[inventories/azure.yml](../inventories/azure.yml) là inventory chung của lab
Azure: controller `192.168.57.10`, các node `.11/.12/.13` trong mạng
`192.168.56.0/24`. Tài khoản vận hành hiện là `labadmin`, đường dẫn private key
trên controller là `~/.ssh/cis_nodes_ed25519`. Private key không nằm trong Git.
Chỉ dùng inventory này từ controller. Mẫu `inventories/dev.yml` được giữ nguyên.

Inventory riêng trước đây vẫn có thể giữ để đối chiếu. Từ bước này, truyền rõ
cùng một inventory cho Ansible và CLI; CLI mặc định vẫn trỏ tới mẫu dev nếu
không có `--inventory`. Không dùng hai inventory cho hai phạm vi khác nhau rồi
coi đó là cùng một lượt nghiệm thu. Credential CQL vẫn để ngoài Git.

## Đưa các tệp mới từ laptop lên controller

Các thay đổi đang ở nhánh tích hợp trên laptop, chưa được commit/push tự động.
Nếu đã publish đúng phiên bản qua Git thì dùng `git pull --ff-only` trên đúng
checkout. Nếu chưa publish, có thể chép riêng các tệp cần thiết bằng PowerShell
tại repository trên laptop, sau khi kiểm tra checkout controller không có sửa
riêng trên các tệp này:

```powershell
$sshCfg = "$env:USERPROFILE/.config/cis-lab-azure/20261213/ssh_config"
ssh -F $sshCfg ctrl-dev 'git -C ~/projects/cis-cassandra-automation status --short'

$files = @(
  'inventories/azure.yml',
  'config/render.py',
  'ansible/cluster-preflight.yml',
  'ansible/cluster-configure.yml',
  'ansible/cluster-start.yml',
  'ansible/cluster-verify.yml'
)
foreach ($file in $files) {
  scp -F $sshCfg $file "ctrl-dev:/home/labadmin/projects/cis-cassandra-automation/$file"
  if ($LASTEXITCODE -ne 0) { throw "Copy failed: $file" }
}
```

Đường dẫn đích trên giả định đã clone theo hướng dẫn trước. Nếu clone ở nơi
khác, sửa đích trước khi chép. Cách chép này tạo working tree có thay đổi;
trước lượt audit nghiệm thu cần chốt commit qua Git và đồng bộ cả nhóm.

## 1. Kiểm tra kết nối và chọn đúng node

Trên controller:

```bash
cd "$HOME/projects/cis-cassandra-automation"
source .venv/bin/activate
INV=inventories/azure.yml

ansible-inventory -i "$INV" --graph
ansible cassandra_nodes -i "$INV" -m ping
ansible cassandra_nodes -i "$INV" --become \
  -m ansible.builtin.command -a 'systemctl is-active cassandra'
```

Mốc mong đợi: ba node trả `pong`, Cassandra còn `inactive`. `systemctl is-active`
trả mã khác 0 khi inactive, vì vậy Ansible có thể hiện failed ở phép đọc này;
đó chưa phải lỗi cài đặt. Nếu dịch vụ đang active hoặc có dữ liệu, không dừng/
xóa dữ liệu để ép đi tiếp. Cần rà soát cụm hiện tại.

Nếu key có passphrase, nạp vào agent bằng `ssh-add ~/.ssh/cis_nodes_ed25519`
trong phiên đã có SSH agent. Các host key phải được xác minh từ bước truy cập.

## 2. Cấu hình cụm mới, chưa khởi động

```bash
ansible-playbook -i "$INV" ansible/cluster-configure.yml \
  -e cluster_operation_confirmed=true
```

Playbook kiểm tra đủ ba node, Ubuntu 22.04, đúng IP, service còn dừng và các
thư mục dữ liệu còn trống trên tất cả node trước khi ghi. Nó không xóa dữ liệu,
không hỗ trợ chạy thiếu node qua `--limit` hoặc dùng check mode.

Sau đó ghép dictionary theo namespace:

* TV1: tên cụm `CISLab`, seeds từ inventory, snitch
  `GossipingPropertyFileSnitch`, cấu hình token allocator cho lab nhỏ.
* TV3: `listen_address` và `rpc_address` là private IP của chính node.
* Giữ các khóa auth, audit và TLS hiện có. Nếu khác baseline ban đầu, playbook
  từ chối thay vì tắt bảo vệ. Chưa cài role/password hoặc bật hardening.

DC/rack được ghi riêng vào `cassandra-rackdc.properties`:

| Node | DC | Rack |
| --- | --- | --- |
| cass-dev1 | DC1 | RACK1 |
| cass-dev2 | DC1 | RACK1 |
| cass-int3 | DC2 | RACK1 |

Hai DC này là topology Cassandra trong cùng Azure region Japan West. Chuẩn bị
hai DC để phục vụ phép thử chức năng bổ sung cho 3.6; CIS không bắt buộc mọi cụm
phải có hai DC. Không tự chuyển DC của một node đã có dữ liệu.

`allocate_tokens_for_local_replication_factor: 1` là giả định của bộ cấp phát
token trong lab chỉ có một node DC2. Nó **không** cấu hình replication factor
của keyspace, không thay `system_auth` và không cung cấp HA cho DC2. Replication
của `system_auth` sẽ được lập kế hoạch riêng khi chuẩn bị auth.

## 3. Đọc cấu hình trước khi bật dịch vụ

```bash
ansible cassandra_nodes -i "$INV" --become \
  -m ansible.builtin.command -a 'cat /etc/cis-lab/cluster-bootstrap.json'

ansible cassandra_nodes -i "$INV" --become \
  -m ansible.builtin.command -a 'cat /etc/cassandra/cassandra-rackdc.properties'
```

Đối chiếu tên cụm, IP, hai seed `.11/.13`, DC/rack theo bảng trên. Manifest
chứa SHA256 của YAML và rack/DC; playbook khởi động kiểm tra các hash này cùng
inventory để phát hiện thay đổi sau bước cấu hình. Có backup của cấu hình trước
thay đổi; vị trí do Ansible tạo trên từng node. Không khôi phục topology bằng
cách chép backup sau khi node đã chạy và có dữ liệu.

## 4. Khởi động và xác minh cụm

Chỉ sau khi đã đọc kết quả bước 3:

```bash
ansible-playbook -i "$INV" ansible/cluster-start.yml \
  -e cluster_operation_confirmed=true
```

Đây là lần khởi động đầu tiên. Playbook kiểm tra lại toàn bộ precondition và
hash trước khi bật node đầu tiên; khởi động nối tiếp, chờ CQL/JMX, kiểm tra
`nodetool status` từ mỗi node có đúng ba IP trạng thái `UN`. CQL kiểm tra thêm
phiên bản 4.0.19, tên cụm, DC/rack local và hai peer theo inventory.

Nếu khởi động dở rồi gặp lỗi, không chạy lại playbook configure/start để reset.
Các node đã sinh dữ liệu sẽ bị chặn. Đọc `systemctl status cassandra` và
`journalctl -u cassandra`, giữ nguyên dữ liệu rồi điều tra nguyên nhân. Thao tác
khởi động lại dịch vụ sau khi sửa lỗi là một lượt vận hành riêng, không phải
bootstrap cụm mới.

Mốc đạt ở bước này là **cụm hoạt động đúng topology**, chưa phải đạt CIS.

### Kiểm tra lại cụm đang chạy, không bootstrap lại

```bash
ansible-playbook -i inventories/azure.yml ansible/cluster-verify.yml
```

Lệnh này chỉ đọc, không restart hoặc thay đổi DC/rack. Dùng sau khi sửa phép
kiểm tra hoặc để kiểm tra lại trạng thái trước hardening. Không dùng configure/
start cho cụm đã có dữ liệu chỉ vì bước verification bị lỗi.

Đã sửa lỗi verifier ban đầu dùng `RoundRobinPolicy`: contact point chỉ dùng
khám phá cụm, không đảm bảo truy vấn `system.local` và `system.peers` chạy trên
cùng node đang kiểm tra. Dùng `WhiteListRoundRobinPolicy([target])` và xác minh
`system.local.rpc_address` bằng địa chỉ đích để tránh gán dữ liệu của peer cho
node local. Không sửa inventory cho khớp kết quả đọc nhầm node.

Ngày 13/12/2026 đã chạy verifier sửa trên Azure: cả ba node `ok=6`, `changed=0`,
`failed=0`, đủ ba IP `UN`, Cassandra 4.0.19 và DC/rack khớp inventory. Đây là
bằng chứng sức khỏe/topology thật, không phải kết quả audit 20 tiêu chí.

## 5. Audit BEFORE

Chuẩn bị policy đối chiếu, credential và SSH config riêng theo
[INTEGRATION.md](INTEGRATION.md). Trong các lệnh preflight/audit dùng
`--inventory inventories/azure.yml`. Policy mẫu chưa được duyệt, metadata cập
nhật còn trống; không tự điền phê duyệt hoặc biến NEEDS_REVIEW thành PASS.

Lưu lượt BEFORE riêng trước mọi thay đổi auth/password/quyền/audit/TLS. Với
AllowAll ban đầu, một số collector quyền chưa đủ điều kiện thực hiện và có thể
trả ERROR. Giữ đúng trạng thái thay vì bật auth trước để che phụ thuộc.

`cluster_operation_confirmed=true` chỉ xác nhận thao tác dựng cụm mới. Nó không
thay thế `plan.json`/`approval.json` cho hardening nhạy cảm.
