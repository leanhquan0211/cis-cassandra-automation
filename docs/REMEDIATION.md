# Remediation cho 20 tiêu chí

Backend dành cho lab Ubuntu 22.04, Cassandra 4.0 và Java 8. Có backend không
có nghĩa tự quyết định quyền, mật khẩu, chứng chỉ hoặc phiên bản. Các giá trị
đó phải được cung cấp và nằm trong kế hoạch được người vận hành duyệt.
Nhãn A/M của CIS giữ nguyên, không quyết định việc sửa tay hay tự động.

## 1. Backend thực hiện gì

[Demo remediation](../demos/remediation.py) chuyển lệnh tới
[commands](../cis_lab/commands.py). [Planning](../cis_lab/planning.py) gọi plan
trong remediation.py của từng mã. [Executor](../cis_lab/executor.py) kiểm nguồn,
chữ ký và trạng thái máy. [Runtime](../cis_lab/remediation_runtime.py) gọi
prepare của mã tương ứng rồi thực hiện các thao tác đã liệt kê.

| Mã | Thao tác hiện thực | Đầu vào cần thiết |
| --- | --- | --- |
| 1.1 | Tạo user/group dịch vụ và quan hệ nhóm | UID/GID chưa dùng nếu user/group chưa tồn tại |
| 1.2 | Kiểm SHA256, cài Java 8 cạnh bản cũ, đổi runtime và kiểm JVM thật | Hồ sơ phiên bản, URL/SHA256 artifact |
| 1.3 | Sao lưu gói cũ, nâng đúng revision Ubuntu Python 3.10, kiểm package/runtime | python_security và nguồn APT có đúng phiên bản gói |
| 1.4 | Drain, stop, backup data/config có ACL/xattr, thay binary, start, upgradesstables, kiểm log/cụm | Artifact Cassandra 4.0 đã duyệt và đủ đĩa backup |
| 1.5 | User dịch vụ, bỏ nhóm/sudo thừa, drop-in systemd, owner data/log | Danh tính dịch vụ, UID/GID, sudoers_files nếu có |
| 1.6 | Cài/bật Chrony hoặc timesyncd, sửa nguồn giờ được chỉ định, xác minh đồng bộ | time_service, tùy chọn servers và kết nối nguồn giờ |
| 2.1 | Ghép PasswordAuthenticator theo namespace, restart/kiểm | Credential quản trị hợp lệ sau bật auth |
| 2.2 | Ghép CassandraAuthorizer, restart/kiểm | Credential và runtime CQL |
| 3.1 | Tạo quản trị thay thế nếu thiếu, kiểm mọi endpoint, rồi bỏ superuser mặc định/ngoài duyệt | replacement_admin, password_secret và danh sách duyệt |
| 3.2 | Đổi password cassandra bằng quản trị thay thế, kiểm password mới | administrator và các secret reference |
| 3.3 | Xử lý nhiều grant, membership, LOGIN/SUPERUSER và role không cần | Policy đầy đủ, closed_world_permissions=true |
| 3.4 | Backend danh tính/quyền dịch vụ của 1.5 | Danh tính dịch vụ và sudoers được duyệt |
| 3.5 | Đặt listen IP được duyệt, bỏ listen_interface xung đột | IP đúng của node trong inventory/policy |
| 3.6 | Ghép CassandraNetworkAuthorizer, restart/kiểm | 2.1 đã đạt trước đó |
| 3.7 | Thu hồi membership/LOGIN không cần | Policy đã duyệt, role lạ xử lý bằng 3.3 trước |
| 3.8 | Bỏ superuser ngoài nhu cầu, giữ quản trị hợp lệ | Danh sách được duyệt, không chạm quyền thành viên |
| 4.1 | Sửa logger OFF trong Logback/runtime, restart | Evidence mức logging |
| 4.2 | Chỉ bật audit_logging_options.enabled, restart | Evidence cờ audit |
| 5.1 | Tạo JKS từ PEM, rolling ba pha, kiểm TLS handshake | PEM cert/key/CA có SHA256 theo node, store password, full inventory |
| 5.2 | Tạo store, enabled=true/optional=false, kiểm CQL TLS | PEM hợp lệ và credentials đã có TLS cho trạng thái sau sửa |

## 2. Private remediation inputs

JSON nằm ngoài Git, thuộc người chạy và quyền 0600. Không đặt bí mật trong
policy đã commit hoặc trên command line. Contract tại
[remediation-inputs.json](../schemas/remediation-inputs.json).

