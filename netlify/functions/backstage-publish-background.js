// netlify/functions/backstage-publish-background.js
// Publish: every pending Backstage edit becomes ONE commit on the site repo. Netlify deploys
// the commit, so the site and the apps have the change a few minutes later.
// A background function (Netlify answers 202 at once and lets this run for minutes); the
// Backstage page watches ?op=changes to see the edits turn Published or Failed.
const { sbAdmin, whoIs, commitChanges } = require('./lib/backstage');

exports.handler = async (event) => {
  const sb = sbAdmin();
  let rows = [];
  try {
    const who = await whoIs(event, sb);
    if (!who || !who.admin) return { statusCode: 403 };
    // Claim the pending rows first, so two taps on Publish cannot write two commits.
    const claim = await sb.from('backstage_changes').update({ status: 'publishing', error: null }).in('status', ['pending', 'failed']).select('id,kind,slug,action,data,note,created_at');
    if (claim.error) throw new Error('Could not read the pending edits.');
    rows = (claim.data || []).sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)));
    if (!rows.length) return { statusCode: 200 };
    const today = new Date().toISOString().slice(0, 10);
    const names = rows.map((r) => `${r.kind} ${r.slug}`);
    const message = `Backstage: ${rows.length === 1 ? names[0] : `${rows.length} changes`}\n\n${names.map((n) => `- ${n}`).join('\n')}\n\nPublished by ${who.name || who.email}`;
    const res = await commitChanges(rows, message, today);
    const held = new Set(res.held || []);
    const done = rows.filter((r) => !held.has(r.id)).map((r) => r.id);
    if (done.length) await sb.from('backstage_changes').update({ status: 'published', published_at: new Date().toISOString(), commit_sha: res.sha }).in('id', done);
    if (held.size) await sb.from('backstage_changes').update({ status: 'held', error: 'A new venue goes live with the next site update, which adds its nearby places and map entry.' }).in('id', Array.from(held));
    return { statusCode: 200 };
  } catch (e) {
    const msg = e && e.message ? String(e.message).slice(0, 300) : 'Publishing failed.';
    if (rows.length) await sb.from('backstage_changes').update({ status: 'failed', error: msg }).in('id', rows.map((r) => r.id));
    return { statusCode: 500 };
  }
};
