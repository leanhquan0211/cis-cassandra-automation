# AGENTS.md — Quy tắc bắt buộc dành cho AI Agent hỗ trợ các thành viên

> **MỤC ĐÍCH TÀI LIỆU:**
> Tài liệu này là bản quy ước kỹ thuật tối cao dành cho các AI Agent (ChatGPT, Claude, Gemini, Copilot, Cursor, Windsurf, v.v.) đang hỗ trợ bất kỳ thành viên nào trong nhóm 4 người (`TV1`, `TV2`, `TV3`, `TV4`).
> Mọi Agent khi làm việc với repository **BẮT BUỘC PHẢI ĐỌC** quy tắc dưới đây.
> Phân quyền mã nguồn và điều phối lab giúp giảm xung đột; không được hiểu rằng
> mỗi thành viên sở hữu riêng một VM hoặc việc phân thư mục bảo đảm không có lỗi tích hợp.

Đây là nơi lưu **phân công thành viên, quyền sửa mã, giao task và quy tắc phối
hợp**. README mô tả sản phẩm; các tài liệu kỹ thuật trong `docs/` mô tả tiêu chí
và cách vận hành. Không chép lại quy định phân công vào README.

---

## 1. Ranh giới sở hữu File và Thư mục (Zero Cross-Boundary Rule)

Mỗi Agent chỉ được phép tạo, chỉnh sửa và xóa các file nằm trong **vùng sở hữu** của thành viên mà Agent đó đang hỗ trợ. **Tuyệt đối cấm Agent chỉnh sửa file thuộc quyền sở hữu của thành viên khác.**

| Thành viên | Phụ trách chính | Thư mục & File Agent ĐƯỢC PHÉP chỉnh sửa | File CẤM Agent tự ý sửa |
| :--- | :--- | :--- | :--- |
| **TV1** *(Bùi Cao Minh Quân)* | Nền tảng Linux, Bootstrap, Runner chung, Config Renderer | • `bootstrap/`<br>• `ansible/roles/platform/`<br>• `checks/platform/`<br>• `config/render.py`<br>• `cis_lab/cli.py`<br>• `ansible/site.yml` | `checks/auth/`<br>`checks/access/`<br>`checks/observability_tls/`<br>`cis_lab/connection.py`<br>`cis_lab/report.py` |
| **TV2** *(Đoàn Thanh Đệ)* | Xác thực (Auth), Phân quyền cơ bản, Helper CQL | • `ansible/roles/auth/`<br>• `checks/auth/`<br>• `cis_lab/connection.py` | `checks/platform/`<br>`checks/access/`<br>`checks/observability_tls/`<br>`config/render.py` |
| **TV3** *(Đoàn Văn Tài)* | Chính sách (Policy), Rà soát quyền, Report & Schema | • `policies/`<br>• `schemas/`<br>• `checks/access/`<br>• `cis_lab/report.py` | `checks/platform/`<br>`checks/auth/`<br>`checks/observability_tls/`<br>`config/render.py` |
| **TV4** *(Lê Anh Quân)* | Log, Audit Log, Mã hóa đường truyền TLS | • `ansible/roles/observability_tls/`<br>• `checks/observability_tls/` | `checks/platform/`<br>`checks/auth/`<br>`checks/access/`<br>`cis_lab/connection.py`<br>`cis_lab/report.py` |

### 1.1. Phần dùng chung và ngoại lệ tích hợp

* TV1 phụ trách thêm các tệp điều phối `cis_lab/__main__.py`,
  `cis_lab/contracts.py`, `cis_lab/assessment.py`; thay đổi contract phải phối hợp
  với TV3 và các module sử dụng nó. TV3 phụ trách role xuất dictionary tại
  `ansible/roles/access_policy/` cùng vùng policy/access hiện có.
* `cis_lab/presentation.py` là phần hiển thị dùng chung của runner và báo cáo;
  TV1/TV3 phối hợp khi sửa. Màu không được thay trạng thái kết quả, A/M hoặc
  scope. Đợt tích hợp hiện tại được phép đồng bộ terminal/HTML/PDF và kiểm thử.