Cấu trúc gồm schema_version=1.0, controls chứa tùy chọn chung theo mã, nodes
chứa tùy chọn riêng từng node và secrets chứa giá trị bí mật được tham chiếu
bằng tên. Tùy chọn node ghi đè tùy chọn chung. Không nhận shell/CQL tùy ý.

Ví dụ cấu trúc để tự điền bên ngoài dự án. Giá trị null và placeholder phải
được thay bằng đầu vào thật trước khi sử dụng:

```json
{
  "schema_version": "1.0",
  "controls": {
    "1.1": {"uid": 998, "gid": 998},
    "1.2": {"artifact": {"url": "https://nguon-da-duyet/temurin8.tar.gz", "sha256": "SHA256_THAT"}},
    "3.1": {"replacement_admin": "lab_dba", "password_secret": "replacement_admin"},
    "3.2": {"administrator": "lab_dba", "administrator_password_secret": "replacement_admin", "password_secret": "vendor_new"}
  },
  "nodes": {
    "cass-dev1": {"controls": {
      "5.1": {
        "certificate": {"path": "/duong/dan/tren/node/node.crt", "sha256": "SHA256_THAT"},
        "private_key": {"path": "/duong/dan/tren/node/node.key", "sha256": "SHA256_THAT"},
        "ca_certificate": {"path": "/duong/dan/tren/node/ca.crt", "sha256": "SHA256_THAT"},
        "store_password_secret": "tls_store"
      }
    }}
  },
  "secrets": {"replacement_admin": null, "vendor_new": null, "tls_store": null}
}
```

UID/GID phải khớp tài khoản hiện có hoặc chưa được dùng. Với 1.5/3.4, khai báo
sudoers_files chứa đúng entry của tài khoản dịch vụ. Không xóa file hoặc quyền
user khác. Alias/rule phức tạp không được đoán, postcondition chưa đạt sẽ không
báo thành công.

Với 1.6 có thể cung cấp servers là danh sách IP/hostname nguồn giờ được duyệt.
Chrony giữ tùy chọn khác và thay các dòng nguồn giờ, timesyncd dùng drop-in
riêng. Không chỉnh trực tiếp đồng hồ để làm kết quả trông đạt.

Artifact phải có HTTPS URL và SHA256 đối chiếu nguồn phát hành. Không nâng
sang Java 11/17, Cassandra 5.x, đổi hệ điều hành hoặc hạ Cassandra. Python dùng
bản vá distro đã duyệt, không thay symlink Python hệ thống tùy ý.

TLS cần PEM được cấp phù hợp môi trường. Backend tạo keystore/truststore,
kiểm chữ ký, hạn dùng, SAN/IP, key khớp và giữ trust cũ. Không tự phát hành CA
mới khiến nhóm mất kết nối, không tắt xác minh SSL. Đường dẫn PEM thuộc node,
JSON inputs thuộc controller. Với 5.2, chuẩn bị ca_file và cert_file/key_file
nếu cần trong credentials trước apply để cùng credential dùng được sau TLS.

## 3. Plan và apply

INV, POLICY, CREDS dùng như [hướng dẫn nhanh](QUICKSTART.md).
REMEDIATION_INPUTS là file riêng đã điền và chmod 600.

