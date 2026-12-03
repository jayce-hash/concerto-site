// netlify/functions/lib/backstage.js
// Concerto Backstage: the shared rules for the private data site.
//
// The repo's data files stay the single source the site and the apps read:
//   data/venues.json, data/venue_info.json, data/tours.json, setlists.json
// Backstage saves each edit as a row in backstage_changes (Supabase), and Publish
// turns every pending row into ONE commit on the site repo. Netlify deploys that commit,
// so a change is on concertocity.com and in the apps a few minutes later, and git
// history is the undo.
//
// Who may use it: an email in backstage_admins (signed in through Supabase), or a caller
// holding BACKSTAGE_KEY (automation). Nothing here is reachable without one of the two.
const { createClient } = require('@supabase/supabase-js');

const H = {
  'Content-Type': 'application/json',
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-Backstage-Key',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Cache-Control': 'no-store',
};
const reply = (statusCode, body) => ({ statusCode, headers: H, body: JSON.stringify(body) });
const sbAdmin = () => createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY);

const SECTIONS = ['bagPolicy', 'parking', 'rideshare', 'concessions', 'accessibility', 'reEntry', 'ticketPickup', 'gates'];
const LISTS = ['allowed', 'prohibited', 'lots', 'stands'];
const TYPES = ['arena', 'stadium', 'amphitheater', 'theater', 'club', 'festival'];
const STATUSES = ['official_source_confirmed', 'official_source_reviewed_no_specific_extract'];
const SLUG = /^[a-z0-9][a-z0-9-]{0,118}$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const FILES = { venues: 'data/venues.json', info: 'data/venue_info.json', tours: 'data/tours.json', setlists: 'setlists.json' };

// ---- Who is asking ----
function timingSafeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
async function whoIs(event, sb) {
  const h = event.headers || {};
  const key = h['x-backstage-key'] || h['X-Backstage-Key'];
  if (key && process.env.BACKSTAGE_KEY && process.env.BACKSTAGE_KEY.length >= 24 && timingSafeEqual(key, process.env.BACKSTAGE_KEY)) {
    return { email: 'claude@backstage', name: 'Claude', admin: true };
  }
  const token = (h.authorization || h.Authorization || '').replace(/^Bearer /i, '');
  if (!token) return null;
  const { data, error } = await sb.auth.getUser(token);
  const email = !error && data && data.user && data.user.email ? data.user.email.toLowerCase() : '';
  if (!email) return null;
  const r = await sb.from('backstage_admins').select('email,name').eq('email', email).maybeSingle();
  if (r.error || !r.data) return { email, admin: false };
  return { email, name: r.data.name || email, admin: true };
}