* `README.md`, `docs/`, `inventories/`, các tệp requirements, kiểm thử tích hợp
  tại `tests/` và phần chuẩn bị audit dùng chung cần được chủ repository điều
  phối, có người phụ trách liên quan rà soát; không tự nhận quyền sở hữu các tệp này.
* Chủ repository có thể **chỉ định rõ** một đợt sửa xuyên phần để tích hợp. Khi
  đã có chỉ định trong phiên làm việc, Agent được thực hiện đúng phạm vi đó trên
  nhánh tích hợp và phải ghi vào nhật ký. Không cần hỏi lại cùng một quyền đã cấp.
* Ngày 13/12/2026, chủ repository/TV4 đã cho phép tích hợp cả bốn phần trên
  `integration/full-audit`, sửa lỗi và chuẩn bị audit; chưa cho phép tự đưa vào
  `main` hoặc áp dụng thay đổi nhạy cảm lên VM. Đây không phải quyền áp dụng mọi
  thay đổi cho những phiên làm việc không có cùng phạm vi.
* Việc thành viên tạm ngưng làm việc **không tự cấp quyền** sửa phần của họ.
  Quyền tích hợp nêu trên xuất phát từ chỉ định của chủ repository.

---

## 2. Quy tắc quản lý Cấu hình `cassandra.yaml` (Namespace Separation)

**Nghiêm cấm dùng lệnh `grep`, `sed`, `echo >>` để chèn bừa bãi vào file `cassandra.yaml`.**

Khi một Agent viết Ansible role hoặc script khắc phục (Remediation/Apply), Agent chỉ được xuất ra một Dictionary các khóa thuộc namespace của mình:

* **TV1 sở hữu:** `cluster_name`, `seed_provider`, `data_file_directories`, `commitlog_directory`, `saved_caches_directory`, `endpoint_snitch`, `allocate_tokens_for_local_replication_factor`.
* **TV2 sở hữu:** `authenticator`, `authorizer`, `role_manager`.
* **TV3 sở hữu:** `listen_address` hoặc `listen_interface`, `network_authorizer`, `rpc_address`.
* **TV4 sở hữu:** `audit_logging_options`, `server_encryption_options`, `client_encryption_options`.

Hai khóa topology `endpoint_snitch` và `allocate_tokens_for_local_replication_factor`
được bổ sung trong đợt tích hợp để dựng cụm mới hai DC trước audit. Playbook
`ansible/cluster-configure.yml` ghép dictionary TV1/TV3; chỉ dùng khi dịch vụ
chưa chạy và thư mục dữ liệu còn trống. `ansible/cluster-start.yml` khởi động
cụm mới sau khi người vận hành xem cấu hình. Không dùng các playbook này để
đổi DC, reset hoặc sửa cụm đã có dữ liệu. Inventory dùng chung của Azure là
`inventories/azure.yml`; private key và credential tiếp tục nằm ngoài Git.

> **Cơ chế ghép:** File `config/render.py` (do TV1 quản lý) sẽ làm nhiệm vụ nạp các dictionary trên và merge an toàn vào file `cassandra.yaml` gốc. Nếu Agent của TV4 ghi đè vào `authenticator` hoặc Agent của TV2 sửa `audit_logging_options`, bộ merge sẽ từ chối và báo lỗi vi phạm phân quyền.

---

## 3. Quy tắc tuân thủ Định dạng Kết quả (`schemas/results.json`)

Mọi hàm kiểm tra (Checker) do Agent viết trong thư mục `checks/` **bắt buộc** phải trả về đối tượng `dict` tuân thủ đúng JSON Schema tại `schemas/results.json`:

```python
{
    "schema_version": "1.0",
    "run_id": "run-id-tu-cli",
    "timestamp_utc": "2026-11-06T12:00:00Z",
    "control_id": "4.1",                 # Định dạng chuẩn: ^[1-5]\.[1-8]$
    "owner": "TV4",                      # TV1 | TV2 | TV3 | TV4
    "cis_status": "A",                   # A (Automated) | M (Manual)
    "scope": "node",                     # node | cluster
    "target": "cass-dev1",               # Hostname hoặc IP của target
    "status": "PASS",                    # PASS | FAIL | NEEDS_REVIEW | ERROR | NOT_IMPLEMENTED | NOT_APPLICABLE
    "actual": "Log level is INFO",       # Giá trị thực tế đã che mật khẩu/bí mật
    "expected": "Log level is not OFF",  # Giá trị mong đợi theo policy
    "evidence": "stdout snippet...",     # Log hoặc bằng chứng kiểm chứng
    "policy_ref": "policies/lab.yml",    # Đường dẫn file policy
    "reason": "Giải thích ngắn gọn lý do kết luận",
    "duration_ms": 12.5                  # Thời gian thực thi (ms)
}
```

