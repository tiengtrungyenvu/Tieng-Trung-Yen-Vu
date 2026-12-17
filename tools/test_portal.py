# -*- coding: utf-8 -*-
"""Kiểm thử tự động Cổng bài tập và script dùng chung yenvu-sync.js (KHÔNG gửi dữ liệu thật lên Google Sheet)."""
import asyncio
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import urllib.parse
from playwright.async_api import async_playwright

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=REPO_ROOT)
    httpd = socketserver.TCPServer(('127.0.0.1', 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


async def run_tests():
    # 1. Verify catalog & all 43 files
    with open(os.path.join(REPO_ROOT, 'shared', 'catalog.json'), 'r', encoding='utf-8') as f:
        cat = json.load(f)

    assert cat['totalLessons'] == 43, f"Expected 43 lessons, got {cat['totalLessons']}"
    for it in cat['items']:
        fp = os.path.join(REPO_ROOT, it['file'].replace('/', os.sep))
        assert os.path.exists(fp), f"Missing file: {fp}"
        with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
            tail = f.read()[-500:]
        assert '../shared/yenvu-sync.js' in tail, f"Missing yenvu-sync.js in {it['file']}"
    print('[PASS] 1. Kiem tra du 43 file & gan yenvu-sync.js')

    httpd, port = start_server()
    base = f'http://127.0.0.1:{port}'
    captured_sheet_posts = []

    try:
        async with async_playwright() as p:
            launch_kw = {}
            for cand in [
                os.environ.get('CHROME_PATH', ''),
                r'C:\Program Files\Google\Chrome\Application\chrome.exe',
                r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
                r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
            ]:
                if cand and os.path.exists(cand):
                    launch_kw['executable_path'] = cand
                    break
            br = await p.chromium.launch(**launch_kw)
            ctx = await br.new_context(viewport={'width': 1280, 'height': 850})

            # Intercept Hub API (mock valid & invalid codes) & Sheet webhook (capture, never send real data)
            async def handle_hub(route):
                url = route.request.url
                q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                ma = (q.get('ma') or [''])[0].upper()
                if ma == 'K2631-01':
                    body = json.dumps({'ok': True, 'ma': 'K2631-01', 'ten': 'Hoàng'})
                else:
                    body = json.dumps({'ok': False, 'ma': ma, 'loi': f'Không có học viên mã {ma}. Em xem lại mã cô gửi qua Zalo nhé.'})
                await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=body)

            async def handle_sheet(route):
                captured_sheet_posts.append(route.request.post_data or '')
                await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body='{"status":"ok"}')

            await ctx.route('**/api/kiem-tra-ma*', handle_hub)
            await ctx.route('https://script.google.com/macros/s/**', handle_sheet)

            # 2. Test Portal desktop + ?ma=K2631-01
            pg = await ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(f'{base}/index.html?ma=K2631-01', wait_until='domcontentloaded')
            await pg.wait_for_timeout(600)
            cards = await pg.locator('.card').count()
            assert cards == 43, f"Expected 43 portal cards, got {cards}"
            status_txt = await pg.locator('#p-status').inner_text()
            assert 'Hoàng' in status_txt and 'K2631-01' in status_txt, f"Unexpected portal status: {status_txt}"
            ov_desk = await pg.evaluate('document.documentElement.scrollWidth - window.innerWidth')
            assert ov_desk <= 2, f"Desktop overflow: {ov_desk}"
            # Fill name on portal so it persists across lessons
            await pg.fill('#p-name', 'Nguyễn Minh Hoàng')
            await pg.select_option('#p-lop', 'HSK2')
            # Filter tab & search check
            await pg.click('.tab[data-g="new-hsk2"]')
            assert await pg.locator('.card').count() == 6
            await pg.click('.tab[data-g="all"]')
            await pg.fill('#q-search', '机场')
            assert await pg.locator('.card').count() >= 2
            await pg.fill('#q-search', '')
            assert not errs, f"Portal errors: {errs}"
            print('[PASS] 2. Cong bai tap index.html (43 the, ?ma=K2631-01, loc & tim kiem, 0 loi)')

            # Mobile viewport check on portal
            await pg.set_viewport_size({'width': 412, 'height': 900})
            await pg.wait_for_timeout(150)
            ov_mob = await pg.evaluate('document.documentElement.scrollWidth - window.innerWidth')
            assert ov_mob <= 2, f"Mobile portal overflow: {ov_mob}"
            await pg.set_viewport_size({'width': 1280, 'height': 850})
            print('[PASS] 3. Cong bai tap tren man hinh dien thoai 412px (0 tran ngang)')

            # 4. Test New-Gen lesson (HSK2 Bai 6): auto-fill from shared localStorage + live badge + block invalid code
            errs.clear()
            await pg.goto(f'{base}/new-hsk2/new-hsk2-bai-6.html', wait_until='domcontentloaded')
            await pg.wait_for_timeout(700)
            val_code = await pg.input_value('#ex-student-logincode')
            val_name = await pg.input_value('#ex-student-name')
            assert val_code == 'K2631-01', f"HSK2 B6 code not autofilled: {val_code}"
            assert val_name == 'Nguyễn Minh Hoàng', f"HSK2 B6 name not autofilled: {val_name}"
            st6 = await pg.locator('#yv-code-status').inner_text()
            assert 'Hoàng' in st6, f"HSK2 B6 missing verified badge: {st6}"
            assert await pg.locator('.yv-home-pill').count() == 1
            # Test invalid code blocks submission
            await pg.click('#enter-btn')
            await pg.wait_for_timeout(200)
            await pg.click('#main-tab-row .tab-btn[data-tab="panel-exercise"]')
            await pg.wait_for_timeout(200)
            await pg.fill('#ex-student-logincode', 'K2631-99')
            await pg.locator('#ex-student-logincode').blur()
            await pg.wait_for_timeout(400)
            st_bad = await pg.locator('#yv-code-status').inner_text()
            assert 'Không có học viên mã K2631-99' in st_bad, f"Bad code warning missing: {st_bad}"
            before_posts = len(captured_sheet_posts)
            await pg.click('#ex-submit-btn')
            await pg.wait_for_timeout(250)
            assert len(captured_sheet_posts) == before_posts, "Invalid code should NOT have posted to sheet!"
            # Restore valid code for next lesson test
            await pg.fill('#ex-student-logincode', 'K2631-01')
            await pg.locator('#ex-student-logincode').blur()
            await pg.wait_for_timeout(300)
            assert not errs, f"HSK2 B6 errors: {errs}"
            print('[PASS] 4. Bai doi moi (New HSK2 Bai 6): tu dien Ma HS + xac nhan Hub + chan ma sai')

            # 5. Test Legacy-Gen lesson (Han Ngu 1 Bai 14): upgraded #ex-student-classcode -> Ma HS + Sheet payload upgraded!
            errs.clear()
            await pg.goto(f'{base}/han-ngu-1/han-ngu-1-bai-14.html', wait_until='domcontentloaded')
            await pg.wait_for_timeout(700)
            ph = await pg.get_attribute('#ex-student-classcode', 'placeholder')
            assert 'Mã HS' in (ph or ''), f"Legacy placeholder not upgraded: {ph}"
            v_code = await pg.input_value('#ex-student-classcode')
            assert v_code == 'K2631-01', f"Legacy code not autofilled: {v_code}"
            st14 = await pg.locator('#yv-code-status').inner_text()
            assert 'Hoàng' in st14, f"Legacy verified badge missing: {st14}"
            # Enter app & exercise tab
            if await pg.locator('#enter-btn').count():
                await pg.click('#enter-btn')
                await pg.wait_for_timeout(150)
            if await pg.locator('#main-tab-row .tab-btn[data-tab="panel-exercise"]').count():
                await pg.click('#main-tab-row .tab-btn[data-tab="panel-exercise"]')
                await pg.wait_for_timeout(150)
            # Test bare class code blocked
            await pg.fill('#ex-student-classcode', 'K2613')
            await pg.locator('#ex-student-classcode').blur()
            await pg.wait_for_timeout(200)
            before_posts = len(captured_sheet_posts)
            await pg.click('#ex-submit-btn')
            await pg.wait_for_timeout(200)
            assert len(captured_sheet_posts) == before_posts, "Bare class code K2613 should be blocked!"
            # Now put valid code & submit -> verify Sheet POST contains mahs=K2631-01 & detail has Ma HS
            await pg.fill('#ex-student-classcode', 'K2631-01')
            await pg.locator('#ex-student-classcode').blur()
            await pg.wait_for_timeout(300)
            await pg.click('#ex-submit-btn')
            await pg.wait_for_timeout(400)
            assert len(captured_sheet_posts) == before_posts + 1, "Legacy valid submit did not fire Sheet POST!"
            post_qs = urllib.parse.parse_qs(captured_sheet_posts[-1])
            assert post_qs.get('mahs') == ['K2631-01'], f"Expected mahs=K2631-01, got {post_qs}"
            assert post_qs.get('malop') == ['K2631'], f"Expected malop=K2631, got {post_qs}"
            assert 'Mã HS: K2631-01' in (post_qs.get('detail') or [''])[0], f"Missing Ma HS in detail: {post_qs}"
            assert not errs, f"HN1 B14 errors: {errs}"
            print('[PASS] 5. Bai doi cu (Han Ngu 1 Bai 14): nang cap Ma HS + chan ma lop thieu so + gui mahs chuan')

            # 6. Test Legacy New HSK1 Bai 12 & Practice page (Han Ngu 1 Bai 1 + Luyen phat am)
            for rel in ['new-hsk1/new-hsk1-bai-12.html', 'han-ngu-1/han-ngu-1-bai-1.html', 'bo-tro/luyen-phat-am.html']:
                errs.clear()
                await pg.goto(f'{base}/{rel}', wait_until='domcontentloaded')
                await pg.wait_for_timeout(400)
                assert await pg.locator('.yv-home-pill').count() == 1, f"Missing home pill on {rel}"
                assert not errs, f"Errors on {rel}: {errs}"
            print('[PASS] 6. New HSK1 Bai 12, Han Ngu 1 Bai 1 & Luyen phat am: 0 loi JS, du nut quay lai Cong')

            await ctx.close()
            await br.close()
    finally:
        httpd.shutdown()

    print('\nALL PORTAL & SYNC TESTS PASSED (6/6)!')


if __name__ == '__main__':
    asyncio.run(run_tests())
