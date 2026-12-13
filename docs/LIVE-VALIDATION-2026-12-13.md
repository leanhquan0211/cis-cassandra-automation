# Kiểm chứng BEFORE → hardening → AFTER trên ba VM thật

Ngày 13/12/2026, chủ repository/TV4 yêu cầu kiểm tra đến AFTER trước khi push và
cho phép bỏ approval riêng tại AGENTS mục 5.4 cho **lượt này**. Quyền đó được
ghi vào nhật ký; không tạo approval giả hoặc tự ghi người duyệt policy.

## Cập nhật sau khi chủ repository duyệt policy và tiêu chí

Chủ repository/TV4 đã xác nhận là người duyệt cuối cùng và chấp thuận policy,
các tiêu chí trong phiên làm việc. Lưu xác nhận thật trong
[owner acceptance](../plans/assessment-approval-20261213/approval.json), gắn SHA256
với [policy đã duyệt](../policies/approved-lab-20261213.yml). Thời điểm ghi nhận
UTC 13/12/2026 11:53:34, hạn rà soát 12/01/2027 theo đề xuất đã trình bày.
Đây là chấp thuận nội bộ lab, không phải chứng nhận độc lập hoặc chữ ký số.

Audit full mới `run-675e97a8f5594c7d9819c15262b66a25`, thư mục
`artifacts/run-approved-after-20261213T115636Z`: **41 PASS, 9 NEEDS_REVIEW,
0 FAIL, 0 ERROR**, exit 3. Theo mã tiêu chí: **17 PASS, 3 NEEDS_REVIEW**.
Không thay cấu hình VM hoặc sửa checker/status để có kết quả này.

* 1.2 và 1.4: chưa đủ hồ sơ rà soát cập nhật bảo mật Java/Cassandra; không tự
  ghi current=true vì có xác nhận chung của owner.
* 1.3: ngưỡng minimum_python_version vẫn chưa được xác định bằng căn cứ kỹ thuật;
  không lấy đúng phiên bản đang cài làm ngưỡng chỉ để PASS.
* Tám mã Manual giữ nhãn M; 16 bản ghi của chúng hiện PASS trong phạm vi điều
  kiện mà collector/evaluator kiểm chứng và xác nhận của owner được lưu riêng.
  M không đồng nghĩa bắt buộc NEEDS_REVIEW; đây vẫn không phải cam kết bao phủ
  mọi khía cạnh của thủ tục rà soát con người ngoài phạm vi công cụ.

Các kết quả dưới đây được giữ làm lịch sử trước khi duyệt. Thay đổi policy
approval giải thích việc chuyển nhiều NEEDS_REVIEW sang PASS; không gán toàn
bộ thay đổi số đếm cho hardening. Chưa push, đưa vào main hoặc tạo B1.

## Kết quả và giới hạn

Phạm vi: `cass-dev1`, `cass-dev2`, `cass-int3` thuộc `rg-cis-audit-20261213`.
Controller không phải node dữ liệu; không sửa mạng public, main hay lab khác.

| Lượt | Run ID | Kết quả |
| --- | --- | --- |
| BEFORE cùng draft target policy | `run-85af57489eb540418f28d9bc589bccda` | 13 FAIL, 28 NEEDS_REVIEW, 9 ERROR / 50 bản ghi |
| AFTER lần đầu, trước sửa collector | `run-1b68eae0595e4882a9424de85bd3fe8a` | 47 NEEDS_REVIEW, 3 ERROR tại 4.2 |
| AFTER sau sửa collector | `run-4bb57269589449b49615500e6c0891f3` | 50 NEEDS_REVIEW; không FAIL/ERROR |
| Thử ROOT OFF trên cass-dev1 | Xem thư mục DRIFT | Checker 4.1 trả FAIL; INFO → OFF → INFO trong 3,9 giây |
| Thử CA không tin cậy, không sửa server | Xem thư mục ERROR | 4.2/5.2 ERROR; không bypass xác minh |
| Full sau khôi phục lỗi thử | `run-bf8a023cffa94206abfbdba34f951348` | 50 NEEDS_REVIEW, không FAIL/ERROR; 30 đối chiếu chức năng đúng |
| Full bản mã cuối sau guard DC | `run-91aaf7737e7141d69060492d390411a5` | 50 NEEDS_REVIEW, không FAIL/ERROR; 30 đối chiếu chức năng đúng |