### Quy tắc gán `status`:
* **`PASS`**: Thỏa mãn 100% điều kiện kỹ thuật và chính sách.
* **`FAIL`**: Không đạt chuẩn an toàn theo benchmark/policy.
* **`NEEDS_REVIEW`**: Thu thập được dữ liệu nhưng thiếu chính sách đối chiếu (ví dụ: phát hiện role người dùng nhưng policy chưa có danh sách phê duyệt). **Tuyệt đối không tự biến NEEDS_REVIEW thành PASS.**
* **`ERROR`**: Không kết nối được tới node, timeout, sai SSH key, lệnh bị crash. **Tuyệt đối không chuyển lỗi kết nối thành PASS hay FAIL.**
* **`NOT_IMPLEMENTED`**: Tiêu chí chưa viết code collector/đánh giá (dùng cho các tiêu chí giai đoạn sau).

---

## 4. Quy tắc Môi trường: Hỗ trợ Máy ảo Cloud thay vì VMware

Mặc dù kế hoạch ban đầu đề cập VMware Workstation Pro, **dự án chính thức chấp thuận việc triển khai toàn bộ máy ảo trên Cloud (AWS, GCP, Azure, DigitalOcean, VPS)** do rào cản phần cứng laptop cá nhân không đủ RAM.

Mọi Agent cần tuân thủ cấu hình mạng Cloud như sau:
1. **Dải mạng khuyến nghị (Private Subnet / VPC):** Cấu hình VPC có dải Private IP `192.168.56.0/24`:
   * `ctrl-dev` (Controller): `192.168.56.10`
   * `cass-dev1` (Cassandra Node 1): `192.168.56.11`
   * `cass-dev2` (Cassandra Node 2): `192.168.56.12`
   * `cass-int3` (Cassandra Node 3): `192.168.56.13`
2. **Nếu Cloud cấp IP ngẫu nhiên:** Cập nhật inventory và `allowed_node_networks`
   trong policy dùng cho lần chạy. `inventories/dev.yml` và `policies/lab.yml` là
   mẫu trong repo; cấu hình vận hành riêng có thể để ngoài Git theo runbook.
   Không hardcode IP thật trong code Python.
3. **Tường lửa (Cloud Security Group):**
   * Chỉ mở cổng `22` (SSH), `7000` (Inter-node cluster), `9042` (CQL transport) **trong nội bộ dải VPC**.
   * **CẤM** mở cổng `7000` và `9042` ra Internet công cộng (`0.0.0.0/0`).
   * **Ngoại lệ được chủ repository/TV4 duyệt ngày 13/12/2026:** cho phép SSH
     từ đúng IP public hiện tại của laptop chủ repository (`/32`) vào riêng
     `ctrl-dev`, qua rule `AllowOwnerSSH` trên `nsg-cis-controller`. Không mở
     SSH cho mọi nguồn hoặc public SSH vào ba node. Khi IP laptop thay đổi,
     cập nhật nguồn của rule hiện có, không tự mở rộng CIDR. Khóa quản trị giữ
     riêng; thành viên khác cần tài khoản, khóa và quyền truy cập riêng.
   * Theo yêu cầu bàn giao của chủ repository trong phiên tích hợp này, có thể
     chuẩn bị truy cập controller cho TV1–TV4 bằng tài khoản/khóa riêng và từng
     IP public `/32` được chủ repository xác nhận. Rule riêng `AllowTV1SSH`...
     chỉ tới TCP 22 của controller, không thay `AllowOwnerSSH`, không mở public
     SSH trên node. Chưa cấp truy cập thật khi chưa có public key và IP cụ thể.

