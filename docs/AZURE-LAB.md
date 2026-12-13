# Lab Azure: hạ tầng đã tạo và lộ trình audit trước/sau CIS

## Trạng thái ngày 13/12/2026

Đã dùng phiên Azure CLI hiện tại của chủ repository, subscription **Azure for
Students**, để tạo nhóm riêng **`rg-cis-audit-20261213`**. Không thay đổi các lab
cũ trong subscription. Lúc tạo hạ tầng chưa cài Cassandra. Ở bước tiếp theo,
chủ repository đã cài và khởi động cụm; Agent kiểm tra trực tiếp sau khi sửa
verifier: đủ ba node UN, Cassandra 4.0.19, DC1 hai node và DC2 một node đúng
inventory. Đã chạy lượt BEFORE đầu tiên trên ba node, đủ 20 tiêu chí/50 bản ghi:
13 FAIL, 28 NEEDS_REVIEW, 9 ERROR. Policy chưa được phê duyệt và chưa cung cấp
tài khoản CQL; đây là quan sát ban đầu, chưa phải nghiệm thu.

Đã tạo B0 `B0-20261213T101812Z` và kiểm chứng restore đủ ba disk sang các VM cũ.
Hiện các node chạy trên disk `b0-<node>-20261213T101812Z-restorecheck`; disk gốc
được giữ lại. Ba node UN/host ID/DC/rack giữ nguyên; full BEFORE sau restore có
50 cặp control/target/status khớp ban đầu. Xem [hồ sơ B0](CHECKPOINT-B0-2026-12-13.md).
Sau đó chủ repository cho phép lượt thử đến AFTER, miễn approval riêng mục
5.4 cho lượt này. Đã triển khai auth/audit/strict TLS, role demo và kiểm tra
full AFTER. Lượt cuối 50 NEEDS_REVIEW, không FAIL/ERROR; policy chưa được duyệt,
không gọi là CIS đạt toàn bộ. Xem [hồ sơ live](LIVE-VALIDATION-2026-12-13.md).
B0 giữ nguyên, hiện node vẫn dùng các disk restorecheck đã có thay đổi hardening;
không dùng disk đang chạy thay snapshot B0 bất biến. Chưa có B1.

Owner sau đó đã duyệt policy và các tiêu chí; audit full mới
`run-675e97a8f5594c7d9819c15262b66a25` đạt 41 PASS, 9 NEEDS_REVIEW, không
FAIL/ERROR. Ba mã còn chờ là 1.2/1.3/1.4; không đổi cấu hình VM cho lượt này.
Policy và receipt xác nhận có trong [hồ sơ live](LIVE-VALIDATION-2026-12-13.md).

| Máy | Khu vực | Cấu hình | Hệ điều hành | IP private |
| --- | --- | --- | --- | --- |
| `ctrl-dev` | East Asia | Standard_B2als_v2, 2 vCPU / 4 GiB | Ubuntu 26.04 | `192.168.57.10` |
| `cass-dev1` | Japan West | Standard_B2als_v2, 2 vCPU / 4 GiB | Ubuntu 22.04 | `192.168.56.11` |
| `cass-dev2` | Japan West | Standard_B2als_v2, 2 vCPU / 4 GiB | Ubuntu 22.04 | `192.168.56.12` |
| `cass-int3` | Japan West | Standard_B2als_v2, 2 vCPU / 4 GiB | Ubuntu 22.04 | `192.168.56.13` |

Mỗi VM có đĩa hệ điều hành Standard SSD 32 GiB, Trusted Launch và SSH bằng khóa.
Python quan sát qua Run Command: controller **3.14.4**, ba node **3.10.12**.
Đây là phiên bản hiện có của image, chưa phải kết luận các mục cập nhật CIS đạt.

## Vì sao dùng hai khu vực?

Subscription giới hạn **6 vCPU mỗi khu vực**. Southeast Asia và Japan East đã
dùng hết quota này; East Asia đã dùng 2/6, Japan West và Indonesia Central còn
0/6 tại thời điểm kiểm tra. SKU 1 vCPU dòng B cũ báo
`NotAvailableForSubscription`; B2als_v2 2 vCPU/4 GiB được phép.

Bốn VM cần 8 vCPU nên không đặt đủ vào một vùng theo quota hiện có. Ba node
Cassandra được giữ cùng Japan West, dùng 6 vCPU. Controller đặt ở East Asia,
dùng thêm 2 vCPU tại vùng đó. Hai VNet mới được nối peering hai chiều; trạng thái
đã kiểm tra là `Connected`.

```text
East Asia:  vnet-cis-controller, 192.168.57.0/24
              ctrl-dev .10
                    │
              VNet peering private
                    │
Japan West: vnet-cis-cassandra, 192.168.56.0/24
              cass-dev1 .11 — cass-dev2 .12 — cass-int3 .13
```

Region Azure không tự quyết định datacenter Cassandra. DC1/DC2 của lab sẽ được
cấu hình khi dựng cụm mới ở bước sau; không đổi DC của node đã có dữ liệu.