NEEDS_REVIEW **không có nghĩa 20 tiêu chí đã đạt**. Policy chưa có người/ngày
duyệt; ngưỡng Python và hồ sơ rà soát cập nhật còn thiếu. Java/Cassandra giữ
đúng phiên bản khóa, không tự ghi `current=true`. Các tiêu chí Manual còn cần
người phụ trách đọc bằng chứng và kết luận theo yêu cầu. Không chỉnh JSON cho
đẹp báo cáo; không tạo policy giả để đổi màu.

Kết quả trong `artifacts/run-before-hardening-20261213T112242Z` (đối chiếu tên
chính xác theo `runs.json`), `artifacts/run-after-verified-20261213T113023Z`,
`artifacts/run-drift-logging-20261213T113145Z`,
`artifacts/run-error-wrong-ca-20261213T113213Z` và
`artifacts/run-after-restored-20261213T113315Z`. Bản mã cuối có thêm
`artifacts/run-final-after-20261213T114016Z`. Bảng so sánh nằm trong
`artifacts/comparison-live-20261213`; mỗi lượt giữ JSON/HTML/PDF riêng.

## Những hành vi đã quan sát thật

* Cụm giữ ba host ID, đúng CISLab, Cassandra 4.0.19, DC1/DC2 và rack.
* `system_auth` chuyển sang NetworkTopologyStrategy DC1=2/DC2=1 và repair trước
  khi bật auth; repair lại sau tạo role. RF này là cấu hình lab ba node.
* PasswordAuthenticator, CassandraAuthorizer, CassandraRoleManager và
  CassandraNetworkAuthorizer chạy trên ba node.
* `lab_dba` được kiểm chứng đăng nhập qua TLS trên **đủ ba endpoint trước** khi
  đổi password, tắt LOGIN và SUPERUSER của `cassandra`. Login mặc định bị từ chối.
* Role/permission demo được tạo; reader chỉ SELECT, writer SELECT/MODIFY trên
  `cis_demo.items`, kế thừa qua reader_role/writer_role. Collector đọc đủ role
  và permission, không lấy salted_hash. Các grant tự sinh của lab_dba khi tạo
  tài nguyên vẫn được thu thập; tài khoản này là admin/superuser của lab.
* `app_reader`: DC1 cho phép trên hai endpoint; DC2 trả datacenter-specific denial.
* Strict TLS 1.2/mTLS, CA/SAN được xác minh; sáu hướng handshake liên node có
  chứng cứ, CQL TLS thành công và plaintext bị từ chối trên cả ba endpoint.
* BinAuditLogger ghi được sự kiện LIST ROLES có marker mới trên cả ba node;
  binary viewer kiểm chứng lại marker, không xuất toàn bộ log ứng dụng.
* Runtime ROOT INFO được trả lại sau phép thử lỗi. Không thay persistent root.

Hồ sơ có `functional-verification.json` đối chiếu quan sát kỹ thuật với cấu
hình mục tiêu nháp. Đây là kiểm chứng chức năng, **không thay thế kết quả CIS
hoặc phê duyệt policy/Manual**.

## Lỗi code tìm thấy và sửa khi chạy live

1. Collector dùng `/opt/cassandra/bin/auditlogviewer`, nhưng bản phân phối 4.0.19
   đặt công cụ tại `/opt/cassandra/tools/bin/auditlogviewer`. Sửa đường dẫn và
   kiểm tra được fresh event trên đủ ba node; thêm regression cho marker và
   trường hợp viewer lỗi.
2. Audit chỉ lưu cache thành công nên thiếu file bằng chứng của probe lỗi.
   Lưu toàn bộ observation đã được che bí mật, gồm safe error code, vào evidence.
   Phép thử CA sai xác nhận file ERROR thực sự được lưu.
3. Đọc `system_auth` baseline RF=1 với LOCAL_ONE có thể lỗi Unavailable khi
   replica nằm ở DC khác. Recipe chuẩn bị dùng ONE cho đọc baseline; collector
   sau hardening giữ consistency hiện có sau khi RF đã đủ hai DC.