---

## 5. Các điều CẤM TUYỆT ĐỐI (Strictly Prohibited)

1. **CẤM Hardcode mật khẩu hoặc Commit Private Key:**
   * Không bao giờ đưa file `.key`, `.pem`, `.p12`, `.jks`, keystore password vào Git.
   * Mọi output evidence phải được che mật khẩu (masking, ví dụ `password=***`).
2. **CẤM Tắt xác thực để "vượt test" (Bypass Verification):**
   * Trong module TLS (5.1, 5.2): Cấm bật chế độ bỏ qua xác minh SSL (`skip_verification = true`, `insecure = true`).
3. **CẤM Thay đổi phiên bản phần mềm cốt lõi:**
   * Node Cassandra bắt buộc dùng **Cassandra 4.0.19** và **Java 8 (Temurin 8u472)**. Không tự ý nâng cấp lên Cassandra 5.x hoặc Java 11/17 vì sẽ gây sai lệch baseline CIS v1.3.0.
4. **CẤM Tự động Apply mà không có Plan & Approval:**
   * Các thay đổi nhạy cảm (đổi pass, thu hồi superuser, bật TLS) bắt buộc phải qua chu trình: `audit` $\rightarrow$ sinh `plan.json` $\rightarrow$ xác nhận `approval.json` $\rightarrow$ `apply`.
   * Ngoại lệ riêng trong phiên tích hợp ngày 13/12/2026: chủ repository/TV4
     yêu cầu chạy đến AFTER trước khi push và cho phép bỏ bước phê duyệt riêng
     tại mục 5.4 cho lượt này. Được triển khai hardening trên đúng ba node lab
     theo kế hoạch đã chuẩn bị, giữ B0 và ghi nhật ký. Đây không phải phê duyệt
     nội dung policy/Manual, không cho phép bỏ xác minh TLS, nâng phiên bản,
     sửa main hoặc tự cấp quyền cho các lượt sau. Không tạo approval giả.
5. **CẤM Commit trực tiếp lên nhánh `main`:**
   * Agent luôn làm việc trên nhánh tính năng của thành viên:
     * TV1: `feature/platform`
     * TV2: `feature/auth`
     * TV3: `feature/access-policy`
     * TV4: `feature/observability-tls`

   TV1 hiện có nhánh `feature/bui-cao-minh-quan` trên remote; không tự xóa/đổi tên
   nhánh này để khớp tên đề xuất. Đợt tích hợp đã được chủ repository chỉ định dùng
   `integration/full-audit` từ `origin/main`; không biến nhánh tích hợp thành main.

---

## 6. Phân công kiểm thử và trình bày trên lab dùng chung

Phân chia theo **module/tiêu chí**, không chia mỗi người một node riêng. Cả bốn
người được sử dụng cùng controller và ba node trong phạm vi truy cập được cấp.
Mỗi người phải đọc hiểu code phần mình, chạy kiểm thử và giải thích kết quả,
điều kiện policy cùng giới hạn tự động hóa.

| Thành viên | Module / mã tiêu chí | Nhiệm vụ ở giai đoạn tích hợp |
| --- | --- | --- |
| **TV1 — Bùi Cao Minh Quân** | `platform`: **1.1–1.6, 3.4** | Kiểm tra nền tảng cả ba node, phiên bản/JVM/Python và nguồn rà soát cập nhật, UID/GID, tài khoản dịch vụ, sudo/quyền OS, đồng bộ giờ. Giải thích runner, scope và renderer; hỗ trợ dựng lab và kết nối. |
| **TV2 — Đoàn Thanh Đệ** | `auth`: **2.1, 2.2, 3.1, 3.2** | Kiểm tra auth trên cả ba endpoint, quản trị thay thế, superuser ngoài policy, mật khẩu mặc định và lỗi đăng nhập/mạng/TLS. Đọc hiểu dữ liệu CQL và cách phân loại lỗi; phối hợp trước thay đổi auth/password. |
| **TV3 — Đoàn Văn Tài** | `access`: **3.3, 3.5, 3.6, 3.7, 3.8** | Chuẩn bị policy để người có thẩm quyền duyệt, kiểm tra quyền kế thừa, role/superuser và mạng; chuẩn bị thử hai DC của nhóm. Giải thích schema, báo cáo, bằng chứng Manual và luồng thu hồi quyền có chữ ký. |
| **TV4 — Lê Anh Quân** | `observability_tls`: **4.1, 4.2, 5.1, 5.2** | Kiểm tra log/audit trên từng node, TLS liên node/client và xác minh chứng chỉ; giải thích điều kiện tăng cường so với PDF CIS. Là chủ repository điều phối nhánh tích hợp, lịch thay đổi và lượt audit full. |

