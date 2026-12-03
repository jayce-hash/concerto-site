// Passes: the server's record of who holds a Show Pass or an Album Pass, and for which show.
//
// A pass is one purchase for one show (or one album). The apps used to keep that on the
// account's profile, in a list a phone can write. This function is now what they ask.
//
//   POST, signed in, no body      -> { ready, passes: [{ key, until }] }
//   POST { claim: { key, kind, until } }
//                                 -> the same, after tying one of this person's own purchases
//                                    that is not yet tied to anything to `key`
//
// `key` is the show's id (the same in Concerto and Reprise), or "album-<id>" for an album that
// is not a show. A claim never creates a pass. It can only attach a purchase that RevenueCat
// confirms this person made, and a purchase is attached once: it cannot be moved to another
// show afterwards. A refunded pass is not returned.
//
// "ready" is false until the database has a place for the show (supabase/staged-2026-12-03-
// purchases.sql, PART 1) and the two RevenueCat settings are in Netlify. Until then the apps carry on
// exactly as they did before.

const { createClient } = require('@supabase/supabase-js');

const KEY = /^[A-Za-z0-9_-]{1,80}$/;
const PASS_LIMIT_MS = 730 * 86400000; // as in the RevenueCat webhook
const isPassProduct = (id) => /show|album_pass/i.test(String(id || ''));
const kindOf = (id) => (/album_pass/i.test(String(id || '')) ? 'album' : 'show');

// RevenueCat's REST API v2, with a read-only key. Needs two settings in Netlify:
//   REVENUECAT_SECRET_API_KEY   a V2 secret key with read access to customer information and
//                               to the product list, and nothing else
//   REVENUECAT_PROJECT_ID       the project's id (the "proj..." in the dashboard address)
const RC = 'https://api.revenuecat.com/v2';
const rcReady = () => Boolean(process.env.REVENUECAT_SECRET_API_KEY && process.env.REVENUECAT_PROJECT_ID);
async function rcList(path) {
  const key = process.env.REVENUECAT_SECRET_API_KEY;
  const project = process.env.REVENUECAT_PROJECT_ID;
  const out = [];
  let url = `${RC}/projects/${encodeURIComponent(project)}${path}`;
  for (let page = 0; url && page < 5; page += 1) {
    const res = await fetch(url, { headers: { Authorization: `Bearer ${key}` } });
    // A customer RevenueCat has never seen has bought nothing.
    if (res.status === 404) return out;
    if (!res.ok) throw new Error(`RevenueCat said ${res.status}`);
    const body = await res.json();
    if (Array.isArray(body.items)) out.push(...body.items);
    const next = typeof body.next_page === 'string' && body.next_page ? body.next_page : '';
    url = next ? (next.startsWith('http') ? next : `https://api.revenuecat.com${next.startsWith('/v2') ? '' : '/v2'}${next}`) : '';
  }
  return out;
}
// RevenueCat's own product ids, mapped to the store's ("concerto_show_pass"). Kept for the life
// of the function instance; the product list changes a few times a year.
let productNames = null;
async function storeProductId(id) {
  if (!productNames) {
    const map = new Map();
    for (const p of await rcList('/products?limit=100')) if (p && p.id) map.set(String(p.id), String(p.store_identifier || ''));
    productNames = map;
  }
  return productNames.get(String(id)) || '';
}
const ms = (v) => (typeof v === 'number' ? v : Date.parse(v));

/** This person's pass purchases, as RevenueCat holds them. Null when it cannot be asked. */
async function purchasesAtRevenueCat(userId) {
  if (!rcReady()) return null;
  try {
    const who = `/customers/${encodeURIComponent(userId)}`;
    // A pass is sold as a one-time purchase or as a non-renewing subscription, depending on how
    // the store product was set up, so both lists are read and judged by the product alone.
    const [bought, subscribed] = await Promise.all([rcList(`${who}/purchases?limit=100`), rcList(`${who}/subscriptions?limit=100`)]);
    const out = [];
    for (const t of [...bought, ...subscribed]) {
      if (!t || t.status === 'refunded') continue;
      const productId = await storeProductId(t.product_id);
      if (!isPassProduct(productId)) continue;
      // The webhook records the store's transaction id; RevenueCat's own id is the fallback.
      const ids = [t.store_purchase_identifier, t.store_subscription_identifier, t.id].filter((x) => x !== undefined && x !== null && x !== '').map(String);
      const at = ms(t.purchased_at !== undefined ? t.purchased_at : t.starts_at);
      if (ids.length) out.push({ ids, productId, at: Number.isFinite(at) ? at : Date.now() });
    }
    return out.sort((a, b) => a.at - b.at);
  } catch (_) { return null; }
}

