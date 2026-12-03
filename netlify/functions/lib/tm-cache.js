// netlify/functions/lib/tm-cache.js
// One shared cache in front of the Ticketmaster Discovery API, so thousands of app opens
// cost a handful of Ticketmaster calls instead of one each.
//
// Why: every Concerto user, the website and the alerts job share ONE Ticketmaster key
// (default quota 5,000 calls a day, 5 a second). Before this, every request went straight
// through: the app sends startDateTime to the second and raw GPS, so no two requests matched
// and nothing could be reused. On 2026-09-28 the key ran out and Near Me went empty for everyone.
//
// How:
//   1. Normalise the request so equivalent requests share one key: times rounded down (to
//      30 minutes for a short window such as "this week", to 6 hours for a long or open-ended
//      one such as a tour's dates), lat/lng rounded to 2 decimals (about 1 km), params sorted,
//      apikey removed. The normalised request is also what gets sent, so the cached answer
//      matches it exactly.
//   2. Two layers: a per-instance memory map (instant) and Netlify Blobs (shared by every
//      function instance and every deploy of this site).
//   3. Fresh for TTL: events 30 minutes, or 6 hours for a long or open-ended window; venues
//      and attractions 7 days (names and photos).
//   4. If Ticketmaster fails (429 over quota, 5xx, network), serve the last good answer up to
//      3 days old instead of an empty screen, and pause calls for 15 minutes after a 429. The
//      request's times are part of its key, so the last good answer is also looked for under
//      the few time steps before this one.
//   5. Never cache a failure, and never pass Ticketmaster's own error text on: its over-quota
//      message names the API key. (On 2026-12-03 the key ran out again and that message was
//      what the proxy returned.)
// If Netlify Blobs is unavailable (local runs, misconfiguration) it falls back to memory only
// and never throws, so the worst case is today's behaviour.

const crypto = require('crypto');

const TM_BASE = 'https://app.ticketmaster.com/discovery/v2';
const MIN = 60 * 1000;
const SHORT = 30 * MIN;         // a short window: tonight, this week
const LONG = 6 * 60 * MIN;      // a long or open-ended window: a tour's dates, a search
const LONG_WINDOW = 14 * 24 * 60 * MIN;
const TTL = { events: SHORT, venues: 7 * 24 * 60 * MIN, attractions: 7 * 24 * 60 * MIN };
const STALE_MAX = 3 * 24 * 60 * MIN;
const COOLDOWN = 15 * MIN;
const STEPS_BACK = 6;            // how many earlier time steps to look under when Ticketmaster fails
const MEM_MAX = 500;

const mem = new Map();          // key -> { t, status, body }
let coolUntil = 0;              // this instance's 429 pause
let blobsStore;                 // undefined = not tried, null = unavailable

function store(event) {
  if (blobsStore !== undefined) return blobsStore;
  try {
    const blobs = require('@netlify/blobs');
    if (event && blobs.connectLambda) blobs.connectLambda(event);   // Lambda-style handlers need this once
    blobsStore = blobs.getStore('tm-cache');
  } catch (e) {
    blobsStore = null;
  }
  return blobsStore;
}

const floorTo = (iso, step) => {
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return iso;
  return new Date(Math.floor(t / step) * step).toISOString().replace(/\.\d{3}Z$/, 'Z');
};

// How coarsely a request's times are rounded, which is also how long its answer stays fresh.
// Open-ended ("from now on") or longer than two weeks: 6 hours. Otherwise 30 minutes.
function stepOf(params) {
  const p = new URLSearchParams(params);
  const a = Date.parse(p.get('startDateTime') || ''), b = Date.parse(p.get('endDateTime') || '');
  if (Number.isNaN(a) && Number.isNaN(b)) return SHORT;
  if (Number.isNaN(a) || Number.isNaN(b)) return LONG;
  return b - a > LONG_WINDOW ? LONG : SHORT;
}

