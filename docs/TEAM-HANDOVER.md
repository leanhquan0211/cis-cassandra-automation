# Bàn giao: đọc → nhận mã → kiểm thử → quay demo → báo cáo

Ngày bàn giao: 13/12/2026. Nhánh nguồn: `integration/full-audit`.
Mốc phiên bản: **tag `handover/2026-12-13`**; lấy full commit hash theo mục 3.

**Đọc hết tài liệu và các phần liên quan trong AGENTS trước khi chạy lệnh.**
Phân công, phạm vi sửa, giao task và đầu ra bắt buộc ở [AGENTS mục 6–9](../AGENTS.md).
Hướng dẫn này không tự cấp quyền sửa chéo, apply, restart, thử lỗi hoặc restore.

## 1. Prompt thành viên đưa cho Agent

Điền đúng TV/nhánh thật, không đưa password, token hoặc private key vào prompt:

```text
Tôi là TV[1/2/3/4], nhánh cá nhân [tên nhánh thật].
Tôi nhận bản từ integration/full-audit, tag handover/2026-12-13.
Trước khi chạy lệnh hoặc sửa file, đọc AGENTS.md, toàn bộ docs/TEAM-HANDOVER.md
và tài liệu kỹ thuật của phần tôi được giao. Hãy giải thích lại bằng tiếng Việt:
mục tiêu đồ án, mô hình controller + ba node, trạng thái lab, phạm vi của tôi,
code cần đọc, cách kiểm thử, Manual, quy tắc sửa và các việc cần lượt thay đổi.
Sau đó kiểm tra Git, hướng dẫn lấy commit bàn giao vào nhánh riêng, đọc hiểu
collector/evaluator, kiểm thử, lưu bằng chứng, quay demo và viết báo cáo.
Bắt đầu với đọc code/offline. Audit live chỉ sau khi được cấp đầu vào và lượt
READ_ONLY. Không chạy lệnh quản trị chỉ vì tài liệu có ví dụ. Thiếu quyền hoặc
đầu vào thì nêu rõ, vẫn tiếp tục đọc/offline. Không dùng ngoại lệ tích hợp hay
approval cũ của owner làm quyền thay đổi VM hoặc sửa chéo cho công việc của tôi.
```

Agent phải trình bày để thành viên hiểu việc sắp làm, không chỉ đưa lệnh.
Nếu chưa biết hỗ trợ TV nào thì xác định danh tính/phạm vi trước khi sửa.

## 2. Trạng thái được bàn giao

| Hạng mục | Thực tế |
| --- | --- |
| Lab | Một controller và ba node Cassandra dùng chung; một cụm CISLab |
| Topology | cass-dev1/cass-dev2: DC1; cass-int3: DC2 |
| Phiên bản | Cassandra 4.0.19, Temurin 8u472-b08; node Ubuntu 22.04/Python 3.10 |
| Dịch vụ | AFTER: đã bật auth, audit log, TLS và có role demo |
| Full sau owner duyệt | 41 PASS, 9 NEEDS_REVIEW, không FAIL/ERROR; 17/20 mã PASS |
| Còn chờ | 1.2/1.4: căn cứ cập nhật; 1.3: ngưỡng Python và căn cứ cập nhật |
| Policy | [approved-lab-20261213.yml](../policies/approved-lab-20261213.yml), owner đã duyệt |
| Manual | Tám mã giữ M; có hỗ trợ thu thập/đối chiếu và owner acceptance, không phải mọi thủ tục đã tự động hóa |
| B0 | B0-20261213T101812Z có thật và đã thử restore đủ ba node |
| B1 | Chưa tạo, chưa có mốc khôi phục AFTER đã kiểm chứng |
| Truy cập thành viên | Chưa cấp; cần public key, IP cụ thể và quyết định cấp quyền |
| Main | Chưa nhận bản tích hợp; thành viên làm trên nhánh cá nhân |

