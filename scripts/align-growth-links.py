"""Targeted, idempotent conversion links, after public page generation/copy alignment.
Preserves page heads, data, partner links and existing layouts.
"""
from pathlib import Path
from public_chrome import app_link
ROOT = Path(__file__).resolve().parent.parent
old = '<a class="c-btn c-btn-navy" href="/your-night">Explore Your Night</a><a class="c-link" href="/download">Get Concerto</a>'
counts = {'venue': 0, 'tour': 0, 'setlist': 0}
for kind in ('venue', 'tour'):
    for p in sorted((ROOT/kind).glob('*.html')):
        s = p.read_text()
        if old not in s: continue
        label = 'Open Venue In Concerto' if kind == 'venue' else 'Find Your Show In Concerto'
        primary = app_link(kind, p.stem, label, 'c-btn c-btn-navy')
        secondary = '<a class="c-link" href="/your-night" data-growth-action="learn_your_night">How Your Night Works</a>'
        p.write_text(s.replace(old, primary + secondary, 1)); counts[kind] += 1
for p in sorted((ROOT/'setlist').glob('*.html')):
    if not (ROOT/'tour'/p.name).exists(): continue
    s = p.read_text()
    old_link = f'<a class="c-btn c-btn-line" href="/tour/{p.stem}#dates-h">Tour Dates And Venues</a>'
    new_link = f'<a class="c-btn c-btn-line" href="/tour/{p.stem}" data-growth-action="setlist_to_tour">Find Your Show &amp; Plan Your Night</a>'
    if old_link in s:
        p.write_text(s.replace(old_link, new_link, 1)); counts['setlist'] += 1
print('Growth link alignment:', counts)
