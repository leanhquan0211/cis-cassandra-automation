# Vận hành lab dành cho chủ repository hoặc người được chỉ định

Đây là phụ lục quản trị của [tài liệu bàn giao](TEAM-HANDOVER.md), không phải
danh sách lệnh thành viên phải chạy khi nhận việc. Quyền thao tác và phân công
theo [AGENTS.md](../AGENTS.md). Chỉ dùng từng phần trong lượt thay đổi được duyệt;
đọc hết điều kiện và thay placeholder trước khi chạy. Tài liệu không tự cấp quyền
sudo, restart, cấp role hay restore cho người đọc hoặc Agent của họ.

Lab đang AFTER; B0 có thật và đã thử restore, **B1 chưa tạo**. Không chụp trạng
thái AFTER rồi đặt tên B0. Muốn lưu AFTER cần kế hoạch B1 riêng, ghi rõ còn ba
mã NEEDS_REVIEW và chỉ gọi restore đã kiểm chứng sau khi thực sự thử đủ bộ.

## 1. Cấp truy cập cá nhân

Luồng truy cập:

```text
Laptop của từng người -- SSH /32 + khóa cá nhân --> controller (user tv1/tv2/tv3/tv4)
                                                    |
                                              khóa riêng của user
                                                    |
                                              3 node private
```

Không cần phát tài khoản Azure CLI, owner private key hoặc dùng chung `labadmin`
cho người chỉ đọc code/chạy audit. SSH account trên Linux khác Cassandra role.
Chủ repository dùng Azure CLI để cấp network; thành viên dùng SSH để làm việc.

### 1.1. Thành viên tự tạo khóa laptop

Ví dụ TV1 trên PowerShell; TV2/TV3/TV4 thay tên tương ứng:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE/.ssh/cis_lab_tv1" -C "tv1-laptop"
Get-Content "$env:USERPROFILE/.ssh/cis_lab_tv1.pub"
```

Gửi **nội dung `.pub` và IP public hiện tại** cho chủ repository qua kênh nhóm.
Private key và passphrase giữ riêng. Nếu dùng WARP/VPN, thống nhất đường mạng
và IP dùng cho SSH; một trang kiểm tra IP có thể trả nguồn khác luồng SSH.

### 1.2. Chủ repository tạo user trên controller

Ví dụ TV1, public key đã nhận được lưu ở `~/.config/cis-lab/team-keys/tv1-laptop.pub`
trong tài khoản `labadmin`. Kiểm tra fingerprint trước khi cấp. Chạy trên controller:

```bash
ssh-keygen -lf "$HOME/.config/cis-lab/team-keys/tv1-laptop.pub"
sudo adduser --disabled-password --gecos "" tv1
sudo chmod 750 /home/tv1
sudo install -d -m 700 -o tv1 -g tv1 /home/tv1/.ssh
sudo install -m 600 -o tv1 -g tv1 \
  "$HOME/.config/cis-lab/team-keys/tv1-laptop.pub" /home/tv1/.ssh/authorized_keys
```

Các lệnh này dành cho user mới. Nếu đã có user/authorized_keys, đọc và đối chiếu
trước, không ghi đè để mất khóa đang dùng. Không thêm tv1 vào sudo trên controller.
Lặp lại theo danh sách thành viên thực sự được cấp; TV4 có thể tiếp tục quản trị
bằng `labadmin`, không bắt buộc tạo user TV4 mới nếu chưa cần tách vai trò.

### 1.3. Chủ repository mở đúng IP vào controller

Ví dụ TV1: thay chuỗi IP mẫu bằng IPv4 đã xác nhận, giữ `/32`. Chạy trên laptop
chủ repository có Azure CLI; không chạy nguyên placeholder:

```powershell
$memberCidr = '<TV1_PUBLIC_IPV4>/32'
az network nsg rule create `
  --subscription 9ce9a865-0d46-434c-9e1e-d73451f7694c `
  --resource-group rg-cis-audit-20261213 `
  --nsg-name nsg-cis-controller --name AllowTV1SSH `
  --priority 160 --direction Inbound --access Allow --protocol Tcp `
  --source-address-prefixes $memberCidr --source-port-ranges '*' `
  --destination-address-prefixes 192.168.57.10/32 --destination-port-ranges 22
