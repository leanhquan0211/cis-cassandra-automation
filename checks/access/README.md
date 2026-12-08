# TV3: Kiểm tra quyền, báo cáo và khắc phục có phê duyệt

Người thực hiện: **Doan Van Tai**. Nhánh: `feature/access-policy`.

Module audit **3.3, 3.5, 3.6, 3.7 và 3.8**, giữ schema 1.0 và xuất báo cáo
HTML/JSON/PDF. Lệnh `apply` của TV3 xử lý một quyền thừa trực tiếp trên bảng
người dùng theo plan và chữ ký của người duyệt.

## Các file chính

| File | Chức năng |
|---|---|
| `__main__.py` | Nhận lệnh audit, report, plan và apply của TV3 |
| `__init__.py` | Điều phối kiểm tra qua `run_all_checks` |
| `collector.py` | Gửi yêu cầu qua SSH và nhận bằng chứng |
| `remote_probe.py` | Thu thập role, quyền, DC, config, socket và thực hiện REVOKE đã được xác minh |
| `controls/` | Mỗi mã CIS có file đánh giá riêng |
| `policy.py` | Đọc YAML, kiểm tra phê duyệt và tính role kế thừa |
| `common.py` | Kiểm tra định dạng kết quả và che bí mật |
| `plan.py` | Đề xuất xử lý để rà soát |
| `remediation.py` | Sinh plan thu hồi quyền, xác minh chữ ký và đối chiếu trạng thái trước/sau |
| `cis_lab/report.py` ở thư mục gốc | Tổng hợp và xuất HTML/JSON/PDF |
| `pdf_report.py` | Tạo bản PDF ngắn gọn để in |
| `report_text.py` | Các câu giải thích dùng chung cho HTML và PDF |

## Điều kiện chạy

- Controller dùng Python 3.14; node dùng Python 3.10, Cassandra 4.0.19 và
  Temurin 8u472-b08 theo baseline nhóm.
- Node đã bật `PasswordAuthenticator` và `CassandraAuthorizer`. Probe dùng
  `/opt/cis-lab/venv/bin/python` trên node với `cassandra-driver==3.29.2` và
  `PyYAML==6.0.3`. Không cài driver lên Controller.
- SSH config có alias và host key đã xác minh khớp inventory. Tài khoản SSH
  có quyền chạy probe với `sudo -n`.
- Module dùng tài khoản superuser của lab để kiểm tra khả năng liệt kê đủ
  role/quyền. Đây chưa phải tài khoản audit ít quyền cho môi trường thực tế.

Từ thư mục gốc repository, tạo venv riêng và chạy test:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r checks/access/requirements-test.txt
python -m pytest -q checks/access/tests
```

PDF tiếng Việt cần gói hệ thống `fonts-dejavu-core`. Runtime dùng
`requirements.txt`; khi chạy test PDF cài thêm `requirements-test.txt`.

## Cấu hình riêng ngoài Git

`policies/lab.yml` là mẫu **chưa được duyệt**. Lưu bản policy cho lab đang dùng
ngoài repository, có người phê duyệt thật, ngày hiệu lực và thời hạn rà soát.
Metadata `approved_by` không phải chữ ký xác thực danh tính.

Ví dụ, chuẩn bị thư mục cấu hình riêng:

```bash
TV3_PRIVATE="$HOME/.config/cis-lab-tv3"
mkdir -p -m 700 "$TV3_PRIVATE"
```

Tạo ba file trong thư mục này:

- `policy.yml`: bản chính sách đã được duyệt cho lab.
- `ssh_config`: SSH config cho các alias trong inventory.
- `cql.json`: JSON có hai trường `username`, `password` của tài khoản audit;
  đặt quyền file 0600. Credential được truyền qua SSH stdin, không đưa vào argv.
  Nếu chạy thử 3.6 xuyên DC, thêm object `datacenter_probe` chứa `username`,
  `password` của login role trùng với `access.datacenter_probe.role` trong policy.

Không đưa secret, private key hoặc token phê duyệt vào Git. Metadata policy
trong bản kết quả đã lưu chỉ áp dụng cho lab được kiểm tra. Khi bật TLS,
credential có thể thêm object `tls` với đường dẫn `ca_file`, `cert_file`,
`key_file`. Probe giữ xác minh TLS.

## Audit trên node thật

Sau khi chuẩn bị các file cấu hình, chạy từ thư mục gốc repository:

```bash
chmod 600 "$TV3_PRIVATE/cql.json"
TV3_RUN="$(mktemp -d artifacts/run-tv3-XXXXXX)"
python -m checks.access audit \
  --inventory inventories/dev.yml \
  --policy "$TV3_PRIVATE/policy.yml" \
  --ssh-config "$TV3_PRIVATE/ssh_config" \
  --credentials-file "$TV3_PRIVATE/cql.json" \
  --out "$TV3_RUN"
