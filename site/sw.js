// 인터넷이 되면 항상 새 파일(매일 갱신되는 data/items.json 포함), 안 되면 마지막에 받아 둔 파일
const CACHE = 'cgbp-shell-v2';   // 같은 주소(github.io)의 다른 앱 저장분과 섞이지 않게 'cgbp-' 로 시작
const SHELL = ['./', 'index.html', 'install.html', 'inapp.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL.map(u => new Request(u, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('cgbp-shell-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || !url.href.startsWith(self.registration.scope)) return;
  const key = url.origin + url.pathname;
  const saved = () => caches.match(key).then(hit => hit || (e.request.mode === 'navigate' ? caches.match('index.html') : undefined));
  // no-cache: 브라우저에 남은 사본(GitHub Pages 는 10분)을 쓰기 전에 서버에 바뀌었는지 꼭 묻는다
  e.respondWith(fetch(url.href, { cache: 'no-cache', credentials: 'same-origin' }).then(res => {
    if (res.ok) {
      const copy = res.clone();
      e.waitUntil(caches.open(CACHE).then(c => c.put(key, copy)).catch(() => {}));
      return res;
    }
    return saved().then(hit => hit || res);
  }).catch(() => saved().then(hit => hit || Response.error())));
});
