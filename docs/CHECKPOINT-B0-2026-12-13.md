# B0 đã tạo và kiểm chứng khôi phục trên Azure

Checkpoint: **B0-20261213T101812Z**. Phạm vi chỉ ba node Cassandra thuộc
`rg-cis-audit-20261213`; controller giữ chạy. Chủ repository yêu cầu thực hiện
chu trình BEFORE → snapshot → hardening được duyệt → AFTER trong phiên này.

## Tài nguyên và trạng thái

| Node | Snapshot B0 | OS disk hiện đang chạy sau thử restore |
| --- | --- | --- |
| cass-dev1 | b0-cass-dev1-20261213T101812Z | b0-cass-dev1-20261213T101812Z-restorecheck |
| cass-dev2 | b0-cass-dev2-20261213T101812Z | b0-cass-dev2-20261213T101812Z-restorecheck |
| cass-int3 | b0-cass-int3-20261213T101812Z | b0-cass-int3-20261213T101812Z-restorecheck |

Cả ba snapshot incremental đều `Succeeded`, Japan West, OS disk 32 GiB,
Trusted Launch. Disk khôi phục được tạo từ snapshot rồi gắn vào **đúng VM cũ**;
giữ NIC/private IP, không tạo VM mới hoặc tắt Secure Boot/vTPM.

Các disk gốc `cass-dev1-osdisk`, `cass-dev2-osdisk`, `cass-int3-osdisk` được giữ
nguyên, hiện tách khỏi VM. Có thêm phí lưu trữ cho ba disk khôi phục và snapshot.
Không có thao tác xóa tài nguyên. Lab khác trong subscription không thay đổi.

## Những gì đã kiểm chứng

1. Kiểm tra cụm hoạt động trước khi đóng băng.
2. Drain đủ ba node, dừng dịch vụ; xác nhận MainPID=0 và không còn tiến trình
   CassandraDaemon trước khi chụp disk. Unit cũ báo failed do JVM exit 143 dù
   đã DRAINED; lưu bằng chứng rồi reset-failed sau khi xác nhận đã dừng.
3. Deallocate cả ba VM, chụp đủ bộ trong khi cả cụm giữ dừng.
4. Tạo đủ ba managed disk từ snapshot, thay hết disk trước khi boot node đầu.
5. Khởi động, kiểm tra SSH, đồng bộ giờ, service active, ba node UN và đúng
   Cassandra 4.0.19, CISLab, DC/rack, local/peer metadata.
6. Đối chiếu host ID vẫn giữ nguyên:

| IP | Host ID |
| --- | --- |
| 192.168.56.11 | 9c135c68-011d-4d51-b7ab-4a7b5905f27a |
| 192.168.56.12 | 355ec476-ae89-4b41-bc93-ca5967da48fb |
| 192.168.56.13 | 50c4fa73-3a39-43c3-9d00-6096150e9101 |

7. Audit full mới sau restore: `run-184f40cc31cd4eadae4f033a1de25f8b`, thư mục
   `artifacts/run-before-restore-20261213T103602Z` trên controller và laptop.
   **50 cặp tiêu chí/target có trạng thái giống BEFORE gốc**: 13 FAIL,
   28 NEEDS_REVIEW, 9 ERROR. Exit 2 đúng vì có ERROR, không phải restore hỏng.

Đây là kiểm chứng khôi phục baseline đang có, không chứng minh mọi kịch bản
khôi phục ở tương lai hoặc toàn bộ CIS đã đạt. Chưa hardening và chưa có AFTER.

## Hồ sơ ngoài Git

Trên laptop chủ repository:
`%USERPROFILE%/.config/cis-lab-azure/checkpoints/B0-20261213T101812Z/`.

Có manifest mapping VM/disk/snapshot, metadata network và VM, source archive,
source hashes/Git status, freeze/quiescence logs và restore-verification.json.
Snapshot lưu trạng thái node; source/controller và báo cáo được lưu riêng.
Source archive có 124 tệp tại thời điểm trước checkpoint, commit nền 6fa7e7d
với working tree chưa commit. Các candidate hardening mới không nằm trong B0.

Azure từ chối đặt `--security-type TrustedLaunch` tường minh khi tạo disk theo
CreateOption Copy. Bỏ tham số đó để kế thừa từ snapshot, rồi **kiểm tra output
disk vẫn TrustedLaunch trước swap**; không hạ security type. Các script private
trong hồ sơ ghi lại lần kiểm chứng cụ thể này, không phải công cụ reset dùng
chung/idempotent cho các lượt sau.

## Dùng B0 cho lần diễn lại sau

Theo quy trình điều phối trong [AGENTS.md](../AGENTS.md), dừng toàn cụm và tạo
**disk mới từ snapshot B0 bất biến** cho từng lần restore. Disk restorecheck
đang chạy có thể thay đổi sau hardening, không được coi là bản B0 bất biến.
Không khôi phục lẻ một node vào hai node mới đang chạy. Giữ kết quả/credential
profile/code riêng, chọn lại input BEFORE và kiểm tra đầy đủ sau restore.

B0 hiện chỉ có tài khoản SSH đã tồn tại lúc chụp, chưa có user thành viên mới
hoặc tài khoản Cassandra sau hardening. Nếu cấp account sau này, restore có thể
đưa chúng về trạng thái cũ; cần tái cấp theo hồ sơ được duyệt. Cert ở B1 tương
lai còn phải kiểm tra thời hạn theo thời gian thật, không chỉnh lùi đồng hồ.

Kế hoạch hardening: [HARDENING-PLAN.md](HARDENING-PLAN.md). Sau khi tạo B0,
chủ repository cấp ngoại lệ mục 5.4 cho lượt thử đến AFTER; đã thực hiện theo
[hồ sơ live](LIVE-VALIDATION-2026-12-13.md). Policy chưa duyệt, chưa có B1 và
generic apply vẫn chưa có backend chung. Snapshot B0 giữ trạng thái cũ bất biến.
