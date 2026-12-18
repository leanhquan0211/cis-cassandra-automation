# Hồ sơ cấp truy cập TV3

[plan.public.json](plan.public.json) là bản tham khảo đã che trường mật khẩu,
không phải kế hoạch để apply. Hai file gốc plan.json và proposal.original.json
được giữ cục bộ, nằm ngoài Git vì có trường nhạy cảm. Bản công khai ghi hash
nguồn để đối chiếu khi người có quyền xem hồ sơ gốc.

Các file approval/execution/plan.sha256 giữ nguyên dữ liệu lịch sử. Hash trong
chúng tham chiếu hồ sơ gốc, không tham chiếu bản đã che. Không thay hash để
coi bản công khai là bản gốc và không dùng xác nhận này cho thay đổi mới.
