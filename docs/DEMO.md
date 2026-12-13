# Kịch bản demo, checkpoint và khôi phục lab

Phạm vi: một controller và ba node Azure dùng chung, Cassandra 4.0.19, hai DC
logic. Phân công người trình bày theo module nằm trong [AGENTS.md](../AGENTS.md).
Tài liệu này hướng dẫn diễn tập; B0 đã tạo và thử restore, lượt hardening/AFTER
và thử lỗi đã có [hồ sơ thực tế](LIVE-VALIDATION-2026-12-13.md). Generic apply
chưa có backend chung; policy/Manual chưa nghiệm thu toàn bộ CIS, chưa có B1.

Lệnh thực hành tạo B0, cấp truy cập và quy trình vào lab nằm trong
[TEAM-HANDOVER.md](TEAM-HANDOVER.md). Không chạy lệnh dừng/restore trong lúc
thành viên khác đang audit hoặc thay đổi cụm.

## Có thể quay về trạng thái ban đầu không?

Có, nhưng cần chuẩn bị checkpoint **trước hardening** và kiểm chứng khôi phục
trước buổi trình bày. Lưu hai bộ nếu dung lượng/credit cho phép:

| Checkpoint | Nội dung | Dùng khi nào |
| --- | --- | --- |
| B0 — before | Cụm đang hoạt động đúng topology, chưa hardening | Diễn lại từ đầu |
| B1 — after | Cụm sau thay đổi đã duyệt và được kiểm chứng | Trở lại trạng thái tốt sau thử sai lệch |

Lab hiện dùng OS disk để chứa cả hệ điều hành, cấu hình và dữ liệu. Chụp đủ OS
disk của **cả ba node** cùng một đợt đóng băng trạng thái. Nếu sau này thêm data
disk thì phải đưa đủ các disk đó vào bộ khôi phục. Một snapshot riêng lẻ không
phải checkpoint nhất quán cho cả cụm.

Quy trình chuẩn bị B0/B1 dự kiến:

1. Lưu báo cáo, evidence, policy, inventory, commit và hash ra laptop hoặc kho
   riêng không nằm trên các disk sẽ khôi phục. Backup controller/config/khóa
   riêng bằng phương án có kiểm soát, không đưa bí mật vào Git.
2. Dừng client ghi dữ liệu và các tác vụ thay đổi lab. Ghi rõ ba node, topology,
   nguồn cấu hình và trạng thái auth/TLS của checkpoint.
3. Dừng Cassandra có kiểm soát trên cả ba node, xác nhận đã dừng rồi mới dừng/
   deallocate VM và chụp đủ các disk. Không chạy lại dịch vụ giữa lúc chụp bộ.
4. Ghi manifest snapshot IDs ↔ VM/disk IDs ↔ IP/DC/rack ↔ code/policy/config.
   Lưu thêm cấu hình Azure: snapshot disk không lưu NSG, VNet hoặc NIC.
5. Khởi động lại theo lượt vận hành đã thống nhất và xác minh sức khỏe cụm.

Azure disk snapshot là bản sao tại một thời điểm, từng disk được chụp riêng;
Microsoft khuyến nghị dừng VM khi cần trạng thái nhất quán ứng dụng. Tham khảo
[quản lý disk/snapshot](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/tutorial-manage-disks).

Để khôi phục: xuất báo cáo mới trước, dừng toàn bộ cụm, tạo managed disk từ
đúng snapshot rồi thay disk của cả ba VM theo manifest. Giữ nguyên tài nguyên
mạng/IP, kiểm tra khả năng tương thích region/Trusted Launch của disk khôi phục.
Không cho một node B0 gia nhập hai node B1 còn chạy. Sau khôi phục, xác minh
SSH, đồng hồ, ba node UN, tên cụm, DC/rack và trạng thái auth/TLS trước khi audit.
Controller phải chọn credential/CA đúng checkpoint; lỗi credential là ERROR,
không được biến thành PASS. Snapshot/disk bổ sung có chi phí lưu trữ.

**B0 đầu tiên đã tạo và thử restore cả ba node**, xem
[hồ sơ checkpoint](CHECKPOINT-B0-2026-12-13.md); B1 chưa tạo. Các thao tác dừng và
khôi phục tiếp theo là lượt thay đổi có kế hoạch riêng trên lab chung. Không chạy
cluster-configure/cluster-start để reset checkpoint đã có dữ liệu; chúng chỉ
dùng cho bootstrap lần đầu. `nodetool snapshot` riêng không thay thế bộ khôi
phục cả OS/config/certificate/credential và trạng thái cụm.

## Luồng trình bày được đề xuất

| Bước | Thao tác | Điều cần giải thích |
| --- | --- | --- |
| 1 | Show topology và kiểm tra cụm | Controller khác node; DC logic khác Azure region |
| 2 | Audit full BEFORE | 20 mã/50 bản ghi; phân biệt FAIL, ERROR, NEEDS_REVIEW |
| 3 | Show policy và kế hoạch thay đổi đã duyệt | Audit thu thập/đánh giá, apply mới thay đổi hệ thống |
| 4 | Áp dụng từng nhóm thay đổi theo phụ thuộc, audit module | Mỗi người giải thích code, bằng chứng và điều kiện kết luận phần mình |
| 5 | Audit full AFTER riêng | Xác nhận toàn cụm trên cùng policy, không ghép kết quả module |
| 6 | Tạo một sai lệch nhỏ đã duyệt | Checker phát hiện thay đổi thật, kết quả đổi đúng tiêu chí/node |
| 7 | Audit khi có sai lệch, khôi phục, audit lại | Giữ riêng ba run AFTER/DRIFT/RESTORED |

