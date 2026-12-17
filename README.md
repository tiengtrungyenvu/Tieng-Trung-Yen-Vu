# Cổng Bài Ôn Tập · Tiếng Trung Yến Vũ

Kho tổng hợp **43 bài ôn tập web** chuẩn hoá từ bản mới nhất (giữ nguyên toàn bộ audio, nội dung giảng dạy, bảo vệ lưu tiến độ 3 lớp), đồng bộ **Mã HS** xuyên suốt tất cả các bài với Sổ bài tập (`tiengtrungyenvu-hub.netlify.app`).

## Cấu trúc thư mục
- `index.html` — Cổng bài tập trung tâm (học viên lưu 1 link duy nhất, nhập Mã HS 1 lần).
- `shared/yenvu-sync.js` — Script dùng chung gắn vào mọi bài:
  - Nhớ `Mã HS`, tên, trình độ xuyên suốt mọi bài học (`localStorage` chung).
  - Tự gọi API `/api/kiem-tra-ma` xác nhận đúng tên học viên theo thời gian thực (an toàn khi mất mạng).
  - Hỗ trợ link cá nhân hóa `?ma=K2631-01`.
  - Nâng cấp đồng bộ 21 bài đời cũ (`Hán Ngữ 1 B6–15`, `New HSK 1 B1–8, B10–12`) lên chuẩn `Mã HS`.
- `new-hsk1/` (15 bài), `new-hsk2/` (6 bài), `new-hsk3/` (1 bài), `han-ngu-1/` (15 bài), `bo-tro/` (6 trang bổ trợ & trò chơi).
- `tools/sync_catalog.py` — Script cập nhật lại danh mục khi có bài mới.

## Xem trước ngay trên máy (0 tốn credit)
Bấm đúp [xem-truoc-local.bat](./xem-truoc-local.bat) để mở Cổng bài tập tại `http://localhost:8080`.

## Phát hành miễn phí bằng GitHub Pages (0 tốn credit Netlify)
1. Sau khi kiểm tra hài lòng trên máy, bấm đúp [day-len-github-pages.bat](./day-len-github-pages.bat) và gõ `DONG Y`.
2. Vào `https://github.com/tiengtrungyenvu/Tieng-Trung-Yen-Vu/settings/pages` → chọn **Deploy from a branch** → Branch **`main`**, folder **`/ (root)`** → **Save**.
3. Sau 1–2 phút, gửi 1 link duy nhất cho học viên:
   `https://tiengtrungyenvu.github.io/Tieng-Trung-Yen-Vu/`
   *(Hoặc link gắn sẵn mã từng em: `...?ma=K2631-01`).*