4. Đã áp dụng `SuccessExitStatus=143` trên unit cả ba node, đồng bộ template;
   không bỏ qua kiểm tra MainPID/quiescence khi dừng.
5. Kiểm tra lỗi collector DC trước khi xét policy: policy chưa duyệt không
   được che lỗi SSH/CQL của 3.6 thành NEEDS_REVIEW. Có regression riêng.

Regression sau bổ sung guard DC: **236 test và 52 subtest đạt** trên WSL. Đây là
kết quả kiểm thử mã nguồn, tách biệt 50 bản ghi audit từ VM thật.

## Recipe triển khai để diễn lại

Recipe [lab_hardening.py](../bootstrap/lab_hardening.py) và
[node helper](../bootstrap/lab_hardening_node.py) là luồng riêng cho kế hoạch
lab đã chuẩn bị, **không phải backend generic `cis_lab apply`**. Chỉ người
được điều phối cấp lượt CHANGE mới thực hiện. Các lần sau tiếp tục tuân thủ
AGENTS mục 5.4; ngoại lệ lượt này không cấp quyền cho mọi thành viên.

Trước hết restore **đủ ba node B0** theo [hồ sơ checkpoint](CHECKPOINT-B0-2026-12-13.md),
kiểm tra cụm rồi chọn thư mục private **mới** ngoài repository. Recipe không
idempotent: không chạy lại activate/roles trên cụm đã hardening hoặc tự reset
khi một phase dở dang. Kiểm tra journal rồi xử lý theo checkpoint khi có lỗi.

Ví dụ trên controller, từ gốc repository, **sau khi có quyền thật cho lượt mới**:

```bash
LAB_PRIVATE="$HOME/.config/cis-lab/hardening-$(date -u +%Y%m%dT%H%M%SZ)"
# Đặt CHANGE_REF thành tham chiếu approval/lượt thay đổi đã được chủ lab duyệt.
# Việc tự đặt biến này không tạo quyền hoặc approval.
python bootstrap/lab_hardening.py prepare --execute \
  --private-dir "$LAB_PRIVATE" --authorization-reference "$CHANGE_REF"

# BEFORE: không truyền credential chưa tồn tại trong baseline.
python -m cis_lab audit --inventory inventories/azure.yml \
  --policy "$LAB_PRIVATE/policy.yml" --become \
  --out "artifacts/before-$(date -u +%Y%m%dT%H%M%SZ)"

python bootstrap/lab_hardening.py activate --execute \
  --private-dir "$LAB_PRIVATE" --authorization-reference "$CHANGE_REF"
python bootstrap/lab_hardening.py roles --execute \
  --private-dir "$LAB_PRIVATE" --authorization-reference "$CHANGE_REF"

python -m cis_lab audit --inventory inventories/azure.yml \
  --policy "$LAB_PRIVATE/policy.yml" \
  --credentials-file "$LAB_PRIVATE/credentials.json" --become \
  --out "artifacts/after-$(date -u +%Y%m%dT%H%M%SZ)"
```

Phải xem exit code/kết quả mỗi bước. Audit exit 1/2/3 biểu thị FAIL/ERROR/REVIEW,
không tự tiếp tục apply chỉ vì đã có báo cáo. Lệnh ví dụ không thay quyết định
điều phối hoặc yêu cầu phê duyệt.

Secret, CA signing key và credential nằm trong thư mục private 0700 trên
controller; file bí mật 0600. Node chỉ nhận leaf/probe key riêng của nó và CA
public certificate. Cấu hình live root:cassandra 0640 có password keystore,
không được chép vào Git hoặc artifacts. Không phát credential admin mặc định
cho cả nhóm; truy cập thành viên cần cấp và rà soát riêng.

## Trạng thái sau lượt kiểm tra

Giữ cụm ở trạng thái AFTER để xem kết quả; B0 bất biến vẫn giữ nguyên để demo
lại. **Chưa tạo B1**, chưa commit/push và chưa đưa vào main. Cần chốt policy,
bằng chứng Manual và commit bàn giao trước nghiệm thu chính thức. Controller
giữ code/credential/báo cáo; restore B0 chỉ đưa ba node về baseline cũ.
