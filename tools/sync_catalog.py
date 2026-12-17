# -*- coding: utf-8 -*-
"""
Công cụ gom & nâng cấp kho bài ôn tập web Tiếng Trung Yến Vũ.
- Chỉ sao chép 1 bản mới nhất cho mỗi bài (KHÔNG xoá hay sửa file gốc trong Downloads).
- Gắn <script src="../shared/yenvu-sync.js" defer></script> không xâm lấn trước </body>.
- Xuất shared/catalog.json cho trang Cổng bài tập (index.html).
"""
import json
import os
import re
import shutil
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOADS = r'C:\Users\Asus\Downloads'
WEB_ON_TAP = r'C:\Users\Asus\.gemini\antigravity\scratch\web-on-tap'

SYNC_TAG = '<script src="../shared/yenvu-sync.js" defer></script>'

# Danh sách 43 bản mới nhất đã đối chiếu (không chứa file nháp/trùng)
SOURCES = [
    # --- HÁN NGỮ 1 (15 bài) ---
    ('han-ngu-1', 1, 'han-ngu-1-bai-1.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-1.html')),
    ('han-ngu-1', 2, 'han-ngu-1-bai-2.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-2.html')),
    ('han-ngu-1', 3, 'han-ngu-1-bai-3.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-3.html')),
    ('han-ngu-1', 4, 'han-ngu-1-bai-4.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-4.html')),
    ('han-ngu-1', 5, 'han-ngu-1-bai-5.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-5.html')),
    ('han-ngu-1', 6, 'han-ngu-1-bai-6.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-6.html')),
    ('han-ngu-1', 7, 'han-ngu-1-bai-7.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-7.html')),
    ('han-ngu-1', 8, 'han-ngu-1-bai-8.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-8.html')),
    ('han-ngu-1', 9, 'han-ngu-1-bai-9.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-9-moi.html')),
    ('han-ngu-1', 10, 'han-ngu-1-bai-10.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-10.html')),
    ('han-ngu-1', 11, 'han-ngu-1-bai-11.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-11.html')),
    ('han-ngu-1', 12, 'han-ngu-1-bai-12.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-12.html')),
    ('han-ngu-1', 13, 'han-ngu-1-bai-13.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-13.html')),
    ('han-ngu-1', 14, 'han-ngu-1-bai-14.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-14.html')),
    ('han-ngu-1', 15, 'han-ngu-1-bai-15.html', os.path.join(DOWNLOADS, 'han-ngu-1-bai-15.html')),

    # --- NEW HSK 1 (15 bài) ---
    ('new-hsk1', 1, 'new-hsk1-bai-1.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-1.html')),
    ('new-hsk1', 2, 'new-hsk1-bai-2.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-2.html')),
    ('new-hsk1', 3, 'new-hsk1-bai-3.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-3.html')),
    ('new-hsk1', 4, 'new-hsk1-bai-4.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-4.html')),
    ('new-hsk1', 5, 'new-hsk1-bai-5.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-5.html')),
    ('new-hsk1', 6, 'new-hsk1-bai-6.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-6.html')),
    ('new-hsk1', 7, 'new-hsk1-bai-7.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-7.html')),
    ('new-hsk1', 8, 'new-hsk1-bai-8.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-8.html')),
    ('new-hsk1', 9, 'new-hsk1-bai-9.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-9.html')),
    ('new-hsk1', 10, 'new-hsk1-bai-10.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-10.html')),
    ('new-hsk1', 11, 'new-hsk1-bai-11.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-11.html')),
    ('new-hsk1', 12, 'new-hsk1-bai-12.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-12.html')),
    ('new-hsk1', 13, 'new-hsk1-bai-13.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-13.html')),
    ('new-hsk1', 14, 'new-hsk1-bai-14.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-14.html')),
    ('new-hsk1', 15, 'new-hsk1-bai-15.html', os.path.join(DOWNLOADS, 'new-hsk1-bai-15.html')),

    # --- NEW HSK 2 (6 bài — bản mới nhất có bảo vệ 3 lớp) ---
    ('new-hsk2', 1, 'new-hsk2-bai-1.html', os.path.join(WEB_ON_TAP, 'hsk2-bai-1', 'new-hsk2-bai-1-v2.html')),
    ('new-hsk2', 2, 'new-hsk2-bai-2.html', os.path.join(WEB_ON_TAP, 'hsk2-bai-2', 'new-hsk2-bai-2-v2.html')),
    ('new-hsk2', 3, 'new-hsk2-bai-3.html', os.path.join(WEB_ON_TAP, 'khuon', 'new-hsk2-bai-3-v2.html')),
    ('new-hsk2', 4, 'new-hsk2-bai-4.html', os.path.join(WEB_ON_TAP, 'hsk2-bai-4', 'new-hsk2-bai-4-v6.html')),
    ('new-hsk2', 5, 'new-hsk2-bai-5.html', os.path.join(WEB_ON_TAP, 'hsk2-bai-5', 'new-hsk2-bai-5-v4.html')),
    ('new-hsk2', 6, 'new-hsk2-bai-6.html', os.path.join(WEB_ON_TAP, 'hsk2-bai-6', 'new-hsk2-bai-6-v3.html')),

    # --- NEW HSK 3 (1 bài — bản mới nhất 17/12/2026) ---
    ('new-hsk3', 1, 'new-hsk3-bai-1.html', os.path.join(DOWNLOADS, 'new-hsk3-bai-1.html')),

    # --- BỔ TRỢ & TRÒ CHƠI ÔN TẬP (6 trang) ---
    ('bo-tro', 1, 'luyen-phat-am.html', os.path.join(DOWNLOADS, 'luyen-phat-am.html')),
    ('bo-tro', 2, 'han-ngu-1-tro-choi-on-tap.html', os.path.join(DOWNLOADS, 'han-ngu-1-tro-choi-on-tap.html')),
    ('bo-tro', 3, 'new-hsk1-tro-choi-on-tap.html', os.path.join(DOWNLOADS, 'new-hsk1-tro-choi-on-tap.html')),
    ('bo-tro', 4, 'chem-hoa-qua-hsk2.html', os.path.join(DOWNLOADS, 'chem_hoa_qua_HSK2.html')),
    ('bo-tro', 5, 'hanzi-head-quiz-v4.html', os.path.join(DOWNLOADS, 'Hanzi_Head_Quiz_v4_1file.html')),
    ('bo-tro', 6, 'hsk1-hanzi-quiz.html', os.path.join(DOWNLOADS, 'HSK1_Hanzi_Quiz.html')),
]