Nếu mới làm lần đầu, chạy ví dụ logging/audit ở [QUICKSTART mục 7](QUICKSTART.md#7-tạo-fault-rồi-remediation-và-audit-lại)
trước để hiểu cách lập plan và apply. Ví dụ dưới dành cho giai đoạn auth:
2.1/2.2, không phải lệnh sửa toàn bộ 20 mã.

| Tên biến/tham số | Hiểu đơn giản |
| --- | --- |
| OUT | Thư mục của lượt audit vừa phát hiện điều kiện cần sửa. Gán bằng đường dẫn thật, ví dụ dùng OUT="$DRIFT" nếu đã chạy DRIFT trong hướng dẫn nhanh |
| REMEDIATION_INPUTS | Đường dẫn file JSON riêng chứa giá trị cần cho việc sửa, như quản trị thay thế hoặc chứng chỉ. Đây là dữ liệu bạn chuẩn bị ở mục 2, không phải results.json do audit xuất ra |
| `--input "$OUT"` | Đọc kết quả và bằng chứng từ thư mục audit đó để lập phương án |
| `--controls 2.1,2.2` | Chỉ lập cách sửa cho hai mã xác thực/phân quyền. Đổi danh sách này khi thực hiện giai đoạn khác |
| `--remediation-inputs "$REMEDIATION_INPUTS"` | Đưa dữ liệu sửa riêng cho chương trình. Khi apply phải dùng cùng bộ dữ liệu đã dùng để lập plan |
| `--credentials-file "$CREDS"` | Thông tin để đăng nhập Cassandra hiện tại, khác dữ liệu sửa nói trên |
| `--out "$OUT/auth-plan.json"` | Nơi ghi kế hoạch sửa auth, chưa thay cấu hình node |

Đường dẫn file inputs do người vận hành chọn ngoài Git. Phải chuẩn bị file
thật theo mục 2 và đặt biến trỏ tới nó trước khi chạy. Không copy ví dụ JSON
còn null rồi cho rằng đã đủ dữ liệu.

```bash
python -m demos.remediation plan --input "$OUT" --controls 2.1,2.2 \
  --credentials-file "$CREDS" --become \
  --remediation-inputs "$REMEDIATION_INPUTS" --out "$OUT/auth-plan.json"
```

Plan có blocked không được apply. CLI trả mã 3 khi thiếu đầu vào/quyết định.
Chọn giai đoạn sẵn sàng và đọc kế hoạch. ERROR thu thập không làm căn cứ sửa.
NEEDS_REVIEW kỹ thuật chỉ có thể lập phương án khi đã đủ căn cứ môi trường.
Manual kỹ thuật PASS đang chờ review không tạo action sửa cấu hình.

Thao tác nhạy cảm cần approval ký tin cậy. Tạo form, người duyệt đọc plan,
điền danh tính/thời hạn/lý do, test_only=false và ký bằng khóa được tin cậy:

```bash
python -m demos.remediation approval-template --plan "$OUT/auth-plan.json" \
  --out "$HOME/.config/cis-lab/change-approval.json"
# Người duyệt điền form rồi ký bằng khóa của chính mình.
ssh-keygen -Y sign -f "$HOME/.ssh/reviewer_signing_key" \
  -n cis-cassandra-change-v2 "$HOME/.config/cis-lab/change-approval.json"
python -m demos.remediation apply --plan "$OUT/auth-plan.json" \
  --credentials-file "$CREDS" --become --remediation-inputs "$REMEDIATION_INPUTS" \
  --approval "$HOME/.config/cis-lab/change-approval.json" \
  --signature "$HOME/.config/cis-lab/change-approval.json.sig" \
  --allowed-signers "$HOME/.config/cis-lab/allowed_signers" \
  --out "$OUT/auth-receipt.json"
```

Đọc các bước trên theo thứ tự:

1. approval-template đọc đúng plan và tạo **mẫu xác nhận chưa được duyệt**.
   Mở file này để người có thẩm quyền điền theo yêu cầu ở trên.
2. ssh-keygen -Y sign dùng private key ký của chính người duyệt để ký file
   vừa điền. -f chọn khóa, -n chọn tên dành riêng cho chữ ký thay đổi của dự
   án. Kết quả chữ ký nằm ở file có thêm đuôi .sig.
3. apply đọc plan, dữ liệu sửa, xác nhận và chữ ký. Chỉ khi kiểm hợp lệ nó
   mới thay cấu hình hoặc quyền theo đúng kế hoạch.

| Tham số apply | Chọn gì? |
| --- | --- |
| `--plan` | File kế hoạch cần thực hiện, không phải thư mục audit |
| `--approval` | File xác nhận thay đổi do người duyệt đã điền |
| `--signature` | File chữ ký của chính file approval đó |
| `--allowed-signers` | File danh tính/khóa công khai được tin cậy để kiểm chữ ký, không phải khóa riêng |
| `--out` | File receipt ghi quá trình thực thi. Không phải báo cáo kết luận CIS |

Không dùng file xác nhận Manual thay cho approval thay đổi. Manual trả lời
"bằng chứng đánh giá này có đạt không", còn approval trả lời "có cho phép
thực hiện các thay đổi trong kế hoạch này không". Apply xong vẫn cần audit
mới để biết hệ thống đã đạt yêu cầu chưa.

Trust file do người có thẩm quyền quản lý. Form chưa điền không phải approval.
Agent không ký/duyệt nhân danh người dùng. Logging/audit đơn thuần vẫn có thể
dùng xác nhận token hash trên terminal.

Khi chuyển khỏi credential cassandra tại 3.1/3.2, thêm --next-credentials-file
trỏ tới JSON mới ngoài repository. Candidate được lưu riêng quyền 0600 trước
thay đổi, không ghi đè credential cũ. Chỉ dùng sau khi kiểm receipt/trạng thái.
Role thành viên có sẵn không bị đặt lại password hoặc thu hồi quyền.

## 4. Giai đoạn phụ thuộc

Cụm phải được dựng topology và chạy ổn định trước audit. Không phải mọi mã
đều FAIL từ đầu. Có thể làm 2.1/2.2 trước, audit lại để thu dữ liệu CQL, rồi
làm lần lượt 3.1, 3.2 và cleanup 3.3/3.7/3.8 nếu có phát hiện. Thay đổi role
cấp cụm chỉ chạy một lần rồi audit lại đủ endpoint, không lặp ALTER/DROP ba
lần chỉ vì báo cáo có ba dòng node.

Khi auth còn tắt và bảng system_auth chưa tồn tại, engine xác minh sự vắng mặt
qua system_schema, không giả lập một inventory role đã thu thập. Trong bước
bật auth chỉ cho phép Cassandra khởi tạo role mặc định của chính nó, các thay
đổi role/host/quyền thành viên khác vẫn bị chặn. Sau đó phải audit mới trước
giai đoạn quản trị thay thế và cleanup.

Mỗi kế hoạch CQL là một giai đoạn riêng. Phiên bản/TLS cũng có thể cần giai
đoạn riêng theo tương thích. Audit lại sau mỗi giai đoạn và kiểm postcondition.
Kế hoạch remediation có hiệu lực tối đa một giờ, audit đầu vào phải còn mới.

5.1 chỉ nhận full inventory và cụm ban đầu thống nhất internode_encryption=none.
Rolling accept (none/optional=true và store hợp lệ trên mọi node), rồi encrypt
(all/optional=true), cuối cùng enforce (all/optional=false). Xong đủ node một
pha mới sang pha tiếp. Không dùng pha accept để hạ bảo mật cụm đã mã hóa.
TLS hỗn hợp cần một kế hoạch migration riêng. Không gộp 5.1 với thay đổi khác.

## 5. Journal và khôi phục

Journal ở /var/lib/cis-lab/remediation-transactions, quyền root riêng, có backup
cấu hình nên không in thô hoặc chép vào Git. Receipt giữ transaction ID từ
trước khi gửi thao tác, kể cả khi SSH đứt. Giữ user/SSH/sudo, quyền hiệu lực
CQL và các file TLS/ACL cũ. Store mới không ghi đè key/cert đang cấp cho nhóm.

Đọc trạng thái journal đã lọc bí mật khi apply bị gián đoạn:

```bash
python -m demos.remediation status --plan "$OUT/auth-plan.json" \
  --receipt "$OUT/auth-receipt.json" --credentials-file "$CREDS" --become
```

Lệnh chỉ đọc phase/sự kiện, không xuất nội dung backup. Không chạy lại một
plan lỗi giữa chừng để đoán kết quả. Kiểm trạng thái, audit lại và lập kế hoạch
mới. Sau khi bắt đầu upgradesstables, không tự đổi về binary cũ, cần phục hồi
dữ liệu phối hợp theo backup/checkpoint.

Rollback file chỉ khôi phục đúng file do transaction sở hữu và từ chối drift
ngoài kế hoạch. CQL, APT và SSTable có thể không đảo ngược an toàn. Nếu lỗi
giữa chừng, journal ghi rõ cần rà soát/phục hồi, không giả báo đã rollback hết.
Nâng Cassandra giữ backup data/config và runtime cũ. Chuẩn bị checkpoint và
lịch thay đổi theo AGENTS, không tự xóa bản cũ hoặc dữ liệu.

Apply không tạo review Manual và không sửa JSON cũ thành PASS. Sau apply phải
audit mới rồi người có trách nhiệm xác nhận checklist của chính lượt đó.

## 6. Nguồn kỹ thuật

Yêu cầu CIS tại [controls](../controls/README.md). Cú pháp theo
[Apache Cassandra 4.0 Security](https://cassandra.apache.org/doc/4.0/cassandra/cql/security.html),
TLS theo [Cassandra 4.0 configuration](https://cassandra.apache.org/doc/4.0/cassandra/configuration/cass_yaml_file.html).
Keytool nhận password qua môi trường theo
[Java 8 keytool](https://docs.oracle.com/javase/8/docs/technotes/tools/windows/keytool.html),
không qua command-line. Backend dùng ALTER ROLE có kiểm soát, không UPDATE
trực tiếp bảng system_auth để sửa cờ superuser.

## 7. Phạm vi đã kiểm chứng

- Bản có bổ sung fault CQL 3.1/3.3: 199 kiểm thử mã nguồn và 5 subtest trên
  Linux đạt, gồm plan/prepare cho 20 mã,
  thao tác YAML/Logback trong sandbox, chữ ký, input thay đổi, giữ quyền thành
  viên, CQL theo mô hình ba endpoint, package/artifact và thứ tự pha TLS.
- Component tạo keystore/truststore được chạy bằng Java 8 và OpenSSL thật trên
  node, với PEM thử nghiệm trong thư mục tạm. Tạo/mở JKS thành công, xác minh
  CA/IP và từ chối hostname sai. Không đổi TLS đang chạy.
- Trước đợt dọn source, bản tái cấu trúc đã audit chỉ đọc trên Azure đủ 20 mã/50 bản ghi: 34 PASS,
  16 NEEDS_REVIEW, không FAIL/ERROR. Engine inspection đọc được danh tính và
  quyền cần bảo toàn trên cả ba node. Plan không tạo action khi chỉ còn Manual
  kỹ thuật PASS đang chờ review.

Chưa chạy đủ các thao tác mutating trên cụm Azure dùng chung. Kiểm thử mô hình
không thay thế nghiệm thu live cho đổi quyền/password, nâng package/SSTable hay
rollout TLS toàn cụm. Cần checkpoint, đầu vào thật và lượt CHANGE/approval phù
hợp khi nghiệm thu những thay đổi đó. Không suy diễn kết quả audit hiện tại
là bằng chứng đã áp dụng mọi backend.

## 8. Fault và chu trình demo

Chuẩn bị INV/POLICY/CREDS và audit baseline OUT theo [QUICKSTART](QUICKSTART.md).
Phần này là lượt logging/audit trong CHANGE: 4.1 ROOT OFF và 4.2 audit
enabled=false. Lượt CQL 3.1/3.3 nằm ở mục 10 và phải chạy riêng. Những tiêu chí khác vẫn audit, chỉ bỏ qua tạo sai lệch.
Không hạ phiên bản, tắt auth/TLS, đổi DC hoặc
thu hồi quyền thành viên để quay demo.

```bash
python -m demos.remediation fault-plan --input "$OUT" \
  --controls 4.1,4.2 --targets cass-dev1 --credentials-file "$CREDS" \
  --become --ttl 900 --out "$OUT/fault-plan.json"
python -m demos.remediation apply --plan "$OUT/fault-plan.json" \
  --credentials-file "$CREDS" --become --out "$OUT/fault-receipt.json"
```

Đây là biến đổi file/runtime thật, không phải giả kết quả. Đọc kế hoạch và
xác nhận đúng lượt CHANGE. Node dùng lock, snapshot riêng, hash trước/sau và
TTL watchdog. Các file tài khoản, SSH, sudo, chứng chỉ/ACL TLS và danh tính CQL
được kiểm tra để giữ nguyên. Nếu thay đổi không liên quan xuất hiện thì chặn
ghi đè và cần người vận hành xử lý.

Sau fault, **thu lượt audit mới** để phát hiện lỗi rồi mới lập kế hoạch sửa.
Không lấy run baseline đang PASS làm đầu vào của kế hoạch khắc phục:

```bash
FAULT_OUT="$(mktemp -d "$PWD/artifacts/run-fault-XXXXXX")"
python -m demos.audit --all --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$FAULT_OUT"

python -m demos.remediation plan --input "$FAULT_OUT/remediation-input.json" \
  --controls 4.1,4.2 --targets cass-dev1 --credentials-file "$CREDS" \
  --become --out "$FAULT_OUT/repair-plan.json"
python -m demos.remediation apply --plan "$FAULT_OUT/repair-plan.json" \
  --credentials-file "$CREDS" --become --out "$FAULT_OUT/repair-receipt.json"

AFTER_OUT="$(mktemp -d "$PWD/artifacts/run-after-XXXXXX")"
python -m demos.audit --all --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$AFTER_OUT"
```

Một apply sửa cả hai action trong plan đã duyệt. Có thể chọn chỉ một mã khi
muốn sửa từng lỗi. Mỗi apply không tự chạy full audit và không tự duyệt Manual.
Lệnh audit có thể trả mã thoát 1 hoặc 3 đúng với kết quả, không coi đó là crash.
Trong script tự điều phối phải xử lý mã này, tránh dùng `set -e` rồi dừng ở
trạng thái FAIL/NEEDS_REVIEW mong đợi.

TTL 900 giây là hạn phục hồi khẩn cấp, không phải thời gian được cam kết cho
mọi demo. Hoàn tất kiểm tra và sửa trước hạn. Nếu watchdog đã phục hồi, giữ
receipt và audit lại trạng thái mới, không diễn giải đó là apply đã sửa.

Recovery/watchdog dùng backup riêng để phục hồi khẩn cấp và được ghi rõ. Nó
khác remediation bình thường, vốn tạo cấu hình theo yêu cầu CIS. Không xóa
thư mục transaction trên node hoặc tắt watchdog trong lúc đang thử.

Khi cần phục hồi chủ động trước TTL và còn transaction fault thật:

```bash
python -m demos.remediation recover --plan "$OUT/fault-plan.json" \
  --receipt "$OUT/fault-receipt.json" --target cass-dev1 \
  --credentials-file "$CREDS" --become --out "$OUT/recovery-receipt.json"
```

Lệnh yêu cầu xác nhận RECOVER trên terminal, dùng journal riêng của node và
từ chối ghi đè khi có thay đổi không liên quan. Sau đó chạy audit mới.


## 9. Nguồn bằng chứng và giới hạn vận hành

Plan mới chỉ thực thi từ SSH audit hợp lệ. Fixture luôn là test_only. Chứng
thực cục bộ dùng key riêng của người vận hành nằm ngoài Git tại
`~/.config/cis-lab/provenance.key`, quyền 0600. Đây là cơ chế chống nhầm lẫn/
sửa cờ fixture thành live, không thay thế việc duyệt nội dung policy hoặc
chữ ký của người ra quyết định.

Source, đầu vào hoặc trạng thái node đổi thì phải audit/lập kế hoạch mới.
Không sửa hash/approval để né kiểm tra. Không đổi checkout của người khác.
Mọi tài khoản/khóa/credential riêng và quy tắc điều phối lab vẫn giữ nguyên.

## 10. Fault CQL 3.1 va 3.3

Phần này triển khai đúng hai backend owner yêu cầu thêm: 3.1 và 3.3. Không
bật backend fault 3.7/3.8 hoặc các mã khác. Các kịch bản được kiểm bằng mô
hình CQL có trạng thái và journal thật trong sandbox, chưa được nghiệm thu
CREATE/DROP live trên cụm dùng chung nếu chưa có lượt phê duyệt riêng.

### 10.1. Tạo gì và giữ gì?

| Fault | Role thử | Quyền |
| --- | --- | --- |
| 3.1 | cis_fault_<plan-id>_31 | SUPERUSER=true, LOGIN=false, không membership/grant |
| 3.3 | cis_fault_<plan-id>_33 | SUPERUSER=false, LOGIN=false, không membership/grant |

Tên gắn đúng ID plan và phải chưa tồn tại. Không dùng IF NOT EXISTS để nhận
nhầm role cũ. Không thay password, quyền hoặc membership của cassandra,
lab_dba hay tài khoản thành viên, không tạo keyspace/table hoặc ghi dữ liệu.
Không cấp role thử cho tài khoản nào. SUPERUSER có thể được kế thừa, nên
NOLOGIN chưa đủ nếu role đó bị gán cho role đăng nhập được.

Audit toàn bộ có thể đồng thời nhận FAIL ở 3.7/3.8 do cùng role ngoài policy,
đây là ảnh hưởng thực tế. Không chỉnh evaluator, policy hoặc JSON để che nó.
Số mã FAIL không đồng nghĩa số action CREATE đã chạy.

Audit 3.1 vẫn chạy trên mọi endpoint, nhưng CREATE/DROP role là thay đổi cấp
cụm, chỉ chạy một lần. Coordinator cố định là tên node đầu theo thứ tự sắp
xếp inventory, trong lab hiện tại là cass-dev1. Không chọn cass-dev2 để chạy
song song một giao dịch khác. Planner kiểm inventory đầy đủ, role inventory
nhất quán và node không có fault đang hoạt động. Executor kiểm lại cả ba peer.

### 10.2. Audit baseline mới rồi lập plan CQL

Dùng source mới, INV/POLICY/CREDS theo [QUICKSTART](QUICKSTART.md). Lượt
logging/audit phải được dọn trước. Giữ cùng terminal:

```bash
CQL_SESSION="$(mktemp -d "$PWD/artifacts/run-cql-demo-XXXXXX")"
CQL_BASE="$CQL_SESSION/baseline"
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$CQL_BASE" --color always

python -m demos.remediation fault-plan --input "$CQL_BASE" \
  --controls 3.1,3.3 --targets cass-dev1 \
  --credentials-file "$CREDS" --become --ttl 900 \
  --out "$CQL_SESSION/fault-plan.json"
python -m demos.remediation show-plan --plan "$CQL_SESSION/fault-plan.json"
```

| Biến/phần lệnh | Dùng để làm gì? |
| --- | --- |
| CQL_SESSION | Một thư mục mới riêng cho lượt thử role CQL, không dùng lại hồ sơ lượt logging |
| CQL_BASE | Kết quả audit trước khi tạo role thử |
| `--controls 3.1,3.3` | Chọn đúng hai backend tạo role thử NOLOGIN |
| `--targets cass-dev1` | Chọn một đầu mối gửi thay đổi role cấp cụm. Các node khác vẫn nhìn thấy role đó sau đồng bộ |
| `--ttl 900` | Giới hạn thời gian fault trước khi cơ chế phục hồi khẩn cấp xử lý nếu còn hoạt động, không thay việc tự chạy remediation |
| `--out .../fault-plan.json` | File kế hoạch tạo lỗi CQL để xem và xin xác nhận |

Mong đợi engine=cql_fault, hai action cùng target cass-dev1, không blocked.
Policy cần được duyệt và có danh sách role, các mục được chọn đạt kỹ thuật.
M chờ review nhưng technical_status=PASS không ngăn lập fault-plan.
Không ghép 3.1/3.3 với 4.1/4.2 trong một plan. Plan nguồn fixture bị từ chối
apply live như trước, không sửa source_mode/test_only để né provenance.

### 10.3. Người vận hành ký đúng plan trước khi apply

Sử dụng khóa ký của người duyệt và trust file đã được quản lý ngoài Git.
Các đường dẫn dưới là ví dụ vị trí, phải thay bằng bộ signer thực tế được
chấp thuận. Nếu chưa có signer/trust thì chưa apply. Không dùng JSON boolean
hoặc nhờ Agent tự ký/xác nhận nhân danh người duyệt.

```bash
SIGNING_KEY="$HOME/.ssh/reviewer_signing_key"
SIGNERS="$HOME/.config/cis-lab/allowed_signers"
APPROVAL="$HOME/.config/cis-lab/cql-fault-approval.json"

python -m demos.remediation approval-template \
  --plan "$CQL_SESSION/fault-plan.json" --out "$APPROVAL"
```

SIGNING_KEY là đường dẫn khóa riêng của người ký, SIGNERS là đường dẫn file
danh tính/khóa công khai được tin cậy và APPROVAL là đường dẫn mẫu xác nhận
cho plan tạo lỗi lần này. Việc đặt ba biến chỉ đặt tên đường dẫn, không tự
tạo khóa hoặc cho phép người ký mới. Dùng bộ ký được cấp, không dùng file
manual-review.yml thay vào APPROVAL.

Người duyệt mở form và đọc plan. Giữ nguyên plan_sha256/schema_version, điền
approved_by trùng principal trong trust file, approved_at_utc/expires_at_utc
hợp lệ và reason cụ thể, chỉ đặt test_only=false sau khi thực sự duyệt.
Form trống không phải approval. Sau đó người duyệt tự ký:

```bash
ssh-keygen -Y sign -f "$SIGNING_KEY" \
  -n cis-cassandra-change-v2 "$APPROVAL"

python -m demos.remediation apply --plan "$CQL_SESSION/fault-plan.json" \
  --credentials-file "$CREDS" --become \
  --approval "$APPROVAL" --signature "$APPROVAL.sig" \
  --allowed-signers "$SIGNERS" --out "$CQL_SESSION/fault-receipt.json"
```

Apply giữ xác minh SSH/TLS, kiểm quản trị đăng nhập được đủ endpoint, tạo
watchdog trước câu CREATE đầu và không tự retry câu ghi có kết quả chưa rõ.
Chỉ báo FAULTED sau khi role state hội tụ ở mọi endpoint và evaluator thực
sự phát hiện FAIL. Không restart Cassandra để tạo hai fault CQL này.

### 10.4. Audit sai lệch và dọn bằng remediation 3.3

```bash
CQL_DRIFT="$CQL_SESSION/drift"
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$CQL_DRIFT" --color always

python -m demos.remediation plan --input "$CQL_DRIFT" \
  --controls 3.3 --targets cass-dev1 \
  --credentials-file "$CREDS" --become \
  --out "$CQL_SESSION/repair-plan.json"
python -m demos.remediation show-plan --plan "$CQL_SESSION/repair-plan.json"
```

CQL_DRIFT là thư mục audit sau khi tạo role thử, để có bằng chứng sai lệch
thật. Lệnh plan đọc CQL_DRIFT và chọn --controls 3.3 để lập cách dọn role dư.
Không chọn lại fault-plan vì đó là lệnh lập cách tạo role, không phải dọn.
Khi dọn role thử thừa bằng 3.3, phát hiện superuser thử của 3.1 cũng được giải
quyết vì role đó đã bị xóa, không nhất thiết phải chạy thêm một plan 3.1.

Với baseline chỉ có hai role thử làm sai lệch, plan phải dọn đúng hai role
đó, không đụng các tài khoản đã có. Xem action thực tế, nếu phát hiện drift
khác thì điều tra thay vì tự phê duyệt rộng. Tạo một approval mới cho
repair-plan.json rồi ký và apply bằng cùng quy trình 10.3, dùng file approval/
receipt mới, không dùng lại chữ ký fault-plan. Các lệnh cho plan sửa:

```bash
REPAIR_APPROVAL="$CQL_SESSION/repair-approval.json"
python -m demos.remediation approval-template \
  --plan "$CQL_SESSION/repair-plan.json" --out "$REPAIR_APPROVAL"
nano "$REPAIR_APPROVAL"
```

REPAIR_APPROVAL là file xác nhận cho **kế hoạch sửa**, tách khỏi APPROVAL
của kế hoạch tạo lỗi. Chữ ký của một plan không dùng lại cho plan khác.

Người duyệt điền đúng các trường như mục 10.3 sau khi xem kế hoạch sửa, rồi
tự ký bằng cùng khóa/principal được trust:

```bash
ssh-keygen -Y sign -f "$SIGNING_KEY" \
  -n cis-cassandra-change-v2 "$REPAIR_APPROVAL"
python -m demos.remediation apply --plan "$CQL_SESSION/repair-plan.json" \
  --credentials-file "$CREDS" --become \
  --approval "$REPAIR_APPROVAL" --signature "$REPAIR_APPROVAL.sig" \
  --allowed-signers "$SIGNERS" --out "$CQL_SESSION/repair-receipt.json"
```

Sau dọn, engine kiểm mọi quyền cũ còn nguyên và đóng journal REMEDIATED.
Remediation 3.1 riêng có thể bỏ SUPERUSER của role thử, nhưng role dư vẫn
cần 3.3 dọn. Trong khi fault hoạt động chỉ cho hai remediation 3.1/3.3 tại
coordinator, chặn các loại thay đổi khác. Lượt CQL hoàn tất rồi mới chạy
lượt logging/audit nếu cần.

```bash
CQL_AFTER="$CQL_SESSION/after"
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$CQL_AFTER" --color always
```

CQL_AFTER là kết quả sau dọn. Dùng cùng inventory/policy/credential và kiểm
đủ 20 mã để so sánh với CQL_BASE/CQL_DRIFT. --out ở lệnh audit lại là thư mục
kết quả, không phải file receipt hoặc file plan.

Các mục M kỹ thuật đạt sau sửa vẫn cần người rà soát của lượt mới. Không dùng
remediation để tự xác nhận Manual hoặc lấy kết quả baseline thay AFTER.
Audit tự làm mới một file xác nhận cố định. Người vận hành điền checklist
trong file đó rồi chạy review-manual theo [QUICKSTART mục 8](QUICKSTART.md#8-manual).

### 10.5. Status, TTL và kết quả CREATE chưa rõ

```bash
python -m demos.remediation status --plan "$CQL_SESSION/fault-plan.json" \
  --receipt "$CQL_SESSION/fault-receipt.json" \
  --credentials-file "$CREDS" --become

python -m demos.remediation recover --plan "$CQL_SESSION/fault-plan.json" \
  --receipt "$CQL_SESSION/fault-receipt.json" --target cass-dev1 \
  --credentials-file "$CREDS" --become --out "$CQL_SESSION/recovery-receipt.json"
```

Recover yêu cầu gõ token RECOVER của đúng giao dịch. Chỉ xóa role thuộc journal,
không ghi đè role/quyền khác. Nếu có role được cấp cho tài khoản khác, LOGIN
bị bật hoặc quyền không liên quan thay đổi, recovery bị chặn để người vận hành
điều tra. Giữ journal và không tự xóa marker để chạy tiếp.

CREATE timeout hoặc mất kết nối có thể không biết câu lệnh đã được server
thực hiện hay chưa. Receipt giữ transaction từ trước khi gửi, status có thể
hiện RECOVERY_REQUIRED cùng pending_role. Watchdog không tự nhận role đó là
đã tạo thành công, không xóa bừa. Người vận hành đối chiếu plan/journal và
trạng thái thật, rồi mới xác nhận recover rõ ràng cho tình huống chưa chắc chắn.

TTL/watchdog là phục hồi khẩn cấp có ghi nhận, không thay kết quả remediation.
Nhật ký node ở /var/lib/cis-lab/cql-fault-transactions, root-only, không chứa
credential/password/private key. Nếu source đổi thì phải audit và lập plan mới.