```

Mỗi run tạo `results.json`, `summary.json`, `report.html`, `report.pdf`, `plan.json`,
`plan.sha256`, `run.json` và `evidence/`. Dùng thư mục mới để giữ kết quả cũ. Audit chỉ đọc
dữ liệu; không cấp/thu hồi quyền, đổi mật khẩu hoặc sửa cấu hình.

Exit 0 nghĩa là audit thực thi xong, vẫn có thể có FAIL hoặc NEEDS_REVIEW.
Exit 2 nghĩa là có ERROR thu thập. Exit 1 là lỗi input, contract hoặc vận hành CLI.

## Report và plan offline

Các lệnh sau chỉ đọc kết quả đã lưu, không kết nối database:

```bash
python -m checks.access report \
  --input "$TV3_RUN/results.json" --out "$TV3_RUN/report.html"
python -m checks.access report \
  --input "$TV3_RUN/results.json" --out "$TV3_RUN/report.pdf"
python -m checks.access plan \
  --input "$TV3_RUN/results.json" \
  --policy "$TV3_PRIVATE/policy.yml" --out "$TV3_RUN/plan-review.json"
```

HTML và PDF dùng bảng đơn giản, giải thích ngắn; không in tên người thực hiện,
thời gian hay mã lần chạy. JSON vẫn giữ các thông tin này để truy vết. HTML
hiển thị đủ 20 mã; PDF in các mã có dữ liệu và số mục chưa có kết quả.

Bản giữa kỳ chạy trên ba node nằm ở [KetQuaKiemTraNhom](../../KetQuaKiemTraNhom/README.md).
Run này có bằng chứng cho 3.3, 3.5 và 3.8.

File [kết quả CQL cục bộ](evidence/local-cql-results.json) và
[tóm tắt kiểm thử](evidence/local-cql-summary.json) ghi lần chạy ngày
06/12/2026 trên hai tiến trình Cassandra 4.0.19. Run này kiểm tra 3.3, 3.6,
3.7 và 3.8. Kiểm thử thu hồi gọi trực tiếp backend trên node.

Có thể xuất lại PDF giữa kỳ từ file kết quả đã lưu:

```bash
python -m checks.access report \
  --input KetQuaKiemTraNhom/results.json \
  --out KetQuaKiemTraNhom/report.pdf
```

Mẫu dữ liệu cả bốn owner có ở `tests/fixtures/all-owners-results.json`.
Đây là FIXTURE/SIMULATED để kiểm tra report, không phải kết quả VM của các
thành viên khác. Có thể thử render mẫu bằng lệnh:

```bash
python -m checks.access report \
  --input checks/access/tests/fixtures/all-owners-results.json \
  --out artifacts/run-tv3-fixture/report.html