## Kết quả kiểm tra hạ tầng thật

* ARM deployment: `Succeeded`; đủ bốn VM đã cấp thành công.
* Hai chiều VNet peering: kết nối private đã hoạt động.
* Chạy lệnh đọc qua Azure Run Command trên từng VM, thử TCP 22 và đọc banner SSH
  của ba máy còn lại: **12/12 hướng kết nối private thành công**.
* Đây là kiểm chứng đường mạng/TCP, **chưa phải đăng nhập SSH thành công bằng
  tài khoản của thành viên**, chưa kiểm chứng Cassandra hoặc TLS.
* Ban đầu NSG chỉ cho phép cổng 22 từ các dải private của lab; 7000 giữa các
  node; 9042 trong các dải private liên quan. Ngoại lệ SSH cho laptop được duyệt
  riêng sau đó, xem mục dưới. Có quy tắc từ chối luồng vào còn lại.

Public IP Standard được gắn ban đầu cho đường ra Internet tường minh để VM tải
gói và phần mềm. Chủ repository sau đó duyệt ngoại lệ SSH vào riêng controller
từ IP laptop `/32`; cổng 7000/9042 vẫn không mở từ Internet, ba node không mở
SSH public. Chưa tạo NAT Gateway/Bastion trả phí hoặc VPN quản trị.

Tệp parameters, plan, bằng chứng hạ tầng và khóa quản trị ban đầu được lưu riêng
tại `%USERPROFILE%/.config/cis-lab-azure/20261213/` trên máy chủ repository.
Private key không được đưa vào Git hoặc phát chung cho các thành viên. Thông tin
này không thay thế khóa riêng và tài khoản SSH riêng của mỗi thành viên.

## SSH từ laptop vào controller

Ngày 13/12/2026, chủ repository/TV4 xác nhận cho phép ngoại lệ tại
[AGENTS.md](../AGENTS.md): rule `AllowOwnerSSH`, priority 150, trên
`nsg-cis-controller` chỉ cho TCP 22 từ một IPv4 public `/32` vào
`192.168.57.10/32`. Không tự thêm IP thành viên khác hoặc mở rộng CIDR.
Public IP controller hiện là `20.24.83.115`.

Sau khi người dùng tắt WARP, đã cập nhật nguồn thành `42.119.191.176/32`
và đăng nhập SSH từ laptop thành công: hostname `ctrl-dev`, user `labadmin`,
Python `3.14.4`, exit code 0. Hai dịch vụ kiểm tra IP vẫn trả về khác nhau;
nguồn trên được xác nhận bằng chính lượt SSH thành công. Đây là kiểm chứng
truy cập controller, chưa phải SSH controller → node hoặc audit Cassandra.

Host key ED25519 của controller được lấy qua Azure Run Command và lưu riêng
tại `%USERPROFILE%/.config/cis-lab-azure/20261213/known_hosts`. Fingerprint:
`SHA256:oZATtyot6U7ixkbTegybG4ZyKZahQspeWp7YU5Cud68`.

Đã lưu cấu hình SSH riêng ngoài Git. Trên laptop chủ repository, dùng PowerShell:

```powershell
ssh -F "$env:USERPROFILE/.config/cis-lab-azure/20261213/ssh_config" ctrl-dev
```

Nếu bật VPN/proxy như Cloudflare WARP, IP public có thể khác theo đích kết nối.
IP trả về từ một trang kiểm tra IP chưa chắc là nguồn của luồng SSH tới Azure.
Không mở rộng rule để thử vượt lỗi này. Tạm ngắt VPN theo quyết định của người
dùng, xác định lại IP và cập nhật nguồn của chính rule hiện có, rồi kiểm tra
SSH với host key đã xác minh. Không tắt VPN trên máy người dùng tự động.

Bằng chứng thay đổi NSG và phép thử SSH lưu ngoài Git cùng thư mục cấu hình
cá nhân. Việc thêm rule thành công chưa chứng minh đăng nhập SSH thành công.
Muốn hoàn tác ngoại lệ, xóa riêng rule `AllowOwnerSSH`; giữ các rule private.

## Chi phí và dừng máy

Giá Linux compute niêm yết được tra lúc lập kế hoạch: B2als_v2 Japan West
**0,049 USD/giờ/máy**, East Asia **0,0526 USD/giờ/máy**. Tổng compute bốn máy là
**0,1996 USD/giờ**, khoảng **4,79 USD/ngày** nếu chạy liên tục, chưa tính ưu đãi.
Còn phí đĩa, bốn public IPv4 và lưu lượng peering liên vùng. Đây không phải hóa
đơn tổng hoặc cam kết số dư credit; cần theo dõi Cost Management của subscription.

Đóng Azure Portal không dừng máy. Khi nhóm nghỉ, dừng/deallocate các VM và xác
nhận `Stopped (deallocated)` để ngừng compute; disk/IP có thể tiếp tục tính phí.
Không cấu hình lịch dừng tự động trong đợt này.

Ví dụ deallocate một VM của lab khi người vận hành chủ động muốn dừng:

```powershell
az vm deallocate --resource-group rg-cis-audit-20261213 --name cass-dev1
```

## Các bước tiếp theo đến audit trước và sau

### 1. Chuẩn bị quyền truy cập và controller

* Mỗi thành viên tạo khóa riêng và cung cấp public key; tạo tài khoản Linux,
  thư mục và quyền phù hợp trên controller.
* Chủ repository dùng ngoại lệ SSH `/32` đã duyệt ở trên; các thành viên khác
  cần được cấp đường truy cập riêng. Không mở SSH cho mọi nguồn.
* Đưa đúng commit tích hợp lên controller; tạo venv, cài các requirements và
  Ansible 2.21.5. Lưu cấu hình vận hành và bí mật ngoài Git.
* Tạo khóa controller → node, giữ private key trên controller; cài public key
  trên các node, xác minh host key. Khóa này khác khóa SSH cá nhân của thành viên.

### 2. Cài nền tảng và dựng cụm ban đầu

Hướng dẫn lệnh cụ thể: [Dựng cụm trước audit BEFORE](CLUSTER-BOOTSTRAP.md).
Inventory chung mới là [azure.yml](../inventories/azure.yml); mẫu dev được giữ
nguyên. Chủ repository báo đã hoàn thành các lệnh cài nền tảng/runtime trước
khi bổ sung playbook cụm; Agent chưa xác minh trực tiếp kết quả cài đặt đó.

* Cài Temurin 8u472-b08 và Cassandra 4.0.19 từ nguồn/checksum đã khóa, dựng unit
  và đường dẫn thống nhất. Cài venv collector Python 3.10 trên từng node.
* Cấu hình địa chỉ private, seed và snitch/DC cho **cụm mới**, kiểm chứng đủ ba
  node hoạt động. Controller không cài thành node dữ liệu thứ tư.
* Giữ bộ cấu hình ban đầu để audit: chưa thực hiện các thay đổi auth/quyền,
  audit logging và TLS thuộc kế hoạch hardening. Các cổng vẫn chỉ nội bộ.

Cài nền tảng cần thiết đã có thể tạo user riêng, chạy dịch vụ non-root hoặc bật
logging mặc định. Vì vậy “trước áp dụng CIS” không có nghĩa cố tình làm cả 20 mục
FAIL hoặc đưa dịch vụ ra Internet. Ghi lại chính xác trạng thái ban đầu.

### 3. Audit trước thay đổi

* Chốt code, inventory, policy dùng đối chiếu và trạng thái lab.
* Chạy preflight, rồi audit full với thư mục mới, ví dụ `artifacts/run-before-*`.
* Giữ kết quả và bằng chứng gốc. Cấu hình chưa an toàn có thể FAIL; thiếu quyết
  định policy cần NEEDS_REVIEW; không thu thập được hoặc thiếu điều kiện kỹ thuật
  cần ERROR. Ví dụ collector role hiện cần auth/authorizer phù hợp; không bật
  auth trước chỉ để che các lỗi phụ thuộc trong báo cáo ban đầu.

### 4. Lập kế hoạch và phê duyệt thay đổi

* Xem các phát hiện, xác định thay đổi, node chịu tác động, thứ tự và cách khôi phục.
* Duyệt policy với người có trách nhiệm; duyệt đúng plan/approval cho password,
  quyền và TLS. Không tự tạo approval thật bằng dữ liệu giả lập.
* Generic apply hiện chưa có backend chung. Dùng bộ thực thi đã hỗ trợ đúng phạm
  vi hoặc thao tác/Ansible được review theo kế hoạch; không coi lệnh apply chung
  hiện tại là đã tự động sửa được toàn bộ 20 tiêu chí.

### 5. Áp dụng và kiểm chứng sau thay đổi

* Thực hiện từng nhóm thay đổi đã duyệt, điều phối để người khác không sửa lab
  cùng lúc. Kiểm tra dịch vụ sau từng bước và giữ kết nối quản trị thay thế.
* Kiểm chứng quyền, sự kiện audit, CA/hostname, TLS liên node/client và trường
  hợp từ chối cần thiết; không chỉ đọc YAML.

### 6. Audit sau thay đổi và so sánh

* Chạy full vào thư mục riêng, ví dụ `artifacts/run-after-*`, với cùng phiên bản
  công cụ, phạm vi và policy đối chiếu để so sánh công bằng. Nếu policy buộc phải
  thay đổi, ghi rõ thay đổi đó thay vì quy mọi chênh lệch cho cấu hình.
* So sánh theo mã CIS và node/cụm, giữ hai mã lần chạy riêng; không gộp thành một
  lần audit. Ghi mục đã sửa, chưa sửa, lỗi thu thập, phần Manual và ngoại lệ.
* Mỗi thành viên rà soát và trình bày phần phụ trách. Chỉ sau nghiệm thu mới
  review việc đưa nhánh tích hợp vào main.

Ma trận yêu cầu: [CIS-CONTROLS.md](CIS-CONTROLS.md).
Lệnh audit và đầu vào: [INTEGRATION.md](INTEGRATION.md).
