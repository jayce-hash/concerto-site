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
// purchases.sql, PART 1) and REVENUECAT_SECRET_API_KEY is set. Until then the apps carry on
// exactly as they did before.

const { createClient } = require('@supabase/supabase-js');

const KEY = /^[A-Za-z0-9_-]{1,80}$/;
const PASS_LIMIT_MS = 730 * 86400000; // as in the RevenueCat webhook
const isPassProduct = (id) => /show|album_pass/i.test(String(id || ''));
const kindOf = (id) => (/album_pass/i.test(String(id || '')) ? 'album' : 'show');

/** This person's pass purchases, as RevenueCat holds them. Null when it cannot be asked. */
async function purchasesAtRevenueCat(userId) {
  const key = process.env.REVENUECAT_SECRET_API_KEY;
  if (!key) return null;
  try {
    const res = await fetch(`https://api.revenuecat.com/v1/subscribers/${encodeURIComponent(userId)}`, { headers: { Authorization: `Bearer ${key}` } });
    if (!res.ok) return null;
    const all = ((await res.json()).subscriber || {}).non_subscriptions || {};
    const out = [];
    for (const [productId, list] of Object.entries(all)) {
      if (!isPassProduct(productId) || !Array.isArray(list)) continue;
      for (const t of list) {
        // The webhook records the store's transaction id; RevenueCat's own id is the fallback.
        const ids = [t && t.store_transaction_id, t && t.id].filter((x) => typeof x === 'string' && x);
        const at = Date.parse(t && t.purchase_date);
        if (ids.length) out.push({ ids, productId, at: Number.isFinite(at) ? at : Date.now() });
      }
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
    if (error || !process.env.REVENUECAT_SECRET_API_KEY) return reply(200, { ready: false, passes: [] });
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

exports._test = { untilFor, purchasesAtRevenueCat, view };