```

Report đếm riêng số bản ghi và số mã CIS duy nhất. ERROR ở một node ngăn
aggregate PASS. NO_RESULT nghĩa là chưa có kết quả được cung cấp. Không gộp
các run khác nhau để tăng coverage hoặc coi số bản ghi là tiến độ đồ án.

Plan có mục tiêu, tác động, điều kiện và hash để đối chiếu. `source_results_sha256`
ghi nguồn file; `observation_sha256` dùng các trường quan sát ổn định, không gồm
timestamp/duration. Dùng luồng bên dưới để chuẩn bị một thao tác thu hồi quyền.

## Thu hồi một quyền thừa

Backend hỗ trợ một grant trực tiếp `SELECT` hoặc `MODIFY` trên bảng người
dùng, cấp cho role không có quyền superuser hiệu lực. Plan cần kết quả audit
SSH mới có `run.json` và bằng chứng role. Nếu hiện trạng có thêm sai lệch role,
runner dừng để người có trách nhiệm xử lý trước. Audit và report giữ quyền
đọc. Thay đổi membership, superuser hoặc cấu hình mạng cần quy trình của nhóm.

```bash
python -m checks.access plan-revoke --audit-dir "$TV3_RUN" \
  --policy "$TV3_PRIVATE/policy.yml" --out "$TV3_RUN/revoke-plan.json"
python -m checks.access approval-template --plan "$TV3_RUN/revoke-plan.json" \
  --out "$TV3_PRIVATE/approval.json"
```

Người duyệt đọc plan và xác nhận đúng grant, endpoint, policy và ảnh hưởng.
Sau khi duyệt thật, người đó điền `approved_by` bằng principal trong file
`allowed_signers` đã được nhóm tin cậy, lý do và hai mốc UTC trong
`approved_at_utc`, `expires_at_utc`, rồi đặt `test_only` thành `false`. Ký file
JSON bằng khóa của chính người duyệt với OpenSSH 8.2 trở lên.

```bash
ssh-keygen -Y sign -f "$TV3_REVIEWER_KEY" -n cis-cassandra-tv3-revoke \
  "$TV3_PRIVATE/approval.json"
python -m checks.access apply --plan "$TV3_RUN/revoke-plan.json" \
  --approval "$TV3_PRIVATE/approval.json" --signature "$TV3_PRIVATE/approval.json.sig" \
  --allowed-signers "$TV3_PRIVATE/allowed_signers" --inventory inventories/dev.yml \
  --policy "$TV3_PRIVATE/policy.yml" --ssh-config "$TV3_PRIVATE/ssh_config" \
  --credentials-file "$TV3_PRIVATE/cql.json" --out "$TV3_RUN/apply.json"