Không cần cố tình làm mọi mục BEFORE đều FAIL. Cài đặt ban đầu đã có user riêng,
dịch vụ non-root và đồng bộ giờ; đó là kết quả đúng. Lượt BEFORE đầu tiên hiện
có 13 FAIL, 28 NEEDS_REVIEW, 9 ERROR, không phải 50 lỗi giống nhau.

Module audit phục vụ trình bày theo phần, còn lượt full xác nhận tích hợp.
Thứ tự thay đổi dự kiến là platform → auth + access phối hợp → audit/log/TLS.
Các module có phụ thuộc: collector quyền và sự kiện audit cần xác thực phù hợp;
TLS cần CA/certificate và credential của probe được chuẩn bị trước. Không coi
bốn phần là bốn tác vụ apply độc lập hoặc chạy thay đổi đồng thời trên lab.

Generic `cis_lab apply` hiện chưa có backend thực thi toàn bộ. Muốn demo apply
thật phải hoàn thiện và rehearsal các script/playbook đã review, có plan và
approval đúng thay đổi; không gọi audit rồi mô tả như nó tự sửa máy.

Đạt toàn bộ chỉ được công bố khi đủ điều kiện và bằng chứng. Tám mục CIS Manual
vẫn cần căn cứ policy, người rà soát và ngoại lệ; nhãn M không tự đổi thành A.
Không sửa JSON hoặc nới policy chỉ để màn hình toàn màu xanh. Phiên bản bị khóa
cho lab cũng chưa tự chứng minh là bản cập nhật an toàn hiện tại.

## Kịch bản sai lệch và lỗi thu thập

Chọn một hoặc hai trường hợp ngắn để khán giả thấy rõ nguyên nhân → kết quả:

* **Sai lệch cấu hình thật:** thay log ROOT của một node sang OFF trong khoảng
  thử đã duyệt; kiểm tra 4.1 phải FAIL trên đúng node. Ghi lại giá trị trước,
  khôi phục đúng giá trị đó, audit lại. Không làm trong lúc cần lưu sự kiện audit
  cho một phép thử khác. Đây mới là dự kiến, chưa có lệnh tự động đổi log.
* **Lỗi thu thập:** dùng một bản inventory thử với SSH port không truy cập được
  trên một node, giữ inventory chính nguyên vẹn. Kết quả liên quan phải ERROR,
  không phải FAIL/PASS. Khôi phục đầu vào và chạy lượt riêng.
* **Manual:** trình bày căn cứ duyệt role/quyền và bằng chứng kế thừa/DC; nếu
  thiếu căn cứ thì giải thích NEEDS_REVIEW thay vì sửa nhãn kết quả.

Phân biệt rõ thử trên VM thật với fixture. Fixture dùng để kiểm tra chương trình
và có nhãn giả lập, không dùng thay bằng chứng trình diễn hệ thống thật. Không
mở cổng Cassandra public, vô hiệu xác minh TLS hoặc chạy dịch vụ root để demo.

## Terminal và màu trạng thái

| Trạng thái | Màu | Ý nghĩa |
| --- | --- | --- |
| PASS | Xanh lá | Đạt điều kiện |
| FAIL | Đỏ | Có bằng chứng không đạt |
| NEEDS_REVIEW | Vàng/nâu vàng | Cần rà soát hoặc phê duyệt |
| ERROR | Tím | Không thu thập/đánh giá đủ dữ liệu |
| NOT_IMPLEMENTED | Xanh dương | Chưa triển khai |
| NOT_APPLICABLE | Xám | Không áp dụng |

Terminal, HTML và PDF dùng cùng quy ước. Nhãn chữ vẫn giữ nguyên để đọc khi in
đen trắng; màu không thay đổi trạng thái JSON, A/M, scope hoặc exit code.

Audit mặc định in bảng từng bản ghi và tổng kết. Ví dụ trên controller:

```bash
OUT="artifacts/run-demo-$(date -u +%Y%m%dT%H%M%SZ)"
python -m cis_lab audit \
  --inventory inventories/azure.yml \
  --policy "$HOME/.config/cis-lab/policy.before.yml" \
  --become --out "$OUT" --color auto
```

Lệnh trên dành cho BEFORE chưa có login; AFTER cần thêm credentials-file riêng
đã chuẩn bị. Chạy riêng module bằng `--modules platform`, `auth`, `access` hoặc
`observability_tls`, luôn chọn thư mục kết quả mới. Audit trả mã 1/2/3 khi có
FAIL/ERROR/REVIEW; đó không có nghĩa mọi lần chạy đều bị crash.

Xem lại kết quả lưu sẵn trên terminal, không audit lại:

```bash
python -m cis_lab report --input "$OUT/results.json" --terminal --color always
```

`--color auto` chỉ bật ANSI khi stdout là terminal và không có NO_COLOR/TERM=dumb.
`--color never` tắt màu; `always` ép màu theo lựa chọn người chạy. Nếu cần JSON
cho script, dùng `audit --format json`; stdout JSON không chứa bảng hoặc ANSI.
Các tệp results/run/summary vẫn là JSON như trước.

## Chuẩn bị trước buổi demo

Chốt commit/policy, quyền vận hành và kịch bản cụ thể theo quy tắc lab chung.
Diễn tập khôi phục B0/B1, các bước apply và tình huống sai lệch trước buổi trình
bày. Các bước tải gói, tạo disk và khởi động cụm có thể lâu; chuẩn bị từ trước
hoặc trình bày đúng là kết quả đã lưu khi không thực hiện live. Không đưa số
phút, tỷ lệ hoàn thành hoặc tiêu chí chấm tự đặt vào hồ sơ nghiệm thu.
