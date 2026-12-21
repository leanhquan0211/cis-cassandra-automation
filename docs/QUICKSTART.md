# Hướng dẫn nhanh: cấu trúc và luồng chạy

Đọc tài liệu này để tìm đúng code và chạy audit/remediation. Phân công và
quyền sửa nằm trong [AGENTS](../AGENTS.md), không được suy từ việc có thể SSH
hoặc sudo. Trạng thái hạ tầng, tài khoản và checkpoint ở [lab hiện có](LAB.md).

**Muốn chạy thử ngay:** bắt đầu ở [mục 6](#6-ssh-vào-controller-và-chạy-audit).
Mục 5 giải thích ký hiệu/đầu vào, mục 7 hướng dẫn tạo lỗi và sửa, mục 8 hướng
dẫn điền xác nhận Manual. Mục 1 đến 4 dành cho lúc tìm hiểu cấu trúc code.

## 1. Ba phần của dự án

```text
Tạo VM/mạng → cài nền tảng → cấu hình/khởi động cụm
                                  ↓
                     audit → bằng chứng/kết quả
                                  ↓
                   plan → xác nhận → remediation
                                  ↓
                       audit mới → review Manual
```

| Thư mục/file                                         | Vai trò                                                                               |
| ------------------------------------------------------ | -------------------------------------------------------------------------------------- |
| [bootstrap/azure/](../bootstrap/azure/)                 | Sinh ARM template, Azure CLI triển khai riêng để tạo VM/mạng                     |
| [ansible/](../ansible/)                                 | Cài phần mềm, chuẩn bị runtime và dựng cụm mới                                |
| [controls/](../controls/README.md)                      | Yêu cầu và code riêng của 20 tiêu chí                                           |
| [cis_lab/](../cis_lab/)                                 | Điều phối, SSH, IO dùng chung, plan/apply, review và báo cáo                    |
| [config/render.py](../config/render.py)                 | Đọc/ghép YAML, kiểm khóa trùng và namespace của từng owner                    |
| [demos/audit.py](../demos/audit.py)                     | Entry point audit một mã, một nhóm hoặc tất cả                                  |
| [demos/remediation.py](../demos/remediation.py)         | Entry point plan/apply, fault được hỗ trợ, status/recover                         |
| [inventories/](../inventories/)                         | Topology và danh tính kết nối mẫu, không chứa khóa riêng                      |
| [policies/](../policies/)                               | Căn cứ môi trường được duyệt để đối chiếu nhu cầu/quyền/phiên bản    |
| [schemas/](../schemas/)                                 | Contract kết quả, review, plan và remediation inputs                                |
| [tests/](../tests/)                                     | Kiểm thử source, không phải báo cáo audit VM                                     |
| [plans/](../plans/)                                     | Hồ sơ thay đổi/cấp quyền đã ghi nhận, không phải source để tự chạy lại |
| [artifacts/](../artifacts/)                             | Kết quả/evidence/báo cáo, mỗi lượt có thư mục mới                           |
| tai_lieu/ (chỉ có ở bản cục bộ)                       | Tài liệu benchmark và báo cáo của nhóm, không đưa lên Git |
| [requirements.txt](../requirements.txt)                 | Thư viện chạy công cụ                                                             |
| [requirements-ansible.txt](../requirements-ansible.txt) | Thư viện provisioning khi cần Ansible                                               |
| [requirements-test.txt](../requirements-test.txt)       | Thư viện kiểm thử                                                                  |

Code cũ đã lưu ngoài dự án và bỏ khỏi nhánh. Không còn recipe hardening ban
đầu trong luồng chạy. JSON lịch sử vẫn đọc được, không sửa trạng thái lịch sử
để giống schema mới.

## 2. Đọc một tiêu chí ở đâu?

Các tiêu chí dùng cùng một cấu trúc. Thay X_Y bằng mã tương ứng, ví dụ 4_1:

```text
controls/
└── cis_X_Y/
    ├── __init__.py       Khai báo package Python
    ├── CIS.md            Yêu cầu và thủ tục CIS, trang nguồn để đối chiếu
    ├── EXPLAIN.md        Giải thích yêu cầu, audit, remediation và cấu hình
    ├── audit.py          collect(ctx) và evaluate(data, policy)
    ├── remediation.py    plan(...) và prepare(...), helper riêng nếu cần
    ├── fault.py          Khả năng tạo sai lệch thật an toàn
    └── review.yml        Chỉ có ở tiêu chí Manual
```

Đọc theo thứ tự CIS.md → EXPLAIN.md → audit.py → remediation.py. Với M, đọc
thêm review.yml trước khi xác nhận kết quả. Không phải fault.py nào cũng tạo
được lỗi, trường supported cho biết khả năng thực tế.

Ví dụ [4.1](../controls/cis_4_1/):

| File                                                | Đọc để biết                                                           |
| --------------------------------------------------- | -------------------------------------------------------------------------- |
| [CIS.md](../controls/cis_4_1/CIS.md)                 | CIS yêu cầu gì, Audit/Remediation nguyên bản và trang nguồn         |
| [EXPLAIN.md](../controls/cis_4_1/EXPLAIN.md)         | Cần làm gì, code thu gì/sửa gì, giải nghĩa XML/YAML/CQL liên quan |
| [audit.py](../controls/cis_4_1/audit.py)             | `collect` thu bằng chứng, `evaluate` đánh giá                     |
| [remediation.py](../controls/cis_4_1/remediation.py) | `plan` chọn cách sửa, `prepare` mô tả thao tác thực thi         |
| [fault.py](../controls/cis_4_1/fault.py)             | Có hỗ trợ tạo sai lệch thật an toàn hay không                      |

Mục M còn có checklist review.yml, ví dụ [4.2](../controls/cis_4_2/review.yml).
Fault hiện có 3.1/3.3 cấp cụm và 4.1/4.2 theo node. Hai nhóm chạy ở các lượt
riêng, nhóm CQL cần approval ký. Remediation có backend cho đủ 20 mã trong phạm vi
Ubuntu 22.04/Cassandra 4.0/Java 8, không đồng nghĩa đã apply live mọi backend.

Các file tiêu chí là module cho framework gọi. Không chạy trực tiếp đường
dẫn audit.py rồi kỳ vọng tự SSH/xuất report. Dùng một lệnh chọn đúng mã qua CLI.

## 3. Ansible: từng file làm gì?

| File                                                                                   | Chức năng và lúc sử dụng                                                          |
| -------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| [site.yml](../ansible/site.yml)                                                         | Điểm vào cài nền tảng VM mới, mặc định chỉ role platform                     |
| [cluster-preflight.yml](../ansible/cluster-preflight.yml)                               | Kiểm điều kiện trước khi dựng cụm mới, chặn trạng thái không phù hợp     |
| [cluster-configure.yml](../ansible/cluster-configure.yml)                               | Ghép topology cho cụm chưa chạy, dữ liệu còn trống                              |
| [cluster-start.yml](../ansible/cluster-start.yml)                                       | Khởi động cụm mới và kiểm danh tính/version/DC/rack                             |
| [cluster-verify.yml](../ansible/cluster-verify.yml)                                     | Kiểm cụm đang chạy mà không bootstrap lại                                        |
| [audit-runtime.yml](../ansible/audit-runtime.yml)                                       | Cài venv/thư viện CQL-YAML trên node trước audit                                  |
| [platform/tasks/main.yml](../ansible/roles/platform/tasks/main.yml)                     | Cài user/group, Java/Cassandra, thư mục và dịch vụ theo baseline                  |
| [platform/defaults/main.yml](../ansible/roles/platform/defaults/main.yml)               | Giá trị mặc định, phiên bản/artifact và điều kiện xác nhận bootstrap       |
| [cassandra.service.j2](../ansible/roles/platform/templates/cassandra.service.j2)        | Template systemd cho tiến trình Cassandra                                             |
| [auth/tasks/main.yml](../ansible/roles/auth/tasks/main.yml)                             | Xuất dictionary namespace TV2, không tự đổi password/role hoặc kích hoạt auth   |
| [access_policy/tasks/main.yml](../ansible/roles/access_policy/tasks/main.yml)           | Xuất dictionary mạng/phân quyền DC thuộc TV3                                       |
| [observability_tls/tasks/main.yml](../ansible/roles/observability_tls/tasks/main.yml)   | Xuất dictionary audit/TLS đề xuất, không tự bật TLS/restart                      |
| [generate_tls_certs.sh](../ansible/roles/observability_tls/files/generate_tls_certs.sh) | Helper chuẩn bị vật liệu TLS, chỉ dùng theo kế hoạch cấp chứng chỉ phù hợp |

Audit hiện hành không tự gọi Ansible. Cụm đã được dựng thì không chạy lại
playbook cài đặt để sửa một phát hiện. Các role xuất dictionary chưa đồng nghĩa
đã áp dụng cấu hình live. Toàn bộ bước cài môi trường và dựng cụm mới nằm
trong [DEPLOYMENT](DEPLOYMENT.md).

## 4. Framework: từng file làm gì?

### Điểm vào, đầu vào và audit

| File                                                     | Chức năng                                                                    |
| -------------------------------------------------------- | ------------------------------------------------------------------------------ |
| [__init__.py](../cis_lab/__init__.py)               | Khai báo package/phiên bản                                                  |
| [__main__.py](../cis_lab/__main__.py)               | Điểm vào `python -m cis_lab`                                              |
| [cli.py](../cis_lab/cli.py)                               | Chuyển tới bộ xử lý lệnh                                                 |
| [commands.py](../cis_lab/commands.py)                     | Đọc tham số, chọn lệnh audit/report/review/plan/apply                     |
| [registry.py](../cis_lab/registry.py)                     | Danh mục 20 mã, module, owner, A/M và scope                                 |
| [model.py](../cis_lab/model.py)                           | Outcome, bốn trạng thái và lỗi đầu vào có thông báo an toàn cho người dùng |
| [inputs.py](../cis_lab/inputs.py)                         | Đọc inventory/credential, hash source/đầu vào, ghi JSON riêng tư        |
| [runner.py](../cis_lab/runner.py)                         | Điều phối audit, gọi evaluator và tổng hợp node/cụm                    |
| [transport.py](../cis_lab/transport.py)                   | Gửi source/yêu cầu qua SSH stdin, kiểm phản hồi và host key             |
| [node_entry.py](../cis_lab/node_entry.py)                 | Nhận yêu cầu trên node, gọi collect hoặc engine thay đổi               |
| [collection.py](../cis_lab/collection.py)                 | Context chạy lệnh/đọc cấu hình, cache bằng chứng dùng chung           |
| [probes/platform.py](../cis_lab/probes/platform.py)       | Đọc OS/user/tiến trình/phiên bản/đồng bộ giờ                         |
| [probes/cassandra.py](../cis_lab/probes/cassandra.py)     | CQL session, credential mặc định, role inventory và mạng                  |
| [probes/__init__.py](../cis_lab/probes/__init__.py) | Khai báo package helper thu thập                                             |
| [control_utils.py](../cis_lab/control_utils.py)           | Đối chiếu môi trường chung, role kế thừa, tài nguyên và phiên bản |
| [preflight.py](../cis_lab/preflight.py)                   | Chẩn đoán kết nối/dịch vụ, READY không có nghĩa CIS PASS             |

### Thay đổi hệ thống

| File                                                         | Chức năng                                                                    |
| ------------------------------------------------------------ | ------------------------------------------------------------------------------ |
| [planning.py](../cis_lab/planning.py)                         | Tạo plan từ bằng chứng mới, chọn action hoặc ghi blocked                |
| [authorization.py](../cis_lab/authorization.py)               | Biểu mẫu và xác minh approval ký đúng plan                              |
| [executor.py](../cis_lab/executor.py)                         | Kiểm source/input/trạng thái rồi điều phối apply/status/recover         |
| [remediation_support.py](../cis_lab/remediation_support.py)   | Kiểm private inputs, secret reference, identity/artifact/vật liệu TLS       |
| [remediation_runtime.py](../cis_lab/remediation_runtime.py)   | Giao dịch trên node, backup/journal, ghi file, start/stop và hậu kiểm     |
| [remediation_platform.py](../cis_lab/remediation_platform.py) | User dịch vụ, sudo, systemd, đồng bộ giờ và phiên bản/gói            |
| [remediation_cql.py](../cis_lab/remediation_cql.py)           | Role/password/grant/membership, kiểm admin và trạng thái trước/sau       |
| [remediation_tls.py](../cis_lab/remediation_tls.py)           | Kiểm PEM, tạo store và triển khai các pha TLS                             |
| [node_mutations.py](../cis_lab/node_mutations.py)             | Fault logging/audit, lock, TTL/watchdog và phục hồi khẩn cấp              |
| [fault_cql.py](../cis_lab/fault_cql.py)                       | Fault role NOLOGIN 3.1/3.3, kiểm quyền cũ, journal và phục hồi cấp cụm |

### Kết quả, Manual và bảo vệ bằng chứng

| File                                         | Chức năng                                                            |
| -------------------------------------------- | ---------------------------------------------------------------------- |
| [review.py](../cis_lab/review.py)             | Cập nhật một biểu mẫu Manual, kiểm quyết định con người và tổng kết đúng run |
| [review_reuse.py](../cis_lab/review_reuse.py) | Kế thừa xác nhận còn hiệu lực khi bằng chứng mới không đổi, hủy khi thay đổi/lỗi |
| [validation.py](../cis_lab/validation.py)     | Kiểm schema kết quả/review/plan và đọc lịch sử                 |
| [redaction.py](../cis_lab/redaction.py)       | Che secret trước khi lưu/hiển thị                                 |
| [provenance.py](../cis_lab/provenance.py)     | Chứng thực cục bộ lượt live, không cho fixture giả thành live |
| [presentation.py](../cis_lab/presentation.py) | Bảng terminal và màu trạng thái                                   |
| [report.py](../cis_lab/report.py)             | HTML/PDF từ cùng kết quả đã lưu                                 |

Không phải một lần audit gọi mọi file. Các helper remediation chỉ được dùng
khi chọn thao tác liên quan. Tách helper để tránh viết SSH/CQL/ghi file lặp
20 lần, không phải CIS yêu cầu phải có từng ấy file.

## 5. Inventory, policy, credential

Ba file này là đầu vào cho audit. Hiểu đơn giản:

- Inventory trả lời: kiểm tra những máy nào, kết nối SSH bằng user/key nào?
- Policy trả lời: trong môi trường này, tài khoản/quyền/cấu hình nào đã được
  chấp thuận để đem ra đối chiếu với yêu cầu CIS?
- Credentials trả lời: đăng nhập Cassandra bằng tài khoản nào, dùng chứng chỉ
  nào để xác minh kết nối TLS?

| Tham số           | Chọn cái gì?                                                                   | Không làm gì?                      |
| ------------------ | --------------------------------------------------------------------------------- | ------------------------------------- |
| --inventory        | Node/IP, user/key SSH, DC/rack và đường dẫn vận hành                       | Không tự tạo cụm                  |
| --policy           | Quyền/role/interface/phiên bản được chấp thuận làm căn cứ đối chiếu | Không tự cấp hoặc thu hồi quyền |
| --credentials-file | Danh tính CQL và các đường dẫn TLS                                         | Không phải mật khẩu SSH           |

Cùng cụm và lượt nghiệm thu phải dùng cùng source và nội dung policy.
Inventory cá nhân chỉ đổi danh tính kết nối, credential riêng cho từng người.
Quyền thu thập đủ thì kết quả kỹ thuật không phụ thuộc người chạy là owner hay TV2.

Các biến `$INV`, `$POLICY`, `$CREDS`, `$OUT` thuộc shell đang chạy. Nếu đã SSH
vào controller thì file đầu vào/output nằm trên controller. Ổ đĩa laptop không
tự nhận kết quả. Các đường dẫn CA/cert/key trong credential phải đúng chỗ
collector trên node sử dụng. Không cat secret/YAML chứa password lên terminal.

### Đọc ký hiệu trong các lệnh bên dưới

| Cách viết | Nghĩa là gì? |
| --- | --- |
| `INV="/home/labadmin/.../azure.yml"` | Đặt tên ngắn INV cho một đường dẫn. Khi gán biến, không có khoảng trắng quanh dấu = |
| `"$INV"` | Lấy đường dẫn đã đặt tên INV và đưa vào lệnh. Dấu nháy giữ đường dẫn thành một giá trị, kể cả có khoảng trắng |
| `$HOME` | Home của người đang đăng nhập. Với labadmin là /home/labadmin, với tv2 là /home/tv2 |
| `$PWD` | Thư mục bạn đang đứng trên controller |
| `$(một_lệnh)` | Chạy lệnh trong ngoặc, lấy kết quả của nó để gán vào biến hoặc đưa vào lệnh ngoài |
| `${TÊN:-giá_trị}` | Dùng giá trị của biến TÊN nếu đã đặt và không rỗng. Nếu chưa đặt thì dùng giá_trị ở sau dấu :- |
| `\` ở cuối dòng | Lệnh còn tiếp ở dòng sau. Copy cả khối, không bỏ một dòng giữa. Không thêm khoảng trắng sau dấu này |
| `--tên-tham-số giá_trị` | Nói cho chương trình chọn đầu vào hoặc cách chạy nào |
| `--all`, `--become`, `--confirm` | Tham số bật một lựa chọn, không cần viết true ở phía sau |
| `python -m demos.audit` | Dùng Python trong venv để mở phần chạy audit của dự án |
| `python -m demos.remediation` | Dùng Python trong venv để mở phần lập kế hoạch/thực thi thay đổi |

Các dòng gán biến chỉ giúp gõ lệnh ngắn hơn, không tự cài cấu hình hoặc cấp
quyền. Ví dụ --inventory "$INV" nghĩa là đọc file có đường dẫn trong INV,
không phải đọc một file tên là $INV. Nếu mở terminal SSH khác, khai báo lại
các biến. Không dùng lệnh Bash của phần dưới trong PowerShell trên laptop.

## 6. SSH vào controller và chạy audit

Nếu mới chạy lần đầu, đi theo thứ tự này, không copy toàn bộ tài liệu chạy
một lượt:

| Thứ tự | Bạn làm gì? | Đọc chỗ nào? |
| --- | --- | --- |
| 1 | SSH, chọn code/venv, khai báo biến | 6.1 đến 6.3 |
| 2 | Audit trạng thái ban đầu | 6.4 |
| 3 | Đọc và xác nhận Manual của lần audit đó | Mục 8 |
| 4 | Nếu đã có lượt thay đổi, lập plan rồi tạo fault | 7.1 và 7.2 |
| 5 | Audit để phát hiện lỗi vừa tạo | 7.3 |
| 6 | Lập plan sửa, xác nhận rồi áp dụng | 7.4 |
| 7 | Audit sau sửa, kiểm lại Manual | 7.5 rồi mục 8 |

Chỉ cần kiểm tra hệ thống thì làm tới bước 3. Fault và remediation là các
bước thay đổi thật, không phải việc bắt buộc sau mọi lần audit.

### 6.1. Từ laptop: SSH vào đúng tài khoản

Owner/TV4 chạy trong PowerShell của laptop:

```powershell
ssh -F "$env:USERPROFILE/.config/cis-lab-azure/20261213/ssh_config" ctrl-dev
```

Cấu hình này dùng labadmin@20.24.83.115 và khóa owner, có xác minh host key.
Trong lệnh trên, ssh mở kết nối tới máy từ xa, -F chọn file cấu hình SSH,
$env:USERPROFILE là thư mục user Windows và ctrl-dev là tên máy được đặt
trong cấu hình đó. Sau khi kết nối, dấu nhắc có dạng labadmin@ctrl-dev.
Thành viên khác dùng khóa và tài khoản của mình, ví dụ TV2:

```powershell
ssh -i "DUONG_DAN_PRIVATE_KEY_CUA_TV2" tv2@20.24.83.115
```

Thay đúng đường dẫn khóa, không dùng file .pub và không tắt kiểm tra host key.
Trong lệnh của TV2, -i chọn private key, tv2 là user Linux và 20.24.83.115 là
IP controller. Đây là kết nối laptop → controller. Sau đó chương trình audit
mới dùng inventory để kết nối controller → các node Cassandra.
Sau SSH, các lệnh Bash bên dưới chạy trên controller, không chạy ở PowerShell.

### 6.2. Chọn source và venv

Để owner thử bản code hiện tại, đã chuẩn bị một bản source riêng trên controller:

```bash
cd /home/labadmin/projects/cis-cassandra-refactor-20261219-confirm
source .venv/bin/activate
python -m demos.audit list
```

| Dòng vừa chạy | Làm gì? |
| --- | --- |
| `cd ...` | Đi vào bản source trên controller để Python tìm đúng code |
| `source .venv/bin/activate` | Chọn môi trường Python đã cài thư viện cho dự án. Dấu nhắc thường có thêm (.venv) |
| `python -m demos.audit list` | Liệt kê các mã tiêu chí, module và khả năng audit/remediation/fault. Chưa kiểm tra hay thay đổi node |

Đây là bản source triển khai riêng từ nhánh refactor/cis-controls, không chứa
metadata Git. Venv được liên kết tới môi trường có sẵn của owner, không cài
lại dependency hoặc sửa checkout của thành viên. Không dùng git pull trong
bản sao này. Thành viên lấy commit đã publish từ nhánh refactor/cis-controls
vào checkout/venv riêng và thay đường dẫn cd cho đúng bản của mình.

Nếu môi trường chưa chuẩn bị, đọc [DEPLOYMENT](DEPLOYMENT.md). Không chạy lại
provisioning hoặc bootstrap trên cụm hiện có chỉ để audit.

### 6.3. Điền ba đầu vào và nơi lưu kết quả

Với owner trong lab hiện có, dùng đúng các đường dẫn sau:

```bash
INV="/home/labadmin/projects/cis-cassandra-full/inventories/azure.yml"
POLICY="/home/labadmin/.config/cis-lab/team-policy-tv1-tv2-tv3-20261214.yml"
CREDS="/home/labadmin/.config/cis-lab/hardening-20261213-live-v2/credentials.json"
REVIEW="$HOME/.config/cis-lab/manual-review.yml"
export CIS_MANUAL_REVIEW="$REVIEW"

mkdir -p artifacts
SESSION="$(mktemp -d "$PWD/artifacts/run-demo-XXXXXX")"
BASE="$SESSION/baseline"
PREFAULT="$SESSION/pre-fault"
DRIFT="$SESSION/drift"
AFTER="$SESSION/after"
VERIFY="$SESSION/verify"
TARGETS="cass-dev1"
echo "Thư mục kết quả: $SESSION"
```

Chạy khối trên một lần để chuẩn bị các tên viết tắt. Đọc bảng này để biết từng
biến được dùng ở bước nào:

| Biến/dòng lệnh | Chứa gì hoặc làm gì? | Được dùng ở đâu? |
| --- | --- | --- |
| INV | Đường dẫn file inventory đã có, không phải nội dung file | Audit dùng để biết danh sách máy và danh tính SSH |
| POLICY | Đường dẫn policy đã được chấp thuận | Audit dùng làm căn cứ môi trường để đối chiếu |
| CREDS | Đường dẫn file đăng nhập CQL/TLS riêng, không chứa mật khẩu trực tiếp trong câu lệnh | Audit, lập plan và apply dùng khi cần kết nối Cassandra |
| REVIEW | Đường dẫn file để bạn nhập xác nhận Manual | Mở bằng nano và đưa cho review-manual |
| `export CIS_MANUAL_REVIEW="$REVIEW"` | Báo cho các lệnh Python tiếp theo dùng đúng file REVIEW | Audit ghi biểu mẫu vào đó, review-manual đọc biểu mẫu đó |
| `mkdir -p artifacts` | Tạo thư mục chứa kết quả nếu chưa có | Chuẩn bị nơi tạo SESSION |
| `mktemp -d .../run-demo-XXXXXX` | Tạo một thư mục mới có tên riêng. XXXXXX tự được thay bằng ký tự ngẫu nhiên, không cần sửa tay | Tránh ghi đè một phiên demo trước |
| SESSION | Đường dẫn thư mục mới vừa tạo, chứa toàn bộ hồ sơ của một chu trình demo | Đặt nơi lưu baseline, drift, after và các plan/receipt |
| BASE | Thư mục kết quả trước khi tạo lỗi | Audit đầu ghi vào đây, fault-plan đọc từ đây |
| PREFAULT | Audit lại sát lúc tạo fault nếu BASE đã quá 15 phút | Giữ PASS Manual còn hiệu lực, làm đầu vào fault-plan mới |
| DRIFT | Thư mục kết quả sau khi tạo lỗi | Audit lần hai ghi vào đây, plan sửa lỗi đọc từ đây |
| AFTER | Thư mục kết quả sau khi đã khắc phục | Audit cuối ghi vào đây để kiểm tra lại |
| VERIFY | Lượt audit chốt sau khi đã duyệt mục Manual còn lại | Kiểm chứng kế thừa và xem HTML mới |
| TARGETS | Tên node sẽ bị tạo lỗi hoặc được sửa trong ví dụ | Truyền vào --targets của fault-plan/plan, không tự giới hạn lệnh audit --all |
| `echo ...` | In đường dẫn SESSION để bạn biết kết quả nằm ở đâu | Không kiểm tra hoặc thay đổi node |

TARGETS mặc định ở đây là cass-dev1 để demo nhanh trên một máy. Audit --all
vẫn kiểm tra đầy đủ ba node trong inventory. Nếu lượt thay đổi đã chọn cả ba
node, đặt TARGETS="cass-dev1,cass-dev2,cass-int3" trước khi lập fault-plan và
dùng cùng giá trị tới khi khắc phục xong. Gõ tên node đúng như inventory,
không thay bằng tên user TV1/TV2.

Ví dụ SESSION được in là /home/labadmin/projects/.../artifacts/run-demo-Ab12Cd,
thì BASE là thư mục baseline bên trong đó. BASE, DRIFT và AFTER chỉ là tên
giúp nhớ trước lỗi, đang có lỗi và sau sửa, không phải ba máy khác nhau.

TV1–TV3 thay ba đầu vào bằng bản cá nhân đã cấp, không lấy credential owner:

```bash
INV="$HOME/.config/cis-lab/inventory.yml"
POLICY="$HOME/.config/cis-lab/policy.yml"
CREDS="$HOME/.config/cis-lab/credentials.json"
```

Cùng cụm phải thống nhất source và nội dung policy, khác danh tính kết nối.
Giữ cùng terminal SSH trong cả chu trình để các biến còn tồn tại. Mở terminal
mới thì khai báo lại đúng giá trị, không lấy nhầm run cũ để apply.
Không chạy lại khối tạo SESSION giữa chừng, vì sẽ chuyển các biến sang một
phiên mới, tách khỏi các plan/receipt của phiên đang làm.

### 6.4. Audit toàn bộ

Luồng thực hiện: CLI chọn mã → SSH tới node → collect của tiêu chí → trả dữ
liệu về controller → evaluate đối chiếu CIS/policy → evidence/results/report.
Audit không tự remediation khi thấy FAIL.
Mục tiêu của bước này là biết trạng thái ban đầu của cụm. Chạy một lần:

```bash
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become \
  --out "$BASE" --color always
```

Đọc từng phần của lệnh:

| Phần lệnh | Nghĩa là gì? |
| --- | --- |
| `python -m demos.audit` | Bắt đầu kiểm tra cấu hình hiện tại |
| `--all` | Chọn đủ 20 mã tiêu chí |
| `--inventory "$INV"` | Đọc danh sách node và cách SSH từ file đã gán cho INV |
| `--policy "$POLICY"` | Đọc căn cứ môi trường đã được duyệt từ file POLICY, không tự thay quyền trên node |
| `--credentials-file "$CREDS"` | Đọc thông tin đăng nhập CQL/TLS từ file riêng |
| `--become` | Cho collector dùng quyền sudo đã được cấp trên node để đọc các thông tin cần thiết. Không tự cấp sudo mới |
| `--out "$BASE"` | Lưu kết quả lần này vào thư mục baseline của SESSION |
| `--color always` | Luôn dùng màu khi in trạng thái lên terminal |

Ví dụ --inventory "$INV" được shell thay thành --inventory rồi tới đường dẫn
/home/labadmin/projects/cis-cassandra-full/inventories/azure.yml đã gán ở trên.
Bạn không cần viết lại đường dẫn dài trong mỗi lệnh.

Chạy xong sẽ có bảng PASS/FAIL/NEEDS_REVIEW/ERROR trên terminal, các file kết
quả trong BASE và file xác nhận Manual tại REVIEW. Đây là kết quả thật của
lần kiểm tra, không phải lệnh cố làm cho hệ thống đạt.

Thay --all bằng --control 4.1 khi muốn chọn một mã. Bốn module và lệnh độc lập
dưới đây dùng lại INV/POLICY/CREDS đã khai báo, mỗi lệnh tạo thư mục kết quả mới.
Chọn module cần chạy, không cần chạy thêm cả bốn nếu đã audit --all.
--module chọn một nhóm tiêu chí. --control chọn một hoặc nhiều mã cách nhau
bằng dấu phẩy, ví dụ 4.1 hoặc 4.1,4.2. Không dùng cùng lúc --all, --module và
--control. Tất cả các lựa chọn đều chạy trên các node phù hợp trong inventory.

| Thành viên | Module dùng trong lệnh | Các mã |
| --- | --- | --- |
| TV1 | platform | 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 3.4 |
| TV2 | auth | 2.1, 2.2, 3.1, 3.2 |
| TV3 | access | 3.3, 3.5, 3.6, 3.7, 3.8 |
| TV4 | observability_tls | 4.1, 4.2, 5.1, 5.2 |

```bash
# TV1
python -m demos.audit --module platform \
  --inventory "$INV" --policy "$POLICY" --credentials-file "$CREDS" \
  --become --out "$(mktemp -d "$PWD/artifacts/run-tv1-XXXXXX")" --color always

# TV2
python -m demos.audit --module auth \
  --inventory "$INV" --policy "$POLICY" --credentials-file "$CREDS" \
  --become --out "$(mktemp -d "$PWD/artifacts/run-tv2-XXXXXX")" --color always

# TV3
python -m demos.audit --module access \
  --inventory "$INV" --policy "$POLICY" --credentials-file "$CREDS" \
  --become --out "$(mktemp -d "$PWD/artifacts/run-tv3-XXXXXX")" --color always

# TV4
python -m demos.audit --module observability_tls \
  --inventory "$INV" --policy "$POLICY" --credentials-file "$CREDS" \
  --become --out "$(mktemp -d "$PWD/artifacts/run-tv4-XXXXXX")" --color always
```

Trong bốn lệnh trên, --out "$(mktemp -d ...)" vừa tạo thư mục trống có tên
riêng, vừa đưa đường dẫn đó cho --out. Nếu muốn dễ theo dõi hơn, có thể tách
thành hai dòng như ví dụ chỉ kiểm tra 4.1 sau đây:

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-4-1-XXXXXX")"
python -m demos.audit --control 4.1 \
  --inventory "$INV" --policy "$POLICY" --credentials-file "$CREDS" \
  --become --out "$OUT" --color always
```

OUT là tên biến tự đặt cho một thư mục kết quả, giống BASE nhưng không chỉ
thời điểm trước lỗi. Muốn kiểm tra cặp 4.1/4.2 thì thay --control 4.1 thành
--control 4.1,4.2 và dùng thư mục OUT mới. Ví dụ chỉ kiểm 4.1 không có mục M
nên file xác nhận Manual được làm mới thành danh sách rỗng.

--all không đi với --limit. Một lượt đủ 20 mã trên ba node tạo 50 bản ghi.
Đầu ra nằm trên controller. Audit giữ bảng kết quả màu ngắn trên terminal,
không in snapshot quyền, hash và ACL nội bộ. Mỗi audit cập nhật đúng một file
REVIEW. Mục đã được xác nhận hợp lệ có thể giữ PASS theo mục 8.8. Mục mới hoặc
thay đổi thì chờ rà soát. Sau khi sửa và lưu YAML, thêm --confirm-manual vào
lệnh audit tiếp theo để vừa xác nhận vừa thu thập lại. Audit không có cờ đó
không coi câu trả lời mới gõ là đã duyệt và sẽ làm mới biểu mẫu.

```bash
python -m demos.audit report --input "$BASE/results.json" --terminal
python -m demos.audit report --input "$BASE/results.json" --out "$BASE/report.pdf"
```

Hai lệnh report chỉ đọc kết quả đã lưu, không SSH để audit lần nữa. --input
ở đây là file JSON cần đọc, --terminal là xem lại bảng trên terminal, còn
--out .../report.pdf là lưu bản PDF tại đường dẫn đã chỉ định. Nếu muốn xem
kết quả sau khi đã duyệt Manual, dùng file final-results.json được lệnh
review-manual in ra, không dùng lại results.json gốc đang chờ duyệt.

results.json giữ kết luận gốc, evidence/ giữ bằng chứng node/mã, run.json giữ
source/input/phạm vi. findings.json là các mục cần xử lý, review-requests.json
chỉ checklist M, remediation-input.json tham chiếu run cho planner.
File REVIEW là biểu mẫu đang thao tác, tách khỏi các kết quả audit gốc.
Sau audit, xem [mục 8](#8-manual) để điền file này và chạy review-manual.

Mã thoát: 0 PASS, 1 có FAIL, 2 có ERROR/đầu vào lỗi, 3 còn NEEDS_REVIEW. Không
dùng set -e cho chu trình demo mà không xử lý các mã này. Chỉ tiếp tục tạo
fault khi 4.1/4.2 đạt kỹ thuật trên phạm vi kiểm tra. M chờ review nhưng
technical_status=PASS vẫn đủ điều kiện kỹ thuật để lập fault-plan.

### 6.5. Mở HTML từ laptop qua SSH tunnel

Ngay từ lúc SSH ở mục 6.1, có thể dùng lệnh này thay cho lệnh SSH thường:

```powershell
ssh -F "$env:USERPROFILE/.config/cis-lab-azure/20261213/ssh_config" -L 8765:127.0.0.1:8765 -o ExitOnForwardFailure=yes ctrl-dev
```

Giữ phiên SSH này. Trên controller, sau khi tạo SESSION, chạy web server riêng
cho thư mục kết quả. Không cần mở cổng 8765 trên Azure:

```bash
python -m http.server 8765 --bind 127.0.0.1 --directory "$SESSION" >"$SESSION/http.log" 2>&1 &
REPORT_PID=$!
```

Trên trình duyệt laptop mở http://127.0.0.1:8765/baseline/report.html sau audit
BASE, hoặc http://127.0.0.1:8765/after/report.html sau audit AFTER. Nếu đã
review thì dùng final-report.html trong thư mục kết quả lệnh review-manual
vừa in ra. Với --out "$AFTER/reviewed", đường dẫn là
http://127.0.0.1:8765/after/reviewed/final-report.html.
Nếu audit thêm VERIFY="$SESSION/verify", xem http://127.0.0.1:8765/verify/report.html.

Kết thúc quay, chạy kill "$REPORT_PID" trên controller rồi exit để đóng
tunnel. Không dùng killall/pkill để tránh dừng server của người khác.

## 7. Tạo fault rồi remediation và audit lại

### 7.1. Có bao nhiêu fault?

Hiện hỗ trợ **4 mã fault**, chia hai lượt riêng. Quy trình 7.2–7.5 dưới đây
dành cho **2 mã logging/audit**. Lượt CQL 3.1/3.3 ở phần 7.6.

| Mã | Fault làm gì?                                  | Phạm vi                 |
| --- | ------------------------------------------------ | ------------------------ |
| 3.1 | Tạo role thử NOLOGIN có SUPERUSER ngoài danh sách duyệt | Cấp cụm, qua cass-dev1 |
| 3.3 | Tạo role thử NOLOGIN không cần thiết ngoài policy | Cấp cụm, qua cass-dev1 |
| 4.1 | Đặt ROOT logging OFF trong Logback và runtime | Từng node được chọn |
| 4.2 | Đặt audit_logging_options.enabled=false        | Từng node được chọn |

Với TARGETS="cass-dev1" ở phần chuẩn bị, lượt logging/audit có **2 thao tác**,
mỗi mã một thao tác trên cass-dev1. Nếu chọn cả ba node thì có 2 mã × 3 node
= **6 thao tác**, sau audit dự kiến 6 bản ghi FAIL tương ứng nếu fault được
áp dụng đủ và chưa được khôi phục. Từ action trong output nghĩa là thao tác.
Không hỗ trợ tạo fault cho 16 mã còn lại. Không tạo ERROR hoặc NEEDS_REVIEW
giả bằng cách sửa JSON. Các mục M khác vẫn có thể NEEDS_REVIEW đúng quy trình.

Lượt 4.1/4.2 thay cấu hình thật và có restart dịch vụ. Lượt 3.1/3.3 tạo role
thử thật trong Cassandra, không cần restart chỉ để tạo các role này.
Chỉ chạy trong lượt CHANGE
đã điều phối, không chạy chồng với người khác. Không restore snapshot chỉ để
bắt đầu chu trình này. Giữ nguyên quyền/tài khoản, auth và TLS của nhóm.

### 7.2. Lập kế hoạch và tạo hai fault logging/audit

Mục tiêu: tắt logging/audit trên node đã chọn để xem audit có phát hiện được
không. Có hai bước tách nhau: **fault-plan chỉ lập danh sách việc sẽ làm,
apply mới thực sự tạo lỗi**. Đầu vào phải là BASE của lượt audit còn mới.

```bash
python -m demos.remediation fault-plan --input "$BASE" \
  --controls 4.1,4.2 --targets "$TARGETS" \
  --credentials-file "$CREDS" --become --ttl 900 \
  --out "$SESSION/fault-plan.json"
```

| Phần lệnh | Nghĩa là gì? |
| --- | --- |
| `fault-plan` | Lập kế hoạch đưa các tiêu chí được chọn về trạng thái không đạt. Chưa tắt logging/audit |
| `--input "$BASE"` | Đọc thư mục kết quả trước lỗi. Chương trình đọc cả kết quả và bằng chứng bên trong, không chỉ một chữ PASS |
| `--controls 4.1,4.2` | Chỉ tạo lỗi cho hai mã 4.1 và 4.2 |
| `--targets "$TARGETS"` | Chỉ thực hiện trên node có tên trong TARGETS, ví dụ cass-dev1 |
| `--credentials-file "$CREDS" --become` | Dùng thông tin đăng nhập và quyền đọc/kiểm trạng thái node đã cấp |
| `--ttl 900` | Nếu fault còn hoạt động tới hạn, watchdog sẽ cố phục hồi khẩn cấp sau 900 giây, tức 15 phút. Không đặt này để kéo dài hạn của plan |
| `--out "$SESSION/fault-plan.json"` | Lưu kế hoạch vào file fault-plan.json của SESSION |
| `show-plan --plan ...` | Chỉ dùng khi muốn xem lại sau đó. fault-plan đã tự in bảng, không cần chạy tiếp ngay |

--input trong lệnh plan là một **thư mục audit**, khác --input của report là
một **file kết quả JSON**. --out của fault-plan là **file kế hoạch**, còn
--out của audit là **thư mục kết quả**. Xem loại đầu ra của lệnh đang chạy,
không thay tất cả đường dẫn thành cùng một file.

Đọc bảng kế hoạch trước khi apply:

| Bảng in ra | Bạn cần kiểm tra gì? |
| --- | --- |
| Mã CIS và máy đích | Đúng 4.1/4.2 và đúng TARGETS đã chọn |
| Thao tác | Có tắt logging và tắt audit như bạn định thử không |
| Tổng thao tác | Một node thường là 2, ba node thường là 6 |
| Bị chặn / blocked | Phải bằng 0 trước khi tiếp tục. Có mục bị chặn thì đọc lý do và dừng |
| Bỏ qua / skipped | Có tiêu chí chưa đủ điều kiện để tạo lỗi không. Không coi bị bỏ qua là đã tạo lỗi thành công |

Nếu các mục được chọn không đạt kỹ thuật từ đầu, không dùng fault để tạo
thêm lỗi. Hãy xử lý trạng thái hiện có trước. Kế hoạch rỗng không thay đổi gì.
Khi kế hoạch đúng và lượt thay đổi đã được điều phối, chạy:

```bash
python -m demos.remediation apply --plan "$SESSION/fault-plan.json" \
  --credentials-file "$CREDS" --become \
  --out "$SESSION/fault-receipt.json"
```

| Phần lệnh apply | Nghĩa là gì? |
| --- | --- |
| `apply` | Thực hiện đúng các thao tác có trong kế hoạch |
| `--plan "$SESSION/fault-plan.json"` | Chọn kế hoạch tạo lỗi vừa xem. Chưa phải kế hoạch sửa lỗi |
| `--credentials-file "$CREDS" --become` | Kết nối/thực hiện bằng quyền đã cấp. Không tự tạo tài khoản hoặc quyền mới |
| `--out "$SESSION/fault-receipt.json"` | Ghi hồ sơ những gì đã thực hiện, có hoàn tất hay không. Receipt là hồ sơ thực thi, không phải kết quả audit |

Đến lệnh apply, node mới thực sự bị thay đổi. Không chạy lại cùng apply nhiều
lần vì chưa thấy chữ FAIL. Muốn biết tiêu chí có FAIL phải chạy audit ở 7.3.

Terminal yêu cầu token hash của đúng plan. Người vận hành đọc và nhập để xác
nhận. Không dùng lại token/approval của phiên cũ. TTL 900 giây là watchdog
phục hồi khẩn cấp cho fault, không phải cam kết mọi thao tác hoàn thành trong
15 phút. Sau apply, làm tiếp phần audit/sửa ngay và kiểm receipt nếu có lỗi.
Planner chỉ nhận lượt audit live còn mới trong 15 phút. Nếu việc đọc và duyệt
Manual mất lâu, thu baseline mới trước fault-plan, không sửa timestamp hoặc
dùng lại plan đã hết hạn. M đang chờ xác nhận không cản fault nếu kỹ thuật đạt.

### 7.3. Audit mới để phát hiện sai lệch

Chạy cùng cách kiểm tra như baseline, nhưng đổi nơi lưu từ BASE sang DRIFT:

```bash
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become \
  --out "$DRIFT" --color always
```

--out "$DRIFT" nghĩa là lưu riêng kết quả sau khi tạo lỗi. Lệnh không đọc
kết quả baseline để đoán, mà kết nối lại và thu dữ liệu mới từ các node.
Với ví dụ một node, tìm hai dòng 4.1/4.2 của cass-dev1 để xem lỗi được phát
hiện. Các node chưa bị thay đổi vẫn được audit theo trạng thái của chúng.

Mong đợi FAIL ở 4.1/4.2 trên các node đã tạo lỗi. ERROR là lỗi thu thập cần
điều tra, không phải một fault thành công. Giữ bằng chứng của lượt DRIFT để
làm đầu vào remediation, không dùng BASE đang PASS để lập phương án sửa.

### 7.4. Remediation từ đúng lượt phát hiện lỗi

Remediation nghĩa là khắc phục điều kiện chưa đạt. Ví dụ ở đây là bật lại
logging/audit theo yêu cầu đã chọn, rồi kiểm tra trạng thái sau thực hiện.
Lại có hai bước: **plan chỉ lập cách sửa, apply mới thực sự sửa node**.

Luồng: planner đọc DRIFT → gọi plan của 4.1/4.2 → kiểm trạng thái hiện tại →
người vận hành xác nhận → prepare mô tả thao tác → runtime ghi/restart/hậu kiểm.

```bash
python -m demos.remediation plan --input "$DRIFT" \
  --controls 4.1,4.2 --targets "$TARGETS" \
  --credentials-file "$CREDS" --become \
  --out "$SESSION/repair-plan.json"
```

| Phần lệnh | Nghĩa là gì? |
| --- | --- |
| `plan` | Đọc phát hiện và lập kế hoạch khắc phục. Khác fault-plan là lập kế hoạch tạo lỗi |
| `--input "$DRIFT"` | Đọc lượt audit đã phát hiện lỗi, không đọc BASE vốn đang đạt trước khi tạo lỗi |
| `--controls 4.1,4.2` | Chỉ xem xét sửa hai mã này. Không tự sửa cả 20 mã |
| `--targets "$TARGETS"` | Sửa trên node đã chọn. Với ví dụ hiện tại là cass-dev1 |
| `--credentials-file "$CREDS" --become` | Đọc thông tin kết nối và kiểm quyền/trạng thái hiện tại |
| `--out "$SESSION/repair-plan.json"` | Ghi kế hoạch sửa vào file riêng. Không ghi đè fault-plan.json |

Đọc bảng kế hoạch giống bước tạo lỗi: đúng tiêu chí, đúng máy, đúng thao tác,
không bị chặn. Chỉ NEEDS_REVIEW vì đang chờ người xác nhận mà kỹ thuật đã PASS
thì không cần sửa cấu hình, nên không có action remediation cho mục đó.

Khi bảng kế hoạch sửa đúng, chạy:

```bash
python -m demos.remediation apply --plan "$SESSION/repair-plan.json" \
  --credentials-file "$CREDS" --become \
  --out "$SESSION/repair-receipt.json"
```

Lệnh apply giống bước trước nhưng đọc **repair-plan.json**, nên lần này nó
sửa lỗi. Output là **repair-receipt.json**, ghi hồ sơ sửa thay vì hồ sơ tạo
lỗi. Không đưa nhầm fault-plan.json vào đây, vì đó là kế hoạch gây lỗi.
Apply thành công chưa thay thế phép audit, cần làm tiếp 7.5.

Một apply xử lý các action 4.1/4.2 trong plan. Đổi controls thành một mã nếu
muốn sửa riêng từng tiêu chí. Đây là sửa cấu hình theo yêu cầu, không chỉnh
JSON hoặc lấy bản PASS cũ làm kết quả mới.

Các mã nhạy cảm khác cần private inputs/approval ký và giai đoạn riêng trong
[REMEDIATION](REMEDIATION.md). Chỉ M chờ xác nhận nhưng kỹ thuật đã đạt thì
không có cấu hình cần sửa, không dùng remediation để tự duyệt Manual.

### 7.5. Audit toàn bộ sau khắc phục

Mục tiêu: kiểm tra lại bằng cùng 20 tiêu chí và cùng đầu vào như ban đầu.
Chỉ đổi nơi lưu kết quả sang AFTER để giữ cả ba lần kiểm tra:

```bash
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become \
  --out "$AFTER" --color always
```

--out "$AFTER" là thư mục sau sửa. Bạn đối chiếu BASE trước lỗi, DRIFT đang
có lỗi và AFTER sau sửa, không ghi đè ba lần vào cùng thư mục.

4.1 phải trở lại PASS. 4.2 trên node đã bị phát hiện lỗi cần review lại dù
đã bật lại, vì xác nhận cũ của mục đó đã bị hủy khi audit DRIFT. Các mục Manual
không đổi vẫn có thể kế thừa xác nhận còn hiệu lực. Nếu đã duyệt đủ baseline
và chỉ tạo hai fault trên cass-dev1, AFTER thường có 49 PASS/1 NEEDS_REVIEW.
Nếu chưa duyệt baseline thì có thể vẫn là 34 PASS/16 NEEDS_REVIEW. Kết luận
theo dữ liệu thật, không ép số liệu.

Muốn hoàn tất AFTER, mở REVIEW và kiểm tra mục còn NEEDS_REVIEW, thường là
4.2/cass-dev1. Điền câu trả lời/lý do rồi chạy lượt VERIFY mới với
--confirm-manual theo mục 8.6. Không sửa inherited_review của mục đã kế thừa.
Nếu chỉ muốn xuất PDF kết quả gốc, chạy:

```bash
python -m demos.audit report --input "$AFTER/results.json" --out "$AFTER/report.pdf"
```

PDF trên giữ các mục M chưa duyệt là NEEDS_REVIEW. Muốn PDF có kết luận đã
duyệt, thay --input bằng đường dẫn final-results.json mà review-manual vừa
in ra, rồi chọn một đường dẫn PDF khác cho --out.

Nếu apply lỗi giữa chừng, xem status theo plan/receipt và hướng dẫn recovery
trong [REMEDIATION](REMEDIATION.md), không chạy lại plan cũ để đoán. Nếu watchdog
đã phục hồi trước khi sửa, giữ receipt, audit trạng thái mới và ghi rõ watchdog
phục hồi, không nhận đó là remediation đã thực hiện.

### 7.6. Fault CQL 3.1 và 3.3

Sau khi đã dọn lượt logging/audit và audit baseline mới, có thể tạo hai role
thử NOLOGIN để kiểm tra 3.1/3.3. Không trộn bốn mã vào cùng plan vì CQL thay
đổi một lần cấp cụm, logging thay đổi theo node và có cơ chế bảo vệ khác nhau.

```bash
python -m demos.remediation fault-plan --input "$BASE" \
  --controls 3.1,3.3 --targets cass-dev1 \
  --credentials-file "$CREDS" --become --ttl 900 \
  --out "$SESSION/cql-fault-plan.json"
```

Đầu vào BASE phải là audit mới có đủ inventory và kỹ thuật đạt 3.1/3.3.
--controls 3.1,3.3 chọn cặp lỗi role thay vì cặp logging. --targets cass-dev1
chọn node làm đầu mối gửi thay đổi CQL một lần cho cả cụm, không có nghĩa chỉ
cass-dev1 nhìn thấy role mới. --out là file kế hoạch CQL riêng của phiên này.
Plan có hai action qua cass-dev1, nhưng kiểm đủ ba endpoint. Cần approval ký,
không dùng xác nhận token đơn thuần như logging. Xem toàn bộ lệnh ký/apply,
remediation 3.3, status và recovery tại [REMEDIATION mục 10](REMEDIATION.md#10-fault-cql-31-va-33).

Không có backend fault 3.7/3.8, nhưng các mục này có thể cùng FAIL do chính role
ngoài policy đã tạo. Remediation 3.3 dọn role thử sẽ giải quyết các phát hiện
liên quan. Manual cần review mới khi chưa có xác nhận hợp lệ hoặc đã đổi ngữ cảnh.

## 8. Manual

<a id="manual"></a>

M là phương pháp đánh giá của CIS, không có nghĩa không thể tự sửa bằng code.
Trong công cụ này, mục M kỹ thuật PASS cần xác nhận của con người. Xác nhận
còn hiệu lực có thể được kế thừa nếu audit mới xác minh ngữ cảnh không đổi.
Các mục M là 1.1, 1.6, 3.3, 3.5, 3.6, 3.7, 3.8 và 4.2. Một lượt full ba node
có 16 bản ghi M, gồm cả scope node và cluster. Checklist gốc trong mỗi
[thư mục tiêu chí](../controls/) được code đọc, không sửa checklist để duyệt.

### 8.1. Hiểu nhanh trước khi làm

Ví dụ: máy đã bật audit logging nên code kiểm tra được `technical_status: PASS`.
Nhưng tiêu chí 4.2 là Manual, cần bạn xem bằng chứng và xác nhận. Khi bạn chưa
xác nhận, kết quả chung vẫn là NEEDS_REVIEW, nghĩa là đang chờ người kiểm tra.

Bạn làm theo thứ tự này:

```text
Chạy audit → mở file xác nhận → đọc bằng chứng và câu hỏi
          → điền câu trả lời và kết luận → lưu file → audit mới --confirm-manual
```

**Không chỉ đổi NEEDS_REVIEW thành PASS. Phải trả lời các câu hỏi và ghi lý do.**
Sau khi điền, audit --confirm-manual kiểm và ghi nhận các quyết định đã lưu,
rồi thu thập dữ liệu mới. Không cần chạy review-manual riêng. Cờ này là lời
xác nhận của người chạy, không tự điền câu trả lời. Xác nhận được xét kế thừa
theo mục 8.8. Lệnh audit không có cờ vẫn chỉ thu thập và xét các xác nhận cũ.

### 8.2. Bước 1: mở file xác nhận trên controller

Sau khi đã chạy audit ở mục 6, vẫn dùng terminal SSH và venv đó. Chạy:

```bash
REVIEW="${CIS_MANUAL_REVIEW:-$HOME/.config/cis-lab/manual-review.yml}"
nano "$REVIEW"
```

`nano` là trình sửa văn bản ngay trong terminal. Không phải một lệnh audit.
Dòng REVIEW=... phía trên lấy đường dẫn CIS_MANUAL_REVIEW nếu đã đặt trong
phần chuẩn bị. Nếu chưa đặt, nó dùng file mặc định trong home. Còn nano
"$REVIEW" nghĩa là mở file có đường dẫn đó để bạn sửa.
Nếu bạn đã chọn đường dẫn khác bằng --review-file khi audit, thay REVIEW
bằng đúng đường dẫn ấy trước khi mở.

Đây là **một file cố định**, mỗi lần audit hoàn tất sẽ cập nhật chính file này.
Mỗi tài khoản thành viên có file riêng trong home của mình.
File nội bộ manual-review.state.json bên cạnh do công cụ quản lý để giữ hạn
và nguồn xác nhận. Bạn không sửa file nội bộ đó, vẫn chỉ điền một file YAML.

### 8.3. Bước 2: tìm đúng tiêu chí và đúng máy

Ví dụ bạn muốn duyệt **4.2 trên cass-int3**:

1. Trong nano, nhấn Ctrl+W, gõ `control_id: '4.2'`, rồi nhấn Enter.
2. Xem dòng `target` ngay dưới mã tiêu chí. Nếu chưa phải cass-int3, nhấn
   Alt+W để tìm lần xuất hiện tiếp theo, tới khi đúng máy.
3. Kiểm tra bạn đang ở mục có hai dòng sau:

```yaml
control_id: '4.2'
target: cass-int3
```

Cùng mã 4.2 có thể xuất hiện ba lần vì có ba node. Duyệt cass-int3 không tự
duyệt cass-dev1 hoặc cass-dev2. Một số tiêu chí có target là tên cụm vì đánh
giá chung cả cụm. Luôn xem cả control_id và target trước khi sửa.

### 8.4. Bước 3: đọc trước, rồi điền câu trả lời

Trong mục vừa tìm, đọc các phần này:

| Tên trong file | Hiểu đơn giản |
| --- | --- |
| technical_status | Code kiểm tra điều kiện kỹ thuật có đạt không |
| actual | Giá trị code đã thu thập được từ hệ thống |
| expected | Điều kiện cần đạt để đối chiếu |
| evidence | Tên file bằng chứng, nằm trong thư mục audit_dir ghi ở đầu biểu mẫu |
| checklist | Các câu hỏi bạn cần đọc và tự xác nhận |
| answers | Nơi điền câu trả lời cho từng câu hỏi |
| decision | Kết luận của bạn: PASS, FAIL hoặc NEEDS_REVIEW |
| reason | Lý do bạn đưa ra kết luận đó |
| inherited_review | Nguồn xác nhận đã được kế thừa. Chỉ đọc, không sửa |

Ví dụ 4.2: xem actual có `enabled: true` không, đọc bằng chứng được dẫn và
hai câu hỏi trong checklist. Chỉ khi đã kiểm tra đủ và xác nhận phù hợp, mới
điền đạt theo ví dụ dưới. Nếu chưa rõ một câu hỏi, giữ chờ rà soát.

**Trước khi bạn điền**, phần cần sửa của 4.2 sẽ như sau:

```yaml
answers:
  enabled: null
  context: null
decision: NEEDS_REVIEW
reason: ''
```

**Sau khi thực sự kiểm tra và xác nhận cả hai câu đều đạt**, sửa thành:

```yaml
answers:
  enabled: true
  context: true
decision: PASS
reason: "Đã kiểm tra bằng chứng audit logging được bật và cấu hình phù hợp."
```

Đây chỉ là phần trích để minh họa. Sửa các dòng tương ứng trong mục đang mở,
không chép đè cả mục và không xóa các dòng khác. Giữ nguyên khoảng trắng đầu
dòng như file đã tạo. Không dùng phím Tab để thụt dòng.

| Bạn thấy gì? | Cần làm gì? |
| --- | --- |
| `enabled: null`, đã kiểm tra và đồng ý câu hỏi enabled | Đổi thành `enabled: true` |
| `context: null`, đã kiểm tra và đồng ý câu hỏi context | Đổi thành `context: true` |
| Cả hai câu đều được xác nhận và kỹ thuật PASS | Đổi `decision: NEEDS_REVIEW` thành `decision: PASS` |
| `reason: ''` | Viết lý do thực tế giữa hai dấu nháy |
| Chưa kiểm tra xong | Giữ `decision: NEEDS_REVIEW`, có thể để câu trả lời null |

`null` = chưa trả lời. `true` = đồng ý câu hỏi sau khi kiểm tra. `false` =
không đồng ý câu hỏi. Viết true/false thường và **không đặt trong dấu nháy**.
`"true"` là chữ, chương trình không nhận nó là câu trả lời đúng kiểu.

Nếu bạn kết luận không đạt, dùng decision: FAIL, ghi lý do và trả lời đủ mọi
câu bằng true/false. Câu nào không đạt thì false. Nếu chưa đủ thông tin để
kết luận, giữ NEEDS_REVIEW. Nếu technical_status là ERROR, cần xử lý lỗi thu
thập rồi audit lại, không đổi ERROR thành kết luận đạt hoặc không đạt.

Các tiêu chí khác có câu hỏi và tên answers khác. Đọc checklist của chính
mục đó, không chép hai tên enabled/context của 4.2 sang tiêu chí khác.
Bạn chỉ sửa **answers, decision, reason**. Giữ nguyên mọi thông tin còn lại.

### 8.5. Bước 4: lưu và thoát nano

1. Nhấn Ctrl+O để lưu.
2. Nhấn Enter để xác nhận giữ nguyên tên file.
3. Nhấn Ctrl+X để thoát về terminal.

### 8.6. Bước 5: audit lại, đồng thời gửi xác nhận đã lưu

Sau khi thoát nano, copy cả khối sau. NEXT là thư mục mới cho lượt audit:

```bash
NEXT="$(mktemp -d "$SESSION/after-manual-XXXXXX")"
python -m demos.audit --all \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become \
  --review-file "$REVIEW" --confirm-manual --valid-hours 24 \
  --out "$NEXT" --color always
```

| Phần lệnh | Nghĩa là gì? |
| --- | --- |
| --review-file "$REVIEW" | Đọc đúng file YAML đã lưu, trước khi cập nhật nó theo audit mới |
| --confirm-manual | Bạn xác nhận các answers/decision/reason đã điền là nhận xét thật của mình |
| --valid-hours 24 | Xác nhận mới có hiệu lực tối đa 24 giờ từ bằng chứng được duyệt, không tự gia hạn |
| --all | Thu thập lại đủ 20 mã. Cũng có thể chọn --control hoặc --module |
| --out "$NEXT" | Ghi audit mới vào thư mục riêng, không ghi đè kết quả cũ |

Lệnh kiểm biểu mẫu trước. Sai câu trả lời, sửa trường chỉ đọc hoặc chọn nhầm
source/inventory/policy thì dừng và giữ nguyên file để bạn sửa. Không có
quyết định mới thì không tạo thêm một bộ review rỗng, chỉ tiếp tục audit.
Sau khi xác nhận, SSH thu thập dữ liệu mới. Kỹ thuật FAIL/ERROR mới không
thể bị PASS của bằng chứng cũ che đi. Quyết định FAIL của người rà soát cũng
được giữ khi còn hiệu lực, kỹ thuật vẫn PASS và ngữ cảnh không đổi.

Kết quả dùng để trình bày nằm ở "$NEXT/results.json" và "$NEXT/report.html".
Hồ sơ xác nhận của bằng chứng trước được giữ riêng và đường dẫn được in ra,
đồng thời ghi vào run.json của lượt mới. Không có nghĩa audit tự áp dụng cấu hình.

Lần đầu dùng source mới, chạy audit không có --confirm-manual để tạo biểu mẫu
của đúng phiên bản, rồi điền và dùng cờ ở lần tiếp theo. Sau nâng source,
không dùng biểu mẫu/plan cũ để coi như đã rà soát code mới.

**Tùy chọn: chỉ gửi xác nhận mà không thu thập lại.** Lệnh riêng vẫn hỗ trợ:

```bash
python -m demos.audit review-manual --file "$REVIEW" --confirm --valid-hours 24 --color always
```

| Phần lệnh | Nghĩa là gì? |
| --- | --- |
| `python -m demos.audit` | Mở chương trình chung phụ trách audit và kết quả |
| `review-manual` | Chọn chức năng đọc xác nhận của con người. Không phải chạy audit trên node |
| `--file "$REVIEW"` | Đọc đúng file YAML bạn vừa sửa bằng nano |
| `--confirm` | Bạn xác nhận các câu trả lời và nhận xét đã điền là thật. Không có nghĩa tự chọn PASS cho tất cả |
| `--color always` | In trạng thái có màu để dễ nhìn |
| `--valid-hours 24` | Xác nhận có hiệu lực tối đa 24 giờ tính từ lúc thu thập bằng chứng. Có thể chọn 1 đến 168 giờ |

Lệnh không cần --inventory, --policy hoặc --credentials-file, vì nó đọc ngữ
cảnh của lượt audit đã được ghi trong biểu mẫu, không kết nối lại tới node.

Lệnh này đọc file bạn vừa sửa và in kết quả cuối. **Không cần chạy audit lại
để lấy PASS sau khi điền file.** Đây là bước xác nhận bằng chứng đã có, không
phải bước thu thập lại trên node. --confirm có nghĩa bạn xác nhận các nhận xét
vừa điền là của mình, không phải phê duyệt thay đổi cấu hình máy.

Ví dụ bạn chỉ duyệt 4.2 của cass-int3 thì chỉ mục đó chuyển sang PASS. Những
mục chưa duyệt vẫn NEEDS_REVIEW. Muốn duyệt tiếp, mở lại cùng file, điền các
mục tiếp theo, giữ các quyết định trước còn muốn đưa vào kết quả rồi chạy
lại lệnh review-manual trên.

Chương trình tự lưu kết quả và nhận xét cùng lượt audit trong final-results.json,
final-report.html và manual-review-records.json. Bạn không cần sửa các file
này. Nếu duyệt bổ sung, chương trình lưu bản tổng hợp mới trong thư mục
manual-final để giữ bản trước. Đường dẫn kết quả cuối được in trên terminal.
Audit gốc vẫn giữ nguyên, vì vậy xem đúng kết quả cuối vừa được in.

### 8.7. Nếu gặp thông báo lỗi thì kiểm tra gì?

| Tình huống | Cách kiểm tra và sửa |
| --- | --- |
| Đã chọn PASS nhưng một câu trong answers vẫn null | Xem lại câu hỏi, chỉ đổi sang true nếu đã kiểm tra và đồng ý. Chưa kiểm tra thì đưa decision về NEEDS_REVIEW |
| Đã chọn PASS nhưng có câu trả lời false | Không chọn PASS. Xem lại căn cứ để kết luận FAIL hoặc giữ NEEDS_REVIEW nếu chưa rõ |
| Đã chọn PASS/FAIL nhưng reason còn trống | Điền lý do thực tế |
| Đã gõ `"true"` hoặc `"false"` | Bỏ dấu nháy để thành true hoặc false |
| Kỹ thuật đang FAIL hoặc NEEDS_REVIEW mà bạn chọn PASS | Xử lý điều kiện chưa đạt hoặc thiếu căn cứ, rồi audit mới. Không sửa technical_status |
| Đã xóa dòng, đổi mã/máy hoặc thay bằng chứng | Dừng duyệt, đối chiếu file gốc. Nếu không khôi phục đúng nội dung thì audit mới để tạo lại biểu mẫu |

Nếu một mục điền sai, lệnh từ chối cả lần tổng hợp, chưa công bố các xác nhận
khác trong lần chạy đó. Sửa mục sai, lưu file rồi chạy audit mới --confirm-manual
hoặc lệnh review-manual riêng.
Không sửa results.json hoặc checklist gốc để né lỗi. Agent không tự trả lời
hoặc xác nhận thay người kiểm tra.

### 8.8. Audit lại có giữ PASS Manual không?

**Có, nếu đã xác nhận bằng audit --confirm-manual hoặc review-manual,
còn hiệu lực và ngữ cảnh không đổi.**
Audit vẫn SSH thu thập dữ liệu mới. Công cụ so sánh theo từng mã/target:
đúng máy thật và phạm vi, inventory/policy, phiên bản source/checklist, dữ liệu
liên quan đã thu thập. Không so sánh mã run, thời gian chạy hay độ lệch NTP
dao động thông thường. Thứ tự hiển thị danh sách không làm mất xác nhận.

| Trường hợp mới | Trạng thái và việc cần làm |
| --- | --- |
| Kỹ thuật PASS, xác nhận còn hiệu lực và ngữ cảnh không đổi | PASS, lý do ghi kế thừa, giữ người/thời điểm duyệt gốc |
| Chưa duyệt, hết hạn, mất hồ sơ gốc hoặc có thay đổi | NEEDS_REVIEW, đọc bằng chứng mới rồi xác nhận lại |
| Kỹ thuật FAIL | FAIL, hủy xác nhận cũ của đúng mục đó |
| Thu thập ERROR | ERROR, không dùng PASS cũ để che lỗi |
| Đã phát hiện lỗi rồi cấu hình được khắc phục về giá trị cũ | Vẫn cần review mới cho mục bị lỗi, không hồi sinh xác nhận đã hủy |

Ví dụ đã duyệt đủ 16 mục rồi audit lại ngay thì có thể có 50 PASS. Tạo lỗi
4.1/4.2 trên cass-dev1 và audit sẽ hủy xác nhận 4.2/cass-dev1. Sau khắc phục,
chỉ mục đó cần duyệt lại nếu các mục khác vẫn đủ điều kiện kế thừa. Mục có
inherited_review giữ câu trả lời cũ để bạn đọc, mục cần review mới có answers
null. Muốn chủ động yêu cầu rà soát lại một mục đang kế thừa, đổi decision
thành NEEDS_REVIEW rồi chạy audit mới --confirm-manual.

Mặc định hiệu lực tối đa 24 giờ từ bằng chứng gốc, không tự gia hạn khi kế thừa.
Đây là lựa chọn vận hành của công cụ, không phải thời hạn do CIS quy định.
Ngữ cảnh chưa thu đủ thì không được kế thừa. Công cụ không theo dõi liên tục
và không chứng minh được một thay đổi bên ngoài đã diễn ra rồi hoàn nguyên
giữa hai lượt audit. Nhu cầu kinh doanh thay đổi ngoài dữ liệu quan sát cần
người có trách nhiệm thu hồi xác nhận và rà soát lại.

Muốn quay từ trạng thái chưa duyệt, chạy lệnh dưới **trước lượt audit mới**:

```bash
python -m demos.audit review-reset --file "$REVIEW"
```

Lệnh chỉ thu hồi cache cho lượt sau, không sửa báo cáo/evidence lịch sử, không
thay đổi node. Cache và file YAML thuộc riêng người chạy, không chia sẻ xác
nhận giữa các user. Cache live có kiểm toàn vẹn cục bộ, không thay chữ ký độc
lập của người rà soát. Xác nhận fixture không dùng cho audit VM thật.

Nếu muốn chỉ kiểm tra lại tám mã M, dùng lệnh dưới sau khi đã khai báo
INV/POLICY/CREDS ở mục 6:

```bash
python -m demos.audit --control 1.1,1.6,3.3,3.5,3.6,3.7,3.8,4.2 \
  --inventory "$INV" --policy "$POLICY" --credentials-file "$CREDS" \
  --become --out "$(mktemp -d "$PWD/artifacts/run-manual-XXXXXX")" --color always
```

Đây là audit mới chỉ có M, không phải full 20 mã và không thay thế AFTER full.

### 8.9. Không cần in toàn bộ kế hoạch

Phần hash, ACL, mode/UID/GID và protected state trong plan dùng chống drift,
bảo vệ quyền thành viên và kiểm trước apply. Không xóa khỏi hồ sơ. Lệnh plan
và fault-plan mặc định chỉ in bảng thao tác, blocked/skipped và nơi lưu file.

```bash
python -m demos.remediation show-plan --plan "$SESSION/fault-plan.json"
# Chỉ khi cần điều tra sâu mới bật phần chi tiết đầy đủ.
python -m demos.remediation show-plan --plan "$SESSION/fault-plan.json" --details
```

Không cần chạy json.tool để đổ cả hồ sơ ra terminal khi quay demo. Xác nhận
Manual và approval cho fault/remediation là hai việc khác nhau.

## 9. Nhận source, kiểm thử và bàn giao

Nhận đúng commit owner đã chốt trên nhánh riêng, giữ an toàn công việc chưa
lưu trước khi merge. Source ở laptop và controller là hai bản riêng, không
tự đồng bộ. Không đổi checkout/venv đang được người khác dùng. Quy định phân
công, quyền sửa và lượt thay đổi nằm duy nhất trong [AGENTS](../AGENTS.md).

Đọc CIS.md → EXPLAIN.md → audit.py/remediation.py của phần được giao. Chuẩn bị
inventory/credential của mình, cùng nội dung policy và phiên bản source đã
chốt. Kiểm thử offline trên Linux bằng:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q tests
```

Test source không thay bằng chứng audit thật. Kịch bản trình bày đi từ yêu cầu
CIS tới bằng chứng, phát hiện, khắc phục được phép và audit mới. Giải thích
Manual và giới hạn, không lấy kết quả lịch sử thay lượt nghiệm thu mới.

Bàn giao commit/source, lệnh/đầu vào/phạm vi, kết quả/evidence, nhận xét Manual
và trạng thái lab. Báo cáo cá nhân theo nơi được giao trong AGENTS. Không sửa
JSON cho đẹp hoặc dùng fixture như bằng chứng VM thật.

## 10. Chọn đúng tài liệu

| Cần làm gì?                                                           | Đọc ở đâu?                               |
| ------------------------------------------------------------------------ | --------------------------------------------- |
| Tìm file, chạy audit/plan/apply cơ bản, review Manual                | Tài liệu này                               |
| Đầu vào 20 backend, ký duyệt, fault/recovery và xử lý giao dịch | [REMEDIATION](REMEDIATION.md)                  |
| Cài controller/node và dựng cụm mới                                 | [DEPLOYMENT](DEPLOYMENT.md)                    |
| Truy cập lab hiện có, topology và snapshot/restore                   | [LAB](LAB.md)                                  |
| Phân công, quyền sửa và quy tắc phối hợp                         | [AGENTS](../AGENTS.md)                         |
| Những thay đổi và phép kiểm chứng đã làm                       | [Nhật ký hiện hành](WORKLOG-2026-12-18.md) |