Run tham chiếu `run-675e97a8f5594c7d9819c15262b66a25`, thư mục
`artifacts/run-approved-after-20261213T115636Z` trong checkout owner và bản tải
về laptop owner. Xem [hồ sơ live](LIVE-VALIDATION-2026-12-13.md). Raw artifacts,
credential và video không đi theo Git; nhận bằng chứng được phép chia sẻ từ
điều phối, không tự dựng lại kết quả tham chiếu bằng fixture.

Giữ AFTER để đọc/audit trước. Không restore B0 ngay khi nhận việc. Snapshot
không thay thế lưu code, policy vận hành và báo cáo riêng trên controller/laptop.

## 3. Lấy bản tích hợp vào nhánh riêng

Các lệnh Git dưới dùng Bash/Git Bash/WSL, trong repo cá nhân. Đọc git status
trước; lưu công việc đang dở bằng commit đã review hoặc stash có chủ đích.
Chỉ merge khi working tree sạch; không tự reset/clean hoặc bỏ thay đổi của ai.
Ví dụ TV2, thay MEMBER_BRANCH bằng nhánh thật theo AGENTS:

```bash
git status --short
git fetch origin
git fetch origin tag handover/2026-12-13
AUDIT_COMMIT=$(git rev-parse 'refs/tags/handover/2026-12-13^{commit}')
git show --no-patch --format=fuller "$AUDIT_COMMIT"
MEMBER_BRANCH=feature/auth
git switch "$MEMBER_BRANCH"
git merge "$AUDIT_COMMIT"
git status --short
git log -1 --oneline
git merge-base --is-ancestor "$AUDIT_COMMIT" HEAD
```

Nếu nhánh chỉ có trên remote, dùng `git switch --track origin/feature/auth`
thay dòng switch ví dụ. TV1 giữ nhánh `feature/bui-cao-minh-quan` đang có.
Nếu chưa có repo, clone bằng danh tính GitHub riêng rồi tạo nhánh mới từ
AUDIT_COMMIT với tên được điều phối thống nhất; không tạo lại tên đã tồn tại.

Xung đột cần đọc từng vùng và phối hợp khi vượt phạm vi; không chọn hàng loạt
ours/theirs. Chưa giải quyết xong thì chưa audit nghiệm thu. Ghi HEAD thực tế
sau merge: commit cá nhân có thể khác tag dù chứa bản bàn giao. Không dùng
HEAD mới nhất của nhánh tích hợp để âm thầm đổi mốc trong lúc đang nghiệm thu.

Mỗi người clone/checkout riêng trên controller. Có thể tạo thêm checkout
detached tại AUDIT_COMMIT để đối chiếu; sửa mã trên nhánh cá nhân. Không đổi
branch/pull trong thư mục người khác, không tự push vào main/nhánh tích hợp.

## 4. Thứ tự đọc và giải thích phần mình

1. [AGENTS](../AGENTS.md): phân công, quyền sửa, đầu ra và điều phối.
2. [README](../README.md): sản phẩm, mô hình, chức năng.
3. [CIS-CONTROLS](CIS-CONTROLS.md): yêu cầu CIS, A/M, scope và phần nhóm tăng cường.
4. [AZURE-LAB](AZURE-LAB.md), [LIVE-VALIDATION](LIVE-VALIDATION-2026-12-13.md),
   [B0](CHECKPOINT-B0-2026-12-13.md): trạng thái đã có, bằng chứng và giới hạn.
5. [INTEGRATION](INTEGRATION.md), [SHARED-LAB](SHARED-LAB.md), [DEMO](DEMO.md).
6. [Schema](../schemas/results.json), [contracts](../cis_lab/contracts.py),
   [runner](../cis_lab/cli.py), code và test phần mình.

