# Luồng kiểm thử trên hạ tầng cloud dùng chung

## Một môi trường chung gồm những gì?

Mô hình dùng **một tài khoản/subscription sở hữu tài nguyên, bốn VM**. Bản thiết
kế ban đầu dùng AWS/EC2; ngày 13/12/2026 đã tạo hạ tầng Azure tương ứng, xem
[trạng thái lab Azure](AZURE-LAB.md). Luồng kiểm thử dưới đây áp dụng cho cả hai.

| Máy | Vai trò |
| --- | --- |
| `ctrl-dev` | Máy điều khiển: chạy CLI, bộ điều phối, Ansible và xuất báo cáo |
| `cass-dev1` | Node dữ liệu Cassandra thứ nhất |
| `cass-dev2` | Node dữ liệu Cassandra thứ hai |
| `cass-int3` | Node dữ liệu Cassandra thứ ba |

Đó là **một cụm Cassandra ba node, cộng một controller**. Controller không tham
gia lưu dữ liệu và không được tính là node thứ tư của cụm Cassandra.

```mermaid
flowchart TB
    TEAM["Laptop của bốn thành viên"] -->|"Đăng nhập qua đường quản trị đã duyệt"| CTRL
    subgraph CLOUD["Tài khoản/subscription cloud — mạng private dùng chung"]
        CTRL["ctrl-dev: chạy công cụ audit"]
        CTRL -->|"SSH: bộ thu thập trên node"| N1["cass-dev1"]
        CTRL -->|"SSH"| N2["cass-dev2"]
        CTRL -->|"SSH"| N3["cass-int3"]
        N1 <-->|"Giao tiếp Cassandra"| N2
        N2 <-->|"Giao tiếp Cassandra"| N3
        N3 <-->|"Giao tiếp Cassandra"| N1
    end
```

Dùng chung subscription Azure hoặc tài khoản AWS không có nghĩa dùng chung
credential quản trị. Cấp danh tính/quyền riêng khi cần; người chỉ chạy kiểm thử
có thể chỉ cần quyền truy cập controller, không nhất thiết cần Azure Portal hoặc
AWS Console. Với AWS, xem thêm [khuyến nghị danh tính](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html).

Các node Cassandra dùng kết nối private. Security group cho 7000/9042 chỉ cho
phép nguồn phù hợp bên trong lab, không mở ra Internet. Đường quản trị từ laptop
vào controller phải được nhóm chọn và duyệt, chẳng hạn qua SSM hoặc VPN; không
tự mở cổng công khai để thay cho phương án đó. Xem
[quy tắc security group](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html).

Nếu cần nghiệm thu phần thử hai DC của nhóm, có thể dựng lab mới với hai node
thuộc DC1 và một node thuộc DC2, vẫn trong một cụm. DC là topology Cassandra cần
cấu hình đúng, không tự động xuất hiện khi đặt tên máy. Phải chuẩn bị replication
của `system_auth` và role thử trước. Thủ tục CIS 3.6 kiểm tra cấu hình
`network_authorizer`; thử truy cập giữa hai DC là phần kiểm chứng bổ sung của nhóm.

## Cả bốn người có dùng chung các máy được không?

**Có.** Sau tích hợp, mỗi người vẫn có thể chạy module mình phụ trách trên chính
ba node dùng chung và cùng đọc mã nguồn đã ghép. Không cần chia mỗi người một
node riêng; phân công theo **tiêu chí**, không chia độc quyền theo máy.

Ví dụ, kiểm tra xác thực phải nhìn cả ba node; kiểm tra TLS cũng cần nhìn các
node đó. Nếu chỉ giao TV2 một máy và TV4 một máy rồi kết luận toàn cụm, bằng
chứng sẽ thiếu.

Phần trách nhiệm cá nhân gồm: đọc hiểu collector/evaluator, đối chiếu PDF CIS và
policy, chạy kịch bản đúng/sai/lỗi, đọc kết quả và trình bày giới hạn tự động hóa.
Người phụ trách không chỉ xác nhận “code chạy được”. Phân công cụ thể nằm trong
[AGENTS.md](../AGENTS.md), không thuộc README mô tả sản phẩm.

## Mã nguồn chung và phiên làm việc riêng

* Chọn một commit tích hợp đã kiểm thử làm phiên bản nghiệm thu; ghi mã commit
  và giữ nguyên trong suốt lượt chạy. Không vừa chạy vừa đổi nhánh hoặc cập nhật
  checkout dùng để nghiệm thu.
* Mỗi thành viên dùng danh tính SSH riêng, thư mục làm việc riêng và môi trường
  Python riêng trên controller. Có thể cùng lấy mã từ một commit; không cần sửa
  chung một working tree đang chạy.
* Mỗi lần audit có thư mục kết quả mới và mã lần chạy riêng. Không ghi đè hoặc
  gom kết quả của bốn lần chạy module thành một “lần audit full”.
* Tài khoản CQL dùng thu thập phải đúng policy. Không tự tạo thêm superuser để
  tiện thử và không gửi credential qua Git hoặc chat. Các đường dẫn CA/chứng chỉ
  trong credential của collector trỏ tới tệp trên node.

## Hai cách chạy audit

**Chạy riêng module** phục vụ học mã và kiểm thử phần phụ trách. Cùng một CLI,
chỉ thêm `--modules`:

