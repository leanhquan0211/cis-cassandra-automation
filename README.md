# Đánh giá CIS Apache Cassandra 4.0

Công cụ thu thập bằng chứng và đánh giá **20 tiêu chí của CIS Apache Cassandra
4.0 Benchmark v1.3.0**, hỗ trợ rà soát Manual, lập kế hoạch khắc phục và xuất
kết quả màu trên terminal, HTML, PDF.

Bản tái cấu trúc đặt yêu cầu và code của từng tiêu chí tại cùng một nơi.
Bắt đầu từ [hướng dẫn nhanh về cấu trúc và lệnh chạy](docs/QUICKSTART.md),
sau đó mở [tiêu chí cần đọc](controls/README.md).

## Cấu trúc

Code lịch sử, demo cũ và cầu nối v1 đã được loại khỏi cây source. Bằng chứng,
receipt cấp quyền, checkpoint và tài liệu báo cáo được giữ riêng. Một nhánh
Git tách biệt không tự làm thư mục sạch, việc dọn file phải thực hiện rõ ràng.

```text
controls/cis_*/      Yêu cầu CIS, audit, remediation, fault, giải thích và checklist M
cis_lab/            Runner, SSH, collector dùng chung, policy, review, plan/apply, report
cis_lab/probes/     Helper lấy dữ liệu OS và Cassandra
config/             Parser và renderer cấu hình có kiểm soát namespace
ansible/            Playbook và role chuẩn bị/cấu hình môi trường
bootstrap/          Sinh template hạ tầng Azure
inventories/        Topology mẫu, không chứa private key
policies/           Quyết định môi trường và hồ sơ đối chiếu
schemas/            Contract kết quả, review và kế hoạch
demos/audit.py      Audit một tiêu chí, module hoặc tất cả
demos/remediation.py Lập kế hoạch, khắc phục, tạo sai lệch được hỗ trợ, recovery
tests/              Kiểm thử source và hồi quy
```

## Luồng hoạt động

```mermaid
flowchart LR
    I[Inventory và policy] --> C[Thu thập qua SSH]
    C --> E[Evaluate của từng tiêu chí]
    E --> R[JSON và báo cáo]
    R --> M[Rà soát các mục Manual]
    R --> P[Kế hoạch khắc phục được hỗ trợ]
    P --> A[Người vận hành xác nhận rồi apply]
    A --> N[Audit mới để kiểm chứng]
```

Audit không sửa cấu hình hoặc quyền, không restart dịch vụ. Mỗi lần chạy tạo
bằng chứng và kết quả riêng. Audit vẫn có thể tạo log và tải truy vấn.

CIS cung cấp yêu cầu và thủ tục Audit/Remediation. Inventory chọn máy và danh
tính SSH. Policy cung cấp ngữ cảnh cần thiết như tài khoản dịch vụ, admin/quyền
được chấp thuận, interface được phép và hồ sơ cập nhật phần mềm. Policy không
thay đổi nhãn A/M hay biến ngoại lệ tùy ý thành yêu cầu CIS.

Bốn trạng thái kết quả mới là **PASS, FAIL, NEEDS_REVIEW, ERROR**. Tiêu chí M
đạt kỹ thuật vẫn chờ người xác nhận theo checklist trước khi có PASS cuối.
Xác nhận đã gửi, còn hiệu lực và không đổi ngữ cảnh được kế thừa khi audit
mới vẫn đạt kỹ thuật. Cách duyệt/thu hồi ở [QUICKSTART](docs/QUICKSTART.md#88-audit-lại-có-giữ-pass-manual-không).
Sau khi sửa và lưu biểu mẫu, dùng audit --confirm-manual để gửi nhận xét và
thu thập lại trong một lệnh. Không cần chạy review-manual riêng.
Kết quả lịch sử giữ nguyên. Source evaluator/demo v1 đã được dọn khỏi cây dự án.

## Chạy audit

Môi trường vận hành là Linux trên controller, dùng Python trong venv đã cài
[requirements](requirements.txt). Node có Python và các thư viện CQL/YAML cần
thiết theo [hướng dẫn môi trường](docs/DEPLOYMENT.md). Giữ xác minh SSH/TLS và
sử dụng inventory, credential riêng đã được cấp.

```bash
source .venv/bin/activate
INV="$HOME/.config/cis-lab/inventory.yml"
POLICY="$HOME/.config/cis-lab/policy.yml"
CREDS="$HOME/.config/cis-lab/credentials.json"
OUT="$(mktemp -d "$PWD/artifacts/run-audit-XXXXXX")"
python -m demos.audit --all --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
python -m demos.audit report --input "$OUT/results.json" --out "$OUT/report.pdf"
```

Thay --all bằng --control 4.1 hoặc --module observability_tls để thu hẹp tiêu
chí. Audit toàn bộ trên inventory ba node tạo 50 bản ghi cho 20 mã, gồm cả
kết quả cấp node và cấp cụm. Một lượt giới hạn node được đánh dấu phạm vi một
phần. Lệnh list và explain giúp tìm đúng file:

```bash
python -m cis_lab list
python -m cis_lab explain 4.1
python -m cis_lab --help
```

Mã thoát: 0 đạt, 1 có FAIL, 2 có ERROR/đầu vào lỗi, 3 còn NEEDS_REVIEW.

## Khắc phục và demo

Backend remediation có cho đủ **20 mã** trong phạm vi Ubuntu 22.04,
Cassandra 4.0 và Java 8. Các giá trị môi trường/bí mật phải được cung cấp qua
đầu vào riêng, thao tác nhạy cảm cần kế hoạch ký duyệt. Mã A/M không quyết
định sửa tay hay tự động. Xem [REMEDIATION](docs/REMEDIATION.md) cho đầu vào,
thứ tự phụ thuộc và giới hạn khôi phục. Fault hỗ trợ 3.1/3.3 qua role thử
NOLOGIN cấp cụm và 4.1/4.2 qua cấu hình logging/audit trên node. Hai nhóm chạy
ở các lượt riêng, có journal/watchdog. CQL cần approval ký. Không hạ phiên
bản, tắt auth/TLS hay thu hồi quyền thành viên.

Plan đọc phát hiện và bằng chứng của đúng run, kiểm tra nguồn dữ liệu và trạng
thái máy. Apply yêu cầu xác nhận kế hoạch, thao tác CQL yêu cầu chữ ký tin cậy.
Sửa xong phải audit lại. Chi tiết lệnh và giới hạn nằm trong
[hướng dẫn duy nhất cho demo mới](docs/QUICKSTART.md).

## Tài liệu

- [Tra cứu yêu cầu và code của 20 tiêu chí](controls/README.md).
- [Cấu trúc, audit/remediation cơ bản, Manual và bàn giao](docs/QUICKSTART.md).
- [Đầu vào remediation nâng cao, fault và recovery](docs/REMEDIATION.md).
- [Cài môi trường và dựng cụm mới](docs/DEPLOYMENT.md).
- [Lab Azure, quyền truy cập và checkpoint](docs/LAB.md).

Các kết quả BEFORE/AFTER cũ là bằng chứng của source và policy ở lượt tương
ứng. Chúng không được dùng thay kết quả kiểm chứng bản tái cấu trúc. Quy định
phân công và quyền sửa được quản lý trong [AGENTS.md](AGENTS.md).
