# Lab hiện có: truy cập, trạng thái và quản trị

Tài liệu gom các thông tin vận hành còn cần từ hồ sơ triển khai/cấp quyền cũ.
Đây là trạng thái đã được ghi nhận, không phải một kiểm tra live mới. Khi làm
thay đổi phải kiểm trạng thái thực tế, không tự suy từ số liệu cũ.

## Topology

Resource group: `rg-cis-audit-20261213`. Controller và node ở hai vùng/VNet
peering do quota. Không tác động lab khác trong cùng subscription.

| Máy | IP private | Vai trò |
| --- | --- | --- |
| ctrl-dev | 192.168.57.10 | Chạy CLI, điều phối và lưu kết quả |
| cass-dev1 | 192.168.56.11 | Cassandra, DC1/RACK1 |
| cass-dev2 | 192.168.56.12 | Cassandra, DC1/RACK1 |
| cass-int3 | 192.168.56.13 | Cassandra, DC2/RACK1 |

Public controller đã cấp: `20.24.83.115`. Ba node truy cập qua mạng private.
SSH controller dùng public key, không password/root SSH. Ngoại lệ AllowTeamSSH
đã duyệt cho TCP 22 controller không cho phép mở Cassandra/node SSH ra Internet.

Ba node đã được refresh lên Cassandra 4.0.21, Temurin 8u514-b01 và Python
Ubuntu 3.10.12 với revision được duyệt. Đây là baseline lab đã lựa chọn,
không phải phiên bản hoặc số lượng node do CIS bắt buộc.

## Danh tính riêng, tài nguyên chung

| Người | Linux controller/node | Role CQL |
| --- | --- | --- |
| Owner/TV4 | labadmin | Dùng credential owner đã có, không chia sẻ |
| TV1 | tv1 | tv1_audit |
| TV2 | tv2 | tv2_audit |
| TV3 | tv3 | tv3_audit |

TV1–TV3 có home, checkout, venv, khóa laptop→controller và khóa controller→node
riêng. Controller không cấp sudo cho các user thành viên. Trên node đã cấp
sudo Python không tương tác, tương đương root hiệu lực, chưa có sandbox chỉ đọc.
Các role CQL thành viên được duyệt LOGIN/SUPERUSER cho phạm vi thu thập hiện có.
Quyền kỹ thuật không thay quy định điều phối CHANGE của [AGENTS](../AGENTS.md).

Trên mỗi tài khoản thành viên đã chuẩn bị các đường dẫn cá nhân:

```text
~/projects/cis-cassandra-automation/
~/.ssh/cis_nodes_ed25519
~/.config/cis-lab/inventory.yml
~/.config/cis-lab/policy.yml
~/.config/cis-lab/credentials.json
```

Cùng chuỗi `~` nhưng mỗi user trỏ tới home khác. Inventory giữ topology chung,
đổi ansible_user/key theo người chạy. Policy cá nhân phải cùng nội dung profile
[team hiện hành](../policies/team-tv1-tv2-tv3-20261214.yml). Credential riêng mode
0600, không in vào chat/ảnh hoặc Git.

Source mới trên nhánh refactor/cis-controls chưa tự được đồng bộ vào các
checkout thành viên. Owner phải chốt/publish và bàn giao đúng phiên bản.
Không lấy một lượt trên code cũ so với code mới rồi kết luận do quyền cao/thấp.

Bản thử owner có kế thừa Manual được chuẩn bị riêng tại
`/home/labadmin/projects/cis-cassandra-refactor-20261219-review`, dùng venv
liên kết của owner. Không có metadata Git và không đổi checkout thành viên.
Đã kiểm thử 236 test/5 subtest trên Linux và audit live chỉ đọc: 34 PASS,
16 NEEDS_REVIEW, đủ 16 ngữ cảnh Manual để so sánh. Không tạo xác nhận Manual
live thay owner và chưa chạy fault/remediation bằng phiên source mới này.
Kịch bản dùng phiên mới, không dùng plan/receipt cũ sau khi đổi source.

Bản gộp xác nhận vào audit nằm riêng tại
`/home/labadmin/projects/cis-cassandra-refactor-20261219-confirm`. Sau audit
đầu của đúng source này, người vận hành điền YAML và chạy audit kế tiếp với
--confirm-manual, không cần lệnh review riêng. Đã đạt 248 test/5 subtest Linux.
Không ghi đè bản review trước hoặc sửa biểu mẫu đang điền của owner khi chuẩn
bị source. Không tự chạy --confirm-manual trên dữ liệu live thay người rà soát.
Lượt chỉ đọc artifacts/run-confirm-validation có 34 PASS/16 NEEDS_REVIEW,
đủ 16 ngữ cảnh, không gửi xác nhận và giữ nguyên file nháp hiện tại của owner.

