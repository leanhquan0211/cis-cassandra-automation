# Đọc code CIS 1.3

## 1. CIS yêu cầu gì và cần làm gì

Dùng Python còn được hỗ trợ, cập nhật bản vá và tương thích môi trường Cassandra/cqlsh. Cần xem cả bản vá do distro backport, không chỉ so số phiên bản upstream.

Nguồn và thủ tục nguyên bản ở [CIS.md](CIS.md). Nhãn CIS **A**, phạm vi
báo cáo của dự án **node**. Scope và bốn trạng thái là thiết kế công cụ.

## 2. Audit thu gì và kết luận thế nào

Collector chạy Python được inventory chỉ định và đọc revision gói Ubuntu bằng `dpkg-query`. `version_review` dùng hồ sơ cập nhật 1.3 và `platform.python_security` để đối chiếu executable, hệ điều hành, phiên bản và revision.

Mở [audit.py](audit.py):

| Hàm | Công việc |
| --- | --- |
| `collect` | Đọc phiên bản Python và revision gói của hệ điều hành. |
| `evaluate` | Đối chiếu Python với phiên bản và revision distro được duyệt. |

`collect` chạy trên node qua SSH, `evaluate` chạy trên controller từ dữ liệu
vừa thu. Framework lo kết nối/lưu kết quả, không đọc PDF lúc chạy và không
lấy một kết quả PASS cũ làm bằng chứng cho lượt mới.

## 3. Remediation sửa như thế nào

`plan` chọn đúng revision đã duyệt. Helper tải/sao lưu gói cũ rồi dùng APT cài gói theo revision, sau đó kiểm package/runtime. Không sửa symlink Python hệ thống tùy ý.

Mở [remediation.py](remediation.py):

| Hàm | Công việc |
| --- | --- |
| `plan` | Chọn revision gói Python từ hồ sơ bảo mật của distro. |
| `prepare` | Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi. |

**Đầu vào cần chuẩn bị:** `platform.update_review['1.3']`, `platform.python_security`, các revision có sẵn trong APT và bản gói cũ để phục hồi khi cần.

`plan` chưa sửa máy. `prepare` tạo mô tả thao tác, framework mới ghi file/
chạy lệnh khi apply kế hoạch được xác nhận. Xem [REMEDIATION](../../docs/REMEDIATION.md)
để chọn giai đoạn, đầu vào riêng và approval tương ứng. Sau apply chạy audit
mới để lưu bằng chứng sau sửa.

## 4. Đọc lệnh và cấu hình liên quan

```bash
/usr/bin/python3 --version
dpkg-query -W python3.10 python3.10-minimal
```

`3.10.12` là phiên bản interpreter. Phần như `-1~22.04.19` là revision đóng gói Ubuntu và có thể chứa bản vá. Tên gói/executable phải khớp hồ sơ thực tế của môi trường.

## 5. Manual và điều kiện kết luận

Đây là Automated. Khi đủ bằng chứng, evaluator có thể kết luận kỹ thuật trực tiếp. Lỗi thu thập luôn là ERROR, không phải FAIL.

## 6. Giới hạn và tạo lỗi

Backend dành cho Python 3.10 trên Ubuntu 22.04. Không tự chuyển distro hoặc xóa interpreter mà hệ điều hành đang phụ thuộc. Hồ sơ phiên bản hết hạn phải rà soát lại, không tự sửa ngày cho đạt.

[fault.py](fault.py): Không hỗ trợ tự tạo lỗi cho tiêu chí này. Không làm thao tác nguy hiểm chỉ để có cảnh quay.

## 7. Chạy riêng tiêu chí

Sau khi chuẩn bị INV/POLICY/CREDS trên controller theo [hướng dẫn nhanh](../../docs/QUICKSTART.md):

```bash
OUT="$(mktemp -d "$PWD/artifacts/run-1.3-XXXXXX")"
python -m demos.audit --control 1.3 \
  --inventory "$INV" --policy "$POLICY" \
  --credentials-file "$CREDS" --become --out "$OUT"
```

Mỗi lượt dùng thư mục kết quả mới. Tham số chọn tiêu chí không tự giới hạn
chỉ một node. Không đổi quyền SSH/sudo/CQL/TLS của thành viên khi thử code.