| Module | Phạm vi tiêu chí | Số bản ghi khi chọn đủ ba node |
| --- | --- | --- |
| `platform` | 1.1–1.6, 3.4 | 21 |
| `auth` | 2.1, 2.2, 3.1, 3.2 | 12 |
| `access` | 3.3, 3.5, 3.6, 3.7, 3.8 | 7 |
| `observability_tls` | 4.1, 4.2, 5.1, 5.2 | 10 |

Ví dụ trên controller, sau khi chuẩn bị cấu hình riêng theo
[INTEGRATION.md](INTEGRATION.md):

```bash
python -m cis_lab audit \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" \
  --credentials-file "$HOME/.config/cis-lab/credentials.json" \
  --become --modules auth --out artifacts/run-auth-01
```

Đổi `auth` thành module cần kiểm thử và chọn thư mục kết quả mới. Có thể dùng
`--limit cass-dev1` khi thử riêng một node, nhưng đó không phải bằng chứng đủ cho
toàn cụm. Đặc biệt, thử TLS liên node hoặc phân quyền hai DC cần đủ endpoint.

**Chạy full** để nghiệm thu hệ thống đã tích hợp: bỏ `--modules` vì mặc định CLI
gọi cả bốn module, hoặc nêu rõ cả bốn như sau:

```bash
python -m cis_lab audit \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" \
  --credentials-file "$HOME/.config/cis-lab/credentials.json" \
  --become --modules platform,auth,access,observability_tls \
  --out artifacts/run-full-01
```

Lượt full trên ba node tạo **50 bản ghi / 20 mã tiêu chí**, cùng một mã lần chạy,
kèm báo cáo HTML và dữ liệu truy vết. Chương trình điều phối các collector và
checker theo thứ tự; một lệnh không có nghĩa tất cả thao tác chạy đồng thời.

## Trình tự kiểm thử trên lab dùng chung

1. **Chốt đầu vào:** commit mã nguồn, inventory/IP, topology, policy được duyệt,
   credential và chứng chỉ. Dựng lab là bước riêng, không nằm trong lệnh audit.
2. **Kiểm tra môi trường:** SSH, sudo, dịch vụ, phiên bản và việc ba node thực sự
   tham gia cùng cụm. Preflight hiện chủ yếu kiểm tra kết nối/nền tảng; cần lưu
   thêm bằng chứng topology và trạng thái cluster.
3. **Kiểm thử riêng:** từng thành viên chạy module phụ trách, đọc code và đối
   chiếu bằng chứng. Chạy được một module không thay thế lượt full.
4. **Thử sai lệch có kiểm soát:** đặt lịch thay đổi riêng, có plan/approval khi
   nhạy cảm, ghi rõ trạng thái trước/sau. Thử một nhóm sai lệch mỗi lần để biết
   nguyên nhân; khôi phục và audit lại trước khi bàn giao cho người khác.
5. **Đóng băng thay đổi:** giữ ổn định quyền, cấu hình, topology và code trong
   thời gian nghiệm thu. Bốn người có thể cùng đọc kết quả; chỉ một lượt full
   được chọn làm kết quả nghiệm thu của trạng thái đó.
6. **Chạy full:** một người vận hành CLI, cả bốn cùng đọc báo cáo và phụ trách
   giải thích phần của mình. Không ghép JSON của các lần chạy riêng để tăng độ phủ.
7. **Rà soát Manual và ngoại lệ:** đối chiếu policy/bằng chứng, ghi phiếu nhận xét
   của con người. Nếu thiếu policy hoặc có lỗi thu thập, giữ nguyên trạng thái
   tương ứng. Sau thay đổi cần lượt audit mới.

## Làm đồng thời đến mức nào?

Nhiều audit chỉ đọc có thể cùng chạy khi code, cấu hình và quyền ổn định, nhưng
vẫn tạo tải và log mới. Nhóm nên ưu tiên chạy nối tiếp khi đang kiểm thử log,
thử lỗi hoặc đo thời gian để dễ giải thích bằng chứng.

Các thao tác đổi auth/password, cấp/thu hồi quyền, đổi interface/DC, bật/tắt
audit, chuyển TLS hoặc restart **phải được điều phối**, không chạy chồng nhau.
Một người sửa auth có thể làm checker của người khác ERROR; đó không phải bằng
chứng module kia sai. Quy tắc đăng ký lượt thay đổi và bàn giao lab được ghi
trong [AGENTS.md](../AGENTS.md).

## Manual không có nghĩa bị bỏ khỏi lượt full

Lượt full vẫn gọi các bộ kiểm tra có nhãn M và ghi dữ liệu thu được. Ví dụ, ở
3.3 chương trình tính quyền kế thừa, nhưng nhóm phải xác nhận quyền nào cần cho
vai trò công việc. Chưa có chính sách thì NEEDS_REVIEW; người rà soát không sửa
JSON để đổi thành PASS.

Xem [ma trận 20 tiêu chí](CIS-CONTROLS.md) để biết yêu cầu CIS, phần policy tăng
cường và bằng chứng người kiểm tra phải bổ sung. Các kết quả kỹ thuật và phiếu
rà soát cùng tạo nên hồ sơ trình bày của đồ án.
