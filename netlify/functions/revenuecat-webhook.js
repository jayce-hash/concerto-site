// RevenueCat -> Supabase entitlement synchronization.
// profiles.is_premium remains the shared entitlement read used by app + web.
// IMPORTANT: cancellation and billing-issue events do NOT mean access expired.
// RevenueCat sends EXPIRATION when entitlement access should be removed.

const { createClient } = require('@supabase/supabase-js');

const GRANT_EVENTS = new Set([
  'INITIAL_PURCHASE',
  'RENEWAL',
  'UNCANCELLATION',
  'SUBSCRIPTION_EXTENDED',
  'REFUND_REVERSED',
  'TEMPORARY_ENTITLEMENT_GRANT',
]);
const KEEP_EVENTS = new Set([
  'CANCELLATION',
  'BILLING_ISSUE',
  'SUBSCRIPTION_PAUSED',
  'PRODUCT_CHANGE',
]);
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function tierFor(productId) {
  const p = String(productId || '').toLowerCase();
  return p.includes('annual') || p.includes('year') ? 'annual' : 'monthly';
}
function iso(ms) {
  return Number(ms) > 0 ? new Date(Number(ms)).toISOString() : null;
}
// The Show Pass ($4.99, one show) and Reprise's Album Pass are the same one-time purchase,
// sold in each app. It must never touch the yearly
// membership; it only records how long the pass lasts, so Concerto AI can honor it.
function isShowPass(e) {
  return /show|album_pass/i.test(String(e.product_id || ''));
}
// The app says how long the pass lasts (its show, through the morning after). That value comes
// from the phone, so it is only believed within reason: a show can be on sale up to about
// eighteen months ahead, and nothing further out than two years is a real show date.
const PASS_LIMIT_MS = 730 * 86400000;
function showPassUntil(e) {
  const attr = e.subscriber_attributes && e.subscriber_attributes.show_pass_until;
  const fromApp = attr && Date.parse(attr.value);
  const bought = Number(e.purchased_at_ms) || Date.now();
  if (fromApp && fromApp > Date.now() && fromApp <= bought + PASS_LIMIT_MS) return new Date(fromApp).toISOString();
  return new Date(bought + 7 * 86400000).toISOString();
}
// Which show the pass was bought for, when the app said. Kept beside the pass so each pass can
// be tied to its show. Only letters, numbers, dashes and underscores are kept.
function showPassEvent(e) {
  const attr = e.subscriber_attributes && e.subscriber_attributes.show_pass_event;
  const id = attr && typeof attr.value === 'string' ? attr.value.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 80) : '';
  return id || null;
}
// RevenueCat sends an event again when it does not hear back in time. One purchase is one pass.
async function recordShowPass(supabase, userId, e) {
  const transactionId = e.transaction_id || null;
  if (transactionId) {
    const { data: seen, error } = await supabase.from('show_passes').select('id').eq('user_id', userId).eq('transaction_id', transactionId).limit(1);
    if (error) throw error;
    if (seen && seen.length) return;
  }
  const row = { user_id: userId, until: showPassUntil(e), transaction_id: transactionId };
  const eventId = showPassEvent(e);
  if (eventId) {
    // The show's id is stored once the table has a place for it (supabase/staged-2026-12-03-purchases.sql).
    // Until then the insert below is exactly what it has always been.
    const { error } = await supabase.from('show_passes').insert({ ...row, event_id: eventId, product_id: String(e.product_id || '').slice(0, 120) || null });
    // 23505: this purchase, or a pass for this show, is already recorded. One is enough.
    if (!error || error.code === '23505') return;
    if (!/event_id|product_id|column|schema cache/i.test(String(error.message || '')) && error.code !== '42703' && error.code !== 'PGRST204') throw error;
  }
  // Without a show, the product is still kept when the table can hold it, so the purchase can
  // be tied to its show later (netlify/functions/passes.js).
  const withProduct = await supabase.from('show_passes').insert({ ...row, product_id: String(e.product_id || '').slice(0, 120) || null });
  if (!withProduct.error || withProduct.error.code === '23505') return;
  const { error } = await supabase.from('show_passes').insert(row);
  if (error && error.code !== '23505') throw error;
}
// Whether RevenueCat itself says this customer holds the membership right now. Used only when a
// membership moves between accounts, and only when the read-only V2 key and the project id are
// set in Netlify; without them this answers null and the webhook behaves as it did before.
// The project has one entitlement (Concerto+), so any active entitlement is the membership.
async function membershipAtRevenueCat(appUserId) {
  const key = process.env.REVENUECAT_SECRET_API_KEY;
  const project = process.env.REVENUECAT_PROJECT_ID;
  if (!key || !project) return null;
  try {
    const res = await fetch(`https://api.revenuecat.com/v2/projects/${encodeURIComponent(project)}/customers/${encodeURIComponent(appUserId)}`, { headers: { Authorization: `Bearer ${key}` } });
    if (res.status === 404) return { active: false, expiresAt: null };
    if (!res.ok) return null;
    const items = (((await res.json()).active_entitlements || {}).items) || [];
    if (!items.length) return { active: false, expiresAt: null };
    const ends = items.map((x) => (x && x.expires_at != null ? (typeof x.expires_at === 'number' ? x.expires_at : Date.parse(x.expires_at)) : null));
    if (ends.some((t) => t === null)) return { active: true, expiresAt: null };
    const last = Math.max(...ends.filter(Number.isFinite));
    if (!Number.isFinite(last)) return null;
    return { active: last > Date.now(), expiresAt: new Date(last).toISOString() };
  } catch (_) { return null; }
}
function premiumEvent(e) {
  // Older/sample events may omit entitlement_ids. When present, never let an
  // unrelated RevenueCat product alter Concerto+.
  return !Array.isArray(e.entitlement_ids) || e.entitlement_ids.length === 0 || e.entitlement_ids.includes('premium');
}