GROUPS = [
    {'id': 'new-hsk1', 'name': 'New HSK 1', 'sub': 'Giáo trình 新HSK教程 1 (15 bài)', 'badge': 'HSK 1'},
    {'id': 'new-hsk2', 'name': 'New HSK 2', 'sub': 'Giáo trình 新HSK教程 2 (Bài 1–6 · Chuẩn mới)', 'badge': 'HSK 2'},
    {'id': 'new-hsk3', 'name': 'New HSK 3', 'sub': 'Giáo trình 新HSK教程 3 (Bài 1 · Chuẩn mới)', 'badge': 'HSK 3'},
    {'id': 'han-ngu-1', 'name': 'Hán Ngữ 1', 'sub': 'Giáo trình Hán Ngữ Quyển 1 (15 bài)', 'badge': 'Hán Ngữ 1'},
    {'id': 'bo-tro', 'name': 'Bổ trợ & Trò chơi', 'sub': 'Luyện phát âm & trò chơi củng cố chữ Hán', 'badge': 'Bổ trợ'},
]


def extract_clean_title(html: str, fallback: str) -> str:
    m = re.search(r'<title>(.*?)</title>', html[:25000], re.I | re.S)
    if not m:
        return fallback
    t = re.sub(r'\s+', ' ', m.group(1)).strip()
    t = re.sub(r'\s*[·—-]\s*Tiếng Trung Yến Vũ.*$', '', t, flags=re.I)
    t = re.sub(r'\s*·\s*Bài\s+\d+.*$', '', t, flags=re.I)
    t = re.sub(r'^Bài\s+\d+\s*:\s*', '', t, flags=re.I)
    return t.strip() or fallback


def inject_sync_script(html: str) -> str:
    if '../shared/yenvu-sync.js' in html:
        return html
    idx = html.rfind('</body>')
    if idx != -1:
        return html[:idx] + '\n' + SYNC_TAG + '\n' + html[idx:]
    return html + '\n' + SYNC_TAG + '\n'


def detect_mode(html: str) -> str:
    has_sheet = 'script.google.com/macros/s/' in html
    if not has_sheet:
        return 'practice'
    if 'ex-student-logincode' in html:
        return 'native_code'
    if 'ex-student-classcode' in html:
        return 'upgraded_code'
    return 'sheet_other'


def main():
    catalog_items = []
    total_bytes = 0
    missing = []

    for group, order, dest_name, src_path in SOURCES:
        if not os.path.exists(src_path):
            missing.append(src_path)
            continue

        dest_dir = os.path.join(REPO_ROOT, group)
        os.makedirs(dest_dir, exist_ok=True)
        dest_path = os.path.join(dest_dir, dest_name)

        with open(src_path, 'r', encoding='utf-8', errors='ignore') as f:
            raw = f.read()

        mode = detect_mode(raw)
        has_ux_guard = ('gram-modal' in raw) or ('resume-ex-btn' in raw)
        title = extract_clean_title(raw, dest_name.replace('.html', ''))
        upgraded = inject_sync_script(raw)

        with open(dest_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(upgraded)

        sz = os.path.getsize(dest_path)
        total_bytes += sz
        catalog_items.append({
            'group': group,
            'order': order,
            'file': f'{group}/{dest_name}',
            'title': title,
            'label': f'Bài {order}' if group != 'bo-tro' else title,
            'mode': mode,
            'uxGuard': has_ux_guard,
            'sizeMB': round(sz / (1024 * 1024), 2),
            'sourceFile': os.path.basename(src_path),
        })

    if missing:
        print('MISSING SOURCES:')
        for m in missing:
            print('  -', m)
        raise SystemExit(1)

    catalog = {
        'generatedAt': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'totalLessons': len(catalog_items),
        'totalSizeMB': round(total_bytes / (1024 * 1024), 1),
        'groups': GROUPS,
        'items': catalog_items,
    }
    cat_path = os.path.join(REPO_ROOT, 'shared', 'catalog.json')
    with open(cat_path, 'w', encoding='utf-8') as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    cat_js_path = os.path.join(REPO_ROOT, 'shared', 'catalog-data.js')
    with open(cat_js_path, 'w', encoding='utf-8') as f:
        f.write('window.__YENVU_CATALOG__ = ')
        json.dump(catalog, f, ensure_ascii=False, indent=2)
        f.write(';\n')

    by_mode = {}
    for it in catalog_items:
        by_mode[it['mode']] = by_mode.get(it['mode'], 0) + 1

    print(f'OK: Da gom & nang cap {len(catalog_items)} bai ({catalog["totalSizeMB"]} MB)')
    print('Phan loai:', json.dumps(by_mode, ensure_ascii=False))
    print('Catalog:', cat_path)


if __name__ == '__main__':
    main()
