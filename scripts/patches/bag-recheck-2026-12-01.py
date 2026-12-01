#!/usr/bin/env python3
"""Bag policies re-read on the venues' own pages on Dec 1, 2026. Safe to run more than once."""
import json, pathlib
p = pathlib.Path(__file__).resolve().parents[2] / 'data' / 'venue_info.json'
d = json.loads(p.read_text())
DAY = '2026-12-01'
for k in ['the-o2', 'caesars-superdome', 'jma-wireless-dome', '3arena', 'ovo-hydro', 'american-airlines-center',
          'paramount-theatre', 'state-farm-arena', 'schottenstein-center', 'cryptocom-arena']:
    b = (d.get(k) or {}).get('bagPolicy')
    if b: b['verified'] = DAY
def swap(x, a, b):
    if isinstance(x, str): return x.replace(a, b)
    if isinstance(x, list): return [swap(i, a, b) for i in x]
    if isinstance(x, dict): return {key: swap(v, a, b) for key, v in x.items()}
    return x
if 'american-airlines-center' in d:  # the arena's page names this door the Chase entrance
    d['american-airlines-center'] = swap(d['american-airlines-center'], 'Chime Lane entrance', 'Chase entrance')
o = (d.get('ovo-hydro') or {}).get('bagPolicy')
if o:
    o['officialLink'] = 'https://www.ovohydro.com/visitor-information/faqs/faqs-restrictions'
    o['note'] = 'Large bags that are not allowed in can be left at the cloakroom in the SEC Centre for £5 per item. All bags are searched.'
s = (d.get('state-farm-arena') or {}).get('bagPolicy')
if s:
    s['summary'] = 'State Farm Arena allows bags 14" x 14" x 6" or smaller. It generally does not enforce a clear bag policy, but an event can set its own. All bags are screened.'
p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + '\n')
print('PATCHED venue_info.json: 10 bag policies marked checked', DAY)