| Phần theo AGENTS | Code cần lần theo | Số bản ghi đủ ba node |
| --- | --- | ---: |
| TV1 / platform | [collector](../checks/platform/collector.py), [checker](../checks/platform/checker.py), [role](../ansible/roles/platform/), [renderer](../config/render.py) | 21 |
| TV2 / auth | [checker](../checks/auth/checker.py), [connection](../cis_lab/connection.py), [probe dùng chung](../checks/access/remote_probe.py), [role](../ansible/roles/auth/) | 12 |
| TV3 / access | [controls](../checks/access/controls/), [policy](../checks/access/policy.py), [collector](../checks/access/collector.py), [report](../cis_lab/report.py) | 7 |
| TV4 / observability_tls | [checker](../checks/observability_tls/checker.py), [probe dùng chung](../checks/access/remote_probe.py), [role](../ansible/roles/observability_tls/), [presentation](../cis_lab/presentation.py) | 10 |

Đọc file dùng chung không tự cấp quyền sửa. Giải thích một đường đi cụ thể:
CLI chọn node → SSH/CQL/TLS thu thập → evaluator so policy → schema/status →
terminal/HTML/PDF. Nêu vì sao controller không phải node dữ liệu thứ tư, scope
node cần đủ ba máy, dữ liệu nào live/fixture và vì sao kết luận từng trạng thái.

## 5. Môi trường và truy cập cá nhân

Trong clone riêng trên controller Linux hoặc môi trường offline Linux/WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ansible.txt -r requirements-test.txt
python -m pytest -q bootstrap/tests tests checks/access/tests
```

Một số module cần grp/fcntl nên dùng Linux/WSL. Baseline regression hiện là
236 test + 52 subtest. Pytest fixture/mock đạt không chứng minh VM đạt CIS;
không dùng fixture-policy thay policy live hoặc chạy bootstrap lại data cũ.

Live cần user/key laptop → controller và controller → ba node, host key đã
xác minh, sudo phù hợp, credential CQL/TLS/probe được cấp. Thiếu đầu vào thì
báo rõ và tiếp tục đọc/offline. Chỉ gửi public key/IP cho điều phối; không đưa
private key/password vào Git, prompt, video hoặc file báo cáo.

Collector cần sudo Python trên node, tương đương root, chưa có sandbox chỉ đọc.
Auth/access cần CQL superuser để chứng minh đủ dữ liệu quyền; owner quyết định
cấp danh tính hoặc trực tiếp vận hành lượt có quyền cao. Thêm CQL role sẽ ảnh
hưởng closed-world policy, không tự thêm superuser để tiện audit.

Sau khi được cấp user node, tạo inventory cá nhân chỉ thay SSH identity:

```bash
install -d -m 700 "$HOME/.config/cis-lab"
python - <<'PY'
import getpass, os
from pathlib import Path
import yaml
user = getpass.getuser()
if user not in {'tv1', 'tv2', 'tv3', 'tv4'}:
    raise SystemExit('Use the allocated member account')
inventory = yaml.safe_load(Path('inventories/azure.yml').read_text())
inventory['all']['vars']['ansible_user'] = user
inventory['all']['vars']['ansible_ssh_private_key_file'] = str(Path.home()/'.ssh/cis_nodes_ed25519')
output = Path.home()/'.config/cis-lab/inventory.yml'
with output.open('x') as stream:
    os.chmod(output, 0o600)
    yaml.safe_dump(inventory, stream, sort_keys=False)