exports._test = { showPassUntil, showPassEvent, recordShowPass, membershipAtRevenueCat };

exports.handler = async function (event) {
  if (event.httpMethod !== 'POST') return { statusCode: 405, body: 'Method Not Allowed' };

  const auth = event.headers.authorization || event.headers.Authorization || '';
  const expected = process.env.REVENUECAT_WEBHOOK_SECRET || '';
  if (!expected || (auth !== `Bearer ${expected}` && auth !== expected)) {
    return { statusCode: 401, body: 'Unauthorized' };
  }

  let payload;
  try { payload = JSON.parse(event.body || '{}').event; }
  catch { return { statusCode: 400, body: 'Bad payload' }; }
  if (!payload || !payload.type) return { statusCode: 400, body: 'Bad payload' };
  const supabase = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY);
  const type = payload.type;

  if (isShowPass(payload)) {
    const userId = payload.app_user_id;
    if (!userId || !UUID.test(userId)) return { statusCode: 200, body: 'ignored' };
    try {
      if (type === 'NON_RENEWING_PURCHASE' || type === 'INITIAL_PURCHASE') {
        await recordShowPass(supabase, userId, payload);
      } else if (type === 'CANCELLATION' && payload.cancel_reason === 'CUSTOMER_SUPPORT') {
        // A refunded pass ends now.
        const now = new Date().toISOString();
        const marked = await supabase.from('show_passes').update({ until: now, refunded_at: now }).eq('user_id', userId).eq('transaction_id', payload.transaction_id || '');
        if (marked.error) {
          // Before the table can record a refund as such, ending the pass is what it always did.
          const { error } = await supabase.from('show_passes').update({ until: now }).eq('user_id', userId).eq('transaction_id', payload.transaction_id || '');
          if (error) throw error;
        }
      }
      return { statusCode: 200, body: 'ok' };
    } catch (err) {
      console.error('revenuecat-webhook show pass error:', err);
      return { statusCode: 500, body: 'db update failed' };
    }
  }
  if (!premiumEvent(payload)) return { statusCode: 200, body: 'ignored' };

  try {
    // A transfer removes entitlement from the old Concerto account and moves it
    // to the destination account. Copy known tier/expiry before revoking source.
    if (type === 'TRANSFER') {
      const from = (payload.transferred_from || []).filter((id) => UUID.test(id));
      const to = (payload.transferred_to || []).filter((id) => UUID.test(id));
      let prior = null;
      if (from.length) {
        const { data } = await supabase
          .from('profiles')
          .select('premium_tier,premium_expires_at')
          .in('id', from)
          .eq('is_premium', true)
          .limit(1);
        prior = data && data[0];
        const { error } = await supabase.from('profiles').update({
          is_premium: false,
          premium_tier: null,
          premium_expires_at: null,
        }).in('id', from);
        if (error) throw error;
      }
      for (const id of to) {
        // What moved may not have been a membership at all (a one-show pass moves the same way).
        // When RevenueCat can be asked, its answer decides; otherwise this is as it was before.
        const held = await membershipAtRevenueCat(id);
        if (held && !held.active) continue;
        const expiresAt = (held && held.expiresAt) || (prior && prior.premium_expires_at) || null;
        const { error } = await supabase.from('profiles').update({
          is_premium: true,
          ...(prior?.premium_tier ? { premium_tier: prior.premium_tier } : {}),
          ...(expiresAt ? { premium_expires_at: expiresAt } : {}),
        }).eq('id', id);
        if (error) throw error;
      }
      return { statusCode: 200, body: 'ok' };
    }

    const userId = payload.app_user_id;
    if (!userId || !UUID.test(userId)) return { statusCode: 200, body: 'ignored' };

    if (type === 'EXPIRATION') {
      const { error } = await supabase.from('profiles').update({
        is_premium: false,
        premium_tier: null,
        premium_expires_at: iso(payload.expiration_at_ms),
      }).eq('id', userId);
      if (error) throw error;
      return { statusCode: 200, body: 'ok' };
    }

    if (GRANT_EVENTS.has(type)) {
      const expiresAt = iso(payload.grace_period_expiration_at_ms) || iso(payload.expiration_at_ms);
      const { error } = await supabase.from('profiles').update({
        is_premium: true,
        premium_tier: tierFor(payload.product_id),
        premium_expires_at: expiresAt,
      }).eq('id', userId);
      if (error) throw error;
      return { statusCode: 200, body: 'ok' };
    }

    if (KEEP_EVENTS.has(type)) {
      // Preserve current access. Cancellation means auto-renew is off;
      // billing issue can still be in grace; product change can be deferred.
      // We may safely refresh the known end/grace date without flipping access.
      const expiresAt = iso(payload.grace_period_expiration_at_ms) || iso(payload.expiration_at_ms);
      if (expiresAt) {
        const { error } = await supabase.from('profiles')
          .update({ premium_expires_at: expiresAt })
          .eq('id', userId);
        if (error) throw error;
      }
      return { statusCode: 200, body: 'ok' };
    }

    return { statusCode: 200, body: 'ignored' };
  } catch (err) {
    console.error('revenuecat-webhook error:', err);
    return { statusCode: 500, body: 'db update failed' };
  }
};