```

TV2/TV3 dùng tên rule riêng và priority trống, ví dụ 161/162. Khi đổi IP, cập
nhật nguồn rule đang có; không thêm dải rộng hoặc sửa rule owner. Chưa có các
rule thành viên này ở thời điểm lập tài liệu.

### 1.4. Thành viên đăng nhập controller

```powershell
ssh -i "$env:USERPROFILE/.ssh/cis_lab_tv1" tv1@20.24.83.115
```

Đối chiếu ED25519 fingerprint qua chủ repository/kênh Azure:
`SHA256:oZATtyot6U7ixkbTegybG4ZyKZahQspeWp7YU5Cud68`.
Khi VM/host key thay đổi phải xác minh lại, không bỏ StrictHostKeyChecking.

### 1.5. Khóa controller → node và quyền audit live

Trong tài khoản tv1 trên controller:

```bash
install -d -m 700 "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/cis_nodes_ed25519" -C "tv1-controller"
cat "$HOME/.ssh/cis_nodes_ed25519.pub"
```

Gửi public key này cho chủ repository. Chủ repository tạo user tv1 trên đủ ba
node và cài key đó; không chép private key của labadmin. Ví dụ, dùng Ansible
từ checkout quản trị `labadmin`, public node key đã lưu ở đường dẫn bên dưới:

```bash
INV=inventories/azure.yml
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.group -a 'name=tv1 state=present'
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.user \
  -a 'name=tv1 group=tv1 shell=/bin/bash create_home=true state=present'
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.file \
  -a 'path=/home/tv1 mode=0750 owner=tv1 group=tv1 state=directory'
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.file \
  -a 'path=/home/tv1/.ssh mode=0700 owner=tv1 group=tv1 state=directory'
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.copy \
  -a "src=$HOME/.config/cis-lab/team-keys/tv1-node.pub dest=/home/tv1/.ssh/authorized_keys owner=tv1 group=tv1 mode=0600"
```

Ví dụ trên cũng chỉ dành cho user mới; không ghi đè authorized_keys có sẵn mà
chưa đối chiếu. Kiểm tra node host key qua Azure/chủ repository rồi đăng nhập
từng private IP bằng user tv1 để ghi known_hosts đã xác minh.

**Giới hạn quyền hiện tại:** full collector chạy Python với sudo không tương
tác trên node. Cho phép sudo Python cũng tương đương root; hiện chưa có runner
giới hạn quyền đọc bằng kỹ thuật. Nếu chủ lab duyệt quyền cao cho named users
trong lab này, có thể tạo riêng sudoers, ví dụ TV1, trên đủ ba node:

```bash
printf '%s\n' 'tv1 ALL=(root) NOPASSWD: ALL' > "$HOME/.config/cis-lab/team-keys/tv1.sudoers"
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.copy \
  -a "src=$HOME/.config/cis-lab/team-keys/tv1.sudoers dest=/etc/sudoers.d/cis-audit-tv1 owner=root group=root mode=0440 validate='/usr/sbin/visudo -cf %s'"