Không có quy định “một thành viên chỉ chạy checker trên một VM”. Kiểm tra cấp
node phải chạy trên đủ máy thuộc phạm vi nghiệm thu; kiểm tra cấp cụm cần đủ dữ
liệu từ các endpoint liên quan.

### 6.1. Đầu ra bắt buộc khi bàn giao một phần

1. Commit mã nguồn và mã CIS đã kiểm tra; dẫn tới collector/evaluator liên quan.
2. Câu lệnh tái hiện, phiên bản policy, topology và phạm vi máy đã chọn.
3. Thư mục kết quả/mã lần chạy; bằng chứng trường hợp đúng, sai và lỗi thu thập
   phù hợp tiêu chí. Nêu rõ dữ liệu giả lập hay VM thật.
4. Với mục M: nhận xét con người, căn cứ phê duyệt policy, ngoại lệ và việc còn
   thiếu. Không tự đổi nhãn CIS hoặc sửa trạng thái JSON cho đẹp báo cáo.
5. Giải thích ngắn để trình bày: CIS yêu cầu gì, nhóm thêm điều kiện gì, code đọc
   dữ liệu nào, vì sao kết luận, tình huống nào cần rà soát.

Không tự quy định tỷ lệ chấm, mốc nộp hoặc tuyên bố một tỷ lệ hoàn thành nếu chưa
có rubric chính thức và bằng chứng tương ứng.

## 7. Điều phối bốn VM cloud dùng chung

Hạ tầng tích hợp đã tạo trên Azure ngày 13/12/2026, xem `docs/AZURE-LAB.md`.
Các quy tắc dùng chung vẫn áp dụng; không tự sửa/dừng các lab khác trong cùng
subscription. Nhóm riêng là `rg-cis-audit-20261213`. Controller dùng dải private
192.168.57.0/24, ba node Cassandra dùng 192.168.56.0/24, nối VNet peering do quota
không đủ bốn VM trong một vùng. Đã thử hardening và full AFTER theo ngoại lệ
chủ repository cấp trong phiên này; xem `docs/LIVE-VALIDATION-2026-12-13.md`.

B0 `B0-20261213T101812Z` đã được tạo và kiểm chứng khôi phục cả ba node ngày
13/12/2026; xem `docs/CHECKPOINT-B0-2026-12-13.md`. Disk gốc vẫn giữ lại; node
hiện chạy trên disk được tạo từ snapshot B0 và đã hardening. Chưa có B1;
chủ repository sau đó đã duyệt policy và tiêu chí, lưu receipt riêng. Lượt full
sau duyệt có 41 PASS, 9 NEEDS_REVIEW; ba mã 1.2/1.3/1.4 còn thiếu căn cứ cập nhật
hoặc ngưỡng Python, không được tự ép PASS. Ngoại lệ lượt thử không cấp quyền thay đổi
VM cho thành viên hoặc cho các lượt sau.

* Một tài khoản AWS sở hữu tài nguyên không có nghĩa dùng chung root AWS, MFA,
  access key hay private key SSH. Cấp danh tính/quyền phù hợp cho từng người.
  Không phải ai chạy audit cũng cần quyền quản trị AWS.
* Mỗi thành viên dùng tài khoản SSH, thư mục và môi trường Python riêng trên
  controller. Không đổi branch/pull/sửa checkout đang được người khác dùng để chạy.
* Chốt một commit tích hợp và bộ đầu vào được duyệt cho lượt nghiệm thu; giữ ổn
  định code, cấu hình, role/quyền và topology trong thời gian đó.
