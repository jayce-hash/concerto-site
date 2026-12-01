/* Concerto Backstage: the private editor for venue, tour and setlist data.
   Reads the same files the site and the apps read. Saves edits through
   /.netlify/functions/backstage, and Publish writes them to the site in one go. */
(function () {
  'use strict';
  var SUPABASE_URL = 'https://qgvukssbtfkbvahaiejm.supabase.co';
  var SUPABASE_ANON = 'sb_publishable_xuc86SqqrndgPMj5ToBuvw_EHDkRwYY';
  var FN = '/.netlify/functions';
  var REPO = 'jayce-hash/concerto-site';
  var sb = window.supabase.createClient(SUPABASE_URL, SUPABASE_ANON);
  var S = { venues: [], info: {}, tours: [], setlists: {}, pending: [], published: [], me: null, session: null, loaded: false };
  var CHECKED = 'official_source_confirmed';
  var SEC = [
    { k: 'bagPolicy', t: 'Bag Policy', lists: [['allowed', 'Allowed'], ['prohibited', 'Not Allowed']] },
    { k: 'gates', t: 'Entrances And Doors' },
    { k: 'ticketPickup', t: 'Tickets And Will Call' },
    { k: 'accessibility', t: 'Accessibility' },
    { k: 'parking', t: 'Parking', lists: [['lots', 'Lots And Garages']] },
    { k: 'rideshare', t: 'Rideshare' },
    { k: 'concessions', t: 'Food And Drink', lists: [['stands', 'Stands']] },
    { k: 'reEntry', t: 'Re-entry' }
  ];
  var TYPES = ['arena', 'stadium', 'amphitheater', 'theater', 'club', 'festival'];

  var $ = function (q, el) { return (el || document).querySelector(q); };
  var $$ = function (q, el) { return Array.prototype.slice.call((el || document).querySelectorAll(q)); };
  var view = $('[data-view]');
  function esc(v) { return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function today() { var d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function nice(d) { if (!d) return 'Never'; var p = d.split('-'); var m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][Number(p[1]) - 1]; return m ? m + ' ' + Number(p[2]) + ', ' + p[0] : d; }
  function slugify(v) { return String(v).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 110); }
  var toastTimer;
  function toast(msg, bad) { var t = $('[data-toast]'); t.textContent = msg; t.className = 'toast' + (bad ? ' bad' : ''); t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.hidden = true; }, bad ? 7000 : 3500); }

  function api(path, body) {
    var opts = { headers: { Authorization: 'Bearer ' + (S.session ? S.session.access_token : '') } };
    if (body) { opts.method = 'POST'; opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    return fetch(FN + path, opts).then(function (r) {
      return r.text().then(function (t) { var j = {}; try { j = t ? JSON.parse(t) : {}; } catch (e) {} if (!r.ok) { var err = new Error(j.error || 'Backstage could not do that. Try again.'); err.list = j.errors; throw err; } return j; });
    });
  }
  function getJson(url) { return fetch(url, { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error('Could not load ' + url); return r.json(); }); }

  // ---------- Health ----------
  function secsOf(slug) { var v = S.info[slug] || {}; return SEC.map(function (s) { return v[s.k] || {}; }); }
  function checkedCount(slug) { return secsOf(slug).filter(function (s) { return s.verificationStatus === CHECKED; }).length; }
  function lastChecked(slug) { return secsOf(slug).map(function (s) { return s.verified || ''; }).sort().pop() || ''; }
  function daysSince(d) { return d ? Math.floor((Date.now() - Date.parse(d + 'T12:00:00')) / 86400000) : 9999; }
  function pendingFor(kind, slug) { return S.pending.filter(function (c) { return c.kind === kind && c.slug === slug; })[0]; }

  // ---------- Views ----------
  function setNav(name) {
    $$('[data-nav] a').forEach(function (a) { if (a.getAttribute('href') === '#' + name) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    var n = S.pending.filter(function (c) { return c.status === 'pending' || c.status === 'failed'; }).length;
    var c = $('[data-count]'); c.hidden = !n; c.textContent = n;
    var tp = $('[data-top-publish]'); tp.hidden = !n || name === 'changes'; tp.textContent = 'Publish ' + n + (n === 1 ? ' Change' : ' Changes');
  }
  function head(title, sub, action, crumb) { return '<div class="head"><div>' + (crumb ? '<p class="crumb">' + crumb + '</p>' : '') + '<h1>' + esc(title) + '</h1>' + (sub ? '<p>' + sub + '</p>' : '') + '</div>' + (action || '') + '</div>'; }
  function mono(text, type) { return '<span class="mono t-' + esc(type || 'arena') + '" aria-hidden="true">' + esc(String(text || '?').replace(/^the /i, '').charAt(0).toUpperCase()) + '</span>'; }

  function home() {
    setNav('home');
    var total = S.venues.length * SEC.length, checked = 0, full = 0, none = 0, stale = 0;
    var per = SEC.map(function () { return 0; });
    S.venues.forEach(function (v) { var secs = secsOf(v.id), n = 0; secs.forEach(function (x, i) { if (x.verificationStatus === CHECKED) { n++; per[i]++; } }); checked += n; if (n === SEC.length) full++; if (n === 0) none++; if (daysSince(lastChecked(v.id)) > 90) stale++; });
    var pct = Math.round(checked / total * 100), C = 2 * Math.PI * 56;
    var noSet = S.tours.filter(function (t) { return !S.setlists[t.tourId] || !(S.setlists[t.tourId].songs || []).length; });
    var thin = S.venues.filter(function (v) { return /arena|stadium|amphitheater/.test(v.type) && checkedCount(v.id) < SEC.length; }).sort(function (a, b) { return checkedCount(a.id) - checkedCount(b.id); }).slice(0, 6);
    var open = S.pending.filter(function (c) { return c.status !== 'held'; });
    var bars = SEC.map(function (s, i) { return { t: s.t, p: Math.round(per[i] / S.venues.length * 100) }; }).sort(function (a, b) { return a.p - b.p; });
    view.innerHTML = head('Home', 'What concertocity.com and the Concerto apps are showing right now.')
      + '<div class="stack"><div class="card hero">'
      + '<div class="ring" role="img" aria-label="' + pct + ' percent of venue sections checked"><svg viewBox="0 0 132 132"><circle class="bgc" cx="66" cy="66" r="56"/><circle class="fgc" cx="66" cy="66" r="56" stroke-dasharray="' + C.toFixed(1) + '" stroke-dashoffset="' + (C * (1 - pct / 100)).toFixed(1) + '"/></svg><b>' + pct + '%</b></div>'
      + '<div><h2>' + checked.toLocaleString('en-US') + ' of ' + total.toLocaleString('en-US') + ' venue sections are checked against the venue’s own page.</h2><p class="hint">' + full + ' venues are complete, ' + none + ' have nothing confirmed yet, and ' + stale + ' have not been checked in 90 days. <a href="#venues?f=work">See what needs work</a></p></div>'
      + '<div class="stats">' + stat2(S.venues.length.toLocaleString('en-US'), 'venues') + stat2(S.tours.length, 'tours') + stat2(Object.keys(S.setlists).length, 'setlists') + '</div></div>'
      + '<div class="grid2">'
      + '<div class="card"><h2>Policies, Weakest First</h2><p class="hint">Share of venues where each policy is checked.</p><div class="bars">' + bars.map(function (b) { return '<div class="bar-row"><span>' + esc(b.t) + '</span><span class="track"><i class="' + (b.p < 50 ? 'low' : '') + '" style="width:' + b.p + '%"></i></span><b>' + b.p + '%</b></div>'; }).join('') + '</div></div>'
      + '<div class="stack"><div class="card"><h2>Waiting To Publish</h2>' + (open.length ? '<ul class="list">' + open.slice(0, 5).map(changeRow).join('') + '</ul><p class="hint"><a href="#changes">Open Changes to publish</a></p>' : '<p class="empty">Nothing is waiting. Edits you save show up here.</p>') + '</div>'
      + '<div class="card"><h2>Recent Updates</h2><p class="sub" style="margin:2px 0 8px">Everything that changed on the site and in the apps. <a href="#changes">See all</a></p>' + updatesList(5) + '</div></div>'
      + '<div class="card"><h2>Big Venues With Gaps</h2>' + (thin.length ? '<ul class="list">' + thin.map(venueRow).join('') + '</ul>' : '<p class="empty">Every arena, stadium and amphitheater is fully checked.</p>') + '</div>'
      + '<div class="card"><h2>Tours Without A Setlist</h2><p class="hint">' + noSet.length + ' of ' + S.tours.length + ' tours.</p><ul class="list">' + noSet.slice(0, 6).map(function (t) { return '<li><a class="rowlink" href="#setlist/' + esc(t.tourId) + '">' + mono(t.artist, 'tour') + '<span class="grow"><span class="name">' + esc(t.artist) + '</span><span class="sub">' + esc(t.tourName) + '</span></span><span class="pill warn">Add Setlist</span></a></li>'; }).join('') + '</ul></div>'
      + '</div></div>';
  }
  function stat2(n, cap) { return '<div class="stat"><div class="num">' + esc(n) + '</div><div class="cap">' + esc(cap) + '</div></div>'; }
  function venueRow(v) { var n = checkedCount(v.id), p = pendingFor('venue', v.id); return '<li><a class="rowlink" href="#venue/' + esc(v.id) + '">' + mono(v.name, v.type) + '<span class="grow"><span class="name">' + esc(v.name) + '</span><span class="sub">' + esc(v.city + (v.state ? ', ' + v.state : '')) + ' · last checked ' + esc(nice(lastChecked(v.id))) + '</span></span>' + (p ? '<span class="pill warn">Edited</span>' : '') + '<span class="meter" aria-hidden="true"><i style="width:' + (n / SEC.length * 100) + '%"></i></span><span class="pill ' + (n === SEC.length ? 'good' : n === 0 ? 'bad' : '') + '">' + n + ' of ' + SEC.length + '</span></a></li>'; }

  var vq = '', vf = 'all', vn = 40, drawVenues = null;
  function venues(arg) {
    setNav('venues');
    if (arg && arg.indexOf('f=work') >= 0) vf = 'work';
    view.innerHTML = head('Venues', S.venues.length.toLocaleString('en-US') + ' venues. Open one to edit its policies.', '<a class="btn" href="#venue-new">Add A Venue</a>')
      + '<div class="tools"><input type="search" aria-label="Search venues" placeholder="Search by venue, city or state" value="' + esc(vq) + '" data-q>'
      + '<div class="chips">' + [['all', 'All'], ['work', 'Needs Work'], ['full', 'Fully Checked'], ['stale', 'Not Checked In 90 Days']].map(function (c) { return '<button type="button" class="chip" data-f="' + c[0] + '" aria-pressed="' + (vf === c[0]) + '">' + c[1] + '</button>'; }).join('') + '</div></div>'
      + '<div class="card"><ul class="list" data-list></ul><p class="hint" data-more></p></div>';
    var draw = function () {
      var q = vq.trim().toLowerCase();
      var rows = S.venues.filter(function (v) {
        if (q && (v.name + ' ' + v.city + ' ' + v.state).toLowerCase().indexOf(q) < 0) return false;
        var n = checkedCount(v.id);
        return vf === 'all' || (vf === 'work' && n < SEC.length) || (vf === 'full' && n === SEC.length) || (vf === 'stale' && daysSince(lastChecked(v.id)) > 90);
      });
      if (vf === 'work') rows.sort(function (a, b) { return checkedCount(a.id) - checkedCount(b.id); });
      $('[data-list]').innerHTML = rows.slice(0, vn).map(venueRow).join('') || '<li class="empty">No venue matches. Try a shorter search, or choose All.</li>';
      $('[data-more]').innerHTML = rows.length > vn ? '<button type="button" class="link" data-show-more>Show 40 more of ' + rows.length.toLocaleString('en-US') + '</button>' : rows.length + (rows.length === 1 ? ' venue' : ' venues');
    };
    drawVenues = draw; draw();
    $('[data-q]').addEventListener('input', function (e) { vq = e.target.value; vn = 40; draw(); });
  }

  function field(label, name, value, cls, extra) { var id = 'f-' + name.replace(/[^a-z0-9]/gi, '-'); return '<div class="' + (cls || '') + '"><label for="' + id + '">' + esc(label) + '</label><input id="' + id + '" name="' + esc(name) + '" value="' + esc(value == null ? '' : value) + '" ' + (extra || '') + '></div>'; }
  function area(label, name, value, hint, rows) { var id = 'f-' + name.replace(/[^a-z0-9]/gi, '-'); return '<div class="full"><label for="' + id + '">' + esc(label) + '</label><textarea id="' + id + '" name="' + esc(name) + '" rows="' + (rows || 4) + '">' + esc(value || '') + '</textarea>' + (hint ? '<p class="hint">' + esc(hint) + '</p>' : '') + '</div>'; }
  function saveBar(label) { return '<div class="savebar"><div class="savebar-in"><input name="_note" aria-label="What changed" placeholder="What changed (optional)"><input name="_source" aria-label="Source link, kept private" placeholder="Source link, kept private (optional)" inputmode="url"><button class="btn" type="submit">' + esc(label) + '</button></div></div>'; }

  var activePanel = 'basics', activeFor = '';
  function venueEditor(slug, isNew) {
    setNav('venues');
    var base = isNew ? {} : S.info[slug];
    var row = isNew ? {} : S.venues.filter(function (v) { return v.id === slug; })[0] || {};
    if (!isNew && !base) { view.innerHTML = head('Venue Not Found', '<a href="#venues">Back to Venues</a>'); return; }
    if (activeFor !== (slug || 'new')) { activeFor = slug || 'new'; activePanel = 'basics'; }
    var p = !isNew && pendingFor('venue', slug);
    var draft = p && p.data ? p.data : null;
    var cur = {};
    SEC.forEach(function (s) { cur[s.k] = Object.assign({}, base[s.k] || {}, draft && draft.sections && draft.sections[s.k] ? draft.sections[s.k] : {}); });
    var b = draft ? draft.basics : { name: base.name, city: base.city, state: base.state, country: base.country, lat: base.lat, lng: base.lng, type: row.type };
    var bodyOf = function (c) { return c.note != null || c.body == null ? 'note' : 'body'; };
    var html = '<form data-form novalidate>' + head(isNew ? 'Add A Venue' : b.name, isNew ? 'A new venue goes live with the next site update, which adds its nearby places and map entry.' : esc((b.city || '') + (b.state ? ', ' + b.state : '')) + ' · ' + checkedCount(slug) + ' of ' + SEC.length + ' policies checked' + (p ? ' · <strong>You have an unpublished edit.</strong>' : ''), isNew ? '' : '<a class="btn ghost small" href="/venue/' + esc(slug) + '" target="_blank" rel="noopener">See The Live Page</a>', '<a href="#venues">Venues</a>')
      + '<div class="edit"><div class="card steps" role="tablist" aria-label="Parts of this venue">'
      + '<button type="button" class="step" role="tab" data-step="basics"><span class="dot none"></span>The Basics</button>'
      + SEC.map(function (s) { var ok = cur[s.k].verificationStatus === CHECKED, has = cur[s.k].summary || cur[s.k].note || cur[s.k].body; return '<button type="button" class="step" role="tab" data-step="' + s.k + '"><span class="dot ' + (ok ? 'ok' : has ? '' : 'none') + '"></span>' + s.t + (draft && draft.sections && draft.sections[s.k] ? '<span class="edited">Edited</span>' : '') + '</button>'; }).join('')
      + '</div><div class="stack">'
      + '<div class="card" data-panel="basics"><div class="panel-head"><h2>The Basics</h2></div><div class="fields">'
      + field('Venue Name', 'name', b.name, 'wide', 'required') + field('City', 'city', b.city) + field('State Or Region', 'state', b.state)
      + field('Country Code', 'country', b.country || 'US', '', 'maxlength="3"')
      + '<div><label for="f-type">Kind Of Venue</label><select id="f-type" name="type">' + TYPES.map(function (t) { return '<option value="' + t + '"' + (b.type === t ? ' selected' : '') + '>' + t.charAt(0).toUpperCase() + t.slice(1) + '</option>'; }).join('') + '</select></div>'
      + field('Latitude', 'lat', b.lat, '', 'inputmode="decimal"') + field('Longitude', 'lng', b.lng, '', 'inputmode="decimal"')
      + (isNew ? '' : field('Seating Chart Link', 'seatingChartLink', base.seatingChartLink, 'wide', 'inputmode="url" placeholder="https://"') + field('Capacity', 'capacity', base.capacity))
      + '</div></div>';
    SEC.forEach(function (s) {
      var c = cur[s.k], body = bodyOf(c), ok = c.verificationStatus === CHECKED;
      html += '<div class="card" data-panel="' + s.k + '" hidden><div class="panel-head"><h2>' + s.t + '</h2><span class="pill ' + (ok ? 'good' : 'warn') + '">' + (ok ? 'Checked ' + esc(nice(c.verified)) : 'Not Confirmed') + '</span></div><div class="fields">'
        + field('One-Line Answer', s.k + '.summary', c.summary, 'full', 'maxlength="240"')
        + area('The Details', s.k + '.' + body, c[body], 'Plain sentences, as the venue states it.', 5)
        + (s.lists || []).map(function (l) { return area(l[1] + ' (One Per Line)', s.k + '.' + l[0], (c[l[0]] || []).join('\n'), '', 4); }).join('')
        + field('Official Link', s.k + '.officialLink', c.officialLink, 'full', 'inputmode="url" placeholder="https://"')
        + '<div class="wide"><label for="f-' + s.k + '-verified">Checked On</label><input id="f-' + s.k + '-verified" type="date" name="' + s.k + '.verified" value="' + esc(c.verified || '') + '"><p class="hint"><button type="button" class="link" data-today="' + s.k + '">Set To Today</button></p></div>'
        + '<div class="wide"><label for="f-' + s.k + '-st">Status</label><select id="f-' + s.k + '-st" name="' + s.k + '.verificationStatus"><option value="' + CHECKED + '"' + (ok ? ' selected' : '') + '>Checked Against The Official Page</option><option value="official_source_reviewed_no_specific_extract"' + (ok ? '' : ' selected') + '>Reviewed, Not Confirmed</option></select></div>'
        + '</div></div>';
    });
    html += saveBar(isNew ? 'Save New Venue' : 'Save Changes') + '</div>'
      + '<aside class="preview" aria-label="How this looks in the app"><div class="phone"><p class="phone-top">In The App</p><div data-preview></div></div></aside></div></form>';
    view.innerHTML = html;
    var form = $('[data-form]'), f = form.elements;
    var show = function (k) { activePanel = k; $$('[data-panel]', form).forEach(function (el) { el.hidden = el.dataset.panel !== k; }); $$('[data-step]', form).forEach(function (el) { el.setAttribute('aria-selected', String(el.dataset.step === k)); }); preview(); };
    var preview = function () {
      var out = '<h3>' + esc(f.name.value || 'Venue Name') + '</h3><p class="where">' + esc([f.city.value, f.state.value].filter(Boolean).join(', ')) + '</p>';
      SEC.forEach(function (s) {
        var body = bodyOf(cur[s.k]), on = activePanel === s.k, ok = f[s.k + '.verificationStatus'].value === CHECKED;
        var sum = f[s.k + '.summary'].value.trim(), det = f[s.k + '.' + body].value.trim();
        out += '<div class="pv' + (on ? ' on' : '') + '"><div class="pv-t"><span class="dot ' + (ok ? 'ok' : sum || det ? '' : 'none') + '"></span>' + s.t + '</div>'
          + (on ? '' : '<p class="pv-s">' + esc(sum || det.split(/(?<=[.!?])\s/)[0] || 'Nothing written yet.') + '</p>');
        if (on) {
          out += '<p class="pv-d">' + esc(sum || det || 'Nothing written yet.') + '</p>';
          (s.lists || []).forEach(function (l) { var items = f[s.k + '.' + l[0]].value.split('\n').map(function (x) { return x.trim(); }).filter(Boolean); if (items.length) out += '<ul class="pv-l">' + items.slice(0, 3).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + (items.length > 3 ? '<li>See All ' + items.length + '</li>' : '') + '</ul>'; });
          if (sum && det) out += '<p class="pv-d" style="color:var(--muted)">' + esc(det) + '</p>';
          if (f[s.k + '.verified'].value) out += '<p class="pv-c">' + (ok ? 'Checked ' : 'Last reviewed ') + esc(nice(f[s.k + '.verified'].value)) + '.</p>';
        }
        out += '</div>';
      });
      $('[data-preview]').innerHTML = out;
    };
    show(activePanel);
    form.addEventListener('input', preview);
    form.addEventListener('click', function (e) {
      var st = e.target.closest('[data-step]'); if (st) show(st.dataset.step);
      var t = e.target.closest('[data-today]'); if (t) { f[t.dataset.today + '.verified'].value = today(); f[t.dataset.today + '.verificationStatus'].value = CHECKED; preview(); }
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var sections = {};
      SEC.forEach(function (s) {
        var c = cur[s.k], body = bodyOf(c), next = {};
        next.summary = f[s.k + '.summary'].value.trim(); next[body] = f[s.k + '.' + body].value.trim();
        (s.lists || []).forEach(function (l) { next[l[0]] = f[s.k + '.' + l[0]].value.split('\n').map(function (x) { return x.trim(); }).filter(Boolean); });
        next.officialLink = f[s.k + '.officialLink'].value.trim(); next.verified = f[s.k + '.verified'].value; next.verificationStatus = f[s.k + '.verificationStatus'].value;
        var was = { summary: (c.summary || '').trim() }; was[body] = (c[body] || '').trim();
        (s.lists || []).forEach(function (l) { was[l[0]] = c[l[0]] || []; });
        was.officialLink = c.officialLink || ''; was.verified = c.verified || ''; was.verificationStatus = c.verificationStatus === CHECKED ? CHECKED : 'official_source_reviewed_no_specific_extract';
        var filled = next.summary || next[body];
        if ((isNew && filled) || (!isNew && JSON.stringify(next) !== JSON.stringify(was)) || (draft && draft.sections && draft.sections[s.k])) {
          (s.lists || []).forEach(function (l) { if (!next[l[0]].length && !(c[l[0]] || []).length) delete next[l[0]]; });
          sections[s.k] = next;
        }
      });
      var basics = { name: f.name.value, city: f.city.value, state: f.state.value, country: f.country.value, lat: f.lat.value, lng: f.lng.value, type: f.type.value };
      var theSlug = isNew ? slugify(f.name.value) : slug;
      if (isNew && !theSlug) { show('basics'); toast('Add the venue name first.', true); f.name.focus(); return; }
      if (isNew && S.info[theSlug]) { toast('A venue called ' + f.name.value + ' already exists. Open it from Venues to edit it.', true); return; }
      var data = { basics: basics, sections: sections };
      if (!isNew) data.extras = { seatingChartLink: f.seatingChartLink.value, capacity: f.capacity.value };
      save('venue', theSlug, data, f, isNew ? '#changes' : null);
    });
  }

  function save(kind, slug, data, f, go, action) {
    var btn = $('.savebar .btn'); if (btn) { btn.disabled = true; btn.dataset.label = btn.textContent; btn.textContent = 'Saving'; }
    api('/backstage', { op: 'save', kind: kind, slug: slug, action: action || 'upsert', data: data, note: f && f._note ? f._note.value : '', source_url: f && f._source ? f._source.value : '' })
      .then(refreshChanges).then(function () { toast(action === 'remove' ? 'Marked for removal. Publish from Changes.' : 'Saved. Publish from Changes to put it live.'); if (go) location.hash = go; else route(); })
      .catch(function (err) { toast(err.message, true); if (btn) { btn.disabled = false; btn.textContent = btn.dataset.label; } });
  }

  var tq = '';
  function tours() {
    setNav('tours');
    view.innerHTML = head('Tours', S.tours.length + ' tours. Dates come from Ticketmaster on their own; you only add the tour.', '<a class="btn" href="#tour-new">Add A Tour</a>')
      + '<div class="tools"><input type="search" aria-label="Search tours" placeholder="Search by artist or tour" value="' + esc(tq) + '" data-q></div><div class="card"><ul class="list" data-list></ul></div>';
    var draw = function () {
      var q = tq.trim().toLowerCase();
      var rows = S.tours.filter(function (t) { return !q || (t.artist + ' ' + t.tourName).toLowerCase().indexOf(q) >= 0; });
      $('[data-list]').innerHTML = rows.slice(0, 80).map(function (t) { var has = S.setlists[t.tourId] && (S.setlists[t.tourId].songs || []).length; return '<li><a class="rowlink" href="#tour/' + esc(t.tourId) + '">' + mono(t.artist, 'tour') + '<span class="grow"><span class="name">' + esc(t.artist) + '</span><span class="sub">' + esc(t.tourName) + (t.genre ? ' · ' + esc(t.genre) : '') + '</span></span>' + (pendingFor('tour', t.tourId) ? '<span class="pill warn">Edited</span>' : '') + '<span class="pill ' + (has ? 'good' : 'warn') + '">' + (has ? has + ' Songs' : 'No Setlist') + '</span></a></li>'; }).join('') || '<li class="empty">No tour matches that search.</li>';
    };
    draw(); $('[data-q]').addEventListener('input', function (e) { tq = e.target.value; draw(); });
  }
  function tourEditor(slug, isNew) {
    setNav('tours');
    var t = isNew ? {} : S.tours.filter(function (x) { return x.tourId === slug; })[0];
    if (!isNew && !t) { view.innerHTML = head('Tour Not Found', '<a href="#tours">Back to Tours</a>'); return; }
    var p = !isNew && pendingFor('tour', slug); if (p && p.data && p.action !== 'remove') t = Object.assign({}, t, p.data);
    var genres = Array.from(new Set(S.tours.map(function (x) { return x.genre; }).filter(Boolean))).sort();
    view.innerHTML = '<form data-form novalidate>' + head(isNew ? 'Add A Tour' : t.artist, isNew ? 'Find the artist, name the tour, save. The dates fill themselves in.' : '<a href="#tours">Tours</a> · <a href="/tour/' + esc(slug) + '" target="_blank" rel="noopener">See the live page</a> · <a href="#setlist/' + esc(slug) + '">Edit the setlist</a>')
      + '<div class="stack" style="max-width:820px"><div class="card"><div class="fields">'
      + field('Artist', 'artist', t.artist, 'wide', 'required')
      + (isNew ? '<div class="wide"><span class="label">Check The Artist</span><button type="button" class="btn ghost" data-tm>Find On Ticketmaster</button><div class="results" data-tm-results aria-live="polite"></div></div>' : '<div class="wide"></div>')
      + field('Tour Name', 'tourName', t.tourName, 'wide', 'required') + field('Tour Site', 'tourWebsite', t.tourWebsite, 'wide', 'inputmode="url" placeholder="https://"')
      + '<div class="wide"><label for="f-genre">Genre</label><select id="f-genre" name="genre"><option value="">Not Set</option>' + genres.map(function (g) { return '<option' + (t.genre === g ? ' selected' : '') + '>' + esc(g) + '</option>'; }).join('') + '</select></div>'
      + '</div></div>'
      + (isNew ? '' : '<div class="sep"><h2>Remove This Tour</h2><p class="hint">Takes the tour and its page off the site and out of the apps when you publish. The setlist is kept.</p><p style="margin-top:10px"><button type="button" class="btn danger" data-remove>Remove Tour</button></p></div>')
      + saveBar(isNew ? 'Save New Tour' : 'Save Changes') + '</div></form>';
    var form = $('[data-form]'), f = form.elements;
    if (isNew) $('[data-tm]').addEventListener('click', function () {
      var out = $('[data-tm-results]'), q = f.artist.value.trim();
      if (!q) { out.innerHTML = '<p class="hint">Type the artist first, then tap Find On Ticketmaster.</p>'; f.artist.focus(); return; }
      out.innerHTML = '<p class="hint">Looking.</p>';
      getJson(FN + '/tm/attractions.json?size=6&classificationName=music&keyword=' + encodeURIComponent(q)).then(function (r) {
        var list = (r._embedded && r._embedded.attractions) || [];
        out.innerHTML = list.length ? '<ul class="list">' + list.map(function (a) { var n = a.upcomingEvents && a.upcomingEvents._total; return '<li><span class="grow"><span class="name">' + esc(a.name) + '</span><span class="sub">' + (n ? n + ' upcoming dates on Ticketmaster' : 'No upcoming dates listed') + '</span></span><button type="button" class="btn small ghost" data-pick="' + esc(a.name) + '">Use This Name</button></li>'; }).join('') + '</ul>' : '<p class="hint">Ticketmaster has no artist by that name. Check the spelling, or save the tour anyway and its dates will be empty.</p>';
      }).catch(function () { out.innerHTML = '<p class="hint">Ticketmaster did not answer. Try again in a minute.</p>'; });
    });
    form.addEventListener('click', function (e) {
      var pick = e.target.closest('[data-pick]'); if (pick) { f.artist.value = pick.dataset.pick; toast('Artist set to ' + pick.dataset.pick + '.'); }
      if (e.target.closest('[data-remove]')) { var again = e.target.closest('[data-remove]'); if (again.dataset.sure) save('tour', slug, {}, f, '#changes', 'remove'); else { again.dataset.sure = '1'; again.textContent = 'Tap Again To Remove ' + t.artist; } }
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var theSlug = isNew ? slugify(f.artist.value + ' ' + f.tourName.value) : slug;
      if (isNew && S.tours.some(function (x) { return x.tourId === theSlug; })) { toast('That tour is already in Backstage. Open it from Tours.', true); return; }
      save('tour', theSlug, { artist: f.artist.value, tourName: f.tourName.value, tourWebsite: f.tourWebsite.value, genre: f.genre.value }, f, isNew ? '#changes' : null);
    });
  }

  function setlists() {
    setNav('setlists');
    var rows = S.tours.map(function (t) { var s = S.setlists[t.tourId]; return { t: t, n: s && s.songs ? s.songs.length : 0, updated: s ? s.updated : '' }; }).sort(function (a, b) { return (a.n ? 1 : 0) - (b.n ? 1 : 0) || String(a.updated).localeCompare(String(b.updated)); });
    view.innerHTML = head('Setlists', 'Tours with no setlist come first, then the oldest.')
      + '<div class="card"><ul class="list">' + rows.map(function (r) { return '<li><a class="rowlink" href="#setlist/' + esc(r.t.tourId) + '">' + mono(r.t.artist, 'tour') + '<span class="grow"><span class="name">' + esc(r.t.artist) + '</span><span class="sub">' + esc(r.t.tourName) + (r.updated ? ' · updated ' + esc(nice(r.updated)) : '') + '</span></span>' + (pendingFor('setlist', r.t.tourId) ? '<span class="pill warn">Edited</span>' : '') + '<span class="pill ' + (r.n ? 'good' : 'warn') + '">' + (r.n ? r.n + ' Songs' : 'No Setlist') + '</span></a></li>'; }).join('') + '</ul></div>';
  }
  function setlistEditor(slug) {
    setNav('setlists');
    var t = S.tours.filter(function (x) { return x.tourId === slug; })[0], s = S.setlists[slug] || {};
    var p = pendingFor('setlist', slug);
    var d = p && p.data && p.action !== 'remove' ? p.data : { artist: s.artist || (t && t.artist) || '', tour: s.tour || (t && t.tourName) || '', songs: s.songs || [], place: s.source && s.source.venue ? s.source.venue : '', eventDate: s.source && s.source.eventDate ? s.source.eventDate : '' };
    view.innerHTML = '<form data-form novalidate>' + head(d.artist || 'Setlist', '<a href="#setlists">Setlists</a>' + (t ? ' · ' + esc(t.tourName) : '') + ' · <a href="/setlist/' + esc(slug) + '" target="_blank" rel="noopener">See the live page</a>')
      + '<div class="stack" style="max-width:820px"><div class="card"><div class="fields">' + field('Artist', 'artist', d.artist, 'wide') + field('Tour Name', 'tour', d.tour, 'wide')
      + area('Songs, In Order (One Per Line)', 'songs', (d.songs || []).join('\n'), 'Leave out walk-on music, taped songs and DJ sets.', 16)
      + field('Show It Came From', 'place', d.place, 'wide', 'placeholder="Wembley Stadium, London, England"')
      + '<div class="wide"><label for="f-date">Show Date</label><input id="f-date" type="date" name="eventDate" value="' + esc(d.eventDate || '') + '"></div>'
      + '</div><p class="hint">The site and apps show the show and date. The source link below stays private.</p></div>' + saveBar('Save Setlist') + '</div></form>';
    var form = $('[data-form]');
    form.addEventListener('submit', function (e) { e.preventDefault(); var f = form.elements; save('setlist', slug, { artist: f.artist.value, tour: f.tour.value, songs: f.songs.value.split('\n'), place: f.place.value, eventDate: f.eventDate.value }, f); });
  }

  function label(c) {
    if (c.kind === 'venue') return (c.data && c.data.basics && c.data.basics.name) || (S.info[c.slug] && S.info[c.slug].name) || ((S.venues || []).filter(function (v) { return v.id === c.slug; })[0] || {}).name || c.slug;
    if (c.kind === 'tour') return (c.data && c.data.artist ? c.data.artist + ': ' + c.data.tourName : c.slug);
    return (c.data && c.data.artist ? c.data.artist : c.slug) + ' setlist';
  }
  function changeRow(c) {
    var what = c.kind === 'venue' ? (S.info[c.slug] ? 'Venue edit' : 'New venue') : c.kind === 'tour' ? (c.action === 'remove' ? 'Remove tour' : 'Tour') : (c.action === 'remove' ? 'Remove setlist' : 'Setlist');
    var tone = c.status === 'failed' ? 'bad' : c.status === 'published' ? 'good' : 'warn';
    var state = c.status === 'failed' ? 'Failed' : c.status === 'publishing' ? 'Publishing' : c.status === 'held' ? 'Next Site Update' : c.status === 'published' ? 'Published' : 'Ready';
    return '<li><span class="grow"><span class="name">' + esc(label(c)) + '</span><span class="sub">' + what + ' · ' + esc(c.created_by || '') + (c.note ? ' · ' + esc(c.note) : '') + (c.error ? ' · ' + esc(c.error) : '') + '</span></span><span class="pill ' + tone + '">' + state + '</span>' + (c.status === 'published' || c.status === 'publishing' ? '' : '<button type="button" class="btn small ghost" data-discard="' + esc(c.id) + '">Discard</button>') + '</li>';
  }
  var poll;
  function changes() {
    setNav('changes');
    var ready = S.pending.filter(function (c) { return c.status === 'pending' || c.status === 'failed'; });
    var busy = S.pending.some(function (c) { return c.status === 'publishing'; });
    var can = S.me && S.me.publishReady;
    view.innerHTML = head('Changes', 'Publish puts every ready edit on the site and in the apps, usually within five minutes.', '<button type="button" class="btn" data-publish' + (ready.length && can && !busy ? '' : ' disabled') + '>' + (busy ? 'Publishing' : 'Publish ' + (ready.length || '') + (ready.length === 1 ? ' Change' : ' Changes')) + '</button>')
      + (!can ? '<p class="card status bad" style="margin-bottom:16px">Publishing is not switched on yet. Add BACKSTAGE_GITHUB_TOKEN in Netlify, then redeploy. Edits you save are kept until then.</p>' : !ready.length && !busy ? '<p class="hint" style="margin-bottom:16px">Publish is off because nothing is waiting. Save an edit first.</p>' : '')
      + '<div class="stack"><div class="card"><h2>Waiting</h2>' + (S.pending.length ? '<ul class="list">' + S.pending.map(changeRow).join('') + '</ul>' : '<p class="empty">Nothing is waiting. Open a venue, tour or setlist and save a change.</p>') + '</div>'
      + '<div class="card"><h2>Published</h2>' + (S.published.length ? '<ul class="list">' + S.published.map(function (c) { return '<li><span class="grow"><span class="name">' + esc(label(c)) + '</span><span class="sub">' + esc(c.created_by || '') + ' · ' + esc(new Date(c.published_at).toLocaleString()) + (c.note ? ' · ' + esc(c.note) : '') + '</span></span>' + (c.commit_sha ? '<a class="pill" href="https://github.com/' + REPO + '/commit/' + esc(c.commit_sha) + '" target="_blank" rel="noopener">See The Change</a>' : '') + '</li>'; }).join('') + '</ul>' : '<p class="empty">Nothing has been published from Backstage yet.</p>') + '</div>' + '<div class="card"><h2>All Recent Updates</h2><p class="sub" style="margin:2px 0 8px">Includes direct updates that did not go through Publish.</p>' + updatesList(60) + '</div></div>';
    clearTimeout(poll);
    if (busy) poll = setTimeout(function () { refreshChanges().then(function () { if (location.hash.indexOf('#changes') === 0) { var still = S.pending.some(function (c) { return c.status === 'publishing'; }); if (!still) { toast(S.pending.some(function (c) { return c.status === 'failed'; }) ? 'Publishing failed. Nothing changed on the site.' : 'Published. The site and apps update in a few minutes.', S.pending.some(function (c) { return c.status === 'failed'; })); loadData().then(route); } else changes(); } }); }, 5000);
  }
  view.addEventListener('click', function (e) {
    var chip = e.target.closest('[data-f]');
    if (chip && drawVenues) { vf = chip.dataset.f; vn = 40; $$('[data-f]').forEach(function (x) { x.setAttribute('aria-pressed', String(x === chip)); }); drawVenues(); }
    if (e.target.closest('[data-show-more]') && drawVenues) { vn += 40; drawVenues(); }
    var d = e.target.closest('[data-discard]');
    if (d) { d.disabled = true; api('/backstage', { op: 'discard', id: d.dataset.discard }).then(refreshChanges).then(function () { toast('Discarded.'); route(); }).catch(function (err) { toast(err.message, true); }); }
    var pub = e.target.closest('[data-publish]');
    if (pub && !pub.disabled) {
      pub.disabled = true; pub.textContent = 'Publishing';
      fetch(FN + '/backstage-publish-background', { method: 'POST', headers: { Authorization: 'Bearer ' + S.session.access_token } })
        .then(function () { return new Promise(function (r) { setTimeout(r, 2500); }); }).then(refreshChanges).then(changes)
        .catch(function () { toast('Could not reach Backstage. Check your connection and try again.', true); pub.disabled = false; });
    }
  });

  // ---------- Loading and routing ----------
  // Every data change that reached the site, whoever made it: edits published here, and
  // direct updates (Claude's research runs). Read from the site's public change history.
  function loadUpdates() {
    return fetch('https://api.github.com/repos/' + REPO + '/commits?per_page=60', { headers: { Accept: 'application/vnd.github+json' } })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(function (rows) {
        S.updates = (rows || []).map(function (c) {
          var msg = (c.commit && c.commit.message) || '', first = msg.split('\n')[0];
          var m = /^(Data|Backstage):\s*(.+)$/.exec(first);
          if (!m) return null;
          var detail = msg.split('\n').slice(1).filter(function (l) { return l.trim() && !/^(Co-Authored-By|Claude-Session|Published by|- )/.test(l.trim()); })[0] || '';
          return { title: m[2].charAt(0).toUpperCase() + m[2].slice(1), detail: detail.trim(), who: m[1] === 'Backstage' ? 'Backstage' : 'Claude', when: c.commit.author && c.commit.author.date };
        }).filter(Boolean);
      }).catch(function () { S.updates = S.updates || []; });
  }
  function updatesList(n) {
    if (!S.updates) return '<p class="empty">Loading recent updates.</p>';
    var u = S.updates.slice(0, n);
    if (!u.length) return '<p class="empty">No data updates yet. Edits you publish and Claude’s direct updates show up here.</p>';
    return '<ul class="list">' + u.map(function (x) {
      return '<li><span class="grow"><span class="name">' + esc(x.title) + '</span><span class="sub">' + esc(x.who === 'Claude' ? 'Claude, direct update' : 'Published in Backstage') + ' · ' + esc(new Date(x.when).toLocaleString()) + (x.detail ? ' · ' + esc(x.detail) : '') + '</span></span><span class="pill good">Live</span></li>';
    }).join('') + '</ul>';
  }
  function refreshChanges() { return api('/backstage?op=changes').then(function (r) { S.pending = r.pending || []; S.published = r.published || []; }); }
  function loadData() { return Promise.all([getJson('/data/venues.json'), getJson('/data/venue_info.json'), getJson('/data/tours.json'), getJson('/setlists.json')]).then(function (r) { S.venues = r[0]; S.info = r[1]; S.tours = r[2]; S.setlists = r[3]; S.loaded = true; }); }
  function route() {
    if (!S.loaded) return;
    clearTimeout(poll);
    var h = decodeURIComponent(location.hash.replace(/^#/, '')) || 'home', parts = h.split('/');
    window.scrollTo(0, 0);
    if (parts[0] === 'venue' && parts[1]) venueEditor(parts[1]);
    else if (h === 'venue-new') venueEditor('', true);
    else if (parts[0].indexOf('venues') === 0) venues(h);
    else if (parts[0] === 'tour' && parts[1]) tourEditor(parts[1]);
    else if (h === 'tour-new') tourEditor('', true);
    else if (h === 'tours') tours();
    else if (parts[0] === 'setlist' && parts[1]) setlistEditor(parts[1]);
    else if (h === 'setlists') setlists();
    else if (h === 'changes') changes();
    else home();
    $('#main').focus({ preventScroll: true });
  }
  window.addEventListener('hashchange', route);

  function boot(session) {
    S.session = session;
    var gate = $('[data-gate]'), app = $('[data-app]'), status = $('[data-signin-status]');
    if (!session) { gate.hidden = false; app.hidden = true; return; }
    api('/backstage?op=me').then(function (me) {
      S.me = me;
      if (!me.admin) { gate.hidden = false; app.hidden = true; status.className = 'status bad'; status.textContent = (me.email || 'This account') + ' does not have access to Backstage. Sign in with the email that was added to Backstage.'; return; }
      gate.hidden = true; app.hidden = false; $('[data-who-name]').textContent = me.name || me.email;
      view.innerHTML = '<p class="empty">Loading the data.</p>';
      loadUpdates().then(function () { var h = location.hash.replace(/\?.*$/, ''); if (h === '' || h === '#home' || h === '#changes') route(); });
      return Promise.all([loadData(), refreshChanges()]).then(route);
    }).catch(function (err) { status.className = 'status bad'; status.textContent = err.message; });
  }

  // ---------- Search everything, and the theme ----------
  var search = $('[data-search]'), hits = $('[data-hits]');
  function findAll(q) {
    q = q.trim().toLowerCase(); if (q.length < 2) return [];
    var out = [];
    S.venues.forEach(function (v) { if (out.length < 40 && (v.name + ' ' + v.city + ' ' + v.state).toLowerCase().indexOf(q) >= 0) out.push({ href: '#venue/' + v.id, name: v.name, sub: v.city + (v.state ? ', ' + v.state : ''), kind: 'Venue', tile: mono(v.name, v.type), rank: v.name.toLowerCase().indexOf(q) === 0 ? 0 : 1 }); });
    S.tours.forEach(function (t) { if ((t.artist + ' ' + t.tourName).toLowerCase().indexOf(q) >= 0) out.push({ href: '#tour/' + t.tourId, name: t.artist, sub: t.tourName, kind: 'Tour', tile: mono(t.artist, 'tour'), rank: t.artist.toLowerCase().indexOf(q) === 0 ? 0 : 1 }); });
    return out.sort(function (a, b) { return a.rank - b.rank; }).slice(0, 8);
  }
  function drawHits() {
    var list = findAll(search.value);
    hits.hidden = !search.value.trim() || document.activeElement !== search;
    hits.innerHTML = list.length ? list.map(function (h, i) { return '<a class="hit" href="' + esc(h.href) + '"' + (i === 0 ? ' aria-selected="true"' : '') + '>' + h.tile + '<span class="grow"><span class="name">' + esc(h.name) + '</span><span class="sub">' + esc(h.sub) + '</span></span><small>' + h.kind + '</small></a>'; }).join('') : '<p class="empty">Nothing matches. Try the venue, the city or the artist.</p>';
  }
  search.addEventListener('input', drawHits);
  search.addEventListener('focus', drawHits);
  search.addEventListener('keydown', function (e) { if (e.key === 'Enter') { var first = $('.hit', hits); if (first) { location.hash = first.getAttribute('href'); search.value = ''; hits.hidden = true; search.blur(); } } if (e.key === 'Escape') { search.value = ''; hits.hidden = true; search.blur(); } });
  hits.addEventListener('click', function (e) { if (e.target.closest('.hit')) { search.value = ''; hits.hidden = true; } });
  document.addEventListener('click', function (e) { if (!e.target.closest('.search')) hits.hidden = true; });
  document.addEventListener('keydown', function (e) { if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) && !$('[data-app]').hidden) { e.preventDefault(); search.focus(); } });
  function isDark() { var t = document.documentElement.getAttribute('data-theme'); return t ? t === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches; }
  function themeLabel() { $('[data-theme-label]').textContent = isDark() ? 'Light Mode' : 'Dark Mode'; }
  $('[data-theme-toggle]').addEventListener('click', function () { var next = isDark() ? 'light' : 'dark'; document.documentElement.setAttribute('data-theme', next); try { localStorage.setItem('backstage.theme', next); } catch (e) {} themeLabel(); });
  themeLabel();

  $('[data-signin]').addEventListener('submit', function (e) {
    e.preventDefault();
    var email = e.target.elements.email.value.trim(), status = $('[data-signin-status]');
    if (!email) { status.className = 'status bad'; status.textContent = 'Type your email first.'; return; }
    status.className = 'status'; status.textContent = 'Sending.';
    sb.auth.signInWithOtp({ email: email, options: { emailRedirectTo: location.origin + location.pathname, shouldCreateUser: false } }).then(function (r) {
      if (r.error) { status.className = 'status bad'; status.textContent = /rate|seconds/i.test(r.error.message) ? 'A link was just sent. Wait a minute, then try again.' : 'No link was sent. Check the email address, then try again.'; }
      else status.textContent = 'Check your email and open the link on this device.';
    });
  });
  $('[data-signout]').addEventListener('click', function () { sb.auth.signOut().then(function () { location.hash = ''; location.reload(); }); });
  sb.auth.getSession().then(function (r) { boot(r.data ? r.data.session : null); });
  sb.auth.onAuthStateChange(function (ev, session) { if (ev === 'SIGNED_IN' && !S.session) boot(session); if (ev === 'TOKEN_REFRESHED') S.session = session; });
})();