// ---- Cleaning what comes in ----
const str = (v, max) => (typeof v === 'string' ? v.replace(/\s+/g, ' ').trim().slice(0, max) : '');
function https(v) {
  const s = str(v, 400); if (!s) return '';
  try { const u = new URL(s); return u.protocol === 'https:' && !u.username && !u.password ? u.href : null; } catch (_) { return null; }
}
function cleanSection(input, errs, label) {
  const out = {};
  for (const f of ['summary', 'note', 'body', 'title', 'quote']) {
    if (input[f] != null) { const v = str(input[f], f === 'summary' ? 240 : 1600); if (v) out[f] = v; }
  }
  for (const f of LISTS) {
    if (Array.isArray(input[f])) out[f] = input[f].map((x) => str(x, 160)).filter(Boolean).slice(0, 60);
  }
  const link = https(input.officialLink);
  if (link === null) errs.push(`${label}: the official link has to start with https://`);
  out.officialLink = link || '';
  const verified = str(input.verified, 10);
  if (verified && !DATE.test(verified)) errs.push(`${label}: the checked date has to look like 2026-11-30`);
  out.verified = verified;
  out.verificationStatus = STATUSES.includes(input.verificationStatus) ? input.verificationStatus : STATUSES[1];
  if (out.verificationStatus === STATUSES[0] && !out.officialLink) errs.push(`${label}: add the official link before marking it Checked`);
  if (!out.summary && !out.note && !out.body) errs.push(`${label}: write a summary or the details`);
  return out;
}
// Returns { data } ready to store, or { errors: [...] } in words a person can act on.
function clean(kind, slug, action, input) {
  const errs = [];
  if (!['venue', 'tour', 'setlist'].includes(kind)) return { errors: ['Unknown kind of record.'] };
  if (!SLUG.test(slug || '')) return { errors: ['The address name can only use lowercase letters, numbers and dashes.'] };
  if (action === 'remove') {
    if (kind === 'venue') return { errors: ['Venues cannot be removed from Backstage yet.'] };
    return { data: {} };
  }
  const d = input && typeof input === 'object' ? input : {};
  if (kind === 'venue') {
    const b = d.basics || {};
    const basics = { name: str(b.name, 120), city: str(b.city, 80), state: str(b.state, 60), country: str(b.country, 3).toUpperCase(), lat: Number(b.lat), lng: Number(b.lng), type: TYPES.includes(b.type) ? b.type : '' };
    if (!basics.name) errs.push('Add the venue name.');
    if (!basics.city) errs.push('Add the city.');
    if (!basics.country) errs.push('Add the country code, such as US.');
    if (!Number.isFinite(basics.lat) || Math.abs(basics.lat) > 90 || !Number.isFinite(basics.lng) || Math.abs(basics.lng) > 180) errs.push('Add the map position (latitude and longitude).');
    if (!basics.type) errs.push('Choose the kind of venue.');
    const sections = {};
    for (const k of SECTIONS) if (d.sections && d.sections[k]) sections[k] = cleanSection(d.sections[k], errs, k);
    const extras = {};
    if (d.extras) {
      const sc = https(d.extras.seatingChartLink); if (sc === null) errs.push('The seating chart link has to start with https://'); else extras.seatingChartLink = sc;
      extras.capacity = str(d.extras.capacity, 20);
    }
    return errs.length ? { errors: errs } : { data: { basics, sections, extras } };
  }
  if (kind === 'tour') {
    const site = https(d.tourWebsite);
    if (site === null) errs.push('The tour site has to start with https://');
    const out = { tourId: slug, tourName: str(d.tourName, 140), artist: str(d.artist, 120), tourWebsite: site || '', genre: str(d.genre, 60) };
    if (!out.tourName) errs.push('Add the tour name.');
    if (!out.artist) errs.push('Add the artist.');
    return errs.length ? { errors: errs } : { data: out };
  }
  // setlist
  const songs = Array.isArray(d.songs) ? d.songs.map((x) => str(x, 160)).filter(Boolean).slice(0, 90) : [];
  const out = { artist: str(d.artist, 120), tour: str(d.tour, 140), songs, place: str(d.place, 160), eventDate: str(d.eventDate, 10) };
  if (!out.artist) errs.push('Add the artist.');
  if (!out.tour) errs.push('Add the tour name.');
  if (songs.length < 3) errs.push('Add the songs, one per line.');
  if (out.eventDate && !DATE.test(out.eventDate)) errs.push('The show date has to look like 2026-11-30');
  return errs.length ? { errors: errs } : { data: out };
}

// ---- Writing the files exactly the way they are kept ----
// Each file is one record per top-level entry, written with two-space indents. Backstage
// replaces only the entries it changed and leaves every other byte alone, so a publish is a
// small, readable commit (and a number written as 18.0 stays 18.0).
function splitEntries(raw, open) {
  // open is '{' for a list of records, or null for a map of "key": { ... } records.
  const lines = raw.split('\n');
  const entries = []; let cur = null;
  for (let i = 1; i < lines.length; i++) {
    const l = lines[i];
    if (!cur) {
      const m = open ? (l === '  {' ? [''] : null) : l.match(/^  ("(?:[^"\\]|\\.)*"): \{$/);
      if (m) cur = { key: open ? null : JSON.parse(m[1]), lines: [l] };
      continue;
    }
    cur.lines.push(l);
    if (l === '  }' || l === '  },') { cur.lines[cur.lines.length - 1] = '  }'; cur.text = cur.lines.join('\n'); entries.push(cur); cur = null; }
  }
  return entries;
}
const entryText = (value, key) => (key == null ? '  ' : `  ${JSON.stringify(key)}: `) + JSON.stringify(value, null, 2).replace(/\n/g, '\n  ');
const joinMap = (entries) => '{\n' + entries.map((e) => e.text).join(',\n') + '\n}\n';
const joinList = (entries) => '[\n' + entries.map((e) => e.text).join(',\n') + '\n]\n';
const valueOf = (e) => JSON.parse(e.key == null ? e.text : e.text.slice(e.text.indexOf(': ') + 2));

const blankSection = () => ({ note: 'Concerto has not confirmed this yet. Check with the venue before you go.', officialLink: '', verified: '', verificationStatus: STATUSES[1] });