* Audit chỉ đọc có thể chạy cùng lúc khi lab ổn định, nhưng ưu tiên nối tiếp khi
  đang thử lỗi hoặc log để dễ truy vết. Audit vẫn sinh log và tạo tải.
* Đổi mật khẩu/auth, cấp/thu hồi quyền, bật/tắt audit/TLS, đổi interface/DC hoặc
  restart phải đăng ký lượt thay đổi với người điều phối. Không chạy chồng các
  kịch bản làm thay đổi trạng thái lab.
* Mỗi lượt thay đổi phải ghi người vận hành, mục tiêu/node, thời gian, commit,
  plan/approval khi nhạy cảm, trạng thái trước/sau, cách khôi phục và việc đã bàn
  giao lại lab. Không nhét password/khóa riêng vào nhật ký.
* Đăng ký lượt có thể thực hiện qua kênh nhóm và ghi vào nhật ký chung theo ngày;
  đây là quy tắc phối hợp, chưa phải một dịch vụ khóa lab được code tự cưỡng chế.
* Mỗi lần chạy dùng thư mục kết quả mới, có mã lần chạy riêng. Không ghi đè kết
  quả của người khác. Lượt full là một lần chạy riêng, không ghép bốn kết quả riêng.

### 7.1. Quy tắc bàn giao và giữ ổn định lab

* Tài liệu bắt đầu của thành viên là `docs/TEAM-HANDOVER.md`. Phạm vi bắt buộc
  vẫn theo mục 1, 6 và 8 của AGENTS.md; tài liệu bàn giao không tự cấp quyền
  sửa xuyên module hoặc thay đổi VM.
* Chủ repository công bố commit tích hợp đã chốt cùng inventory/topology và
  policy dùng đối chiếu. Checkout nghiệm thu của mỗi người giữ nguyên commit;
  sửa lỗi trên checkout/nhánh riêng rồi báo người điều phối tích hợp, không
  chỉnh trực tiếp checkout của người khác hoặc tự đẩy vào main.
* Mỗi người có Linux user, home, khóa laptop → controller, khóa controller →
  node và venv riêng. Không phát khóa quản trị owner hoặc sao chép khóa riêng
  cho nhau. Inventory cá nhân chỉ thay SSH identity, giữ topology theo bản chung.
* Collector hiện cần sudo không tương tác để chạy Python trên node. Quyền đó
  tương đương quyền root, chưa có sandbox chỉ cho đọc. Cấp quyền audit live là
  một quyết định cấp quyền cao của chủ lab; tài khoản trên controller mặc định
  không có sudo. Không mô tả các quy tắc phối hợp là rào chắn kỹ thuật tuyệt đối.
* Trạng thái lab do người điều phối công bố: READ_ONLY (audit được cấp quyền),
  CHANGE (một người thay đổi theo kế hoạch), CHECKPOINT/RESTORE (dừng audit và
  mọi thay đổi). Đăng ký trước qua kênh nhóm và ghi nhật ký, bàn giao lại rõ
  trạng thái dịch vụ/credential/topology. Đây là khóa theo quy trình, chưa có
  dịch vụ lock hoặc lệnh tự cưỡng chế trong code.
* Cần checkpoint B0 và hồ sơ kiểm chứng khôi phục trước các lượt hardening
  dùng để diễn lại từ đầu; B1 lưu sau khi đã xác nhận cấu hình tốt. Chụp/khôi
  phục đủ ba node theo cùng bộ, không để node baseline cũ nhập cụm mới còn chạy.
  Snapshot chưa tạo hoặc chưa thử restore phải được ghi rõ, không tự đánh dấu
  đã có khả năng rollback được kiểm chứng.
* Quyền SSH đọc dự án không đồng nghĩa được restart, đổi role/password/TLS,
  chạy fault injection, dừng VM hoặc restore disk. Các việc đó có lượt thay đổi
  riêng; thay đổi nhạy cảm tiếp tục cần audit → plan → approval → apply.
* Kết quả bàn giao ghi người chạy thực tế, commit/working-tree hash, policy và
  topology, lệnh, thời gian, run ID, phạm vi node, phát hiện và giới hạn. Trường
  owner trong JSON là chủ tiêu chí, không phải danh tính người thực thi.

