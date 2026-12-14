/* 카카오톡 등 앱 안 브라우저에서는 홈 화면 설치가 안 됩니다. 알려 주고 바깥 브라우저로 여는 방법을 보여 줍니다.
   index.html 과 install.html 이 함께 씁니다. */
(function () {
  var ua = navigator.userAgent;
  var kakao = /KAKAOTALK/i.test(ua);
  var inApp = kakao || /NAVER\(inapp|DaumApps|Instagram|FBAN|FBAV|Line\/|; wv\)/i.test(ua);
  window.CGBP_INAPP = inApp;
  if (!inApp) return;
  var ios = /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  var android = /Android/i.test(ua);
  var here = location.href.split('#')[0];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  var style = el('style');
  style.textContent = '.inapp{box-sizing:border-box;max-width:536px;width:calc(100% - 24px);background:#FBF3DD;color:#171A21;border:3px solid #E9B949;border-radius:12px;padding:14px;margin:12px auto;font-size:14px;line-height:1.55;word-break:keep-all}' +
    '.inapp strong{display:block;font-size:17px;margin-bottom:6px}.inapp p{margin:0 0 8px}' +
    '.inapp .go{display:block;box-sizing:border-box;min-height:48px;margin:0 0 8px;border-radius:10px;background:#b3321f;color:#fff;font-size:16px;font-weight:700;text-align:center;text-decoration:none;padding:12px}' +
    '.inapp .row{display:flex;gap:6px}.inapp input{flex:1;min-width:0;height:42px;font:inherit;font-size:16px;padding:8px;border:1px solid #b9a466;border-radius:8px;background:#fff;color:#171A21}' +
    '.inapp .row button{flex:none;font:inherit;font-weight:700;border:1px solid #1f3a52;border-radius:8px;background:#1f3a52;color:#fff;padding:0 14px;height:42px;cursor:pointer}' +
    '@media print{.inapp{display:none!important}}';
  document.head.appendChild(style);

  var box = el('section', 'inapp');
  box.id = 'inappBanner';
  box.setAttribute('role', 'alert');
  box.appendChild(el('strong', '', (kakao ? '카카오톡' : '앱') + ' 안에서는 설치할 수 없어요'));
  if (android) {
    box.appendChild(el('p', '', '아래 빨간 버튼을 눌러 크롬이나 삼성 인터넷으로 열어 주세요.'));
    var go = el('a', 'go', '바깥 브라우저로 열기');
    go.id = 'btnExternal';
    go.href = kakao ? 'kakaotalk://web/openExternal?url=' + encodeURIComponent(here)
      : 'intent://' + here.replace(/^https?:\/\//, '') + '#Intent;scheme=' + location.protocol.slice(0, -1) + ';package=com.android.chrome;end';
    box.appendChild(go);
    box.appendChild(el('p', '', '안 열리면: ⋮ 메뉴 → "다른 브라우저로 열기". 또는 아래 주소를 복사해 크롬에 붙여 넣으세요.'));
  } else {
    box.appendChild(el('p', '', ios ? '화면의 공유·⋯ 버튼 → "Safari로 열기"를 누르세요. 그런 메뉴가 없으면 아래 주소를 복사해 Safari에 붙여 넣으세요.'
      : '아래 주소를 복사해 크롬 등 브라우저에 붙여 넣으세요.'));
  }
  var row = el('div', 'row');
  var input = el('input');
  input.readOnly = true;
  input.value = here;
  input.setAttribute('aria-label', '앱 주소');
  var copy = el('button', '', '주소 복사');
  copy.type = 'button';
  copy.id = 'btnCopyUrl';
  copy.onclick = function () {
    var done = function (ok) { copy.textContent = ok ? '복사했어요' : '길게 눌러 복사'; };
    var old = function () {
      input.focus(); input.select(); input.setSelectionRange(0, input.value.length);
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) {}
      done(ok);
    };
    if (navigator.clipboard) navigator.clipboard.writeText(here).then(function () { done(true); }, old);
    else old();
  };
  row.appendChild(input);
  row.appendChild(copy);
  box.appendChild(row);
  document.body.insertBefore(box, document.body.firstChild);
})();
