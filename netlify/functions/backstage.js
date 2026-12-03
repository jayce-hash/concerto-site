// netlify/functions/backstage.js
// Concerto Backstage: sign-in check, saving edits, and the list of changes.
//   GET  ?op=me                      who am I, and may I use Backstage
//   GET  ?op=changes                 pending edits and the last 40 published ones
//   POST { op:'save', kind, slug, action, data, note, source_url }   save one edit (pending)
//   POST { op:'discard', id }        drop a pending edit
// Publishing is its own function (backstage-publish-background) because one commit of the
// venue file can take longer than a normal function is allowed to run.
const { reply, sbAdmin, whoIs, clean, recentCommits } = require('./lib/backstage');

exports.handler = async (event) => {
  if (event.httpMethod === 'OPTIONS') return reply(204, {});
  try {
    const sb = sbAdmin();
    const who = await whoIs(event, sb);
    const q = event.queryStringParameters || {};
    if (event.httpMethod === 'GET' && q.op === 'me') {
      return reply(200, { signedIn: Boolean(who), admin: Boolean(who && who.admin), email: who ? who.email : null, name: who ? who.name || null : null, publishReady: Boolean(process.env.BACKSTAGE_GITHUB_TOKEN) });
    }
    if (!who) return reply(401, { error: 'Sign in to use Backstage.' });
    if (!who.admin) return reply(403, { error: 'This account does not have access to Backstage.' });

    if (event.httpMethod === 'GET' && q.op === 'changes') {
      const cols = 'id,kind,slug,action,data,note,source_url,status,error,created_by,created_at,published_at,commit_sha';
      const [p, d] = await Promise.all([
        sb.from('backstage_changes').select(cols).in('status', ['pending', 'publishing', 'failed', 'held']).order('created_at', { ascending: true }),
        sb.from('backstage_changes').select('id,kind,slug,action,note,status,created_by,created_at,published_at,commit_sha').eq('status', 'published').order('published_at', { ascending: false }).limit(40),
      ]);
      if (p.error || d.error) throw new Error('Could not read the changes. Has backstage-setup.sql been run?');
      return reply(200, { pending: p.data || [], published: d.data || [] });
    }

    if (event.httpMethod === 'GET' && q.op === 'updates') {
      // Never fails the page: an empty list reads as "no recent updates".
      try { return reply(200, { commits: await recentCommits() }); } catch (_) { return reply(200, { commits: [] }); }
    }

    if (event.httpMethod !== 'POST') return reply(400, { error: 'Unknown request.' });
    let body = {};
    try { body = JSON.parse(event.body || '{}'); } catch (_) { return reply(400, { error: 'The request was not readable.' }); }
    if ((event.body || '').length > 120000) return reply(413, { error: 'That edit is too large to save in one go.' });

    if (body.op === 'save') {
      const action = body.action === 'remove' ? 'remove' : 'upsert';
      const c = clean(body.kind, body.slug, action, body.data);
      if (c.errors) return reply(422, { error: c.errors[0], errors: c.errors });
      let src = '';
      if (body.source_url) { try { const u = new URL(String(body.source_url).slice(0, 400)); if (u.protocol === 'https:') src = u.href; } catch (_) {} }
      // One pending edit per record: a newer save replaces the older one.
      const del = await sb.from('backstage_changes').delete().eq('kind', body.kind).eq('slug', body.slug).in('status', ['pending', 'failed', 'held']);
      if (del.error) throw new Error('Could not save. Has backstage-setup.sql been run?');
      const ins = await sb.from('backstage_changes').insert({ kind: body.kind, slug: body.slug, action, data: c.data, note: String(body.note || '').slice(0, 300), source_url: src, status: 'pending', created_by: who.email }).select('id').single();
      if (ins.error) throw new Error('Could not save that edit.');
      return reply(200, { saved: true, id: ins.data.id });
    }
    if (body.op === 'discard') {
      const r = await sb.from('backstage_changes').delete().eq('id', String(body.id || '')).in('status', ['pending', 'failed', 'held']);
      if (r.error) throw new Error('Could not discard that edit.');
      return reply(200, { discarded: true });
    }
    return reply(400, { error: 'Unknown request.' });
  } catch (e) {
    return reply(500, { error: e && e.message ? e.message : 'Backstage had a problem. Try again.' });
  }
};
