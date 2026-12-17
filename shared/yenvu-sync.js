/* ============================================================================
 * TIẾNG TRUNG YẾN VŨ · Script dùng chung cho toàn bộ kho bài ôn tập web
 * Tính năng:
 *   1. Nhớ Mã HS, Tên học viên, Trình độ xuyên suốt tất cả các bài (localStorage chung).
 *   2. Hỗ trợ mở link cá nhân hóa có sẵn ?ma=K2631-01 (và ?ten=...&lop=...).
 *   3. Gọi API Hub (/api/kiem-tra-ma) xác nhận đúng mã & tên học viên theo thời gian thực
 *      (có cache trong phiên; tự động bỏ qua an toàn khi mất mạng để học viên vẫn làm bài).
 *   4. Nâng cấp đồng bộ các bài đời cũ (#ex-student-classcode) lên chuẩn Mã HS
 *      và tự gắn mahs + "· Mã HS: ..." vào payload gửi Google Sheet.
 *   5. Gắn nút quay lại Cổng bài tập (../index.html) gọn gàng trên mọi trang bài học.
 * ============================================================================ */
(function () {
  if (window.__YENVU_SYNC_LOADED__) return;
  window.__YENVU_SYNC_LOADED__ = true;

  var STORAGE_KEY = 'yenvu_shared_student_v1';
  var CACHE_KEY = 'yenvu_code_verify_cache_v1';
  var CACHE_TTL_MS = 30 * 60 * 1000;
  var HUB_API = 'https://tiengtrungyenvu-hub.netlify.app/api/kiem-tra-ma';
  var SHEET_PREFIX = 'https://script.google.com/macros/s/';

  function normCode(v) {
    return String(v || '')
      .trim()
      .toUpperCase()
      .replace(/\s+/g, '')
      .replace(/[\u2010-\u2015\u2212]/g, '-');
  }

  function isStrictStudentCode(v) {
    var c = normCode(v);
    return /^[A-Z]{1,3}\d{3,5}-\d{1,3}$/.test(c) || /^HV\d{2,5}$/.test(c);
  }

  function isClassCodeOnly(v) {
    var c = normCode(v);
    return /^[A-Z]{1,3}\d{3,5}$/.test(c) && !/^HV\d{2,5}$/.test(c);
  }

  function classOfCode(v) {
    var c = normCode(v);
    return c.indexOf('-') > 0 ? c.split('-')[0] : c;
  }

  function escapeHtml(s) {
    return String(s || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function readProfile() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return { ma: '', name: '', lop: '', verifiedName: '', verifiedMa: '' };
      var obj = JSON.parse(raw);
      return {
        ma: normCode(obj && obj.ma),
        name: String((obj && obj.name) || '').trim(),
        lop: String((obj && obj.lop) || '').trim(),
        verifiedName: String((obj && obj.verifiedName) || '').trim(),
        verifiedMa: normCode(obj && obj.verifiedMa)
      };
    } catch (e) {
      return { ma: '', name: '', lop: '', verifiedName: '', verifiedMa: '' };
    }
  }

  function saveProfile(patch) {
    var cur = readProfile();
    var next = {
      ma: patch.ma !== undefined ? normCode(patch.ma) : cur.ma,
      name: patch.name !== undefined ? String(patch.name || '').trim() : cur.name,
      lop: patch.lop !== undefined ? String(patch.lop || '').trim() : cur.lop,
      verifiedName: patch.verifiedName !== undefined ? String(patch.verifiedName || '').trim() : cur.verifiedName,
      verifiedMa: patch.verifiedMa !== undefined ? normCode(patch.verifiedMa) : cur.verifiedMa,
      updatedAt: Date.now()
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch (e) {}
    return next;
  }

  function readVerifyCache(code) {
    try {
      var raw = sessionStorage.getItem(CACHE_KEY);
      if (!raw) return null;
      var map = JSON.parse(raw);
      var hit = map && map[code];
      if (!hit || Date.now() - hit.ts > CACHE_TTL_MS) return null;
      return hit.res;
    } catch (e) {
      return null;
    }
  }

  function writeVerifyCache(code, res) {
    try {
      var raw = sessionStorage.getItem(CACHE_KEY);
      var map = raw ? JSON.parse(raw) : {};
      map[code] = { ts: Date.now(), res: res };
      sessionStorage.setItem(CACHE_KEY, JSON.stringify(map));
    } catch (e) {}
  }

  function verifyCode(rawCode, forceFresh) {
    var code = normCode(rawCode);
    if (!code) return Promise.resolve({ state: 'empty', ma: '' });
    if (isClassCodeOnly(code)) {
      return Promise.resolve({
        state: 'format',
        ma: code,
        loi: 'Em mới nhập mã lớp (' + code + '), cần thêm số thứ tự học viên (VD: ' + code + '-01).'
      });
    }
    if (!isStrictStudentCode(code)) {
      return Promise.resolve({
        state: 'format',
        ma: code,
        loi: 'Mã HS chưa đúng dạng. VD: K2631-01 (mã lớp, gạch nối, số thứ tự).'
      });
    }
    if (!forceFresh) {
      var cached = readVerifyCache(code);
      if (cached) return Promise.resolve(cached);
    }
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      return Promise.resolve({ state: 'offline', ma: code, msg: 'Máy đang ngoại tuyến — vẫn làm bài bình thường.' });
    }

    return new Promise(function (resolve) {
      var done = false;
      var finish = function (r) {
        if (!done) {
          done = true;
          resolve(r);
        }
      };
      var ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
      var timer = setTimeout(function () {
        if (ctrl) ctrl.abort();
        finish({ state: 'offline', ma: code, msg: 'Kết nối Hub chậm — em vẫn có thể nộp bài bình thường.' });
      }, 6500);

      var origFetch = window.__YENVU_ORIG_FETCH__ || window.fetch;
      if (typeof origFetch !== 'function') {
        clearTimeout(timer);
        return finish({ state: 'offline', ma: code, msg: 'Trình duyệt không hỗ trợ kiểm tra trực tuyến.' });
      }

      origFetch.call(window, HUB_API + '?ma=' + encodeURIComponent(code), {
        method: 'GET',
        mode: 'cors',
        cache: 'no-store',
        signal: ctrl ? ctrl.signal : undefined
      })
        .then(function (r) {
          clearTimeout(timer);
          if (r.status === 429) {
            return finish({ state: 'offline', ma: code, msg: 'Đang kiểm tra quá nhanh, thử lại sau 1 phút.' });
          }
          if (!r.ok) {
            return finish({ state: 'offline', ma: code, msg: 'Chưa kết nối được Hub (' + r.status + ') — vẫn nộp bình thường.' });
          }
          return r.json().then(function (data) {
            if (data && data.ok) {
              var okRes = { state: 'ok', ma: normCode(data.ma || code), ten: String(data.ten || '').trim() };
              writeVerifyCache(code, okRes);
              if (okRes.ma !== code) writeVerifyCache(okRes.ma, okRes);
              finish(okRes);
            } else {
              var badRes = {
                state: 'invalid',
                ma: normCode((data && data.ma) || code),
                loi: (data && data.loi) || ('Không có học viên mã ' + code + '. Em xem lại mã cô gửi qua Zalo nhé.')
              };
              writeVerifyCache(code, badRes);
              finish(badRes);
            }
          });
        })
        .catch(function () {
          clearTimeout(timer);
          finish({ state: 'offline', ma: code, msg: 'Chưa kiểm tra trực tuyến được — em vẫn làm và nộp bài bình thường.' });
        });
    });
  }

  /* Đọc ?ma=..., ?ten=..., ?lop=... ngay khi mở link */
  function absorbUrlParams() {
    try {
      var sp = new URLSearchParams(window.location.search || '');
      var ma = normCode(sp.get('ma') || sp.get('mahs') || sp.get('code') || '');
      var ten = String(sp.get('ten') || sp.get('name') || '').trim();
      var lop = String(sp.get('lop') || '').trim();
      var patch = {};
      if (ma) patch.ma = ma;
      if (ten) patch.name = ten;
      if (lop) patch.lop = lop;
      if (Object.keys(patch).length > 0) saveProfile(patch);
    } catch (e) {}
  }

  /* Chặn nâng cấp payload Google Sheet cho bài đời cũ (gắn thêm mahs + "· Mã HS: ...") */
  function installSheetFetchEnhancer(getCodeFn) {
    if (window.__YENVU_FETCH_WRAPPED__ || typeof window.fetch !== 'function') return;
    window.__YENVU_ORIG_FETCH__ = window.fetch;
    window.__YENVU_FETCH_WRAPPED__ = true;

    window.fetch = function (input, init) {
      try {
        var url = typeof input === 'string' ? input : (input && input.url) || '';
        if (url.indexOf(SHEET_PREFIX) === 0 && init && init.body) {
          var ma = normCode(getCodeFn ? getCodeFn() : readProfile().ma);
          if (ma && isStrictStudentCode(ma)) {
            var params = null;
            if (init.body instanceof URLSearchParams) {
              params = new URLSearchParams(init.body.toString());
            } else if (typeof init.body === 'string' && init.body.indexOf('=') >= 0) {
              params = new URLSearchParams(init.body);
            }
            if (params) {
              if (!params.get('mahs')) params.set('mahs', ma);
              params.set('malop', classOfCode(ma));
              var detail = params.get('detail') || '';
              if (detail.indexOf('Mã HS:') === -1 && detail.indexOf(ma) === -1) {
                params.set('detail', (detail ? detail + ' · ' : '') + 'Mã HS: ' + ma);
              }
              init = Object.assign({}, init, { body: params });
            }
          }
        }
      } catch (e) {}
      return window.__YENVU_ORIG_FETCH__.call(this, input, init);
    };
  }

  function injectStyles() {
    if (document.getElementById('yv-sync-style')) return;
    var st = document.createElement('style');
    st.id = 'yv-sync-style';
    st.textContent = [
      '.yv-code-status{margin-top:8px;padding:7px 11px;border-radius:10px;font-size:13px;line-height:1.45;display:none;align-items:center;gap:6px;flex-wrap:wrap;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;}',
      '.yv-code-status.show{display:flex;}',
      '.yv-code-status.yv-ok{background:#ecfdf5;border:1px solid #a7f3d0;color:#065f46;}',
      '.yv-code-status.yv-bad{background:#fef2f2;border:1px solid #fecaca;color:#991b1b;}',
      '.yv-code-status.yv-warn{background:#fffbeb;border:1px solid #fde68a;color:#92400e;}',
      '.yv-code-status.yv-wait{background:#f8fafc;border:1px solid #e2e8f0;color:#475569;}',
      '.yv-code-hint{margin-top:6px;font-size:12.5px;color:#64748b;line-height:1.45;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;}',
      '.yv-home-pill{position:fixed;right:12px;bottom:12px;z-index:9990;display:inline-flex;align-items:center;gap:6px;padding:8px 13px;border-radius:999px;background:rgba(15,23,42,.88);color:#fff !important;text-decoration:none !important;font-size:13px;font-weight:600;box-shadow:0 6px 18px rgba(15,23,42,.22);backdrop-filter:blur(6px);transition:transform .15s ease,background .15s ease;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;}',
      '.yv-home-pill:hover{background:#b91c1c;transform:translateY(-1px);}',
      '@media print{.yv-home-pill,.yv-code-status{display:none !important;}}'
    ].join('');
    document.head.appendChild(st);
  }

  function injectHomePill() {
    if (document.body.dataset.yvPortal === '1') return;
    if (document.querySelector('.yv-home-pill')) return;
    var a = document.createElement('a');
    a.className = 'yv-home-pill';
    a.textContent = '🏠 Cổng bài tập';
    var p = readProfile();
    a.href = '../index.html' + (p.ma ? '?ma=' + encodeURIComponent(p.ma) : '');
    a.title = 'Quay về trang chọn bài Tiếng Trung Yến Vũ';
    document.body.appendChild(a);
  }

  function fireInputEvent(el, evName) {
    try {
      el.dispatchEvent(new Event(evName || 'input', { bubbles: true }));
    } catch (e) {}
  }

  function enhanceLessonSubmitBar() {
    var loginEl = document.getElementById('ex-student-logincode');
    var legacyEl = document.getElementById('ex-student-classcode');
    var codeEl = loginEl || legacyEl;
    var nameEl = document.getElementById('ex-student-name');
    var classEl = document.getElementById('ex-student-class');
    var btnEl = document.getElementById('ex-submit-btn');
    var resultEl = document.getElementById('ex-submit-result');

    if (!codeEl) return;

    var isLegacy = !loginEl && !!legacyEl;
    var lastVerify = { ma: '', state: 'empty', ten: '', loi: '' };
    var debounceTimer = null;

    /* Nâng cấp ô nhập cho bài đời cũ thành ô Mã HS chuẩn */
    if (isLegacy) {
      codeEl.placeholder = 'Mã HS (VD: K2631-01)';
      codeEl.setAttribute('autocomplete', 'off');
      codeEl.setAttribute('autocapitalize', 'characters');
      codeEl.setAttribute('spellcheck', 'false');
      codeEl.style.maxWidth = '210px';
      codeEl.style.textTransform = 'uppercase';
      codeEl.title = 'Nhập Mã học sinh cô cấp (VD: K2631-01)';
    }

    /* Chèn khung trạng thái kiểm tra mã ngay dưới .submit-name-row */
    var row = codeEl.closest('.submit-name-row') || codeEl.parentElement;
    var statusEl = document.getElementById('yv-code-status');
    if (!statusEl && row && row.parentElement) {
      statusEl = document.createElement('div');
      statusEl.id = 'yv-code-status';
      statusEl.className = 'yv-code-status';
      statusEl.setAttribute('aria-live', 'polite');
      row.parentElement.insertBefore(statusEl, row.nextSibling);

      if (isLegacy) {
        var hintEl = document.createElement('div');
        hintEl.className = 'yv-code-hint';
        hintEl.innerHTML = '🔑 Nhập <b>Mã HS</b> cô gửi qua Zalo (VD: <b>K2631-01</b>) — hệ thống tự nhớ cho mọi bài sau và khớp thẳng vào Sổ bài tập.';
        row.parentElement.insertBefore(hintEl, statusEl.nextSibling);
      }
    }

    function renderStatus(res) {
      lastVerify = res || { ma: '', state: 'empty' };
      if (!statusEl) return;
      statusEl.className = 'yv-code-status';
      if (!res || res.state === 'empty') {
        statusEl.innerHTML = '';
        return;
      }
      if (res.state === 'checking') {
        statusEl.classList.add('show', 'yv-wait');
        statusEl.innerHTML = '⏳ Đang kiểm tra mã học viên <b>' + escapeHtml(res.ma) + '</b>…';
      } else if (res.state === 'ok') {
        statusEl.classList.add('show', 'yv-ok');
        statusEl.innerHTML = '✅ <b>Đúng học viên: ' + escapeHtml(res.ten || res.ma) + '</b> (' + escapeHtml(res.ma) + ')';
      } else if (res.state === 'invalid') {
        statusEl.classList.add('show', 'yv-bad');
        statusEl.innerHTML = '⚠️ <b>' + escapeHtml(res.loi) + '</b>';
      } else if (res.state === 'format') {
        statusEl.classList.add('show', 'yv-warn');
        statusEl.innerHTML = '⚠️ ' + escapeHtml(res.loi);
      } else {
        statusEl.classList.add('show', 'yv-wait');
        statusEl.innerHTML = '📶 ' + escapeHtml(res.msg || 'Đang dùng chế độ ngoại tuyến — em vẫn làm và nộp bài bình thường.');
      }
    }

    function triggerVerify(val, immediate) {
      clearTimeout(debounceTimer);
      var c = normCode(val);
      if (!c) {
        renderStatus({ state: 'empty', ma: '' });
        return;
      }
      var run = function () {
        if (isStrictStudentCode(c)) renderStatus({ state: 'checking', ma: c });
        verifyCode(c, false).then(function (res) {
          if (normCode(codeEl.value) !== c) return;
          renderStatus(res);
          if (res.state === 'ok') {
            if (res.ma && codeEl.value !== res.ma) {
              codeEl.value = res.ma;
              fireInputEvent(codeEl, 'input');
            }
            saveProfile({ ma: res.ma, verifiedName: res.ten, verifiedMa: res.ma });
            var pill = document.querySelector('.yv-home-pill');
            if (pill) pill.href = '../index.html?ma=' + encodeURIComponent(res.ma);
          }
        });
      };
      if (immediate) run();
      else debounceTimer = setTimeout(run, 480);
    }

    /* Đồng bộ giá trị từ kho chung localStorage → input của bài (và ngược lại) */
    var prof = readProfile();
    var existingCode = normCode(codeEl.value);
    var existingName = nameEl ? nameEl.value.trim() : '';
    var existingLop = classEl ? classEl.value.trim() : '';

    if (prof.ma && (!existingCode || !isStrictStudentCode(existingCode))) {
      codeEl.value = prof.ma;
      fireInputEvent(codeEl, 'input');
    } else if (existingCode && isStrictStudentCode(existingCode) && !prof.ma) {
      saveProfile({ ma: existingCode });
    }

    if (nameEl) {
      if (prof.name && !existingName) {
        nameEl.value = prof.name;
        fireInputEvent(nameEl, 'input');
      } else if (existingName && !prof.name) {
        saveProfile({ name: existingName });
      }
    }

    if (classEl) {
      if (prof.lop && !existingLop) {
        classEl.value = prof.lop;
        fireInputEvent(classEl, 'change');
      } else if (existingLop && !prof.lop) {
        saveProfile({ lop: existingLop });
      }
    }

    /* Nếu đã có Mã HS sẵn → tự kiểm tra ngay để hiện badge xanh */
    if (normCode(codeEl.value)) {
      triggerVerify(codeEl.value, true);
    }

    /* Theo dõi khi học viên gõ thay đổi */
    codeEl.addEventListener('input', function () {
      var c = normCode(codeEl.value);
      if (isStrictStudentCode(c) || c === '') saveProfile({ ma: c });
      triggerVerify(c, false);
    });
    codeEl.addEventListener('blur', function () {
      var c = normCode(codeEl.value);
      if (c && codeEl.value !== c) {
        codeEl.value = c;
        fireInputEvent(codeEl, 'input');
      }
      if (isStrictStudentCode(c)) saveProfile({ ma: c });
      triggerVerify(c, true);
    });

    if (nameEl) {
      nameEl.addEventListener('input', function () {
        saveProfile({ name: nameEl.value });
      });
    }
    if (classEl) {
      classEl.addEventListener('change', function () {
        saveProfile({ lop: classEl.value });
      });
    }

    /* Nâng cấp fetch payload gửi Google Sheet cho bài đời cũ */
    installSheetFetchEnhancer(function () {
      return codeEl.value;
    });

    /* Capture guard khi bấm Nộp bài: chặn mã sai định dạng (bài đời cũ) & mã Hub đã xác nhận không tồn tại */
    if (btnEl) {
      btnEl.addEventListener(
        'click',
        function (e) {
          var c = normCode(codeEl.value);
          if (c && codeEl.value !== c) {
            codeEl.value = c;
            fireInputEvent(codeEl, 'input');
          }
          if (isLegacy) {
            if (!c) {
              if (resultEl) {
                resultEl.innerHTML =
                  '<div class="submit-warn">⚠️ Cần có <b>Mã HS</b> mới nộp bài được. Em nhập mã cô gửi qua Zalo (VD: <b>K2631-01</b>) nhé.</div>';
              }
              codeEl.focus();
              e.preventDefault();
              e.stopImmediatePropagation();
              return;
            }
            if (!isStrictStudentCode(c)) {
              var msg = isClassCodeOnly(c)
                ? 'Em mới nhập mã lớp <b>' + escapeHtml(c) + '</b>, hãy thêm số thứ tự học viên (VD: <b>' + escapeHtml(c) + '-01</b>).'
                : 'Mã HS “<b>' + escapeHtml(c) + '</b>” chưa đúng dạng (VD: <b>K2631-01</b>). Em kiểm tra lại với cô nhé.';
              if (resultEl) resultEl.innerHTML = '<div class="submit-warn">⚠️ ' + msg + '</div>';
              codeEl.focus();
              e.preventDefault();
              e.stopImmediatePropagation();
              return;
            }
          }
          if (lastVerify && lastVerify.state === 'invalid' && lastVerify.ma === c) {
            if (resultEl) {
              resultEl.innerHTML =
                '<div class="submit-warn">⚠️ ' + escapeHtml(lastVerify.loi) + ' Hãy kiểm tra lại Mã HS trước khi nộp bài nhé.</div>';
            }
            codeEl.focus();
            e.preventDefault();
            e.stopImmediatePropagation();
            return;
          }
          if (isStrictStudentCode(c)) {
            saveProfile({
              ma: c,
              name: nameEl ? nameEl.value : undefined,
              lop: classEl ? classEl.value : undefined
            });
          }
        },
        true
      );
    }
  }

  /* Hấp thụ ?ma=... ngay khi nạp script để cả index.html lẫn bài học đọc được liền */
  absorbUrlParams();

  function init() {
    injectStyles();
    injectHomePill();
    /* Chạy sau một nhịp ngắn để các script inline trong bài bind xong trước khi ta đồng bộ */
    setTimeout(enhanceLessonSubmitBar, 0);
  }

  window.YenVuSync = {
    HUB_API: HUB_API,
    STORAGE_KEY: STORAGE_KEY,
    normCode: normCode,
    isStrictStudentCode: isStrictStudentCode,
    isClassCodeOnly: isClassCodeOnly,
    classOfCode: classOfCode,
    readProfile: readProfile,
    saveProfile: saveProfile,
    verifyCode: verifyCode
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