## 8. Giao task cho Agent sau khi đã tích hợp

Mỗi task cần nêu thành viên/phạm vi sửa, nhánh làm việc, mã tiêu chí, commit gốc,
lab dùng chung và trạng thái được phép tác động, đầu vào policy, phép thử và đầu
ra mong đợi. Agent đọc tài liệu kỹ thuật trước khi kết luận hoặc sửa hành vi.

* **TV1:** nghiệm thu `platform` trên đủ ba node; bổ sung bằng chứng rà soát
  cập nhật và quyền OS. Không tự nâng Java/Python/Cassandra để ép kết quả đạt.
* **TV2:** nghiệm thu `auth` trên đủ ba node, cả khi TLS đã bật; phải phân biệt
  xác thực bị từ chối với lỗi kết nối. Không tự đổi password/thu hồi admin.
* **TV3:** nghiệm thu `access`, giải thích quyết định Manual và policy; thử DC
  trên lab đã dựng đúng topology. Không đổi DC của node đang có dữ liệu để né
  việc chuẩn bị lab hoặc tự revoke quyền.
* **TV4:** nghiệm thu log/audit/TLS trên cùng cụm; giữ xác minh chứng chỉ, lưu
  bằng chứng sự kiện thật và phối hợp trước mọi restart/chuyển trạng thái TLS.
* **Tích hợp:** chỉ thực hiện sửa xuyên phần khi chủ repository đã cấp phạm vi;
  chạy regression, review rồi mới đề xuất đưa vào main. Không tự tạo approval thật.

Nhật ký theo ngày nằm trong `docs/WORKLOG-YYYY-MM-DD.md`. Mỗi đợt ghi công việc,
phép kiểm thử, kết quả, phạm vi bằng chứng và việc còn lại. Không dùng nhật ký
thay thế hồ sơ audit thật.

Tài liệu đọc kèm:

* [Ma trận yêu cầu và phép kiểm tra CIS](docs/CIS-CONTROLS.md).
* [Luồng kiểm thử trên lab dùng chung](docs/SHARED-LAB.md).
* [Chuẩn bị môi trường và lệnh audit](docs/INTEGRATION.md).
* [Bàn giao, truy cập cá nhân và checkpoint](docs/TEAM-HANDOVER.md).

## 9. Yêu cầu bắt buộc khi nhận bản bàn giao, demo và báo cáo

Chủ repository yêu cầu các thành viên tự nghiệm thu phần được giao từ bản tích
hợp; Agent của thành viên phải thực hiện theo trình tự dưới đây. Bản nguồn là
`integration/full-audit`, mốc chốt là tag `handover/2026-12-13`; lấy full commit
hash sau fetch và ghi vào hồ sơ, không tự di chuyển/ghi đè tag bàn giao.

### 9.1. Đọc và trình bày trước khi thao tác

1. Xác định đang hỗ trợ TV nào, nhánh nào và phạm vi ở mục 1/6. Nếu chưa rõ thì
   hỏi đúng thông tin còn thiếu; không tự nhận quyền tích hợp của chủ repository.
2. Đọc hết AGENTS, `docs/TEAM-HANDOVER.md`, README, ma trận CIS, trạng thái live
   và các tài liệu/code/test liên quan trước khi chạy lệnh hoặc sửa file.
3. Trình bày bằng tiếng Việt cho thành viên: mục tiêu đồ án; controller + ba
   node; AFTER/B0/B1 hiện có; mã tiêu chí và file được giao; luồng collector →
   evaluator → policy → kết quả; A/M và scope; việc đã kiểm chứng/còn thiếu;
   lộ trình audit, sửa, demo, báo cáo và các việc cần lượt thay đổi.
4. Sau giải thích, tiến hành phần đã được giao/quyền đã cấp; không hỏi lại quyền
   cho đọc/offline hoặc quyền đã xác nhận. Thiếu truy cập/lịch CHANGE thì nêu
   chính xác và tiếp tục phần độc lập, không tự mở rộng quyền hoặc làm thay VM.

### 9.2. Nhánh riêng, nghiệm thu và sửa lỗi