```

Sau apply, chạy audit với thư mục mới và thử lại bằng kết nối mới của role ứng
dụng sau khi cache quyền đã cập nhật. Một lần chạy lại cùng plan còn hiệu lực ghi `changed=false` nếu trạng thái
đã khớp chính xác hậu điều kiện. Khi gặp lỗi hoặc timeout, đọc lại hiện trạng
trước khi thử lại. Giữ quyền/role ổn định trong phiên bảo trì vì Cassandra
không có giao dịch nguyên tử giữa lần đọc CQL và `REVOKE`.

## Logic đánh giá và tích hợp

- 3.3 tính quyền qua role và tài nguyên cha; phát hiện quyền thừa, quyền cần có
  bị thiếu, role hoặc thuộc tính khác policy.
- 3.5 so config/process/socket đang chạy. Config mới hơn process hoặc chưa đủ
  bằng chứng đã nạp config thì NEEDS_REVIEW. Không thay thế kiểm tra firewall,
  TLS hoặc mọi runtime override qua JMX.
- 3.6 kiểm tra `CassandraNetworkAuthorizer` và `PasswordAuthenticator` trên
  từng node. Để kết luận PASS, policy cần nêu hai DC và một login role không
  có superuser hiệu lực. Trên lab đa DC tạo mới, cấu hình replication của
  `system_auth` theo topology, gán quyền DC bằng CQL và dùng inventory chứa
  endpoint của cả hai DC. Probe dùng kết nối CQL riêng đến từng endpoint,
  xác minh thành viên trong cùng cụm và nhận diện đúng lỗi từ chối theo DC.
  Thiếu một DC hoặc thiếu login thử thì trả NEEDS_REVIEW. Lỗi xác thực/SSH
  thông thường trả ERROR.
- 3.7 đối chiếu `can_login`, membership trực tiếp và membership kế thừa của
  các role do người dùng định nghĩa. Policy role dùng chung với 3.3.
- 3.8 kiểm tra superuser hiệu lực, kể cả quyền nhận qua role khác.
- Thiếu/hết hạn policy trả NEEDS_REVIEW. Lỗi thu thập trả ERROR.
- Hai lần đọc role bằng nhau không phải snapshot nguyên tử toàn cluster.
  Caches và thay đổi đồng thời có thể cần audit lại.

Giữ API `run_all_checks(target_node, policy)`. TV1 có thể truyền keyword
`collector` hoặc `snapshot`, hoặc đặt `CIS_LAB_ACCESS_RUNTIME` tới JSON ngoài
repo có các trường `inventory`, `ssh_config`, `credentials_file`, `timeout`.
Dùng đường dẫn tuyệt đối thực tế trong runtime JSON. Thiếu runtime hợp lệ
thì trả ERROR, không giả định đã kiểm tra thành công.

TV3 trả 3.5 theo `scope=node`, còn 3.3, 3.6, 3.7 và 3.8 theo
`scope=cluster`. Runner TV1 ở `89e6338` hiện từ chối scope cluster cho bốn mã
này. Để tích hợp, TV1 cần chấp nhận scope TV3, ghi mỗi mục cấp cụm một lần với
tên cụm và ghi 3.5 theo từng node. Khi runner dùng chung tích hợp apply, cần
thống nhất định dạng plan và backend trước. Các mục TV3 giữ nhãn CIS Manual.

Policy Python 1.3 đang chờ nhóm duyệt. Ứng viên là `3.10.12` cho Cassandra
node Ubuntu 22.04.5, dựa trên environment lock trước đây của lab. Bản kiểm tra
TV1 hiện so phiên bản từ interpreter. Để đánh giá bản vá bảo mật của distro,
cần kiểm tra thêm revision của gói `python3.10` theo Ubuntu; khóa cũ ghi
`3.10.12-1~22.04.18`. Controller vẫn theo baseline Python 3.14 của nhóm.

## Truy vết

| Mã | File đánh giá | Ca kiểm thử | Bằng chứng |
|---|---|---|---|
| 3.3 | [cis_3_3_privileges.py](controls/cis_3_3_privileges.py) | Quyền thừa do kế thừa, quyền trên tài nguyên cha, quyền còn thiếu | `results.json`, `evidence/*-roles.json` |
| 3.5 | [cis_3_5_listen_addresses.py](controls/cis_3_5_listen_addresses.py) | Bind ngoài CIDR, socket không khớp, lỗi SSH | `results.json`, `evidence/*-network.json` |
| 3.6 | [cis_3_6_datacenter_authorization.py](controls/cis_3_6_datacenter_authorization.py) | Cấu hình mặc định, thiếu DC, cho phép và từ chối ở hai DC | `results.json`, `evidence/*-datacenter.json` |
| 3.7 | [cis_3_7_user_roles.py](controls/cis_3_7_user_roles.py) | Login flag, membership trực tiếp và membership theo chuỗi | `results.json`, `evidence/*-roles.json` |
| 3.8 | [cis_3_8_superusers.py](controls/cis_3_8_superusers.py) | Superuser ngoài policy, superuser nhận qua role | `results.json`, `evidence/*-roles.json` |

## Kiểm thử

`tests/test_midterm.py` kiểm tra quyền kế thừa, tài nguyên cha, quyền thiếu,
superuser, policy thiếu/hết hạn, bind/socket, schema, HTML escaping, masking,
ERROR theo node, API tương thích và fingerprint plan ổn định.
`tests/test_pdf_report.py` kiểm tra tiếng Việt, che bí mật, dữ liệu thiếu/lỗi,
đánh dấu fixture, đầu ra CLI và PDF ngắn gọn. Lệnh `report --matrix` có thể
xuất PDF so sánh các lần chạy đã lưu trong những thư mục riêng. Không gộp
các lần chạy thành một lần audit.
`tests/test_final.py` kiểm tra hai DC, membership theo chuỗi, từ chối chữ ký
sai, kế hoạch hết hạn, trạng thái bị đổi và apply lặp lại.

Nguồn kỹ thuật:
[CQL security](https://cassandra.apache.org/doc/4.0/cassandra/cql/security.html),
[Cassandra Security](https://cassandra.apache.org/doc/4.0/cassandra/operating/security.html).