// Applies pending changes to the four files. `files` holds raw text by key; returns
// { files: { key: newText }, summary: [...] } with only the files that changed.
function apply(files, changes, today) {
  const venues = splitEntries(files.venues, '{'), tours = splitEntries(files.tours, '{');
  const info = splitEntries(files.info, null), setlists = splitEntries(files.setlists, null);
  for (const e of venues) e.id = valueOf(e).id;
  for (const e of tours) e.id = valueOf(e).tourId;
  const summary = [], held = [];
  const setEntry = (list, key, value, mapKey, front) => {
    const text = entryText(value, mapKey ? key : null);
    const hit = list.find((e) => (mapKey ? e.key : e.id) === key);
    if (hit) hit.text = text; else if (front) list.unshift({ key: mapKey ? key : null, id: key, text }); else list.push({ key: mapKey ? key : null, id: key, text });
  };
  const drop = (list, key, mapKey) => { const i = list.findIndex((e) => (mapKey ? e.key : e.id) === key); if (i >= 0) list.splice(i, 1); return i >= 0; };
  for (const c of changes) {
    const d = c.data || {};
    if (c.kind === 'venue') {
      const hit = info.find((e) => e.key === c.slug);
      // A new venue also needs its nearby places, its map entry and the release counts, which the
      // site update builds. Backstage holds it instead of publishing half a venue.
      if (!hit) { held.push(c.id); continue; }
      const cur = valueOf(hit);
      const b = d.basics;
      const next = {};
      // Keep the key order the file uses: basics, the eight sections, then the extras.
      for (const k of ['name', 'city', 'state', 'country', 'lat', 'lng']) next[k] = b[k];
      for (const k of SECTIONS) {
        const incoming = d.sections && d.sections[k];
        if (incoming) {
          const keep = cur[k] || {}; next[k] = {};
          if (keep.title && !incoming.title) next[k].title = keep.title;
          Object.assign(next[k], incoming);
          // Anything else the record carried (a venue's own marks, for instance) stays. An old
          // word-for-word quote does not: it was evidence for the text that was just replaced.
          for (const f of Object.keys(keep)) if (!(f in next[k]) && !['summary', 'note', 'body', 'title', 'quote', ...LISTS].includes(f)) next[k][f] = keep[f];
        } else next[k] = cur[k] || blankSection();
      }
      next.seatingChartLink = d.extras && d.extras.seatingChartLink != null ? d.extras.seatingChartLink : (cur.seatingChartLink || '');
      next.photo = cur.photo || '';
      next.capacity = d.extras && d.extras.capacity != null ? d.extras.capacity : (cur.capacity || '');
      for (const k of Object.keys(cur)) if (!(k in next)) next[k] = cur[k];
      if (!hit || JSON.stringify(next) !== JSON.stringify(cur)) setEntry(info, c.slug, next, true);
      const row = venues.find((e) => e.id === c.slug);
      const basics = { name: b.name, city: b.city, state: b.state, country: b.country, lat: b.lat, lng: b.lng };
      if (row) { const v = valueOf(row); const nv = { ...v, ...basics, type: b.type }; if (JSON.stringify(nv) !== JSON.stringify(v)) row.text = entryText(nv, null); }
      else setEntry(venues, c.slug, { id: c.slug, ...basics, guideUrl: `/cityguide/${c.slug}`, type: b.type }, false);
      summary.push(`${hit ? 'Updated' : 'Added'} ${b.name}`);
    } else if (c.kind === 'tour') {
      if (c.action === 'remove') { if (drop(tours, c.slug, false)) summary.push(`Removed tour ${c.slug}`); continue; }
      const hit = tours.find((e) => e.id === c.slug);
      const row = { ...(hit ? valueOf(hit) : {}), tourId: c.slug, tourName: d.tourName, artist: d.artist };
      if (d.tourWebsite) row.tourWebsite = d.tourWebsite; else delete row.tourWebsite;
      if (d.genre) row.genre = d.genre; else delete row.genre;
      setEntry(tours, c.slug, row, false, true);
      summary.push(`${hit ? 'Updated' : 'Added'} tour ${d.artist}`);
    } else if (c.kind === 'setlist') {
      if (c.action === 'remove') { if (drop(setlists, c.slug, true)) summary.push(`Removed setlist ${c.slug}`); continue; }
      const had = setlists.some((e) => e.key === c.slug);
      const entry = { artist: d.artist, tour: d.tour, updated: today, songs: d.songs };
      // The public file never names where a setlist came from. The source link stays in Backstage.
      if (d.place) { entry.note = `Reported setlist from ${d.place}${d.eventDate ? `, ${d.eventDate}` : ''}.`; entry.source = { kind: 'reported', venue: d.place, ...(d.eventDate ? { eventDate: d.eventDate } : {}) }; }
      setEntry(setlists, c.slug, entry, true);
      summary.push(`${had ? 'Updated' : 'Added'} setlist ${d.artist}`);
    }
  }
  const out = {};
  const v2 = joinList(venues), t2 = joinList(tours), i2 = joinMap(info), s2 = joinMap(setlists);
  if (v2 !== files.venues) out.venues = v2;
  if (t2 !== files.tours) out.tours = t2;
  if (i2 !== files.info) out.info = i2;
  if (s2 !== files.setlists) out.setlists = s2;
  return { files: out, summary, held };
}