```

Đây là quyền root thật trên ba node, không phải sandbox chỉ đọc; phải ghi nhận
quyết định cấp quyền và tuân thủ điều phối. Chưa chạy lệnh này cho thành viên
nào. Nếu chưa duyệt quyền cao, họ vẫn đọc code/kết quả và chạy fixture, nhưng
chưa chạy được full audit live theo collector hiện tại. Không cấp sudo controller
hoặc sửa user dịch vụ `cassandra` để giải quyết quyền truy cập của thành viên.


## 2. Checkpoint và khôi phục

**Chỉ chủ lab chạy phần này trong lượt CHECKPOINT đã thông báo.** B0 đầu tiên
đã được tạo và thử restore theo [hồ sơ](CHECKPOINT-B0-2026-12-13.md); các lệnh
dưới là hướng dẫn cho lượt có kế hoạch riêng, không chạy lại khi nhận bàn giao.
B0 hiện chưa có account thành viên mới. Khi cấp truy cập sau đó cần lưu hồ sơ
tái cấp hoặc tạo bộ checkpoint mới; B1 tạo sau AFTER tốt.

### 2.1. Xuất dữ liệu và dừng Cassandra có kiểm soát

Lưu báo cáo/evidence khỏi các VM, ghi commit/policy/inventory và trạng thái
auth/TLS. Dừng audit, client ghi và mọi tác vụ thay đổi. Trên controller, dùng
inventory quản trị của owner:

```bash
INV=inventories/azure.yml
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.command \
  -a '/usr/bin/env JAVA_HOME=/opt/temurin8 /opt/cassandra/bin/nodetool drain'
ansible cassandra_nodes -i "$INV" --become -m ansible.builtin.systemd_service \
  -a 'name=cassandra state=stopped'
```

Chỉ tiếp tục khi cả ba node hoàn tất và dịch vụ dừng. Không dùng cluster-start
để resume: dữ liệu đã tồn tại. Nếu dừng lỗi, điều tra trước, không snapshot một
bộ nửa chạy nửa dừng rồi gọi là checkpoint nhất quán.

Unit cũ có thể ghi failed do JVM trả exit 143 khi dừng, dù tiến trình đã thoát.
Không tự bỏ qua: kiểm tra MainPID=0, không còn CassandraDaemon và log DRAINED.
Đã sửa SuccessExitStatus=143 ở source template và áp dụng lên cả ba VM trong
lượt hardening; checkpoint B0 vẫn chứa unit cũ nên lưu ý khi restore.

### 2.2. PowerShell laptop: dừng VM, chụp đủ ba disk và lưu manifest

Lab hiện mỗi node có một OS disk 32 GiB, không có data disk riêng. Script kiểm
tra giả định này; nếu topology disk thay đổi phải sửa kế hoạch để chụp đủ disk.
Controller giữ chạy để không mất đường quản trị, backup cấu hình riêng an toàn.

```powershell
$ErrorActionPreference = 'Stop'
$subId = '9ce9a865-0d46-434c-9e1e-d73451f7694c'
$rgName = 'rg-cis-audit-20261213'
$nodes = @('cass-dev1', 'cass-dev2', 'cass-int3')
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$checkpointDir = Join-Path $env:USERPROFILE ".config/cis-lab-azure/checkpoints/B0-$stamp"
New-Item -ItemType Directory -Path $checkpointDir | Out-Null
$manifest = @()

foreach ($node in $nodes) {
  $vmText = az vm show --subscription $subId -g $rgName -n $node -o json
  if ($LASTEXITCODE -ne 0) { throw "Cannot read $node" }
  $vm = $vmText | ConvertFrom-Json
  if (@($vm.storageProfile.dataDisks).Count -ne 0) { throw 'Plan must include data disks' }
  $vmText | Set-Content -Encoding UTF8 (Join-Path $checkpointDir "$node-vm.json")
  $manifest += [ordered]@{
    vm = $node; location = $vm.location; vm_id = $vm.id
    os_disk_id = $vm.storageProfile.osDisk.managedDisk.id
    snapshot_name = "b0-$node-$stamp"; snapshot_id = $null
    security_type = $vm.securityProfile.securityType
  }
}

foreach ($node in $nodes) {
  az vm deallocate --subscription $subId -g $rgName -n $node
  if ($LASTEXITCODE -ne 0) { throw "Deallocate failed: $node" }
}