// Returns the params that will actually be sent (without apikey), normalised.
// `back` moves the request that many time steps earlier (used only to find an older answer).
function normalise(params, back = 0) {
  const p = new URLSearchParams(params);
  p.delete('apikey');
  const step = stepOf(p);
  for (const k of ['startDateTime', 'endDateTime']) {
    if (!p.get(k)) continue;
    const t = Date.parse(p.get(k));
    p.set(k, Number.isNaN(t) ? p.get(k) : floorTo(new Date(Math.floor(t / step) * step - back * step).toISOString(), step));
  }
  const ll = p.get('latlong');
  if (ll) {
    const [a, b] = ll.split(',').map(Number);
    if (Number.isFinite(a) && Number.isFinite(b)) p.set('latlong', `${a.toFixed(2)},${b.toFixed(2)}`);
  }
  if (p.get('keyword')) p.set('keyword', p.get('keyword').trim());
  const sorted = new URLSearchParams([...p.entries()].sort(([x], [y]) => (x < y ? -1 : x > y ? 1 : 0)));
  return sorted;
}

const keyOf = (resource, p) => crypto.createHash('sha256').update(`${resource}?${p.toString()}`).digest('hex').slice(0, 40);

async function readBlob(s, key) {
  if (!s) return null;
  try { return await s.get(key, { type: 'json' }); } catch { return null; }
}
async function writeBlob(s, key, value) {
  if (!s) return;
  try { await s.setJSON(key, value); } catch { /* cache write failures never fail the request */ }
}
function remember(key, value) {
  if (mem.size >= MEM_MAX) mem.delete(mem.keys().next().value);
  mem.set(key, value);
}

/**
 * Fetch a Ticketmaster Discovery resource through the shared cache.
 * @param {'events'|'venues'|'attractions'} resource
 * @param {string|URLSearchParams|object} params  query params (apikey is ignored and injected here)
 * @param {object} [opts] { key: api key, event: the Netlify function event, now: ms (tests), fetchImpl (tests) }
 * @returns {Promise<{status:number, body:string, cache:'hit'|'miss'|'stale'|'bypass'}>}
 */
async function tmFetch(resource, params, opts = {}) {
  const now = opts.now ?? Date.now();
  const fetchImpl = opts.fetchImpl ?? fetch;
  const p = normalise(params);
  const key = keyOf(resource, p);
  const ttl = resource === 'events' ? stepOf(p) : (TTL[resource] ?? SHORT);
  const s = opts.store !== undefined ? opts.store : store(opts.event);

  let cached = mem.get(key);
  if (!cached || now - cached.t >= ttl) {
    const fromBlob = await readBlob(s, key);
    if (fromBlob && (!cached || fromBlob.t > cached.t)) { cached = fromBlob; remember(key, fromBlob); }
  }
  if (cached && now - cached.t < ttl) return { status: cached.status, body: cached.body, cache: 'hit' };

  // The last good answer: this request's own, or the same request from a few time steps ago.
  const stale = async () => {
    if (cached && now - cached.t < STALE_MAX) return { status: cached.status, body: cached.body, cache: 'stale' };
    const timed = new URLSearchParams(p).get('startDateTime') || new URLSearchParams(p).get('endDateTime');
    for (let back = 1; timed && back <= STEPS_BACK; back += 1) {
      const k = keyOf(resource, normalise(params, back));
      const old = mem.get(k) || await readBlob(s, k);
      if (old && now - old.t < STALE_MAX) return { status: old.status, body: old.body, cache: 'stale' };
    }
    return null;
  };
  const busy = (status) => ({ status, body: JSON.stringify({ error: status === 429 ? 'Ticketmaster is busy, try again shortly' : 'Ticketmaster is unavailable, try again shortly' }), cache: 'bypass' });
  if (now < coolUntil) return (await stale()) ?? busy(429);

  const send = new URLSearchParams(p);
  send.set('apikey', opts.key || process.env.TICKETMASTER_API_KEY || process.env.TM_API_KEY || '');
  let r, body;
  try {
    r = await fetchImpl(`${TM_BASE}/${resource}.json?${send.toString()}`);
    body = await r.text();
  } catch (e) {
    return (await stale()) ?? { status: 502, body: JSON.stringify({ error: 'proxy failed' }), cache: 'bypass' };
  }
  if (r.status === 429) coolUntil = now + COOLDOWN;
  // Ticketmaster's error text is never passed on: the over-quota one names the API key.
  if (r.status !== 200) return (await stale()) ?? busy(r.status === 429 ? 429 : (r.status >= 400 && r.status < 500 ? r.status : 502));

  const entry = { t: now, status: 200, body };
  remember(key, entry);
  await writeBlob(s, key, entry);
  return { status: 200, body, cache: 'miss' };
}

module.exports = { tmFetch, normalise, _reset: () => { mem.clear(); coolUntil = 0; blobsStore = undefined; } };