// ---- GitHub: read the four files, write one commit ----
function gh(path, opts = {}) {
  const repo = process.env.BACKSTAGE_REPO || 'jayce-hash/concerto-site';
  return fetch(`https://api.github.com/repos/${repo}${path}`, {
    ...opts,
    headers: { Authorization: `Bearer ${process.env.BACKSTAGE_GITHUB_TOKEN}`, Accept: opts.raw ? 'application/vnd.github.raw' : 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'concerto-backstage', ...(opts.body ? { 'Content-Type': 'application/json' } : {}) },
  });
}
async function ghJson(path, opts) {
  const r = await gh(path, opts);
  if (!r.ok) throw new Error(`GitHub said ${r.status} for ${path.split('?')[0]}`);
  return r.json();
}
/** The site's recent change history, read with the publishing token so the repository can be private. */
async function recentCommits() {
  if (!process.env.BACKSTAGE_GITHUB_TOKEN) return [];
  const rows = await ghJson('/commits?per_page=60');
  return (Array.isArray(rows) ? rows : []).map((c) => ({
    message: String((c.commit && c.commit.message) || '').slice(0, 600),
    date: (c.commit && c.commit.author && c.commit.author.date) || null,
  }));
}
async function commitChanges(changes, message, today) {
  if (!process.env.BACKSTAGE_GITHUB_TOKEN) throw new Error('Publishing is not set up yet: BACKSTAGE_GITHUB_TOKEN is missing in Netlify.');
  const branch = process.env.BACKSTAGE_BRANCH || 'main';
  const ref = await ghJson(`/git/ref/heads/${branch}`);
  const head = ref.object.sha;
  const commit = await ghJson(`/git/commits/${head}`);
  const files = {};
  await Promise.all(Object.entries(FILES).map(async ([k, p]) => {
    const r = await gh(`/contents/${p}?ref=${head}`, { raw: true });
    if (!r.ok) throw new Error(`Could not read ${p} from the site repo (${r.status}).`);
    files[k] = await r.text();
  }));
  const res = apply(files, changes, today);
  const changed = Object.keys(res.files);
  if (!changed.length) return { sha: null, summary: res.summary, held: res.held, nothing: true };
  // Never publish a file that no longer parses or that lost records.
  for (const k of changed) {
    const before = JSON.parse(files[k]), after = JSON.parse(res.files[k]);
    const n = (x) => (Array.isArray(x) ? x.length : Object.keys(x).length);
    const removed = changes.filter((c) => c.action === 'remove').length;
    if (n(after) < n(before) - removed) throw new Error(`Stopped: ${FILES[k]} would lose records.`);
  }
  const tree = [];
  for (const k of changed) {
    const blob = await ghJson('/git/blobs', { method: 'POST', body: JSON.stringify({ content: res.files[k], encoding: 'utf-8' }) });
    tree.push({ path: FILES[k], mode: '100644', type: 'blob', sha: blob.sha });
  }
  const newTree = await ghJson('/git/trees', { method: 'POST', body: JSON.stringify({ base_tree: commit.tree.sha, tree }) });
  const made = await ghJson('/git/commits', { method: 'POST', body: JSON.stringify({ message, tree: newTree.sha, parents: [head] }) });
  await ghJson(`/git/refs/heads/${branch}`, { method: 'PATCH', body: JSON.stringify({ sha: made.sha }) });
  return { sha: made.sha, summary: res.summary, held: res.held };
}

module.exports = { H, reply, sbAdmin, whoIs, clean, apply, commitChanges, recentCommits, SECTIONS, TYPES, STATUSES, FILES };