foreach ($entry in $manifest) {
  $states = az vm get-instance-view --subscription $subId -g $rgName -n $entry.vm `
    --query 'instanceView.statuses[].code' -o tsv
  if ($LASTEXITCODE -ne 0 -or $states -notcontains 'PowerState/deallocated') {
    throw "VM is not deallocated: $($entry.vm)"
  }
}

foreach ($entry in $manifest) {
  $snapshotId = az snapshot create --subscription $subId -g $rgName `
    -n $entry.snapshot_name --location $entry.location --source $entry.os_disk_id `
    --sku Standard_LRS --incremental true --query id -o tsv
  if ($LASTEXITCODE -ne 0) { throw "Snapshot failed: $($entry.vm)" }
  $entry.snapshot_id = $snapshotId
  $manifest | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 (Join-Path $checkpointDir 'manifest.json')
}

az snapshot list --subscription $subId -g $rgName `
  --query '[].{Name:name,State:provisioningState,Location:location}' -o table
```

B0 chỉ được ghi là đã tạo khi đủ ba snapshot Succeeded và manifest đầy đủ.
Giữ cả ba VM dừng trong suốt lúc chụp. Nếu một bước lỗi, giữ trạng thái để rà
soát, không bỏ qua lỗi rồi ghi hoàn thành. Snapshot/disk có chi phí lưu trữ.
Lưu thêm NSG/VNet/inventory/policy/config hashes: disk snapshot không chứa các
tài nguyên mạng này. Không chia sẻ SAS hoặc bản sao bí mật của controller.

Khởi động lại ba VM sau khi chụp xong:

```powershell
foreach ($node in $nodes) {
  az vm start --subscription $subId -g $rgName -n $node
  if ($LASTEXITCODE -ne 0) { throw "Start failed: $node" }
}
```

Trên controller, khi SSH đã sẵn sàng:

```bash
ansible cassandra_nodes -i inventories/azure.yml --become \
  -m ansible.builtin.systemd_service -a 'name=cassandra state=started'
ansible-playbook -i inventories/azure.yml ansible/cluster-verify.yml
```

Verifier này dùng CQL baseline chưa bật auth/TLS. Với B1 đã hardening, dùng
cơ chế kiểm chứng/audit có credential và CA phù hợp, không tắt TLS để chạy
verifier baseline.

### 2.3. Khôi phục để diễn lại

Phải diễn tập restore riêng trước buổi demo; tạo snapshot thành công chưa
chứng minh restore thành công. Quy trình:

Bộ B0 đầu tiên đã được kiểm chứng đúng quy trình này và audit lại 50 trạng thái
khớp BEFORE; bộ mới hoặc thay topology/disk vẫn cần xác minh tương ứng.

1. Xuất các kết quả mới ra ngoài vùng restore, công bố RESTORE và dừng toàn cụm.
2. Chọn đúng manifest B0 hoặc B1, xác minh đủ ba VM/snapshot, region và disk.
3. Tạo managed disk mới từ từng snapshot, tương thích kích thước, generation,
   encryption và Trusted Launch của VM. Không xóa disk hiện tại.
4. Khi cả ba VM dừng, thay OS disk từng VM bằng đúng disk khôi phục; xác minh
   mapping cả ba trước khi khởi động bất kỳ node nào. Giữ NIC/private IP.
5. Khởi động, đối chiếu SSH host key, thời gian, account/key và đúng credential
   profile, ba node UN/DC/rack rồi audit riêng sau restore.

Microsoft mô tả `az disk create --source <snapshot-id>` và
`az vm update --os-disk <replacement-disk-id>`; với VM Trusted Launch cần kiểm
tra thuộc tính disk tương thích trước khi swap. Không chạy lệnh với ID tự đoán.
Tham khảo [snapshot](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/tutorial-manage-disks)
và [OS disk swap](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/os-disk-swap).

Không chạy bootstrap để xóa/làm lại dữ liệu, không chỉ restore một node rồi
cho gia nhập hai node đang giữ trạng thái mới. Nếu user/key được tạo sau B0,
restore có thể làm mất chúng; cấp lại theo hồ sơ đã duyệt. Báo cáo BEFORE/AFTER
và nhật ký không bị ghi đè khi diễn lại.
