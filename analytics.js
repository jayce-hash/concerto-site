/* Concerto website analytics, with consent.
   Google Analytics loads only after a visitor chooses Accept. The choice is kept in this browser
   (localStorage "concerto.cookies": "yes" or "no"). A browser that sends Global Privacy Control is
   treated as Decline and is not asked. Any element with data-cookie-settings reopens the question. */
(function () {
  var ID = 'G-GBM2Z91QJX', KEY = 'concerto.cookies', loaded = false;
  function get() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function set(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  function allowed() { return !navigator.globalPrivacyControl && get() === 'yes'; }
  function load() {
    if (!allowed()) return;
    window['ga-disable-' + ID] = false;
    if (loaded) return; loaded = true;
    var s = document.createElement('script'); s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID; document.head.appendChild(s);
    window.dataLayer = window.dataLayer || [];
    function gtag() { if (allowed()) window.dataLayer.push(arguments); }
    window.gtag = gtag; gtag('js', new Date()); gtag('config', ID);
  }
  function clear() {
    document.cookie.split(';').forEach(function (c) {
      var n = c.split('=')[0].trim();
      if (n.indexOf('_ga') === 0) ['', '; domain=.concertocity.com', '; domain=concertocity.com'].forEach(function (d) {
        document.cookie = n + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
      });
    });
  }
  function ask() {
    if (navigator.globalPrivacyControl) return;
    if (document.getElementById('cc-ask')) return;
    var css = '#cc-ask{position:fixed;left:16px;right:16px;bottom:16px;z-index:9000;max-width:560px;margin:0 auto;background:#fff;color:#121E36;border:1px solid rgba(18,30,54,.14);border-radius:16px;padding:18px 20px;font:400 15px/1.5 "DM Sans",system-ui,sans-serif;box-shadow:0 10px 30px rgba(18,30,54,.12)}'
      + '#cc-ask p{margin:0 0 14px}#cc-ask a{color:#121E36;text-decoration:underline}'
      + '#cc-ask div{display:flex;gap:10px}#cc-ask button{flex:1;min-height:44px;border-radius:999px;border:1.5px solid #121E36;font:600 15px/1 "DM Sans",system-ui,sans-serif;cursor:pointer}'
      + '#cc-ask .cc-no{background:#fff;color:#121E36}#cc-ask .cc-yes{background:#121E36;color:#fff}'
      + '#cc-ask button:focus-visible,#cc-ask a:focus-visible{outline:3px solid #5A6478;outline-offset:2px}';
    var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    var box = document.createElement('section'); box.id = 'cc-ask'; box.setAttribute('aria-label', 'Cookie choice');
    box.innerHTML = '<p>Concerto would like to use analytics cookies to see which pages are useful. The site works the same either way. <a href="/cookies">Cookie Policy</a></p>'
      + '<div><button type="button" class="cc-no">Decline</button><button type="button" class="cc-yes">Accept</button></div>';
    box.querySelector('.cc-no').addEventListener('click', function () { set('no'); window['ga-disable-' + ID] = true; clear(); box.remove(); });
    box.querySelector('.cc-yes').addEventListener('click', function () { set('yes'); box.remove(); load(); });
    document.body.appendChild(box);
  }
  function start() {
    var v = get();
    if (navigator.globalPrivacyControl) { window['ga-disable-' + ID] = true; clear(); }
    else if (v === 'yes') load();
    else if (v !== 'no' && !navigator.globalPrivacyControl) ask();
    document.addEventListener('click', function (ev) {
      var t = ev.target.closest && ev.target.closest('[data-cookie-settings]');
      if (t) { ev.preventDefault(); ask(); }
    });
  }
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