* Fetch mốc bàn giao, merge commit đó vào nhánh cá nhân sau khi giữ an toàn công
  việc chưa lưu. Không reset/clean, force-push, lấy toàn bộ ours/theirs để né
  xung đột hoặc chỉnh checkout của người khác. Nhánh TV1 hiện có tiếp tục giữ.
* Mỗi người đọc hiểu và chạy test/audit module của mình trên đủ phạm vi. Phân
  biệt fixture/mock với VM thật; ghi HEAD thực tế sau merge và working-tree
  hash khi dirty. Không vừa đổi code/policy vừa thu thập một lượt nghiệm thu.
* Phát hiện sai phải phân loại lỗi code / cấu hình / thiếu policy / thu thập,
  giữ run và bằng chứng. Sửa đúng vùng sở hữu trên nhánh cá nhân, kiểm tra liên
  quan, commit/push nhánh cá nhân và gửi commit/PR cho owner tích hợp. Lỗi ngoài
  quyền báo owner cùng cách tái hiện; không tự sửa chéo.
* Không coi trạng thái REVIEW là lỗi phải sửa cho xanh. 1.2/1.3/1.4 phải có căn
  cứ cập nhật/ngưỡng phù hợp; không tự nâng bản khóa, giả approver/current=true,
  dùng fixture policy live hoặc đổi JSON kết quả. Manual giữ nhãn M; PASS của
  điều kiện đã code không chứng minh mọi phần thủ tục con người đã tự động hóa.
* Truy cập SSH/CQL/sudo phải được owner cấp phù hợp; quyền đọc code không tự
  cấp root/superuser hoặc quyền thay đổi lab. Áp dụng đúng mục 5/7 cho VM.

### 9.3. Demo và báo cáo bắt buộc theo phần được giao

* Chuẩn bị kịch bản, quay video giải thích yêu cầu CIS, code thu thập/đánh giá,
  input và phạm vi, BEFORE/AFTER phù hợp, tình huống sai/lỗi thu thập được phép,
  khôi phục và kết quả cuối. Không giả live bằng fixture hoặc đọc báo cáo cũ;
  đoạn lưu sẵn/thao tác người khác phải nói rõ. Không cần tạo lỗi nguy hiểm chỉ
  để có cảnh quay; ghi giới hạn khi kịch bản không phù hợp hoặc chưa được duyệt.
* Restore/hardening/fault injection có lượt chung riêng và người được chỉ định.
  Có thể triển khai hardening tích hợp một lượt, từng người trình bày phần mình;
  không tự nhận có bốn apply độc lập hoặc chạy chồng trên cụm dùng chung.
* Viết báo cáo cá nhân ở vùng sở hữu dưới đây, làm nguồn tổng hợp báo cáo chung;
  đọc hướng dẫn cấu trúc trong TEAM-HANDOVER. Không tự sửa báo cáo chung/Word
  cuối hoặc thêm quy định phân công vào README. Video/evidence lớn để ngoài Git,
  gửi qua kênh nhóm và dẫn tên/link, run ID, đoạn video tương ứng trong báo cáo.

| Thành viên | Vị trí báo cáo Markdown cá nhân được giao |
| --- | --- |
| TV1 | `bootstrap/handover/TV1.md` |
| TV2 | `checks/auth/handover/TV2.md` |
| TV3 | `checks/access/handover/TV3.md` |
| TV4 | `checks/observability_tls/handover/TV4.md` |

* Đầu ra gửi lại: nhánh + commit/PR, báo cáo, video, run/evidence được phép chia
  sẻ, lệnh/hash/phạm vi, nhận xét Manual/ngoại lệ và trạng thái lab đã trả lại.
  Owner review/tích hợp rồi chạy full riêng; không ghép bốn kết quả module.
* Không tự đặt hạn nộp, thời lượng video, tỷ lệ điểm hoặc tick việc chưa làm.
  Agent phải báo rõ phần hoàn tất, phần chờ quyền/đầu vào/lịch và việc còn lại.

Phụ lục lệnh cấp truy cập/snapshot dành cho owner hoặc người được chỉ định nằm
ở `docs/LAB-ADMIN.md`; đó không phải danh sách lệnh thành viên tự chạy khi nhận việc.