function untilFor(claimed, boughtAt) {
  const t = Date.parse(claimed || '');
  if (Number.isFinite(t) && t > Date.now() && t <= boughtAt + PASS_LIMIT_MS) return new Date(t).toISOString();
  return null;
}

const view = (rows) => rows.filter((r) => r.event_id && !r.refunded_at).map((r) => ({ key: r.event_id, until: r.until }));

exports.handler = async function (event) {
  const headers = { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' };
  const reply = (statusCode, body) => ({ statusCode, headers, body: JSON.stringify(body) });
  if (event.httpMethod !== 'POST') return reply(405, { error: 'Method not allowed' });
  const token = (event.headers.authorization || event.headers.Authorization || '').replace(/^Bearer\s+/i, '').trim();
  if (!token) return reply(401, { error: 'Sign in required' });
  try {
    const supabase = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY);
    const { data: auth, error: authErr } = await supabase.auth.getUser(token);
    if (authErr || !auth || !auth.user) return reply(401, { error: 'Sign in required' });
    const userId = auth.user.id;

    const read = () => supabase.from('show_passes').select('id, event_id, product_id, until, transaction_id, refunded_at, created_at').eq('user_id', userId);
    let { data: rows, error } = await read();
    // No place for the show yet, or no way to confirm a purchase: say so, change nothing.
    if (error || !rcReady()) return reply(200, { ready: false, passes: [] });
    rows = rows || [];

    let body = {};
    try { body = JSON.parse(event.body || '{}') || {}; } catch (_) {}
    const claim = body.claim;
    if (claim && typeof claim === 'object') {
      const key = typeof claim.key === 'string' ? claim.key : '';
      if (!KEY.test(key)) return reply(400, { error: 'Bad key' });
      const kind = claim.kind === 'album' ? 'album' : 'show';
      if (!rows.some((r) => r.event_id === key && !r.refunded_at)) {
        // Record any purchase RevenueCat confirms that the webhook has not written yet
        // (a purchase made before signing in arrives this way).
        const bought = await purchasesAtRevenueCat(userId);
        if (bought === null) return reply(200, { ready: true, passes: view(rows), pending: true });
        const seen = new Set(rows.map((r) => r.transaction_id).filter(Boolean));
        for (const p of bought) {
          if (p.ids.some((id) => seen.has(id))) continue;
          const { error: insErr } = await supabase.from('show_passes').insert({ user_id: userId, until: new Date(p.at + 7 * 86400000).toISOString(), transaction_id: p.ids[0], product_id: String(p.productId).slice(0, 120) });
          // 23505: the webhook wrote the same purchase a moment ago. That is fine.
          if (insErr && insErr.code !== '23505') throw insErr;
        }
        ({ data: rows, error } = await read());
        if (error) throw error;
        rows = rows || [];
        // Attach this person's oldest purchase of this kind that is not tied to anything. Each
        // app only attaches what was bought in it; a pass tied to a show then counts in both.
        const free = rows.filter((r) => !r.event_id && !r.refunded_at).sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)));
        const pick = free.find((r) => kindOf(r.product_id) === kind);
        if (pick) {
          const until = untilFor(claim.until, Date.parse(pick.created_at) || Date.now());
          // "event_id is null" in the condition: two requests at once cannot both take it.
          const { error: upErr } = await supabase.from('show_passes').update({ event_id: key, ...(until ? { until } : {}) }).eq('id', pick.id).is('event_id', null);
          if (upErr && upErr.code !== '23505') throw upErr;
          ({ data: rows, error } = await read());
          if (error) throw error;
          rows = rows || [];
        }
      }
    }
    return reply(200, { ready: true, passes: view(rows) });
  } catch (err) {
    console.error('passes:', String((err && err.message) || err).slice(0, 200));
    return reply(500, { error: 'Passes unavailable' });
  }
};

exports._test = { untilFor, purchasesAtRevenueCat, view, reset: () => { productNames = null; } };