## SSH từ laptop

Owner trên PowerShell dùng cấu hình đã lưu ngoài repo:

```powershell
ssh -F "$env:USERPROFILE/.config/cis-lab-azure/20261213/ssh_config" ctrl-dev
```

Thành viên dùng private key tương ứng public key đã cấp, ví dụ:

```powershell
ssh -i "DUONG_DAN_PRIVATE_KEY_CUA_TV2" tv2@20.24.83.115
```

Thay đường dẫn/user theo mình. Không dùng file .pub để đăng nhập, không gửi
private key cho owner. Host ED25519 đã ghi nhận:
`SHA256:oZATtyot6U7ixkbTegybG4ZyKZahQspeWp7YU5Cud68`.
Đối chiếu khi cần, không tắt host-key verification để vượt lỗi.

TV2 được cấp ACL đọc thư mục TLS và ca.crt/probe.crt/probe.key trên cass-dev1
cho CQL client. Không có quyền ghi thư mục, không đọc node.key/node.keystore.
Đây là client probe material có sẵn, không phải khóa dịch vụ được phát chung.

## Checkpoint đã có

<a id="checkpoint"></a>

| Bộ | Trạng thái đã ghi nhận | Giới hạn |
| --- | --- | --- |
| B0-20261213T101812Z | Đủ ba node, đã thử khôi phục cả bộ | Có trước hardening/refresh và trước cấp đủ thành viên |
| B1-20261213T190720Z | Đủ ba snapshot Succeeded, lưu AFTER trước refresh | Chưa thử restore B1, không chứa bản vá hoặc danh tính cấp sau đó |

Disk gốc vẫn được giữ theo hồ sơ cũ. Không tự restore một node cũ vào cụm đang
chạy. Restore B0/B1 có thể mất user/role/quyền cấp sau snapshot, cần kế hoạch
tái cấp được owner điều phối. Quy trình thao tác nằm ở phần quản trị bên dưới.
Không gọi snapshot 'đã kiểm chứng rollback' nếu mới chụp mà chưa thử restore.

## Bằng chứng và giới hạn

- Hồ sơ cấp quyền: [TV1](../plans/onboarding-tv1-20261214/),
  [TV2](../plans/onboarding-tv2-20261214/), [TV3](../plans/onboarding-tv3-20261213/).
- Hồ sơ refresh: [platform-refresh](../plans/platform-refresh-20261214/).
- ACL TLS TV2: [tv2-tls-client-access](../plans/tv2-tls-client-access-20261215/).
- Audit read-only trước lượt dọn source này trên code tái cấu trúc: 50 bản ghi,
  34 PASS/16 NEEDS_REVIEW, cả 50 kỹ thuật PASS. Mục M chưa được tự duyệt.
- Các lượt 50 PASS của công cụ cũ là dữ liệu lịch sử, không dùng để tự chốt
  Manual của bản mới. Không sửa kết quả cũ cho giống schema mới.
- Backend mới có kiểm thử source và component, chưa apply live đủ mọi mã.
  Đợt dọn/viết lại cách trình bày không tự thay một lần nghiệm thu live mới.

Các tài liệu lịch sử và source trước dọn đã lưu trong bản dự phòng ngoài dự
án. Nhật ký hiện hành ghi vị trí bản lưu, giữ hồ sơ plan/receipt và kết quả audit
thật để truy vết. Không dùng chúng như approval mới cho code/plan đã đổi.

## Quản trị: tạo checkpoint và khôi phục

**Chỉ chủ lab chạy phần này trong lượt CHECKPOINT đã thông báo.** Trạng thái
B0/B1 ở bảng checkpoint phía trên. Các lệnh dưới dành cho lượt có kế hoạch
riêng, không chạy lại khi nhận bàn giao. Lưu hồ sơ tái cấp hoặc tạo bộ
checkpoint mới phù hợp các danh tính và phiên bản cần bảo toàn.

### 1. Xuất dữ liệu và dừng Cassandra có kiểm soát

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

### 2. PowerShell laptop: dừng VM, chụp đủ ba disk và lưu manifest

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

### 3. Khôi phục để diễn lại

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