print(output)
PY
```

Nếu file đã có thì đối chiếu, không ghi đè. Giữ IP/DC/rack/seed theo
[azure.yml](../inventories/azure.yml). Nhận credential JSON 0600 qua kênh riêng
được duyệt; đường dẫn TLS trong JSON là trên node. Không sao chép credential
admin owner. Hướng dẫn cấp account/NSG/snapshot dành riêng owner/người được
chỉ định ở [LAB-ADMIN](LAB-ADMIN.md), không phải phần thành viên tự chạy.

## 6. Chạy audit và đọc kết quả

Chỉ chạy sau khi điều phối xác nhận READ_ONLY, quyền và đầu vào đã được cấp.
Ví dụ module auth của TV2; người khác chọn đúng phần theo AGENTS:

```bash
source .venv/bin/activate
INV="$HOME/.config/cis-lab/inventory.yml"
POLICY=policies/approved-lab-20261213.yml
CREDS="$HOME/.config/cis-lab/credentials.json"
MODULE=auth
git rev-parse HEAD
git status --short
sha256sum "$INV" "$POLICY"
ansible cassandra_nodes -i "$INV" -m ping
OUT="artifacts/run-${USER}-${MODULE}-$(date -u +%Y%m%dT%H%M%SZ)-$$"
python -m cis_lab audit --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --modules "$MODULE" --out "$OUT" --color auto
AUDIT_EXIT=$?
printf 'Audit exit code: %s\n' "$AUDIT_EXIT"
python -m cis_lab report --input "$OUT/results.json" --out "$OUT/report.pdf"
```

Platform có thể bỏ credentials-file. Các module còn lại sau hardening cần
credential/TLS đúng. Chưa được cấp thì không chạy nguyên ví dụ. Không dùng
--limit rồi kết luận đủ cụm. Full do điều phối chạy riêng, bỏ --modules:
50 bản ghi/20 mã, không cộng bốn kết quả module thành một lần full.

Đọc results.json, run.json và evidence, không chỉ chụp tổng kết màu. Exit
0/1/2/3 tương ứng không có trạng thái cần xử lý / FAIL / ERROR / REVIEW hoặc
chưa hoàn tất; khác 0 không tự có nghĩa chương trình crash. Xem kết quả lưu:

```bash
python -m cis_lab report --input "$OUT/results.json" --terminal --color auto
```

Lệnh xem lại không audit live. Mỗi lượt output mới; không thay status để đổi
màu. Thiếu results.json do lệnh lỗi thì điều tra, không lấy file cũ thay thế.

## 7. Khi có lỗi hoặc kết quả khác dự kiến

Theo quy trình tại AGENTS mục 9: giữ run lỗi, ghi mã/node/commit/hash/lệnh và
actual/expected; phân biệt lỗi code, cấu hình, thiếu policy và lỗi thu thập.
Tái hiện, sửa đúng module trên nhánh cá nhân, kiểm thử và xem diff trước commit.
Push nhánh cá nhân rồi gửi commit/PR để review; không stage file ngoài phạm vi.

Thay đổi VM/fault injection cần lượt CHANGE và plan/approval theo AGENTS; kiểm
tra lại rồi trả lab về trạng thái đã thống nhất. Lỗi ngoài phần mình báo owner
cùng bằng chứng. Không đổi AllowAll, bỏ TLS verification, reset data/DC, nâng
phiên bản hoặc sửa policy/status để ép PASS. Approval cũ không cấp quyền lượt mới.

## 8. Chuẩn bị và quay demo

Học/audit trên AFTER trước. Khi quay từ đầu, điều phối đặt lịch và chỉ định
người restore đủ ba node B0. Có thể phải cấp lại user/key được thêm sau B0.
Chưa có B1 để tự quay về AFTER; không restore lẻ hoặc bootstrap data cũ.

| Đoạn quay | Nội dung cần thể hiện |
| --- | --- |
| Giới thiệu | TV/module, yêu cầu CIS, topology, commit/policy và phạm vi |
| BEFORE | Audit trên B0 trong lượt chung; giải thích FAIL/ERROR/REVIEW đúng nguyên nhân |
| Thay đổi | Thao tác được duyệt trong lượt CHANGE; giải thích tác động phần mình |
| AFTER | Audit module đủ phạm vi; mở bằng chứng thật và giải thích kết luận |
| Thử sai/lỗi | Kịch bản phù hợp đã đăng ký; quan sát FAIL/ERROR, khôi phục và kiểm tra lại |
| Kết thúc | Kết quả, Manual/ngoại lệ, run IDs và trạng thái trả lab |

Hardening hiện là recipe tích hợp triển khai auth/audit/TLS chung, chưa có
generic apply full hoặc bốn apply độc lập an toàn để chạy song song. Có thể
dùng một lượt triển khai chung, từng người trình bày/kiểm tra phần mình; full
AFTER cuối do điều phối chạy riêng. Lệnh vận hành ở [hồ sơ live](LIVE-VALIDATION-2026-12-13.md).

Đọc báo cáo cũ phải nói rõ kết quả lưu sẵn; fixture phải ghi rõ fixture. Không
nhận thao tác người khác là mình đã làm. Phép thử không phù hợp/không được phép
thì nêu giới hạn, không cố tạo lỗi nguy hiểm. Không quay key/token/password,
credential JSON, YAML có password keystore hoặc lịch sử lệnh nhạy cảm.

Video để ngoài Git, chia sẻ qua kênh nhóm đã thống nhất; ghi link/tên video,
đoạn theo tiêu chí và run IDs trong báo cáo. Không tự đặt hạn nộp, thời lượng
hoặc tỷ lệ điểm khi chưa có quy định chính thức.

## 9. Viết báo cáo và gửi lại

Vị trí báo cáo theo bảng AGENTS mục 9, trong vùng sở hữu mỗi TV. Markdown cá
nhân là bản nguồn để tổng hợp; tài liệu chung/Word cuối cần điều phối riêng.

1. Người chạy thực tế, module, tag/commit/working tree, thời gian.
2. Topology/phạm vi, phiên bản, inventory/policy hash và quyền được cấp.
3. Bảng từng tiêu chí: CIS yêu cầu, nhóm thêm gì, A/M, scope, collector/evaluator,
   actual/expected/status, run ID/bằng chứng, nhận xét và giới hạn.
4. Lệnh/kịch bản tái hiện đúng/sai/lỗi phù hợp; BEFORE/AFTER tách rõ, ai restore/
   apply, checkpoint và cách xác nhận khôi phục. Không ghép các lần chạy.
5. Lỗi tìm thấy, nguyên nhân, commit sửa/test; hoặc nêu không thấy lỗi trong
   phép thử đã làm, không tuyên bố không thể còn lỗi.
6. Manual, căn cứ owner duyệt, ngoại lệ, việc còn thiếu; 1.2/1.3/1.4 còn REVIEW
   giữ đúng, approver không thay bằng chứng cập nhật khách quan.
7. Link/tên video và thời điểm các đoạn, thư mục evidence, hướng dẫn tái hiện.

Gửi lại nhánh + commit/PR, báo cáo cá nhân, video, run/evidence được phép chia
sẻ và trạng thái lab trả lại. Trường owner trong JSON là chủ tiêu chí, không
phải danh tính người thực thi. Các nghĩa vụ cụ thể nằm ở AGENTS mục 9.

## 10. Checklist nhận và trả việc

- [ ] Đã đọc AGENTS/hướng dẫn; Agent đã giải thích để thành viên hiểu.
- [ ] Tag/commit bàn giao có trong nhánh cá nhân; working tree rõ ràng.
- [ ] Biết mã/file được giao, A/M, scope và đường đi collector/evaluator.
- [ ] Có clone/venv/inventory riêng; hoặc đã báo chính xác phần truy cập còn thiếu.
- [ ] Audit module đủ phạm vi, mỗi lượt output mới, lưu hash/lệnh/run/evidence.
- [ ] Sửa đúng phạm vi, có kiểm tra; thay đổi VM có lượt và quyền tương ứng.
- [ ] Demo/báo cáo phân biệt live/fixture/lưu sẵn, không lộ bí mật.
- [ ] Gửi đủ đầu ra và xác nhận trạng thái trả lab.

Không tick việc chưa làm. Nếu thiếu truy cập/lịch quay thì ghi trạng thái chờ
và phần đã hoàn tất; đọc tài liệu không tự hoàn thành nghiệm thu.
