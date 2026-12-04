import json
"""Concerto public website, V8. Written from scratch on top of the URL list.

Runs after the legacy generators. For every public page it keeps the existing
<head> byte for byte (title, description, canonical, robots, Open Graph, smart
banner, structured data), then writes a new body. Google sees the same pages;
people see a new site. No screenshots and no imitation app UI anywhere: the site
sells with a point of view, real photography of real venues, and the guide itself.
"""
import html, json, re
from pathlib import Path
from public_chrome import header_html, footer_html, app_link, app_link_campaign, play_link_campaign, HEADER_START, FOOTER_START, FOOTER_END
from venue_glance import glance as venue_glance

ROOT = Path(__file__).resolve().parent.parent
def e(v): return html.escape(str(v or ''), quote=True)
VENUES = json.loads((ROOT / 'data/venues.json').read_text())
INFO = json.loads((ROOT / 'data/venue_info.json').read_text())
TOURS = json.loads((ROOT / 'data/tours.json').read_text())
SETS = json.loads((ROOT / 'setlists.json').read_text())
LIVE = {k: v for k, v in SETS.items() if v.get('songs')}
VBY = {v['id']: v for v in VENUES}
N_V, N_T, N_S = len(VENUES), len(TOURS), len(LIVE)
SECTIONS = [('bagPolicy', 'Bag policy', 'bag-policy'), ('gates', 'Entrances and doors', 'entrances'), ('parking', 'Parking', 'parking'),
            ('rideshare', 'Rideshare', 'rideshare'), ('accessibility', 'Accessibility', 'accessibility'), ('concessions', 'Food and drink', 'concessions'),
            ('reEntry', 'Re-entry', 're-entry'), ('ticketPickup', 'Tickets and will call', 'ticket-pickup')]
# Madison Square Garden's file is a watermarked Getty image: never used on the site.
PHOTOS = [('kia-forum', 'Kia-Forum'), ('bridgestone-arena', 'Bridgestone-Arena'),
          ('moody-center', 'Moody-Center'), ('td-garden', 'TD-Garden')]
FEATURED_VENUES = ['american-airlines-center', 'madison-square-garden', 'kia-forum', 'red-rocks-amphitheatre', 'sphere', 'bridgestone-arena',
                   'td-garden', 'united-center', 'moody-center', 'chase-center', 'the-o2', 'sofi-stadium']
STORE = lambda ct: app_link_campaign(ct)
PLAY_STORE = lambda ct: play_link_campaign(ct)
# 37 venues store "USA" and 18 store "UK"; Ticketmaster only understands ISO codes, so tonight's
# lookup on those pages returned nothing. Normalize at the point of use.
ISO = {'USA': 'US', 'UK': 'GB'}

def place(v): return ', '.join(x for x in [v.get('city'), v.get('state') or v.get('country')] if x)
def pretty_date(d):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', d or '')
    if not m: return d or ''
    mon = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(m.group(2)) - 1]
    return f'{mon} {int(m.group(3))}, {m.group(1)}'
def source_label(s):
    src = s.get('source') or {}
    if src.get('eventDate') and src.get('kind') == 'reported': return f"Reported setlist from {src.get('venue') or 'a recent show'}, {pretty_date(src['eventDate'])}"
    if src.get('eventDate'): return f"Confirmed setlist from {src.get('venue') or 'a recent show'}, {pretty_date(src['eventDate'])}"
    if 'apple music' in (s.get('note') or '').lower(): return f"Official tour playlist (Apple Music), updated {pretty_date(s.get('updated'))}"
    return f"Updated {pretty_date(s.get('updated'))}"
def songs_word(n): return f'{n} song' + ('' if n == 1 else 's')
def first_sentence(t, n=190):
    t = (t or '').strip(); m = re.match(r'(.+?[.!?])(\s|$)', t)
    t = m.group(1) if m else t
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + '…'

# ---------------- shared blocks ----------------
def store_button(ct, label='Download on the App Store', tone='black'):
    # Both official badges, unmodified. Apple's: black on light backgrounds, white on dark.
    # Google's comes in one version (black with its own outline), from Google's Partner Marketing Hub.
    # Same height, clear space around each.
    return ('<span class="c-stores">'
            f'<a class="c-store" href="{STORE(ct)}" target="_blank" rel="noopener" aria-label="Download Concerto on the App Store">'
            f'<img src="/img/badges/app-store-{tone}.svg" alt="Download on the App Store" width="160" height="53" loading="eager"></a>'
            f'<a class="c-store c-store-play" href="{PLAY_STORE(ct)}" target="_blank" rel="noopener" aria-label="Get Concerto on Google Play">'
            '<img src="/img/badges/google-play.svg" alt="Get it on Google Play" width="180" height="53" loading="eager"></a>'
            '</span>')

def close(title='See You At The Show.', ct='website-close', fine='Free on iPhone and Android.'):
    return (f'<section class="c-close" id="download" data-reveal><div class="c-wrap">'
            '<img class="c-appicon" src="/img/app-icon-256.png" width="96" height="96" alt="Concerto app icon" loading="lazy">'
            f'<h2>{title}</h2><div class="c-close-row">{store_button(ct, tone="white")}'
            '<img class="c-qr" src="/img/download-qr.png" width="104" height="104" alt="QR code: download Concerto for iPhone or Android" loading="lazy"></div>'
            f'<p class="c-fine">{e(fine)}</p></div></section>')

def testimonials():
    """Real fans only, with their OK: data/testimonials.json is a list of
    {"quote": "...", "name": "First name", "context": "Saw X at Y", "instagram": "handle"}.
    The section stays hidden until there are at least two, so one quote never stands alone."""
    try: items = json.loads((ROOT / 'data/testimonials.json').read_text())
    except Exception: items = []
    items = [t for t in items if t.get('quote') and t.get('name')]
    if len(items) < 2: return ''
    def card(t):
        ig = (t.get('instagram') or '').lstrip('@').strip()
        who = e(t['name']) + (f' · <a href="https://www.instagram.com/{e(ig)}/" target="_blank" rel="noopener">@{e(ig)}</a>' if ig else '')
        return (f'<figure class="c-quote"><blockquote>“{e(t["quote"])}”</blockquote>'
                f'<figcaption><b>{who}</b>{("<span>" + e(t["context"]) + "</span>") if t.get("context") else ""}</figcaption></figure>')
    return ('<section class="c-section c-white" data-reveal><div class="c-wrap">' + eyebrow('From fans') +
            '<h2 class="c-h2 c-h2-sm">What fans say.</h2><div class="c-quotes">' + ''.join(card(t) for t in items[:6]) + '</div></div></section>')

def eyebrow(t): return f'<p class="c-eyebrow">{e(t)}</p>'

def principles():
    items = [('Accurate before clever.', 'Researched from official sources. Dated, every time.'),
             ('Honest about the unknown.', 'Not confirmed? Concerto says so instead of guessing.'),
             ('The essentials are free.', 'Venue guides, setlists, places nearby, and Your Night. Never paywalled.'),
             ('Private by default.', 'Photos and ticket details are handled according to the feature you choose. See our Privacy Policy.')]
    cells = ''.join(f'<div class="c-principle"><span>0{i+1}</span><h3>{e(h)}</h3><p>{e(t)}</p></div>' for i, (h, t) in enumerate(items))
    return f'<section class="c-section c-white" data-reveal><div class="c-wrap">{eyebrow("What we believe")}<h2 class="c-h2">The night deserves accuracy.</h2><div class="c-principles">{cells}</div></div></section>'

def name_section():
    return ('<section class="c-section c-cream" data-reveal><div class="c-wrap c-narrow">' + eyebrow('Why Concerto') +
            '<p class="c-statement">A concerto is written for a soloist and an orchestra.<br>The artist is the soloist. The venue, the city, and the ride home are the orchestra.</p>'
            '<p class="c-statement-after">Concerto is built for everything around the show.</p></div></section>')

def photo_band(title='Every room has rules. We read them first.'):
    tiles = ''
    for slug, fname in PHOTOS:
        v = VBY.get(slug)
        if not v: continue
        tiles += (f'<a class="c-photo" href="/venue/{slug}"><img src="/img/cityguides/{slug}/{fname}.webp" alt="{e(v["name"])}, {e(place(v))}" loading="lazy" width="800" height="560">'
                  f'<span class="c-photo-cap"><b>{e(v["name"])}</b><span>{e(place(v))}</span></span></a>')
    return f'<section class="c-section c-white c-photos-section" data-reveal><div class="c-wrap">{eyebrow("The rooms")}<h2 class="c-h2">{title}</h2></div><div class="c-photos">{tiles}</div></section>'

def numbers():
    items = [(V_COPY, 'venue guides'), (N_T, 'tours followed'), (N_S, 'setlists live'), (8, 'essentials per venue')]
    return '<section class="c-numbers" data-reveal><div class="c-wrap c-numbers-row">' + ''.join(f'<div><b>{n}</b><span>{e(l)}</span></div>' for n, l in items) + '</div></section>'

# Demand, from Google Search Console (Jul 1 to Nov 3, 2026): July averaged about 1,360 search
# appearances a day; the last 7 days averaged about 13,900. Average position 10.9 in July, 9.0 now.
# Update these four values when the numbers move; every page that shows the proof reads them from here.
PROOF_DAY, PROOF_GROWTH, PROOF_POS, PROOF_AS_OF = '14,000', '10×', '9.0', 'November 2026'

def proof_strip():
    items = [(PROOF_DAY, 'Google search appearances a day'), (PROOF_GROWTH, 'as many as in July'), ('Page one', f'average Google position, {PROOF_POS}')]
    return ('<section class="c-numbers c-proof" data-reveal><div class="c-wrap"><div class="c-numbers-row">'
            + ''.join(f'<div><b>{n}</b><span>{e(l)}</span></div>' for n, l in items)
            + f'</div><p class="c-proof-src">Google Search Console, {PROOF_AS_OF}. Search appearances are times Concerto showed in Google results.</p></div></section>')

def guide_index():
    vs = [VBY[s] for s in FEATURED_VENUES if s in VBY][:12]
    ts = [t for t in TOURS if t['tourId'] in LIVE][:12]
    vcol = ''.join(f'<li><a href="/venue/{v["id"]}">{e(v["name"])}</a><span>{e(place(v))}</span></li>' for v in vs)
    tcol = ''.join(f'<li><a href="/tour/{t["tourId"]}">{e(t["artist"])}</a><span>{e(t["tourName"])}</span></li>' for t in ts)
    topics = [('Bag policies', '/bags', 'Venue by venue'), ('Parking', '/parking', 'Lots, garages, and routes'), ('Rideshare', '/rideshare', 'Drop-off and pickup'),
              ('Food and drink', '/concessions', 'What is inside'), ('Setlists', '/setlists', f'{N_S} tours'), ('Near me', '/near-me', 'Shows this week')]
    pcol = ''.join(f'<li><a href="{h}">{e(l)}</a><span>{e(d)}</span></li>' for l, h, d in topics)
    return (f'<section class="c-section c-cream" data-reveal><div class="c-wrap">{eyebrow("The guide")}<h2 class="c-h2">Find Your Next Experience</h2>'
            f'<div class="c-index"><div><h3>Venues</h3><ul>{vcol}</ul><a class="c-more" href="/venues">All {V_COPY} venues</a></div>'
            f'<div><h3>Tours</h3><ul>{tcol}</ul><a class="c-more" href="/tours">All {N_T} tours</a></div>'
            f'<div><h3>Topics</h3><ul>{pcol}</ul><a class="c-more" href="/search">Search the guide</a></div></div></div></section>')

# ---------------- pages ----------------

def problem_section():
    # The homepage names the fan's problem in their own words. The story of the name is a good
    # one, but it explains Concerto rather than the night, so it lives on About instead.
    return ('<section class="c-section c-navy" data-reveal><div class="c-wrap c-narrow">' + eyebrow('The problem') +
            '<p class="c-statement">A ticket has the date and the venue.<br>Planning the rest usually takes five different&nbsp;apps.</p>'
            '<p class="c-statement-after">What can I bring in? Where do I park? Where should we eat before the show?<br>'
            'Venue guidance with official sources and verification dates, and a plan for the evening.</p></div></section>')

def home():
    hero = (f'<section class="c-hero"><div class="c-wrap c-hero-grid"><div class="c-hero-copy">{eyebrow("Your Concert Companion")}'
            '<h1>From the Concert<br>to the City</h1>'
            '<p class="c-lead">The venue’s rules. The setlist. The timing. The way home. One page per show.</p>'
            f'<div class="c-actions">{store_button("website-home")}<a class="c-link c-link-light" href="#what">What Concerto does</a></div></div>'
            '<figure class="c-hero-photo"><img src="/img/cityguides/kia-forum/Kia-Forum.webp" alt="The Kia Forum, Inglewood, California" width="1042" height="731" fetchpriority="high">'
            '<figcaption>The Kia Forum, Inglewood</figcaption></figure></div>'
            f'<div class="c-wrap c-hero-strip"><span>{N_V} venue guides</span><span>{N_T} tours</span><span>{N_S} setlists</span><span>Free on iPhone and Android</span></div></section>')
    rows = [('Know the venue.', f'Bag policy, entrances, parking, rideshare, and accessibility for {N_V} venues, each researched from official sources and dated.', '/venues', f'Browse {N_V} venue guides'),
            ('Know the music.', f'Tour dates and setlists for {N_T} tours, labeled by where they came from, so you can learn the songs before doors.', '/tours', 'Browse tours and setlists'),
            ('Know the night.', 'One saved show. One page, from the first reminder to the ride home.', '/your-night', 'How Your Night works')]
    what = (f'<section class="c-section c-white" id="what" data-reveal><div class="c-wrap">{eyebrow("What Concerto does")}<h2 class="c-h2">Three things, done carefully.</h2><ol class="c-rows">'
            + ''.join(f'<li><span class="c-num">0{i+1}</span><h3>{e(h)}</h3><p>{e(t)}</p><a class="c-link" href="{u}">{e(l)}</a></li>' for i, (h, t, u, l) in enumerate(rows)) + '</ol></div></section>')
    plus = ('<section class="c-section c-gold" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Concerto+') +
            '<h2 class="c-h2">Concerto runs your night.</h2><p class="c-body">It plans the evening, checks your bag, and tells you when and how to leave.<br>' + e(PLUS_PRICE_LINE) + '</p>'
            '<a class="c-link" href="/premium">Explore Concerto+</a><p class="c-free-note">Venue guides, setlists, Your Night, and places nearby are free, always. Concerto+ only adds the planning.</p></div><p class="c-pull">Dinner at 5:45.<br>Out the door at 7:10.<br>Lights down at 7:30.</p></div></section>')
    partners = ('<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('For venues and partners') +
                '<h2 class="c-h2">Built with the rooms we cover.</h2></div><div><p class="c-body">Venues verify their own page and post stage times.<br>Restaurants and hotels reach fans on show night, always labeled.</p>'
                '<div class="c-actions"><a class="c-link" href="/partners">Partner with Concerto</a></div></div></div></section>')
    return '<main id="main-content" class="c-page">' + hero + name_section() + what + photo_band() + numbers() + principles() + plus + testimonials() + partners + guide_index() + close() + '</main>'

def your_night():
    stages = [('Weeks out', 'Learn the songs. Know the rules.', 'The setlist, with the show it came from. Bag policy, entry, and parking, each dated.'),
              ('The week of', 'The forecast arrives. The plan comes together.', 'Weather at seven days out, never sooner. Places to eat nearby, partners labeled.'),
              ('Show day', 'Leave on time. Walk in ready.', 'Alerts in the venue’s time zone. Directions, parking, and rideshare in one place.'),
              ('After the encore', 'The way home is already there.', 'The venue’s pickup guidance and your ride, kept with the show.')]
    tl = ''.join(f'<li><span class="c-when">{e(w)}</span><h3>{e(h)}</h3><p>{e(t)}</p></li>' for w, h, t in stages)
    free = ['Saving shows, from Concerto or your calendar', 'Your Night for every saved show', 'A show-day reminder for every saved show', f'Venue guides for {N_V} venues', 'Setlists, each with its show and date', 'Directions, parking, and rideshare']
    paid = ['Leave Time: know when to head out', 'Bag Check against the venue’s published policy', 'Exit Plan: guidance for leaving the venue', 'Re-plan My Night: suggestions you review before anything changes', 'More show-day alerts: before you leave and the way home', 'More Concerto AI answers each day']
    cols = ('<div class="c-compare"><div><h3>Free</h3><ul>' + ''.join(f'<li>{e(x)}</li>' for x in free) + '</ul></div><div><h3>Concerto+</h3><ul>' + ''.join(f'<li>{e(x)}</li>' for x in paid) +
            '</ul><a class="c-link" href="/premium">About Concerto+</a></div></div>')
    return ('<main id="main-content" class="c-page">' +
            f'<section class="c-hero c-hero-type"><div class="c-wrap c-narrow">{eyebrow("Your Night")}<h1>One page for<br>the whole night.</h1><p class="c-lead">Save a show and Concerto builds the page around it: the venue’s rules, the setlist, the timing, the places nearby, and the way home. It changes as the show gets closer, so the top always says what matters next.</p><div class="c-actions">{store_button("website-your-night", "Save your next show")}</div></div></section>'
            f'<section class="c-section c-white" data-reveal><div class="c-wrap">{eyebrow("How it changes")}<h2 class="c-h2">From the ticket to the way home.</h2><ol class="c-timeline">{tl}</ol></div></section>'
            f'<section class="c-section c-cream" data-reveal><div class="c-wrap">{eyebrow("What it costs")}<h2 class="c-h2">The essentials are free.</h2>{cols}</div></section>'
            + close('Save your next show.', 'website-your-night') + '</main>')

def fx_src(k):
    """Feature screenshots are cached for a year, so each file name carries a hash of its contents.
    Exactly one file per screen: a leftover old capture used to win by alphabetical order."""
    import glob as _g, os as _o
    hits = _g.glob(str(ROOT / 'img' / 'features' / f'{k}.*.webp'))
    if len(hits) != 1:
        raise SystemExit(f'img/features needs exactly one file for "{k}", found {len(hits)}: {sorted(_o.path.basename(h) for h in hits)}')
    return '/img/features/' + _o.path.basename(hits[0])

# Every screenshot is the app inside an iPhone, all one size.
FX_W, FX_H = 657, 1353

def features():
    """Four guest goals, with existing product-capture keys for the approved native screenshots."""
    def shot(k, alt):
        return f'<img class="c-fx-shot" src="{fx_src(k)}" width="{FX_W}" height="{FX_H}" alt="{e(alt)}" loading="lazy">'
    def feature(anchor, label, title, body, images, href, action):
        return (f'<article class="c-fx-feature" id="{anchor}"><div class="c-fx-ftext">{eyebrow(label)}<h3>{e(title)}</h3><p>{e(body)}</p><a class="c-link" href="{href}">{e(action)}</a></div>'
                f'<div class="c-fx-pair{" c-fx-single" if len(images) == 1 else ""}">{"".join(shot(k, alt) for k, alt in images)}</div></article>')
    h = hero('Features', 'Your Concert.<br>Your City. Your Night.',
             'Discover the show, prepare for the evening, enjoy the experience and remember it afterward. Concerto brings the information and planning together, free on iPhone and Android.',
             store_button('website-features') + '<a class="c-link" href="/your-night">Explore Your Night</a>',
             [f'{V_COPY} venue guides', f'{N_T} tours', f'{N_S} setlists'], 'cream')
    nav = ('<div class="c-wrap c-feature-nav"><nav aria-label="Explore Concerto features">'
           '<a href="#discover">Discover</a><a href="#prepare">Prepare</a><a href="#experience">Experience</a><a href="#remember">Remember</a></nav></div>')
    discover = (feature('home', 'Home & Ask', 'A Welcome Made For Your Show.',
                       'Find an artist, venue or city, ask Concerto a question, or open your next saved concert. Favorite artists and venues for a more relevant discovery experience.', [('home', 'Concerto home screen')], '/search', 'Ask Concerto')
                + feature('tours', 'Tours & Setlists', 'Get Closer To The Music.',
                          f'Explore {N_T} tours and their upcoming dates, reveal the setlist when you are ready, and open songs in Apple Music or Spotify. Save a show to begin Your Night, or favorite an artist to keep up with their dates.', [('tours', 'Concerto tours hub'), ('tour', 'Concerto tour details')], '/tours', 'Explore Tours')
                + feature('near-me', 'Near Me', 'Explore Around Your Concert.',
                          'Shows helps you discover concerts near your chosen location. In the app, Places explores dining, hotels and things to do around a venue. With an upcoming saved show there, add a place to Your Night.', [('nearme', 'Concerto nearby discovery')], '/near-me', 'Explore Nearby Shows'))
    prepare = (feature('venues', 'Venues', 'Know Before You Go.',
                       f'Guides to {V_COPY} venues worldwide cover bag policies, entrances, parking, rideshare, accessibility, food and drink, ticket pickup and re-entry. Official sources and verification dates are provided with available guidance. Explore nearby dining and stays, or find your show at the venue.', [('venues', 'Concerto venue hub'), ('venue', 'Concerto venue guide')], '/venues', 'Explore Venues')
               + feature('your-night', 'Your Night · Free', 'Your Evening, Thoughtfully Planned.',
                         'Save a concert and bring your stay, travel, dining, venue essentials, seat, the music and getting home together in a suggested chronological plan. Personalize it as you go. Reservations and transportation are yours to confirm.', [('pyn-start', 'Your Night overview'), ('pyn-night', 'Your Night itinerary')], '/your-night', 'Explore Your Night')
               + app_points([('My Shows', 'Keep upcoming concerts and their plans together. Your next show is featured on Home.'), ('Calendar & Tickets', 'With permission, find concerts from your calendar or add a show to it. Add your seat and ticket details; open tickets where they are stored.'), ('Favorites', 'Keep the artists and venues you care about within reach. Choose which discovery alerts you receive.')]))
    experience = (feature('show-day', 'Concert Day', 'Every Detail Within Reach.',
                          'Open your saved concert for available show and door times, your next itinerary step, venue guidance and directions. With notifications enabled, Concerto can remind you of upcoming shows. At supported arenas, House Map helps you find facilities by section.', [('plus-home', 'Your Night on concert day')], '/your-night', 'See Concert-Day Guidance')
                  + app_points([('Concerto Perks', 'Explore available partner offers near a show. An eligible free account is enough to access Perks; read each offer’s terms before redeeming.'), ('Concerto Partners', 'Restaurants and hotels with paid placement are clearly labeled. Partner offers are optional and availability varies.'), ('Concerto AI', 'Ask questions about the venue, tour or show. Consult the original source for important details. Free use has a daily allowance.')])
                  + '<div class="c-actions"><a class="c-link" href="/perks">Explore Perks</a><a class="c-link" href="/partners">Meet Concerto Partners</a></div>')
    plus_tools = [('plus-planner', 'Re-plan My Night', 'Review suggested dining and transportation changes before updating your evening. Existing confirmed arrangements are protected.'),
                  ('plus-bag', 'Bag Check', 'Check a photo of your bag against the venue’s published policy. The venue makes the final decision.'),
                  ('plus-exit', 'Exit Plan', 'Prepare for the journey home with guidance for leaving the venue.')]
    tools = ''.join(f'<li>{shot(k, "Concerto+ " + t)}<h3>{e(t)}</h3><p>{e(d)}</p></li>' for k, t, d in plus_tools)
    plus = ('<section class="c-section c-navy c-fx-plusband" id="plus" data-reveal><div class="c-wrap"><div class="c-fx-head">' + eyebrow('Concerto+')
            + '<h2 class="c-h2">A Little More Peace Of Mind.</h2><p class="c-lead">Additional services within Your Night, including Leave Time, which uses available travel estimates to help you decide when to head out, and an increased Concerto AI allowance.</p></div>'
            + f'<ul class="c-fx-tools">{tools}</ul><div class="c-actions"><a class="c-btn c-btn-navy" href="/premium">Explore Concerto+</a></div>'
            + f'<p class="c-body">{PLUS_YEAR} a year or {PLUS_PASS} for one eligible show. Purchases currently available on iPhone. Your Night stays free.</p></div></section>')
    remember = (feature('passport', 'Passport · Free', 'Your Life In Live Music.',
                        'Keep your concert history, original plans, notes and music. Confirm attendance to build a record of the artists, venues and cities you have experienced. Your Year In Concerts celebrates the calendar year. Older records are distinguished from confirmed attendance.', [('after-show', 'Concerto completed concert record')], '/your-night#passport', 'Discover Passport')
                + app_points([('Medley', 'Explore the songs, fan setlists and links to streams in our dedicated music app.'), ('Reprise', 'Make the memories yours: organize photos into concert or trip albums and create personal cards. Both sister apps are available on iPhone.')])
                + '<div class="c-actions"><a class="c-link" href="/medley">Explore Medley</a><a class="c-link" href="/reprise">Explore Reprise</a></div>')
    return ('<main id="main-content" class="c-page">' + h + nav
            + section('white', '01 · Discover', 'Find Your Next Experience.', discover, sid='discover')
            + section('cream', '02 · Prepare', 'Every Detail, Brought Together.', prepare, sid='prepare')
            + section('white', '03 · Experience', 'Make The Most Of The Night.', experience, sid='experience') + plus
            + section('cream', '04 · Remember', 'More Than A Night.', remember, sid='remember')
            + close('Start With Your Next Concert.', 'website-features') + '</main>')

def premium():
    feats = [('Re-plan My Night', 'Receive thoughtful suggestions for dining and transportation. Review each proposed change before updating your evening.'),
             ('Bag Check', 'Check your bag against the venue’s published policy before you arrive. The venue still decides at the door.'),
             ('More show-day alerts', 'A nudge before you leave, the way home after the encore, and a Reprise reminder the next morning. The 9am show-day reminder is free.')]
    rows = ''.join(f'<li><span class="c-num">0{i+1}</span><h3>{e(h)}</h3><p>{e(t)}</p></li>' for i, (h, t) in enumerate(feats))
    return ('<main id="main-content" class="c-page">' +
            f'<section class="c-hero c-hero-type"><div class="c-wrap c-narrow">{eyebrow("Concerto+")}<h1>For the nights<br>you want planned.</h1><p class="c-lead">An evening built around your show. Your bag checked against the venue’s rule. More alerts on show day.</p><div class="c-actions">{store_button("website-premium", "Start the 7-day free trial")}</div></div></section>'
            f'<section class="c-section c-white" data-reveal><div class="c-wrap">{eyebrow("What is included")}<h2 class="c-h2">Three things the free app does not do.</h2><ol class="c-rows">{rows}</ol></div></section>'
            '<section class="c-section c-cream" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Pricing') + '<h2 class="c-h2">Simple, and cancel anytime.</h2><p class="c-body">Billed through the App Store. Cancel in your Apple ID settings.</p></div>'
            '<div class="c-prices"><div><b>$7.99</b><span>per month, with a 7-day free trial</span></div><div><b>$69.99</b><span>per year</span></div></div></div></section>'
            '<section class="c-section c-white" data-reveal><div class="c-wrap c-narrow">' + eyebrow('Always free') + '<p class="c-statement">Bag policy, entry, parking, accessibility, setlists, directions.<br>Never behind Concerto+.</p></div></section>'
            + close('Start with the app.', 'website-premium') + '</main>')

def about():
    facts = [('Founded', 'March 2025'), ('Company', 'Concerto LLC'), ('Product', 'Concerto for iPhone and Android'), ('Coverage', f'{N_V} venues, {N_T} tours')]
    return ('<main id="main-content" class="c-page">' +
            f'<section class="c-hero c-hero-type"><div class="c-wrap c-narrow">{eyebrow("About Concerto")}<h1>The ticket is the start<br>of the night.</h1><p class="c-lead">The practical details around a concert, in one place.<br>Less piecing it together. More of the show.</p></div></section>'
            + name_section() +
            '<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('The founder') + '<h2 class="c-h2">Jayce Wells</h2><p class="c-role">Founder</p></div>'
            '<div><p class="c-body">A ticket does not mean the night is figured out. The bag policy, the parking, dinner, the setlist, the ride home: each sends a fan somewhere different.</p>'
            '<p class="c-body">Concerto brings those questions back to the show. Founder-led.</p></div></div></section>'
            + principles() +
            '<section class="c-numbers" data-reveal><div class="c-wrap c-facts">' + ''.join(f'<div><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in facts) + '</div></section>'
            '<section class="c-section c-cream" data-reveal><div class="c-wrap c-links-row"><a class="c-link" href="/press">Press</a><a class="c-link" href="/investors">Investors</a><a class="c-link" href="/contact">Contact</a></div></section>'
            + close() + '</main>')

# Venue types and regions for the Venues filter (same groups as the app, src/lib/filters.ts).
VENUE_TYPES = [('stadium', 'Stadiums'), ('arena', 'Arenas'), ('amphitheater', 'Amphitheaters'),
               ('theater', 'Theaters & halls'), ('club', 'Clubs & small rooms'), ('festival', 'Festivals')]
REGIONS = [('us', 'United States'), ('ca', 'Canada'), ('eu', 'UK & Europe'), ('world', 'Rest of world')]
EUROPE = {'GB', 'IE', 'FR', 'DE', 'ES', 'IT', 'NL', 'BE', 'PT', 'AT', 'CH', 'SE', 'NO', 'DK', 'FI', 'PL', 'CZ', 'HU', 'GR', 'IS', 'LU', 'HR', 'RO', 'SK', 'SI', 'EE', 'LV', 'LT', 'RS', 'BG', 'UK'}
TOUR_GENRES = ['Pop', 'Rock & Alternative', 'Country & Folk', 'Hip-Hop & R&B', 'Latin', 'Electronic', 'Jazz & Blues', 'Classical', 'Other']
def region_of(country):
    c = (country or '').upper()
    return 'us' if c in ('US', 'USA') else 'ca' if c == 'CA' else 'eu' if c in EUROPE else 'world'
def slug_val(x): return re.sub(r'[^a-z0-9]+', '-', x.lower()).strip('-')

def filter_panel(groups):
    """The filter icon's panel: one choice per group, 'All' by default. No chips on the page."""
    out = []
    for key, label, opts in groups:
        rows = ''.join(f'<button type="button" class="c-fopt{" is-on" if not v else ""}" data-fkey="{key}" data-fval="{e(v)}" aria-pressed="{"true" if not v else "false"}">{e(l)}</button>'
                       for v, l in [('', 'All')] + opts)
        cols = ' c-fopts-2' if len(opts) > 5 else ''
        out.append(f'<div class="c-fgroup{cols}" role="group" aria-label="{e(label)}"><p class="c-fhead">{e(label)}</p><div class="c-fopts">{rows}</div></div>')
    return ('<div class="c-fpanel" id="c-fpanel" hidden><div class="c-fgroups">' + ''.join(out) + '</div>'
            + '<div class="c-ffoot"><button type="button" class="c-fclear" data-fclear>Clear</button><button type="button" class="c-btn c-btn-navy c-fdone" data-fdone>Done</button></div></div>')

def hub_intro(kicker, h1, lead, placeholder, target):
    return (f'<section class="c-hero c-hero-type c-hero-hub"><div class="c-wrap">{eyebrow(kicker)}<h1>{h1}</h1><p class="c-lead">{lead}</p>'
            f'<label class="c-filter"><span class="c-sr">{e(placeholder)}</span><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.75" cy="10.75" r="6.75"/><path d="m16 16 4.5 4.5" stroke-linecap="round"/></svg>'
            f'<input type="search" placeholder="{e(placeholder)}" data-filter-target="{target}" autocomplete="off"></label></div></section>')

def request_form(kind):
    """'Missing a venue or tour? Tell us.' Posts to the existing report inbox as a request."""
    noun = 'venue' if kind == 'venue' else 'tour'
    ph = 'Venue name and city' if kind == 'venue' else 'Artist and tour name'
    return (f'<section class="c-section c-cream"><div class="c-wrap c-narrow">{eyebrow("Not here yet?")}'
            f'<h2 class="c-h2 c-h2-sm">Missing a {noun}?<br>Tell us.</h2>'
            f'<form class="c-request" data-request="{noun}"><label class="c-sr" for="req-{noun}">{ph}</label>'
            f'<input id="req-{noun}" name="message" maxlength="200" required placeholder="{ph}">'
            f'<button class="c-btn c-btn-navy" type="submit">Send</button></form>'
            f'<p class="c-request-note" aria-live="polite">We read every request.</p></div></section>')


US_STATES = {'AL':'Alabama','AK':'Alaska','AZ':'Arizona','AR':'Arkansas','CA':'California','CO':'Colorado','CT':'Connecticut','DE':'Delaware','DC':'Washington, DC','FL':'Florida','GA':'Georgia','HI':'Hawaii','ID':'Idaho','IL':'Illinois','IN':'Indiana','IA':'Iowa','KS':'Kansas','KY':'Kentucky','LA':'Louisiana','ME':'Maine','MD':'Maryland','MA':'Massachusetts','MI':'Michigan','MN':'Minnesota','MS':'Mississippi','MO':'Missouri','MT':'Montana','NE':'Nebraska','NV':'Nevada','NH':'New Hampshire','NJ':'New Jersey','NM':'New Mexico','NY':'New York','NC':'North Carolina','ND':'North Dakota','OH':'Ohio','OK':'Oklahoma','OR':'Oregon','PA':'Pennsylvania','RI':'Rhode Island','SC':'South Carolina','SD':'South Dakota','TN':'Tennessee','TX':'Texas','UT':'Utah','VT':'Vermont','VA':'Virginia','WA':'Washington','WV':'West Virginia','WI':'Wisconsin','WY':'Wyoming','PR':'Puerto Rico'}
COUNTRY_NAMES = {'CA':'Canada','GB':'United Kingdom','UK':'United Kingdom','DE':'Germany','FR':'France','IE':'Ireland','IT':'Italy','ES':'Spain','BE':'Belgium','NL':'Netherlands','SE':'Sweden','FI':'Finland','MX':'Mexico','CZ':'Czechia','AU':'Australia','AT':'Austria','CH':'Switzerland','PL':'Poland','PT':'Portugal','DK':'Denmark','NO':'Norway','JP':'Japan','BR':'Brazil','NZ':'New Zealand'}
HUB_PER_GROUP = 6        # venues shown per state on /venues before "See all"
AREA_PAGE_MIN = 3        # a state or country gets its own page at this many venues

def venue_area(v):
    """(sort key, display name, page slug) for the state (US) or country a venue belongs to."""
    c = (v.get('country') or '').upper()
    if c in ('US', 'USA'):
        st = (v.get('state') or '').upper()
        name = US_STATES.get(st, st or 'United States')
        return (0, name), name, slug_val(name.replace(', DC', ''))
    name = COUNTRY_NAMES.get(c, c or 'Other')
    return (1, name), name, slug_val(name)

def venue_areas():
    groups = {}
    for v in VENUES:
        key, name, slug = venue_area(v)
        groups.setdefault(key, {'name': name, 'slug': slug, 'venues': []})['venues'].append(v)
    for g in groups.values():
        g['venues'].sort(key=lambda x: x['name'].lower())
        g['page'] = len(g['venues']) >= AREA_PAGE_MIN
    return [groups[k] for k in sorted(groups)]

def venue_entry(v, more=False):
    _, area, _ = venue_area(v)
    code = (v.get('state') or '') if (v.get('country') or '').upper() in ('US', 'USA') else (v.get('country') or '')
    return (f'<li class="c-entry{" c-more" if more else ""}" data-f-type="{e(v.get("type") or "")}" data-f-region="{region_of(v.get("country"))}" data-q="{e(area)} {e(code)}">'
            f'<a href="/venue/{v["id"]}">{e(v["name"])}</a><span>{e(v.get("city"))}</span></li>')

_AREA_PAGES = None
def area_crumb(v):
    global _AREA_PAGES
    if _AREA_PAGES is None: _AREA_PAGES = {g['slug']: g['name'] for g in venue_areas() if g['page']}
    _, name, slug = venue_area(v)
    return f'<a href="/concert-venues/{slug}">{e(name)}</a><span>/</span>' if slug in _AREA_PAGES else ''

def discovery_card(href, title, subtitle, photo, action):
    return (f'<a class="c-discovery-card" href="{e(href)}">{photo}<div class="c-discovery-copy">'
            f'<h3>{e(title)}</h3><p>{e(subtitle)}</p><span class="c-discovery-action">{e(action)} <span aria-hidden="true">›</span></span></div></a>')

def destination_spotlights():
    picks = ['american-airlines-center', 'madison-square-garden', 'red-rocks-amphitheatre']
    by = {v['id']: v for v in VENUES}
    cards = []
    for slug in picks:
        v = by.get(slug)
        if not v: continue
        photo = f'<div class="c-discovery-photo" data-vphoto data-vname="{e(v["name"])}" data-vcity="{e(v.get("city"))}" data-vlat="{e(v.get("lat"))}" data-vlng="{e(v.get("lng"))}"></div>'
        cards.append(discovery_card(f'/venue/{slug}', v['name'], place(v), photo, 'Explore Venue Guide'))
    return (f'<section class="c-section c-white c-discovery" data-hub-editorial><div class="c-wrap"><h2 class="c-h2">Iconic Destinations</h2><div class="c-discovery-grid">{"".join(cards)}</div></div></section>' if cards else '')

def artist_spotlights():
    # Newest available setlists, not an assertion that the artists have a show near the visitor.
    eligible = [t for t in TOURS if LIVE.get(t['tourId'], {}).get('songs') and LIVE.get(t['tourId'], {}).get('updated')]
    eligible.sort(key=lambda t: LIVE[t['tourId']]['updated'], reverse=True)
    cards, seen = [], set()
    for t in eligible:
        if t['artist'].casefold() in seen: continue
        seen.add(t['artist'].casefold())
        photo = f'<div class="c-discovery-photo" data-artist="{e(t["artist"])}"></div>'
        cards.append(discovery_card(f'/tour/{t["tourId"]}', t['artist'], t['tourName'], photo, 'Explore Tour'))
        if len(cards) == 3: break
    return (f'<section class="c-section c-white c-discovery" data-hub-editorial><div class="c-wrap"><h2 class="c-h2">In The Spotlight</h2><p class="c-discovery-lead">Recently updated setlists from the tour collection.</p><div class="c-discovery-grid">{"".join(cards)}</div></div></section>' if cards else '')

def venues_hub():
    # Every venue stays in the page so search and filters reach all of them; past the first few per
    # state, rows are folded until someone searches, and "See all" opens that state's own page.
    body = ''
    for g in venue_areas():
        vs, url = g['venues'], f'/concert-venues/{g["slug"]}'
        head = f'<a href="{url}">{e(g["name"])}</a>' if g['page'] else e(g['name'])
        rows = ''.join(venue_entry(v, i >= HUB_PER_GROUP) for i, v in enumerate(vs))
        more = (f'<li class="c-seeall"><a href="{url}">See all {len(vs)} in {e(g["name"])}</a></li>' if g['page'] and len(vs) > HUB_PER_GROUP else '')
        # Shown at the top of the results when someone searches for the state itself ("texas", "tx").
        code = vs[0].get('state') if (vs[0].get('country') or '').upper() in ('US', 'USA') else vs[0].get('country')
        top = (f'<li class="c-seeall c-seeall-top" data-area="{e(g["name"])} {e(code or "")}"><a href="{url}">See all {len(vs)} in {e(g["name"])}</a></li>' if g['page'] else '')
        body += f'<div class="c-group"><h2>{head}</h2><ul>{top}{rows}{more}</ul></div>'
    return ('<main id="main-content" class="c-page">' + hub_intro('Venue guides', 'Every Destination.<br>Every Detail.', 'Find the venue and know before you go: bag policy, entry, parking, rideshare and accessibility. Official sources and verification dates.', 'Search venues or cities', '.c-entry',
                      groups=[('type', 'Type', VENUE_TYPES), ('region', 'Region', REGIONS)])
            + destination_spotlights() + f'<section class="c-section c-white" id="venue-directory"><div class="c-wrap"><h2 class="c-h2">Explore All {N_V:,} Venues</h2><p class="c-discovery-lead">Browse by state or country, or search for a city or venue above.</p></div><div class="c-wrap c-directory c-directory-fold">{body}</div></section>' + request_form('venue') + close() + '</main>')

def area_page(g):
    """/concert-venues/<state>: every venue guide in one state or country, by city."""
    cities = {}
    for v in g['venues']: cities.setdefault(v.get('city') or 'Other', []).append(v)
    body = ''.join(f'<div class="c-group"><h2>{e(c)}</h2><ul>' + ''.join(venue_entry(v) for v in vs) + '</ul></div>'
                   for c, vs in sorted(cities.items(), key=lambda kv: (-len(kv[1]), kv[0])))
    n = len(g['venues'])
    present = [t for t in VENUE_TYPES if any(v.get('type') == t[0] for v in g['venues'])]
    intro = hub_intro(f'Venue guides · {g["name"]}', f'Concert venues<br>in {e(g["name"])}.',
                      f'{n} venue guides: bag policy, entry, parking, and rideshare, from each venue’s official sources.',
                      'Search venues or cities', '.c-entry', groups=[('type', 'Type', present)] if len(present) > 1 else None)
    intro = intro.replace('<div class="c-wrap c-hero-inner">', f'<div class="c-wrap c-hero-inner"><nav class="c-crumbs" aria-label="Breadcrumb"><a href="/venues">Venues</a><span>/</span>{e(g["name"])}</nav>', 1)
    return ('<main id="main-content" class="c-page">' + intro
            + f'<section class="c-section c-white"><div class="c-wrap c-directory">{body}</div></section>' + request_form('venue') + close() + '</main>')

# ---------------- blog (articles by Concerto, at /blog) ----------------
def guide_page(g):
    import datetime as _dt
    d = _dt.date.fromisoformat(g['date']).strftime('%B %-d, %Y')
    crumbs = '<nav class="c-crumbs" aria-label="Breadcrumb"><a href="/blog">Blog</a><span>/</span>' + e(g['h1'].split(':')[0]) + '</nav>'
    head = hero(g['kicker'], e(g['h1']), f'By Concerto · {d}', '', None, 'cream', 'c-hero-page', crumbs)
    import re as _re
    _n = iter(range(100))
    g = dict(g, body=_re.sub(r'<h2>', lambda m: f'<h2 id="q{next(_n)}">', g['body']))
    if g['slug'] == 'holiday-concerts-2026': g['body'] = holiday_directory() + g['body']
    faq = ''.join(f'<details class="c-art-q"><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in g['faq'])
    src = ''.join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(t)}</a></li>' for t, u in g['sources'])
    tour = f'<a class="c-btn c-btn-line" href="/tour/{g["tour"]}">Tour page and setlist</a>' if g.get('tour') else ''
    cta = (f'<div class="cx-save"><div class="cx-save-copy"><p class="cx-save-h">Going to a show on this list?</p>'
           f'<p class="cx-save-b">Save it in Concerto. Your Night puts the arena’s bag rule, entrances, parking and rideshare pickup on one page, with a reminder the morning of the show.</p></div>'
           f'{store_button("website-guide", tone="white")}</div>')
    return ('<main id="main-content" class="c-page">' + head
            + f'<section class="c-section c-white c-art-sec"><div class="c-wrap c-art-wrap"><div class="c-art-grid"><article class="c-art">{g["body"]}{cta}'
            + f'<h2>Frequently asked questions</h2><div class="c-art-faq">{faq}</div>'
            + f'<h2>Sources</h2><ul class="c-art-sources">{src}</ul>'
            + f'<p class="c-art-fine">Written by Concerto. Venue rules are from each venue’s official sources, checked on the dates shown in its Concerto guide. Rules can change, so check your venue’s guide before you go. <a href="/founder">About Concerto</a></p>'
            + (f'<div class="c-actions">{tour}<a class="c-btn c-btn-line" href="/blog">More from the blog</a></div>')
            + '</article>' + art_toc(g) + '</div></div></section>' + close() + '</main>')

def art_toc(g):
    """Desktop only: the article's questions in a column beside it, plus the app."""
    import re as _re
    hs = _re.findall(r'<h2 id="(q\d+)">(.*?)</h2>', g['body'])
    items = ''.join(f'<li><a href="#{i}">{h}</a></li>' for i, h in hs)
    return (f'<aside class="c-art-side" aria-label="In this article"><p class="c-art-side-h">In this article</p><ol>{items}</ol>'
            f'<div class="c-art-side-app"><b>Save your show in Concerto</b><span>The bag rule, entrances, parking and pickup for your arena, on one page.</span>'
            f'<a class="c-btn c-btn-navy" href="{STORE("website-blog-side")}" target="_blank" rel="noopener">Get the app</a></div></aside>')

def guides_hub(gs):
    cards = ''.join(f'<a class="c-art-card" href="/blog/{g["slug"]}"><span class="c-eyebrow">{e(g["kicker"])}</span><b>{e(g["h1"])}</b><small>{e(g["desc"])}</small></a>' for g in gs)
    return ('<main id="main-content" class="c-page">' + hero('Blog', 'The Concerto Blog', 'Tours, venues and show nights, written by Concerto from official sources and its venue guides.', '', None, 'cream', 'c-hero-page c-hero-center')
            + f'<section class="c-section c-white"><div class="c-wrap"><div class="c-art-cards">{cards}</div></div></section>' + close() + '</main>')

def build_blog():
    import shutil, sys as _s
    _s.path.insert(0, str(ROOT / 'scripts'))
    from guides import all_guides
    gs = all_guides()
    d = ROOT / 'blog'
    if d.exists(): shutil.rmtree(d)
    d.mkdir()
    for g in gs:
        rel = f'blog/{g["slug"]}.html'
        ensure_page(rel, g['title'] + ' | Concerto', g['desc'], f'/blog/{g["slug"]}')
        rewrite(rel, guide_page(g))
        src = (ROOT / rel).read_text()
        src = re.sub(re.escape(HEADER_START) + r'.*?<!-- CONCERTO_CHROME_HEADER_END -->', lambda _: header_html('/blog'), src, flags=re.S)
        ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': g['h1'], 'description': g['desc'],
              'datePublished': g['date'], 'dateModified': g['date'], 'mainEntityOfPage': f'https://concertocity.com/blog/{g["slug"]}',
              'author': {'@type': 'Organization', 'name': 'Concerto', 'url': 'https://concertocity.com'},
              'publisher': {'@id': 'https://concertocity.com/#org'}, 'image': 'https://concertocity.com/img/app-icon.png'}
        fq = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in g['faq']]}
        tags = ''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace('</', '<\\/') + '</script>' for x in (ld, fq))
        src = src.replace('</head>', tags + '</head>', 1)
        (ROOT / rel).write_text(src)
    for g in gs:   # the tour's own page points to its guide
        tp = ROOT / 'tour' / f'{g.get("tour")}.html'
        if g.get('tour') and tp.exists():
            t = tp.read_text()
            card = (f'<section class="cx-sec cx-sec-tight"><div class="cx-wrap"><a class="cx-house" href="/blog/{g["slug"]}">'
                    f'<span class="cx-house-ic">{icon("info", 20)}</span><span class="cx-house-copy"><b>On the Concerto Blog: {e(g["h1"].split(":")[0])}</b>'
                    f'<small>{e(g["desc"])}</small></span><span class="cx-house-go" aria-hidden="true">›</span></a></div></section>')
            if f'href="/blog/{g["slug"]}"' not in t:
                t = t.replace('<section class="cx-sec c-upcoming" id="dates"', card + '<section class="cx-sec c-upcoming" id="dates"', 1)
                tp.write_text(t)
    ensure_page('blog.html', 'The Concerto Blog: Tours, Venues and Show Nights | Concerto',
                'The Concerto Blog: tour stops and lineups, venue bag rules, re-entry and rideshare pickup, written by Concerto from official sources and its venue guides.', '/blog')
    rewrite('blog.html', guides_hub(gs))
    src = (ROOT / 'blog.html').read_text()
    (ROOT / 'blog.html').write_text(re.sub(re.escape(HEADER_START) + r'.*?<!-- CONCERTO_CHROME_HEADER_END -->', lambda _: header_html('/blog'), src, flags=re.S))

def build_area_pages():
    import shutil
    d = ROOT / 'concert-venues'
    if d.exists(): shutil.rmtree(d)
    d.mkdir()
    for g in venue_areas():
        if not g['page']: continue
        rel = f'concert-venues/{g["slug"]}.html'
        n = len(g['venues'])
        ensure_page(rel, f'Concert Venues in {g["name"]}: Bag Policy, Parking & Entry | Concerto',
                    f'Guides to {n} concert venues in {g["name"]}: bag policy, entry, parking, rideshare, and accessibility, from each venue’s official sources.',
                    f'/concert-venues/{g["slug"]}')
        rewrite(rel, area_page(g))
        src = (ROOT / rel).read_text()
        src = re.sub(re.escape(HEADER_START) + r'.*?<!-- CONCERTO_CHROME_HEADER_END -->', lambda _: header_html('/venues'), src, flags=re.S)
        (ROOT / rel).write_text(src)

def tours_hub():
    groups = {}
    for t in sorted(TOURS, key=lambda x: x['artist'].lower()):
        k = t['artist'][0].upper() if t['artist'][0].isalpha() else '#'
        groups.setdefault(k, []).append(t)
    def row(t):
        n = len(LIVE[t['tourId']]['songs']) if t['tourId'] in LIVE else 0
        return (f'<li class="c-entry" data-f-genre="{slug_val(t.get("genre") or "")}" data-f-setlist="{"yes" if n else ""}"><a href="/tour/{t["tourId"]}">{e(t["artist"])}</a>'
                f'<span>{e(t["tourName"])}{" · " + songs_word(n) if n else ""}</span></li>')
    body = ''.join(f'<div class="c-group"><h2>{e(k)}</h2><ul>' + ''.join(row(t) for t in ts) + '</ul></div>' for k, ts in groups.items())
    return ('<main id="main-content" class="c-page">' + hub_intro('Tours', 'Find Your Next<br>Unforgettable Night.', 'Discover the artists and tours on the road. Explore dates, official tour sites and setlists, each with its show and date.', 'Search artists or tours', '.c-entry',
                      groups=([('genre', 'Genre', [(slug_val(g), g) for g in TOUR_GENRES if any(t.get('genre') == g for t in TOURS)])] if any(t.get('genre') for t in TOURS) else [])
                      + [('setlist', 'Setlist', [('yes', 'Has a setlist')])])
            + artist_spotlights() + f'<section class="c-section c-white" id="tour-directory"><div class="c-wrap"><h2 class="c-h2">Explore All {N_T:,} Tours</h2><p class="c-discovery-lead">Browse the complete A–Z collection, including {N_S} available setlists.</p></div><div class="c-wrap c-directory">{body}</div></section>' + request_form('tour') + close() + '</main>')

STAR = '<svg class="c-star" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.5c.9 5.6 4.9 9.600 10.500 10.500-5.600.900-9.600 4.900-10.500 10.500C11.100 16.900 7.100 12.900 1.500 12 7.100 11.100 11.100 7.100 12 1.500Z" fill="none" stroke="currentColor" stroke-width="1.300" stroke-linejoin="round"/></svg>'

def holiday():
    """The seasonal collection the apps also read (data/holiday.json): its dates and its tours."""
    try: h = json.loads((ROOT / 'data' / 'holiday.json').read_text())
    except Exception: return None
    by = {t['tourId']: t for t in TOURS}
    h['list'] = [by[k] for k in h.get('tours', []) if k in by]
    return h if h['list'] else None

def season_strip():
    """One line under the header on the homepage, in season only. It ships hidden and
    js/public-v6.js shows it between the two dates, so nobody has to remember to take it down."""
    h = holiday()
    if not h: return ''
    return (f'<p class="c-season" data-season-from="{e(h["from"])}" data-season-until="{e(h["until"])}" hidden>{STAR}'
            'Jingle Ball 2026 runs December 1 to 17. <a href="/tour/jingle-ball-2026-tour">See The Guide</a></p>')

def holiday_directory():
    """Jingle Ball city by city, then the holiday tours with their setlists. This sits at the top of
    the Holiday Concerts article (blog/holiday-concerts-2026), so there is one page for Christmas
    concerts, not two competing for the same search."""
    h = holiday(); jb = jingle_ball_data()
    if not h: return ''
    stops = ''.join(f'<li class="c-entry"><a href="/tour/jingle-ball-2026-tour#{e(c["anchor"])}">{e(c["city"].split("/")[0])}</a><span>{e(c["date"])} · {e(c["venueName"])}</span></li>' for c in jb['cities'])
    def tour_row(t):
        s = LIVE.get(t['tourId'])
        extra = f' · <a href="/setlist/{t["tourId"]}">Setlist, {songs_word(len(s["songs"]))}</a>' if s and s.get('songs') else ''
        return f'<li class="c-entry"><a href="/tour/{t["tourId"]}">{e(t["artist"])}</a><span>{e(t["tourName"])}{extra}</span></li>'
    tours = ''.join(tour_row(t) for t in h['list'] if t['tourId'] != 'jingle-ball-2026-tour')
    return ('<div class="c-xmas-dir c-directory c-directory-one">'
            f'<div class="c-group"><h2 class="c-group-h">Jingle Ball 2026 {STAR}</h2><p class="c-xmas-note">Nine arenas from December 1 to 17. Each city has its own lineup, bag rule and start time.</p><ul>{stops}</ul></div>'
            f'<div class="c-group"><h2 class="c-group-h">The Holiday Tours {STAR}</h2><p class="c-xmas-note">Dates and venue guides for each tour, and the songs where the setlist is in.</p><ul>{tours}</ul></div>'
            '</div>')

def latest_setlists(n):
    """The newest setlists by the date of the show they came from. Setlists with no show date
    (a tour playlist) are left out, because there is no performance to date them by."""
    dated = [(k, v) for k, v in LIVE.items() if (v.get('source') or {}).get('eventDate')]
    return sorted(dated, key=lambda kv: (kv[1]['source']['eventDate'], kv[0]), reverse=True)[:n]

def setlists_hub():
    """Every setlist, A to Z, under the ones checked most recently. Setlists are what people search
    for most, and Medley is the app for them, so this page opens and closes on Medley."""
    entry = lambda k, v, extra='': f'<li class="c-entry"><a href="/setlist/{k}">{e(v.get("artist"))}</a><span>{e(v.get("tour"))} · {songs_word(len(v["songs"]))}{extra}</span></li>'
    items = sorted(LIVE.items(), key=lambda kv: (kv[1].get('artist') or '').lower())
    def checked(v):
        import datetime as _dt
        try: return ' · ' + _dt.date.fromisoformat((v.get('source') or {}).get('eventDate') or '').strftime('%b %-d, %Y')
        except Exception: return ''
    fresh = latest_setlists(12)
    recent = '<div class="c-group"><h2 class="c-group-h">Latest Setlists</h2><ul>' + ''.join(entry(k, v, checked(v)) for k, v in fresh) + '</ul></div>'
    body = '<div class="c-group"><h2 class="c-group-h">All Setlists, A To Z</h2><ul>' + ''.join(entry(k, v) for k, v in items) + '</ul></div>'
    store = medley_store('website-setlists-hub')
    get = (f'<p class="c-hub-medley">Want them on your phone? <a href="{e(store)}" data-app-link="medley://" data-else="/medley" rel="noopener">Get Medley, the setlist app by Concerto</a>.</p>' if store else '')
    intro = hub_intro('Setlists', f'{N_S} setlists,<br>each one dated.', 'Every song in order for the tours on the road now, each marked with the show and date it came from. Tap a song to open it in Apple Music or Spotify.', 'Search artists', '.c-entry')
    intro = intro.replace('autocomplete="off"></label>', 'autocomplete="off"></label>' + get, 1) if get else intro
    assert not get or 'c-hub-medley' in intro, 'setlists hub: the Medley line did not land'
    return ('<main id="main-content" class="c-page">' + intro
            + f'<section class="c-section c-white"><div class="c-wrap c-directory c-directory-one">{recent}{body}</div></section>' + medley_close() + '</main>')

# Hidden on the website until the place data is curated (apartments were showing as hotels).
# Flip to True to bring the section back; nothing else changes.
AROUND_THE_VENUE_ON = False

def around_venue(v):
    if not AROUND_THE_VENUE_ON: return ''
    """Restaurants, hotels and more around a venue, from its nearby file, as real HTML so search
    engines can read it ("restaurants near American Airlines Center"). Same data as the app.
    Google Places content: attributed beside it, linked by place ID, refreshed monthly."""
    from urllib.parse import quote
    f = ROOT / 'data' / 'nearby' / f"{v['id']}.json"
    try: d = json.loads(f.read_text())
    except Exception: return ''
    cols = []
    for key, title in (('restaurants', 'Restaurants'), ('hotels', 'Hotels'), ('more', 'More nearby')):
        # Convenience stores, pharmacies, gas and groceries are in Google's results but are not recommendations.
        skip = {'convenience_store', 'gas_station', 'pharmacy', 'drugstore', 'supermarket', 'grocery_store', 'atm', 'bank', 'car_wash', 'car_repair', 'parking', 'apartment_building', 'apartment_complex', 'condominium_complex', 'housing_complex', 'real_estate_agency', 'travel_agency'}  # same list as the app
        items = [x for x in ((d.get('tabs') or {}).get(key) or {}).get('items') or []
                 if x.get('name') and not (set(x.get('types') or []) & skip)][:6]
        if not items: continue
        lis = []
        for x in items:
            mi = x.get('distance_mi'); walk = f"{max(1, round((mi or 0) * 20))} min walk" if mi is not None and mi <= 1.2 else (f"{mi:.1f} mi" if mi is not None else '')
            price = '$' * int(x['price']) if isinstance(x.get('price'), (int, float)) and x['price'] > 0 else ''
            meta = ' \u00b7 '.join(z for z in (walk, price) if z)
            href = f"https://www.google.com/maps/search/?api=1&query={quote(x['name'])}&query_place_id={quote(x['place_id'])}" if x.get('place_id') else ''
            apple = f"https://maps.apple.com/?q={quote(x['name'])}&ll={x['lat']},{x['lng']}" if x.get('lat') is not None and x.get('lng') is not None else ''
            name = (f'<a href="{e(href)}"' + (f' data-apple-maps="{e(apple)}"' if apple else '') + f' target="_blank" rel="noopener nofollow">{e(x["name"])}</a>') if href else e(x['name'])
            lis.append(f'<li>{name}<span>{e(meta)}</span></li>')
        cols.append(f'<div class="c-around-col"><h3>{title}</h3><ul>' + ''.join(lis) + '</ul></div>')
    if not cols: return ''
    return (f'<section class="c-section c-white" data-reveal><div class="c-wrap">{eyebrow("Around the venue")}'
            f'<h2 class="c-h2 c-h2-sm">Near {e(v["name"])}.</h2>'
            f'<div class="c-around">' + ''.join(cols) + '</div>'
            f'<p class="c-source">Google Maps</p></div></section>')


def _miles(a, b):
    import math
    try:
        la1, lo1, la2, lo2 = map(math.radians, (float(a['lat']), float(a['lng']), float(b['lat']), float(b['lng'])))
    except Exception:
        return None
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))

def nearby_venues(v, n=6):
    """The closest venue guides by distance, not the first ones alphabetically in the state."""
    rows = [(d, x) for x in VENUES if x['id'] != v['id'] for d in [_miles(v, x)] if d is not None]
    rows.sort(key=lambda r: r[0])
    return rows[:n]

def dist_label(d, country):
    if country in ('US', 'USA', 'GB', 'UK'):
        return 'Less than 1 mile' if d < 1 else f"{d:.0f} miles" if d >= 10 else f"{d:.1f} miles"
    km = d * 1.609
    return 'Less than 1 km' if km < 1 else f"{km:.0f} km" if km >= 10 else f"{km:.1f} km"

def nb_dims(t):
    """Escape, then keep a size like 22" x 14" x 9" on one line."""
    return re.sub(r'(?<=\S) ([x×]) (?=\S)', '&nbsp;\\1&nbsp;', e(t))

def directions_link(v):
    from urllib.parse import quote
    lat, lng = v.get('lat'), v.get('lng')
    if lat is None or lng is None: return ''
    g = f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"
    a = f"https://maps.apple.com/?daddr={lat},{lng}&q={quote(v['name'])}"
    return f'<a class="c-btn c-btn-line" href="{e(g)}" data-apple-maps="{e(a)}" target="_blank" rel="noopener">Directions</a>'

# ---------- App-style detail pages (venue and tour) ----------
# The website's venue and tour pages share the app's look: a photo card, a serif title, pill
# buttons, chips that jump down the page, and white rounded cards with an icon, a title and the
# date each section was checked. App-only features stay in the app.
# The app's own icons: Ionicons (through @expo/vector-icons), gold, no background tile.
from app_icons import IONICONS, MDI_STADIUM
_ALIAS = {'shield': 'shield-checkmark', 'chev': 'chevron-down', 'pin': 'location', 'music': 'musical-notes',
          'users': 'person-outline', 'info': 'information-circle-outline', 'nav': 'navigate', 'globe': 'globe-outline',
          'bell': 'ticket', 'mic': 'mic', 'stadium': 'stadium'}
def icon(name, size=20):
    name = _ALIAS.get(name, name)
    if name == 'stadium':
        return (f'<svg class="cx-icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="{MDI_STADIUM}"/></svg>')
    return (f'<svg class="cx-icon" width="{size}" height="{size}" viewBox="0 0 512 512" fill="currentColor" aria-hidden="true">{IONICONS[name]}</svg>')

# Same icon for each section as the app's venue screen (app/venue/[slug].tsx).
SECTION_ICON = {'bagPolicy': 'bag-check', 'gates': 'enter', 'parking': 'car', 'rideshare': 'car-sport', 'accessibility': 'accessibility',
                'concessions': 'restaurant', 'reEntry': 'repeat', 'ticketPickup': 'ticket'}

def cx_chips(items):
    return '<nav class="cx-chips" aria-label="On this page">' + ''.join(f'<a href="#{a}">{e(l)}</a>' for a, l in items) + '</nav>'

def cx_ver(text, check=True):
    return f'<span class="cx-ver{"" if check else " cx-ver-plain"}">{icon("shield", 14) if check else ""}{e(text)}</span>'

def cx_card(anchor, ic, title, meta, body, open_=False, section=None, check=True, tag='h2'):
    """A collapsible white card: icon, title, the date it was checked, then the content."""
    ds = f' data-section="{e(section)}"' if section else ''
    return (f'<details class="cx-card" id="{anchor}"{ds}{" open" if open_ else ""}><summary>'
            f'<span class="cx-ic">{icon(ic)}</span><span class="cx-tt"><{tag} class="cx-card-t">{e(title)}</{tag}>'
            f'{cx_ver(meta, check) if meta else ""}</span><span class="cx-chev">{icon("chev", 18)}</span></summary>'
            f'<div class="cx-card-b">{body}</div></details>')

def cx_btn(href, label, ic=None, primary=False, attrs=''):
    return (f'<a class="cx-pill{" cx-pill-gold" if primary else ""}" href="{e(href)}"{attrs}>'
            f'{icon(ic, 17) if ic else ""}<span>{e(label)}</span></a>')

def cx_directions(v):
    from urllib.parse import quote
    lat, lng = v.get('lat'), v.get('lng')
    if lat is None or lng is None: return ''
    g = f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"
    a = f"https://maps.apple.com/?daddr={lat},{lng}&q={quote(v['name'])}"
    return cx_btn(g, 'Directions', 'nav', attrs=f' data-apple-maps="{e(a)}" target="_blank" rel="noopener"')

def cx_app_pill(kind, slug, label, ic):
    """The app deep link, styled as the gold pill. Same link and tracking as app_link()."""
    html = app_link(kind, slug, label, 'cx-pill cx-pill-gold')
    return html.replace('>' + e(label) + '<', '>' + icon(ic, 17) + '<span>' + e(label) + '</span><', 1)


def save_prompt(v):
    """Right after the answer the visitor came for: the one reason to get the app, for this venue."""
    return (f'<div class="cx-save" data-reveal><div class="cx-save-copy"><p class="cx-save-h">Going to a show at {e(v["name"])}?</p>'
            f'<p class="cx-save-b">Save it in Concerto. On the morning of the show you get the doors time and this guide, with Your Night one tap away.</p></div>'
            f'{store_button("website-venue-inline", tone="white")}</div>')

HOUSE = set(json.loads((ROOT / 'data/house/index.json').read_text())) if (ROOT / 'data/house/index.json').exists() else set()

def house_card(v):
    """Venues with a House Map get one card under Venue info, the same entry point the app has."""
    if v['id'] not in HOUSE: return ''
    return (f'<a class="cx-house" href="{STORE("website-house")}" data-app-link="concerto://house/{e(v["id"])}" target="_blank" rel="noopener">'
            f'<span class="cx-house-ic">{icon("pin", 20)}</span><span class="cx-house-copy"><b>House Map</b>'
            f'<small>Every food stand, bar, restroom, and entrance at {e(v["name"])}, by section, from the venue’s own maps. Open it in the Concerto app.</small></span>'
            f'<span class="cx-house-go" aria-hidden="true">›</span></a>')

def upcoming_shell(v):
    """Filled by js/public-v6.js from the same Ticketmaster feed the app uses. Hidden until it has shows."""
    return (f'<section class="cx-sec c-upcoming" id="upcoming" data-venue-upcoming hidden aria-labelledby="up-h"><div class="cx-wrap">'
            f'<div class="cx-sec-head"><h2 class="cx-h2" id="up-h">Upcoming shows at {e(v["name"])}</h2></div><ol class="c-up-list"></ol>'
            f'<p class="cx-note">Save a date in Concerto to bring its venue essentials, nearby places and suggested evening together in Your Night.</p></div></section>')

BAG_FOCUS = json.loads((ROOT / 'data/bag_focus.json').read_text()) if (ROOT / 'data/bag_focus.json').exists() else {}

def can_bring(v):
    """The questions people search before a show here, answered first. Only for venues in data/bag_focus.json."""
    f = BAG_FOCUS.get(v['id']) or {}
    if not f.get('faq'): return ''
    rows = ''.join(f'<div class="cx-faq-row"><h3>{e(q)}</h3><p>{e(a)}</p></div>' for q, a in f['faq'])
    rows = rows.replace('<h3>', '<h4>').replace('</h3>', '</h4>')
    return (f'<details class="cx-faq cx-faq-in" id="can-i-bring"><summary><span>Common Questions</span>{icon("chev", 16)}</summary>{rows}'
            f'<p class="cx-note">From {e(v["name"])}’s official guidance, checked {pretty_date(f["checked"])}.</p></details>')

STAY22_AID = 'concertollc'

# ---------- Venue page ----------
# One page shape, in the order of a night: the place, four things you can do, the bag rule
# (what most people came for), then Before You Go, Getting There, Eat Nearby, Inside, shows,
# hotels, and the questions people ask. Sections are grouped lists, each row showing its
# answer before it is opened.
VENUE_KIND = {'arena': 'Arena', 'stadium': 'Stadium', 'club': 'Club', 'theater': 'Theater', 'amphitheater': 'Amphitheater', 'festival': 'Festival grounds'}
VENUE_GROUPS = [('before', 'Before You Go', ('bagPolicy', 'gates', 'ticketPickup', 'accessibility')),
                ('getting', 'Getting There', ('parking', 'rideshare')),
                ('inside', 'Inside', ('concessions', 'reEntry'))]
VP_TITLE = {'bagPolicy': 'Bag Policy', 'gates': 'Entrances And Doors', 'ticketPickup': 'Tickets And Will Call', 'accessibility': 'Accessibility',
            'parking': 'Parking', 'rideshare': 'Rideshare', 'concessions': 'Food And Drink', 'reEntry': 'Re-entry'}
_DIM = re.compile(r'(\d+(?:\.\d+)?)\s*(?:"|”|″|in\b\.?|inch(?:es)?)?\s*[x×X]\s*(\d+(?:\.\d+)?)\s*(?:"|”|″|in\b\.?|inch(?:es)?)?(?:\s*[x×X]\s*(\d+(?:\.\d+)?))?\s*("|”|″|in\b|inch(?:es)?|cm\b|centimet)?', re.I)

def _sec_text(x):
    return ' '.join(((x or {}).get('summary') or (x or {}).get('note') or (x or {}).get('body') or '').split())

def stay_url(v):
    """Hotels around a venue, through Stay22 (it searches Booking.com, Expedia, Hotels.com and Vrbo).
    By name, not by map point: with a point, Booking.com titles the search after whatever it finds
    nearest (a Starbucks, for Madison Square Garden). A venue it does not know falls back to the
    neighborhood or city, which is still right."""
    from urllib.parse import urlencode
    return 'https://www.stay22.com/allez/roam?' + urlencode({
        'aid': STAY22_AID, 'address': ', '.join(x for x in (v['name'], v.get('city'), v.get('state'), v.get('country')) if x),
        'campaign': 'venue_' + re.sub(r'[^a-z0-9]+', '_', v['id'].lower()).strip('_')})

def stay_link(v):
    if not v.get('city'): return ''
    return ('<section class="vp-sec vp-stay" id="stay"><div class="vp-stay-t"><div class="vp-stay-h"><h2>Staying The Night?</h2>'
            '<details class="vp-info"><summary aria-label="About this link">i</summary><p>Partner link. Concerto may earn a commission if you book, at no extra cost to you.</p></details></div>'
            f'<p>Compare hotel prices around {e(v["name"])}.</p></div>'
            f'<a class="vp-stay-go" href="{e(stay_url(v))}" target="_blank" rel="sponsored nofollow noopener" data-stay="{e(v["id"])}">See Hotels</a></section>')

def _bag_dims(t):
    """The largest size the bag text states, as '12 × 6 × 12 in', or None."""
    best = None
    for m in _DIM.finditer(t or ''):
        vol = 1.0
        for n in m.groups()[:3]:
            if n: vol *= float(n)
        if not best or vol > best[0]: best = (vol, m)
    if not best: return None
    m = best[1]
    unit_txt = (m.group(4) or '') + t[m.start():m.end()]
    unit = ' cm' if re.search(r'cm|centimet', unit_txt, re.I) else (' in' if re.search(r'"|”|″|\bin\b|inch', unit_txt, re.I) else '')
    return '&nbsp;×&nbsp;'.join(e(n) for n in m.groups()[:3] if n) + unit

def vp_card(v, info, key):
    """One topic, fully readable: every card has the same weight, and anything you can do about
    it (directions, a ride) sits inside the card it belongs to."""
    x = info.get(key) or {}
    t = _sec_text(x)
    if not t: return ''
    anchor = next(a for k, l, a in SECTIONS if k == key)
    lists = ''
    if x.get('allowed') or x.get('prohibited'):
        bag = key == 'bagPolicy'
        col = lambda h, items, cls: (f'<div><h4>{h}</h4><ul class="{cls}">' + ''.join(f'<li>{e(a)}</li>' for a in items) + '</ul></div>') if items else '<div></div>'
        ya, na = ('Bring', 'Leave At Home') if bag else ('Allowed', 'Not Allowed')
        a_, b_ = x.get('allowed') or [], x.get('prohibited') or []
        # A long list shows its first three; the rest is one tap away and still on the page.
        cut = 3 if max(len(a_), len(b_)) > 4 else 99
        lists = '<div class="vp-yn">' + col(ya, a_[:cut], 'vp-yes') + col(na, b_[:cut], 'vp-no') + '</div>'
        if len(a_) > cut or len(b_) > cut:
            lists += (f'<details class="vp-all"><summary>See The Full List</summary><div class="vp-yn">' + col(ya, a_[cut:], 'vp-yes') + col(na, b_[cut:], 'vp-no') + '</div></details>')
    tools = ''
    lat, lng = v.get('lat'), v.get('lng')
    if lat is not None and lng is not None:
        from urllib.parse import quote
        if key == 'parking':
            g = f'https://www.google.com/maps/dir/?api=1&destination={lat},{lng}'
            a = f'https://maps.apple.com/?daddr={lat},{lng}&q={quote(v["name"])}'
            tools = f'<div class="vp-tools"><a href="{e(g)}" data-apple-maps="{e(a)}" target="_blank" rel="noopener">Get Directions</a></div>'
        elif key == 'rideshare':
            uber = f'https://m.uber.com/ul/?action=setPickup&pickup=my_location&dropoff[latitude]={lat}&dropoff[longitude]={lng}&dropoff[nickname]={quote(v["name"])}'
            lyft = f'https://ride.lyft.com/ridetype?id=lyft&destination[latitude]={lat}&destination[longitude]={lng}'
            tools = f'<div class="vp-tools"><a href="{e(uber)}" target="_blank" rel="noopener">Open Uber</a><a href="{e(lyft)}" target="_blank" rel="noopener">Open Lyft</a></div>'
    # Only a section whose text was found on the venue's own page says Checked. The rest say when they were last reviewed.
    confirmed = x.get('verificationStatus') == 'official_source_confirmed'
    src = [(f'Checked {pretty_date(x["verified"])}.' if confirmed else f'Last reviewed {pretty_date(x["verified"])}. Confirm with the venue.') if x.get('verified') else 'Not yet verified.']
    if x.get('officialLink'): src.append(f'<a href="{e(x["officialLink"])}" target="_blank" rel="noopener">Official source</a>')
    return (f'<article class="vp-card cx-card" id="{anchor}" data-section="{key}"><header><span class="vp-ri">{icon(SECTION_ICON.get(key, "info"), 19)}</span><h3>{VP_TITLE[key]}</h3></header>'
            f'<div class="cx-card-b"><p>{e(t)}</p>{lists}{tools}<p class="vp-src">{" ".join(src)}</p></div></article>')

def vp_glance(v, info):
    """The short answers, side by side, each one leading to its full card."""
    tiles = ''
    for g in venue_glance(info):
        val = nb_dims(g['value'])
        if g['key'] == 'bag':
            raw = _sec_text(info.get('bagPolicy')) or ''
            first = re.split(r'(?<=[.!?])\s', raw)[0]
            val = e(first) if first and len(first) <= 100 else 'View Full Policy'
        tiles += f'<a class="vp-tile" href="#{e(g["anchor"])}"><span>{e(g["label"])}</span><b>{val}</b></a>'
    return f'<section class="vp-glance" id="glance" aria-label="At a glance">{tiles}</section>' if tiles else ''

# Places nobody plans a night around: chains, coffee, convenience stores, supermarkets.
_CHAIN = re.compile(r"starbucks|mcdonald|subway|7-eleven|burger king|wendy'?s|taco bell|\bkfc\b|domino'?s|pizza hut|dunkin|chipotle|panda express|jack in the box|raising cane|shake shack|in-n-out|whataburger|culver'?s|popeyes|little caesars|wingstop|sizzler|denny'?s|\bihop\b|chick-fil-a|panera|jersey mike|jimmy john|five guys|arby'?s|sonic drive|carl'?s jr|del taco|el pollo loco|papa john|tim hortons|pret a manger|costa coffee|greggs|smoothie king|jamba|vons|walmart|\btarget\b|\bcvs\b|walgreens|whole foods|trader joe|member lounge|club lounge", re.I)
_NOT_FOOD = {'convenience_store', 'gas_station', 'grocery_store', 'supermarket', 'pharmacy', 'drugstore', 'liquor_store', 'food_store', 'hotel', 'lodging', 'atm', 'bank', 'parking', 'stadium', 'arena', 'event_venue'}
_FOOD_KIND = (('seafood_restaurant', 'Seafood'), ('mexican_restaurant', 'Mexican'), ('taco_restaurant', 'Tacos'), ('sushi_restaurant', 'Sushi'), ('ramen_restaurant', 'Ramen'),
              ('japanese_restaurant', 'Japanese'), ('pizza_restaurant', 'Pizza'), ('italian_restaurant', 'Italian'), ('barbecue_restaurant', 'Barbecue'), ('steak_house', 'Steakhouse'),
              ('indian_restaurant', 'Indian'), ('thai_restaurant', 'Thai'), ('chinese_restaurant', 'Chinese'), ('korean_restaurant', 'Korean'), ('vietnamese_restaurant', 'Vietnamese'),
              ('mediterranean_restaurant', 'Mediterranean'), ('greek_restaurant', 'Greek'), ('french_restaurant', 'French'), ('spanish_restaurant', 'Spanish'),
              ('vegan_restaurant', 'Vegan'), ('vegetarian_restaurant', 'Vegetarian'), ('hamburger_restaurant', 'Burgers'), ('chicken_restaurant', 'Chicken'),
              ('brunch_restaurant', 'Brunch'), ('breakfast_restaurant', 'Breakfast'), ('gastropub', 'Gastropub'), ('bar_and_grill', 'Bar And Grill'), ('sports_bar', 'Sports Bar'),
              ('cocktail_bar', 'Cocktails'), ('wine_bar', 'Wine Bar'), ('pub', 'Pub'), ('brewery', 'Brewery'), ('american_restaurant', 'American'), ('bar', 'Bar'),
              ('bakery', 'Bakery'), ('cafe', 'Cafe'), ('restaurant', 'Restaurant'))
TOP_PICKS = {x['slug']: x for x in json.loads((ROOT / 'data/top_picks.json').read_text())} if (ROOT / 'data/top_picks.json').exists() else {}

def vp_eat(v):
    """Where to eat before the show: Concerto's own picks where we have them, then the closest
    real restaurants from the venue's nearby file. Built into the page, so it is there at once."""
    f = ROOT / 'data/nearby' / f'{v["id"]}.json'
    items = []
    if f.exists():
        try: tab = ((json.loads(f.read_text()).get('tabs') or {}).get('restaurants') or {}).get('items') or []
        except Exception: tab = []
        seen = set()
        for i in tab:
            name = (i.get('name') or '').strip()
            types = set(i.get('types') or [])
            try: mi = float(i.get('distance_mi'))
            except (TypeError, ValueError): continue
            if not name or name.lower() in seen or _CHAIN.search(name) or types & _NOT_FOOD or mi > 1.5 or i.get('lat') is None: continue
            seen.add(name.lower())
            kind = next((l for k, l in _FOOD_KIND if k in types), 'Restaurant')
            price = '$' * int(i['price']) if str(i.get('price') or '').isdigit() and 0 < int(i['price']) < 5 else ''
            from urllib.parse import quote
            url = ('https://www.google.com/maps/search/?api=1&query=' + quote(name + ' ' + (i.get('address') or ''))
                   + (f'&query_place_id={quote(i["place_id"])}' if i.get('place_id') else ''))
            mins = max(1, round(mi * 20))
            walk = f'{mins} min walk' if mins <= 20 else dist_label(mi, v.get('country'))
            items.append((mi, name, ' · '.join(x for x in (kind, price) if x), walk, url))
        items.sort()
    picks = (TOP_PICKS.get(v['id']) or {}).get('items') or []
    if len(items) < 2 and not picks: return ''
    out = '<section class="vp-sec" id="eat"><h2>Eat Nearby</h2>'
    if picks:
        from urllib.parse import quote
        cards = ''.join(f'<a class="vp-pick" href="https://www.google.com/maps/search/?api=1&query={quote(p["name"] + " " + (p.get("address") or ""))}" target="_blank" rel="noopener">'
                        + (f'<img src="/{e(p["photo"])}" alt="" loading="lazy" width="232" height="150">' if p.get('photo') and (ROOT / p['photo']).exists() else '<span class="vp-pick-ph"></span>')
                        + f'<b>{e(p["name"])}</b><span>{e(p.get("notes") or "")}</span></a>' for p in picks[:6])
        out += f'<p class="vp-sub">Places we would send a friend before a show at {e(v["name"])}.</p><div class="vp-picks">{cards}</div>'
        if items: out += '<h3 class="vp-h3">Closest To The Doors</h3>'
    if items:
        rows = ''.join(f'<a class="vp-place" href="{e(u)}" target="_blank" rel="noopener"><span class="vp-rt"><b>{e(n)}</b><span>{e(k)}</span></span><em>{e(w)}</em></a>' for mi, n, k, w, u in items[:4])
        more = '<a class="vp-more" href="#around" data-jump-if="around" hidden>See More Places Nearby</a>' if len(items) > 4 else ''
        out += f'<div class="vp-list">{rows}{more}</div><p class="vp-fine">Walking times are estimates.</p>'
    return out + '</section>'

def vp_questions(v, info):
    """The questions people type into a search before a show, answered only from checked facts."""
    name = v['name']
    qs = [(q, a) for q, a in ((BAG_FOCUS.get(v['id']) or {}).get('faq') or [])]
    asked = ' '.join(q.lower() for q, _ in qs)
    g = {x['key']: x['value'] for x in venue_glance(info)}
    dot = lambda t: t if t.endswith(('.', '!', '?')) else t + '.'
    if g.get('clear') and 'clear' not in asked: qs.append((f'Do I need a clear bag at {name}?', dot(g['clear'])))
    if g.get('bag') and not qs and not g.get('clear'): qs.append((f'What is the bag policy at {name}?', dot(g['bag'])))
    if g.get('reentry') and 're-entry' not in asked and 'come back' not in asked: qs.append((f'Can I leave and come back in at {name}?', dot(g['reentry'])))
    if g.get('doors') and 'doors' not in asked: qs.append((f'What time do doors open at {name}?', dot(g['doors'])))
    if g.get('bagcheck'): qs.append((f'Is there a bag check at {name}?', dot(g['bagcheck'])))
    if not qs: return ''
    rows = ''.join(f'<details class="vp-row vp-q"><summary><span class="vp-rt"><h3>{e(q)}</h3></span><span class="vp-chev">{icon("chev", 16)}</span></summary><div class="cx-card-b"><p>{e(a)}</p></div></details>' for q, a in qs)
    # Venues with hand-written bag questions already carry them as structured data in the page
    # head; for every other venue the same questions shown here are described once, here.
    ld = ''
    if not (BAG_FOCUS.get(v['id']) or {}).get('faq'):
        ld = '<script type="application/ld+json">' + json.dumps({'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in qs]}, ensure_ascii=False).replace('</', '<\\/') + '</script>'
    return f'<section class="vp-sec" id="questions"><h2>Questions</h2><div class="vp-list">{rows}</div>{ld}</section>'

def venue_page(v):
    """THE page for a venue: its name, a row that jumps to any part, the short answers side by
    side, then every topic as a readable card in the order of a night, shows, food, hotels,
    and the questions people ask."""
    info = INFO.get(v['id']) or {}
    name = v['name']
    lat, lng = v.get('lat'), v.get('lng')
    local = dict(PHOTOS).get(v['id'])
    fb = f' data-fallback-src="/img/cityguides/{v["id"]}/{local}.webp"' if local else ''
    photo = f'<div class="c-venue-photo vp-photo" data-vphoto data-vname="{e(name)}" data-vcity="{e(v.get("city"))}" data-vlat="{e(lat)}" data-vlng="{e(lng)}"{fb}></div>'
    kind = VENUE_KIND.get(v.get('type'), 'Venue')
    dates = sorted(x.get('verified') for x in info.values() if isinstance(x, dict) and x.get('verified'))
    checked = f' Last updated {pretty_date(dates[-1])}. Each section shows when it was checked.' if dates else ''
    hero = (f'<header class="vp-hero">{photo}<div class="vp-hero-in"><nav class="vp-crumbs" aria-label="Breadcrumb"><a href="/venues">Venues</a><span>/</span>{area_crumb(v)}</nav>'
            f'<h1>{e(name)}</h1><p class="vp-where">{kind} in {e(place(v))}</p></div>'
            f'<div class="tonight cx-tonight" hidden data-venue-tonight data-name="{e(name)}" data-country="{e(ISO.get(v.get("country"), v.get("country") or ""))}" data-lat="{e(lat)}" data-lng="{e(lng)}"></div></header>')
    eat = vp_eat(v)
    groups = []
    for gid, title, keys in VENUE_GROUPS:
        cards = ''.join(vp_card(v, info, k) for k in keys)
        extra = house_card(v) if gid == 'inside' else ''
        if cards or extra:
            groups.append((gid, title, f'<section class="vp-sec" id="{gid}"><h2>{title}</h2>' + (f'<div class="vp-cards">{cards}</div>' if cards else '') + extra + '</section>'))
    body = ''.join(g[2] for g in groups)
    near = nearby_venues(v)
    near_html = ''.join(f'<a class="cx-tile" href="/venue/{x["id"]}"><span class="cx-tile-ic">{icon("pin", 18)}</span><span><b>{e(x["name"])}</b>'
                        f'<small>{e(x.get("city"))} · {dist_label(d, v.get("country"))}</small></span></a>' for d, x in near)
    questions = vp_questions(v, info)
    jump = (''.join(f'<a href="#{gid}">{e(title)}</a>' for gid, title, _ in groups)
            + '<a href="#upcoming" data-jump-if="upcoming" hidden>Shows</a>'
            + ('<a href="#eat">Eat Nearby</a>' if eat else '<a href="#around" data-jump-if="around" hidden>Eat Nearby</a>')
            + ('<a href="#stay">Hotels</a>' if v.get('city') else '')
            + ('<a href="#questions">Questions</a>' if questions else '')
            + ('<a href="#venues">Nearby Venues</a>' if near else ''))
    jumpbar = f'<div class="cx-jumpbar vp-jumpbar"><nav class="vp-jump" aria-label="On this page">{jump}</nav></div>'
    # Plain words for what is on the page: they are also the words people search for.
    have = [w for k, w in (('bagPolicy', 'bag policy'), ('parking', 'parking'), ('gates', 'entry'), ('rideshare', 'rideshare')) if _sec_text(info.get(k))]
    if eat: have.append('food nearby')
    topics = (', '.join(have[:-1]) + ' and ' + have[-1]) if len(have) > 1 else (have[0] if have else 'venue guide')
    intro = f'<p class="vp-intro">{e(name)} {topics}.{checked}</p>'
    return ('<main id="main-content" class="c-page cx vp">'
            + hero + jumpbar
            + '<div class="vp-wrap">' + intro + vp_glance(v, info)
            + f'<section class="vp-sec" id="plan-your-night"><div class="c-venue-plan"><p class="c-eyebrow">Your Night · Free</p><h2>Plan Your Night</h2><p>Have a concert in mind? Save your show in Concerto to bring dining, getting there, the venue essentials, the music and your journey home into a personal plan.</p><div class="c-actions"><a class="c-btn c-btn-navy" href="/your-night">Explore Your Night</a><a class="c-link" href="/download">Get Concerto</a></div></div></section>'
            + body + upcoming_shell(v).replace('class="cx-sec c-upcoming"', 'class="vp-sec c-upcoming"').replace('<div class="cx-wrap">', '<div>', 1)
            + eat + stay_link(v) + questions + '</div>'
            + f'<section class="cx-sec" id="around" data-nearby="{e(v["id"])}" data-name="{e(name)}" hidden><div class="cx-wrap"><div class="cx-sec-head"><h2 class="cx-h2">Beyond The Venue</h2></div><div class="cx-rows"></div><p class="cx-attr">Google Maps</p></div></section>'
            + (f'<section class="cx-sec" id="venues"><div class="cx-wrap"><div class="cx-sec-head"><h2 class="cx-h2">Nearby Venues</h2></div><div class="cx-tiles">{near_html}</div></div></section>' if near else '')
            + f'<section class="cx-sec cx-sec-tight"><div class="cx-wrap"><p class="cx-cta-line"><b>Own a restaurant or hotel near {e(name)}?</b> Reach concert fans planning their night here. <a href="/partners/restaurants">For restaurants</a> · <a href="/partners/hotels">For hotels</a></p></div></section>'
            + close('Make It Your Night.', 'website-venue', f'Save your show at {name} in Concerto for a personal evening plan, venue guidance and concert-day essentials. Free on iPhone and Android.')
            + '</main>')

RULES = (('bagPolicy', 'Bags'), ('gates', 'Entry'), ('reEntry', 'Re-entry'), ('parking', 'Parking'), ('rideshare', 'Rideshare'))

def _rule_line(sec):
    """One short line from a confirmed guide section; None when the venue has not published it."""
    if not sec: return None
    # Newer guides use "summary"; the original 346 keep the text in "body" or "note".
    t = ' '.join((sec.get('summary') or sec.get('body') or sec.get('note') or '').split())
    # A line saying the venue has not published this is not a rule, whatever the status says.
    if t and re.search(r"(may |can )?var(y|ies) (by|for each|from) (event|show)|event-specific|does not publish one universal", t, re.I) and not re.search(r"\d", t):
        return 'Varies by event. Check your event details before you go'
    if not t or re.search(r"not (explicitly |specifically )?(detailed|confirmed|stated|published|specified|listed)|does not (state|specify|publish)|check the (event|show) listing", t, re.I): return None
    t = re.split(r'(?<=[.!?])\s', t)[0].rstrip('.') if t else ''
    if len(t) > 150: return None  # too long for one line: the full guide covers it
    return t or None

def _bag_answer(sec):
    """The one-line bag answer at the top of a venue page: the first sentence that states a size,
    else the first sentence. None when the venue has not published a rule (generic lead instead)."""
    first = _rule_line(sec)
    if not first: return None
    t = ' '.join((sec.get('summary') or sec.get('body') or sec.get('note') or '').split())
    for x in re.split(r'(?<=[.!?])\s', t)[:3]:
        x = x.rstrip('.')
        if re.search(r'\d', x) and len(x) <= 150: return x
    return first

def city_html(city):
    """Keep each part of a city name together; allow a break only after "/" or ", ". No widows."""
    parts = re.split(r'(/|, )', city)
    return ''.join((e(x) + '<wbr>') if x in ('/', ', ') else e(x).replace(' ', '\u00a0') for x in parts)

def jingle_ball_data():
    """The one file both the website and the app read: lineup, rules, tickets, partner per city."""
    from urllib.parse import quote
    d = json.loads((ROOT / 'data' / 'jingle-ball-2026.json').read_text())
    vname = {v['id']: v['name'] for v in VENUES}
    for c in d['cities']:
        info = INFO.get(c['venue'], {})
        c['venueName'] = vname.get(c['venue'], c['venue'])
        vv = next((v for v in VENUES if v['id'] == c['venue']), {})
        c['lat'], c['lng'] = vv.get('lat'), vv.get('lng')
        if c['lat'] is not None:
            c['uber'] = (f"https://m.uber.com/ul/?action=setPickup&pickup=my_location&dropoff[latitude]={c['lat']}"
                         f"&dropoff[longitude]={c['lng']}&dropoff[nickname]={quote(c['venueName'])}")
            c['lyft'] = f"https://ride.lyft.com/ridetype?id=lyft&destination[latitude]={c['lat']}&destination[longitude]={c['lng']}"
        # Verified per-city lines win; otherwise fall back to the venue's guide.
        lines = c.get('ruleLines') or {}
        c['rules'] = [{'label': lab, 'text': lines[lab] if lab in lines else _rule_line(info.get(key))} for key, lab in RULES]
        c['tickets'] = c.get('tickets') or f"https://www.ticketmaster.com/search?q={quote('Jingle Ball ' + c['venueName'])}"
        c['dateISO'] = '2026-12-' + {'dallas':'01','los-angeles':'04','chicago':'07','detroit':'08','new-york':'11','boston':'13','washington-dc':'14','philadelphia':'15','nashville':'17'}[c['anchor']]
        hour, minute = {'dallas':(19,30),'los-angeles':(19,30),'chicago':(19,0),'detroit':(19,30),'new-york':(19,0),'boston':(18,0),'washington-dc':(19,30),'philadelphia':(19,30),'nashville':(19,30)}[c['anchor']]
        offset = '-08:00' if c['anchor'] == 'los-angeles' else '-06:00' if c['anchor'] in ('dallas','chicago','nashville') else '-05:00'
        c['dateTime'] = c['dateISO'] + f'T{hour:02}:{minute:02}:00' + offset
        c['timezone'] = 'America/Los_Angeles' if c['anchor'] == 'los-angeles' else 'America/Chicago' if offset == '-06:00' else 'America/New_York'
        c['localTime'] = f'{hour:02}:{minute:02}:00'
        c['directions'] = 'https://www.google.com/maps/search/?api=1&query=' + quote(c['venueName'] + ' ' + c['city'])
        c['rules'] += [{'label': lab, 'text': _rule_line(info.get(key))} for key, lab in [('accessibility','Accessibility'),('ticketPickup','Ticket pickup')]]
        c['setTimes'] = c.get('setTimes') or None
        c['partner'] = c.get('partner') or None
    (ROOT / 'data' / 'jingle-ball-2026-hub.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n')
    return d

def jb_countdown():
    """Hero countdown: "62 days until Jingle Ball", a live clock to the showtime, following the
    next show or the city the fan picks. The page script keeps it live."""
    import datetime as _dt, json as _json
    months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    tz = {'ET': 5, 'CT': 6, 'MT': 7, 'PT': 8}  # December offsets from UTC (standard time)
    items = []
    for c in jingle_ball_data()['cities']:
        m = re.search(r'([A-Z][a-z]{2}) (\d{1,2})', c['date']); t = re.search(r'(\d{1,2}):(\d{2}) (AM|PM) ([A-Z]T)', c['time'])
        if not (m and t): continue
        h = int(t.group(1)) % 12 + (12 if t.group(3) == 'PM' else 0)
        start = _dt.datetime(2026, months.index(m.group(1)) + 1, int(m.group(2)), h, int(t.group(2))) + _dt.timedelta(hours=tz.get(t.group(4), 6))
        items.append({'a': c['anchor'], 'city': c['city'], 'date': c['date'], 'venue': c['venueName'], 't': start.strftime('%Y-%m-%dT%H:%M:00Z')})
    now = _dt.datetime.utcnow()
    nxt = next((x for x in items if _dt.datetime.strptime(x['t'], '%Y-%m-%dT%H:%M:00Z') > now), None)
    if not nxt: return '<div class="c-jb-count"><strong>That\u2019s a wrap on Jingle Ball 2026.</strong></div>'
    days = max(0, (_dt.datetime.strptime(nxt['t'], '%Y-%m-%dT%H:%M:00Z').date() - now.date()).days)
    lead = 'opens the tour' if nxt['a'] == items[0]['a'] else 'is next'
    data = e(_json.dumps(items, separators=(',', ':')))
    return (f'<div class="c-jb-count" data-cities="{data}" aria-live="polite">'
            f'<div class="c-jb-count-big"><b data-days>{days}</b><span><i data-unit>{"day" if days == 1 else "days"}</i> until<br>Jingle Ball</span></div>'
            f'<div class="c-jb-clock"><span><b data-h>00</b>hrs</span><span><b data-m>00</b>min</span><span><b data-s>00</b>sec</span></div>'
            f'<p class="c-jb-count-city"><strong data-city>{city_html(nxt["city"])}</strong> <span data-line>{lead} \u00b7 {e(nxt["date"])} \u00b7 {e(nxt["venue"])}</span></p>'
            f'<a class="c-jb-count-go" href="#{nxt["a"]}" data-go>See this night \u2192</a></div>')

def jingle_ball_hub():
    """Jingle Ball is nine different nights. Each city gets a ticket-style card with what that night needs."""
    from urllib.parse import quote
    d = jingle_ball_data()
    def card(c):
        acts = ''.join(f'<li><a href="https://music.apple.com/us/search?term={quote(a)}" target="_blank" rel="noopener" data-music-q="{e(a)}">{e(a)}<span>Listen ↗</span></a></li>' for a in c['lineup'])
        rules = ''.join(f'<li><b>{e(r["label"])}</b><span>{e(r["text"]) if r["text"] else "Not published by the venue"}</span></li>' for r in c['rules'])
        partner = (f'<div class="c-jb-partner"><span>Before the show \u00b7 Concerto Partner</span><a href="{e(c["partner"].get("url",""))}" target="_blank" rel="noopener">{e(c["partner"]["name"])}</a>'
                   + (f'<p>{e(c["partner"].get("offer",""))}</p>' if c["partner"].get("offer") else '') + '</div>') if c.get('partner') else ''
        sets = (e(c['setTimes']) + '. ') if c.get('setTimes') else ''
        return (f'<article class="c-jb-card" role="tabpanel" aria-labelledby="tab-{c["anchor"]}" id="{c["anchor"]}">'
                f'<div class="c-jb-stub"><p class="c-jb-when">{e(c["date"])}<br>{e(c["time"])}</p><h3>{city_html(c["city"])}</h3><p class="c-jb-show">{e(c["show"])}</p></div>'
                f'<div class="c-jb-body"><p class="c-jb-label">Lineup</p><ul class="c-jb-acts">{acts}</ul>'
                f'<p class="c-jb-sets">{sets}Lineup order is not performance order.</p>'
                f'<div class="c-jb-info-grid"><div><p class="c-jb-label">Setlists &amp; stage times</p><h4>A different set for every night.</h4><p>Jingle Ball performances can differ from an artist’s own tour. Set times are usually shared by the station close to show day. The listed time is showtime.</p></div><div><p class="c-jb-label">Plan your night</p><h4>Make room for the whole evening.</h4><p>Save your show in Concerto, then plan dinner, travel and your stay with Concerto+.</p>{app_link("tour", "jingle-ball-2026-tour", "Open your concert companion", "c-link")}</div></div>' 
                f'<p class="c-jb-label">At {e(c["venueName"])}</p><ul class="c-jb-rules">{rules}</ul>'
                f'{partner}'
                f'<div class="c-jb-actions"><a class="c-jb-tix" href="{e(c["tickets"])}" target="_blank" rel="noopener nofollow">Get tickets</a>'
                + (f'<a class="c-jb-ride" href="{e(c["uber"])}" target="_blank" rel="noopener nofollow">Uber</a><a class="c-jb-ride" href="{e(c["lyft"])}" target="_blank" rel="noopener nofollow">Lyft</a>' if c.get('uber') else '') +
                f'<a class="c-jb-ride" href="{e(c["directions"])}" target="_blank" rel="noopener">Directions ↗</a><a class="c-jb-venue" href="/venue/{c["venue"]}">Full venue guide \u2192</a></div>'
                f'<p class="c-jb-gives">Benefits {e(c["benefits"])}</p></div></article>')
    tabs = ''.join(f'<button type="button" class="c-jb-chip" id="tab-{c["anchor"]}" role="tab" data-city="{c["anchor"]}" aria-controls="{c["anchor"]}">{e(c["city"])}</button>' for c in d['cities'])
    return ('<section class="c-section c-jb c-jb-glass" data-reveal><div class="c-snow" aria-hidden="true"><i></i><i></i></div><div class="c-wrap c-narrow">'
            + eyebrow('\u2726 Nine cities, nine nights') + '<h2 class="c-h2 c-h2-sm">Every Jingle Ball,<br>in one place.</h2>'
            + '<p class="c-body">Pick your city for the lineup, the arena\u2019s rules for the night, your tickets and your ride.</p>'
            + f'<div class="c-jb-chips" role="tablist" aria-label="Choose a city">{tabs}</div>'
            + '<div class="c-jb-grid">' + ''.join(card(c) for c in d['cities']) + '</div>'
            + f'<p class="c-source">Lineups from {e(d["source"])}, {e(d["sourceDate"])}. Venue rules checked against each arena\u2019s own guest guide on September 30, 2026. {e(d["onSale"])}</p>'
            + f'<div class="c-jb-info-grid c-jb-extras"><div><p class="c-jb-label">Tickets</p><h3>Know your on-sale.</h3><p>{e(d["onSale"])}</p><a class="c-link" href="https://www.iheart.com/jingle-ball/" target="_blank" rel="noopener">Official event updates ↗</a></div><div><p class="c-jb-label">Watch from home</p><h3>The holiday special.</h3><p>{e(d["broadcast"])}</p><p>Broadcast date and time have not been announced here.</p></div></div><details class="c-jb-faq"><summary>Does every city have the same lineup?</summary><p>No. Choose your city above before buying tickets or planning your night.</p></details><details class="c-jb-faq"><summary>Are doors and artist set times the same as showtime?</summary><p>No. Showtime is the event start. Check the event listing for doors, and do not assume the lineup is listed in performance order.</p></details></div></section>' )


def jingle_ball_page(t):
    return ('<main id="main-content" class="c-page c-jb-page"><section class="c-jb-hero"><div class="c-wrap"><nav class="c-crumbs" aria-label="Breadcrumb"><a href="/tours">Tours</a><span>/</span>Jingle Ball 2026</nav><div class="c-jb-hero-grid"><div>' + eyebrow('December 1–17, 2026 · iHeartRadio Jingle Ball') + '<h1>Nine nights.<br>One holiday<br><em>soundtrack.</em></h1><p class="c-lead">Your Jingle Ball 2026 companion. Find your city, meet the lineup and plan everything around the show.</p><div class="c-actions"><a class="c-btn c-btn-navy" href="#jingle-cities">Find your night</a>' + app_link('tour',t['tourId'],'Save in Concerto','c-btn c-btn-line') + '</div></div><figure>' + jb_countdown() + '</figure></div><div class="c-jb-statbar"><span><b>9</b> cities</span><span><b>Dec 1–17</b> holiday concert season</span><span><b>Your city.</b> Your lineup.</span></div></div></section><div id="jingle-cities">' + jingle_ball_hub() + '</div>' + close('Make a night of Jingle Ball.','website-tour') + '</main>')

def jb_lineups():
    """Jingle Ball has no setlist; its lineups sit where the setlist would, in the same style."""
    d = jingle_ball_data()
    parts = []
    for c in d['cities']:
        acts = ''.join(f'<li>{e(a)}</li>' for a in c['lineup'])
        parts.append(f'<div class="c-lineup" id="{c["anchor"]}"><h3 class="c-lineup-city">{city_html(c["city"])}</h3>'
                     f'<p class="c-source">{e(c["date"])} \u00b7 {e(c["time"])} \u00b7 <a class="c-link" href="/venue/{c["venue"]}">{e(c["venueName"])} guide</a></p>'
                     f'<div class="c-songs"><ol class="song-list">{acts}</ol></div></div>')
    return (f'<section class="c-section c-white"><div class="c-wrap c-narrow">{eyebrow("Lineups")}'
            f'<h2 class="c-h2 c-h2-sm">Nine cities,<br>nine lineups.</h2>'
            f'<p class="c-source">From {e(d["source"])}, {e(d["sourceDate"])}. Lineup order is not performance order.</p>'
            + ''.join(parts) + '</div></section>')

HOLIDAY_TOURS = {}  # seasonal headers: none active

def listen_link(t, s, cls='c-btn c-btn-line'):
    """Listen before the show: the official Apple Music set list playlist when the setlist names
    one, otherwise an Apple Music search for it."""
    from urllib.parse import quote
    m = re.search(r'https://music\.apple\.com/\S+', (s or {}).get('note') or '')
    if m: return f'<a class="{cls}" href="{e(m.group(0).rstrip(".,)"))}" target="_blank" rel="noopener">Listen on Apple Music</a>'
    if (s or {}).get('songs'):
        q = quote(f"{t['artist']} {t['tourName']} set list")
        return f'<a class="{cls}" href="https://music.apple.com/us/search?term={q}" target="_blank" rel="noopener">Find it on Apple Music</a>'
    return ''

def related_tours(t, n=6):
    """Six other tours with setlists, different on every page: same artist first letter neighbours
    would cluster, so pick a stable spread from the full list."""
    import hashlib
    pool = [x for x in TOURS if x['tourId'] in LIVE and x['tourId'] != t['tourId']]
    if len(pool) <= n: return pool
    start = int(hashlib.md5(t['tourId'].encode()).hexdigest(), 16) % len(pool)
    step = max(1, len(pool) // n)
    return [pool[(start + i * step) % len(pool)] for i in range(n)]

def show_info(tour_id):
    """Tours that aren't concerts (data/shows.json): no setlist, the cast sits where it would be."""
    try: return json.loads((ROOT / 'data' / 'shows.json').read_text()).get(tour_id)
    except Exception: return None

def tour_dates_shell(t):
    sh = show_info(t['tourId'])
    # A show is listed on Ticketmaster under its own name and outside the Music category,
    # so its dates are searched by that name, in every category, matching the start of the billing.
    extra = (f' data-tour-keyword="{e(sh.get("searchTerm") or t["artist"])}" data-tour-match="prefix"' + (' data-tour-any' if sh.get('anyCategory') else '')) if sh else ''
    site = (f'<a href="{e(t["tourWebsite"])}" target="_blank" rel="noopener">Official Tour Site</a>' if t.get('tourWebsite') else '')
    has_songs = bool((SETS.get(t['tourId']) or {}).get('songs'))
    skel = '<li><i class="tx-s1"></i><div><i class="tx-s2"></i><i class="tx-s3"></i></div></li>' * 3
    # The section is always on the page. js/public-v6.js shows one state at a time: loading, the
    # dates, no upcoming dates, or dates unavailable. Without the script, the last line stands.
    return (f'<section class="cx-sec c-upcoming" id="dates" data-tour-dates data-tour-artist="{e(t["artist"])}" data-tour="{e(t["tourId"])}"{extra} aria-labelledby="dates-h">'
            f'<div class="cx-wrap"><div class="cx-sec-head"><h2 class="cx-h2" id="dates-h">Find Your Show <span class="c-up-count" data-count></span></h2></div>'
            f'<ul class="tx-skel" data-dates-loading aria-hidden="true" hidden>{skel}</ul><p class="sr-only" role="status" data-dates-status></p>'
            '<ol class="c-up-list"></ol>'
            '<div class="tx-state" data-dates-none hidden><h3>No Upcoming Dates Listed</h3><p>No upcoming dates are listed for this tour right now. New dates appear here when they are announced.</p>'
            f'<div class="cx-links">{site}' + ('<a href="#setlist">See The Setlist</a>' if has_songs else '') + '</div></div>'
            '<div class="tx-state" data-dates-error hidden><h3>Tour Dates Are Unavailable Right Now</h3><p>The dates could not be loaded. Try again in a moment' + (', or check the official tour site' if site else '') + '.</p>'
            f'<div class="cx-links"><button type="button" class="tx-retry" data-dates-retry>Try Again</button>{site}</div></div>'
            '<p class="cx-note" data-dates-note hidden>Save a date in Concerto to bring its venue essentials, nearby places and suggested evening together in Your Night.</p>'
            '<noscript><p class="cx-note">Tour dates load in your browser.' + (f' They are also on the {site.replace("Official Tour Site", "official tour site")}.' if site else '') + '</p></noscript>'
            '</div></section>')

def cx_panel(anchor, ic, title, meta, body, check=True):
    """An always-open white card, like the app's Setlist card."""
    return (f'<article class="cx-panel" id="{anchor}"><header><span class="cx-ic">{icon(ic)}</span><span class="cx-tt"><h2 class="cx-card-t">{e(title)}</h2>'
            f'{cx_ver(meta, check) if meta else ""}</span></header><div class="cx-card-b">{body}</div></article>')

def cx_songs(songs, start=1, artist=None):
    """artist names the act for a setlist, so js/public-v6.js can open each song in the reader's
    music app. An empty string means the rows are artists themselves (a lineup)."""
    music = '' if artist is None else f' data-music="{e(artist)}"'
    return f'<ol class="cx-songs"{music}>' + ''.join(f'<li><span class="cx-n">{i}</span><span>{e(x)}</span></li>' for i, x in enumerate(songs, start)) + '</ol>'

def app_store_slot(app, name):
    """The App Store badge once data/family.json holds the app's address, "Coming Soon" until then.
    Written into the page at build time, so there is no flash and search engines see the link."""
    try: store = (json.loads((ROOT / 'data' / 'family.json').read_text()).get(app) or {}).get('store') or ''
    except Exception: store = ''
    live = store.startswith('https://apps.apple.com/')
    return (f'<a class="c-store" data-store{"" if live else " hidden"} href="{e(store) if live else "/" + app}" target="_blank" rel="noopener" aria-label="Download {name} on the App Store">'
            '<img src="/img/badges/app-store-black.svg" alt="Download on the App Store" width="160" height="53" loading="lazy"></a>'
            + ('<p class="c-soon" data-soon hidden>Available On The App Store</p>' if live else '<p class="c-soon" data-soon>Check App Store Availability</p>'))

def medley_store(ct='website-setlist'):
    """Medley's App Store page with a campaign tag, so App Store Connect shows what the setlist
    pages bring in. Empty until data/family.json holds the address."""
    try: store = (json.loads((ROOT / 'data' / 'family.json').read_text()).get('medley') or {}).get('store') or ''
    except Exception: store = ''
    return f'{store}?pt=127753814&ct={ct}&mt=8' if store.startswith('https://apps.apple.com/') else ''

def medley_open(slug, label='Open In Medley', cls='c-btn c-btn-navy', action='', ct='website-setlist'):
    """The main button on a setlist page. On iPhone it opens this setlist in Medley when Medley is
    installed and the App Store when it is not (js/public-v6.js). Anywhere else it goes to the
    Medley page, because Medley is an iPhone app."""
    store = medley_store(ct)
    if not store: return f'<a class="{cls}" href="/medley">{e(label)}</a>'
    track = f' data-growth-action="{action}"' if action else ''
    # data-ios-app: Medley is an iPhone app, so Android hides this button (js/public-v6.js).
    return f'<a class="{cls}" href="{e(store)}" data-app-link="medley://setlist/{e(slug)}" data-else="/medley" data-ios-app{track} rel="noopener">{e(label)}</a>'

def medley_close(slug=None):
    """The last thing on a setlist page: Medley, with one line pointing Concerto at the show itself.
    Without a slug (the setlists hub) that line points at all tours."""
    store = medley_store('website-setlist-close')
    badge = (f'<a class="c-store" href="{e(store)}" target="_blank" rel="noopener" aria-label="Download Medley on the App Store">'
             '<img src="/img/badges/app-store-white.svg" alt="Download on the App Store" width="160" height="53" loading="lazy"></a>') if store else ''
    return ('<section class="c-close c-close-medley" id="medley" data-reveal><div class="c-wrap">'
            f'<img class="c-appicon" src="{app_icon("medley")}" width="96" height="96" alt="Medley app icon" loading="lazy">'
            '<p class="c-eyebrow">Medley, By Concerto</p><h2>Get Medley For Every Setlist</h2>'
            '<p class="c-close-lead">Search any artist, tour or song. Open any song in Apple Music or Spotify. Add the setlist from a show you went to.</p>'
            f'<div class="c-close-row">{badge}<a class="c-link c-link-white" href="/medley">See How Medley Works</a></div>'
            + (f'<p class="c-fine">Free on iPhone. Going to the show? <a href="/tour/{e(slug)}">Concerto has the dates and the venue guide</a>.</p></div></section>' if slug
               else '<p class="c-fine">Free on iPhone. Going to a show? <a href="/tours">Concerto has the dates and the venue guides</a>.</p></div></section>'))

def medley_card():
    """On every page that shows a setlist: what Medley is and the way to get it. The badge is the
    same switch as the Medley page (data/family.json), so it turns on by itself at launch."""
    return ('<aside class="c-medley" id="medley" data-app="medley" aria-label="Medley, the setlist app by Concerto">'
            f'<img class="c-medley-icon" src="{app_icon("medley")}" width="72" height="72" alt="Medley app icon" loading="lazy">'
            '<div class="c-medley-copy"><p class="c-eyebrow">Medley, By Concerto</p><h2>Get Medley For Every Setlist</h2>'
            '<p>Medley is the setlist app by Concerto. Search any artist, tour or song, open any song in Apple Music or Spotify, and add the setlist from a show you went to. Free on iPhone.</p></div>'
            '<div class="c-medley-act">' + app_store_slot('medley', 'Medley') +
            '<a class="c-link" href="/medley">See How Medley Works</a></div></aside>')

def setlist_stamp(s):
    """The small date beside a setlist heading. Only dates that mean something to a reader: the show
    the songs were reported from, or the day the setlist was last checked by hand ("checked").
    The "updated" field is when the file was last rebuilt, so it is never shown as a verification."""
    src = s.get('source') or {}
    if s.get('checked'): return f'Last Checked {pretty_date(s["checked"])}'
    if src.get('eventDate'): return f'Reported {pretty_date(src["eventDate"])}'
    return ''

def setlist_line(s):
    """One plain sentence saying what the setlist is and where it came from, as the app does."""
    src = s.get('source') or {}; n = songs_word(len(s['songs']))
    if src.get('eventDate'):
        kind = 'reported' if src.get('kind') == 'reported' else 'confirmed'
        where = f', {src["venue"]}' if src.get('venue') else ''
        return f'{n} from the latest {kind} show{where}, {pretty_date(src["eventDate"])}. Setlists can change from night to night.'
    if 'apple music' in (s.get('note') or '').lower(): return f'{n} from the official tour playlist on Apple Music. Setlists can change from night to night.'
    return f'{n} from a reported setlist. Setlists can change from night to night.'

def tour_setlist(t, s):
    """The tour page's setlist card. The songs are in the page for search engines and for readers
    without scripts; with scripts they stay covered until the reader taps Reveal Setlist, the same
    choice the app gives. Nothing is remembered: every tour page starts covered."""
    slug = t['tourId']; songs = s['songs']
    m = re.search(r'https://music\.apple\.com/\S+', s.get('note') or '')
    listen = f'<a class="tx-listen" href="{e(m.group(0).rstrip(".,)"))}" target="_blank" rel="noopener">Listen on Apple Music</a>' if m else ''
    return ('<div class="tx-set" data-setlist-veil>'
            f'<p class="tx-setmeta">{e(setlist_line(s))}</p>'
            '<div class="tx-veil"><p>The songs are hidden so the show can stay a surprise.</p>'
            '<button type="button" class="c-btn c-btn-navy" data-setlist-reveal data-growth-action="setlist_reveal">Reveal Setlist</button></div>'
            f'<div class="tx-open">{cx_songs(songs[:8], artist=t["artist"])}'
            f'<div class="tx-setact"><a class="c-btn c-btn-navy" href="/setlist/{slug}" data-growth-action="tour_to_setlist">View Full Setlist</a>'
            + (medley_open(slug, 'Open In Medley', 'c-btn c-btn-line', 'tour_open_medley', 'website-tour-setlist') if medley_store() else '')
            + listen + '<button type="button" class="tx-hide" data-setlist-hide>Hide Setlist</button></div></div>'
            f'<p class="tx-medline"><img src="{app_icon("medley")}" width="24" height="24" alt="" loading="lazy"><span>Setlists by <a href="/medley">Medley</a>, the setlist app by Concerto.</span></p>'
            '</div><script>document.currentScript.previousElementSibling.classList.add("is-veiled")</script>')

def setlist_facts(s):
    """The facts a reader checks first, each under its own label."""
    src = s.get('source') or {}; rows = []
    if src.get('eventDate'): rows.append(('Performance', pretty_date(src['eventDate'])))
    if src.get('venue'): rows.append(('Venue', src['venue']))
    if not src.get('eventDate'): rows.append(('Source', 'Official Tour Playlist' if 'apple music' in (s.get('note') or '').lower() else 'Reported Setlist'))
    rows.append(('Songs', str(len(s['songs']))))
    if s.get('checked'): rows.append(('Last Checked', pretty_date(s['checked'])))
    return '<dl class="sx-facts">' + ''.join(f'<div><dt>{k}</dt><dd>{e(v)}</dd></div>' for k, v in rows) + '</dl>'

def setlist_duo(slug, has_tour):
    """The end of a setlist page: Medley for the setlist, Concerto for the night. On Android the
    Concerto card comes first and Medley's badge is hidden, because Medley is an iPhone app."""
    store = medley_store('website-setlist-close')
    badge = (f'<a class="c-store" data-ios-app href="{e(store)}" target="_blank" rel="noopener" aria-label="Download Medley on the App Store">'
             '<img src="/img/badges/app-store-white.svg" alt="Download on the App Store" width="160" height="53" loading="lazy"></a>') if store else ''
    dates = (f'<a class="c-btn c-btn-navy" href="/tour/{e(slug)}" data-growth-action="setlist_to_tour_card">View Tour Dates</a>' if has_tour
             else '<a class="c-btn c-btn-navy" href="/tours" data-growth-action="setlist_to_tours">Browse Tours</a>')
    return ('<section class="sx-duo"><div class="c-wrap"><div class="sx-duo-grid">'
            '<div class="sx-card sx-card-navy" id="medley">'
            f'<img class="sx-ic" src="{app_icon("medley")}" width="56" height="56" alt="Medley app icon" loading="lazy">'
            '<p class="sx-k">Medley, By Concerto</p><h2>Keep This Setlist In Medley</h2>'
            '<p class="sx-b">Save it, open any song in Apple Music or Spotify, and add the whole set to Apple Music as a playlist.</p>'
            f'<div class="sx-row">{badge}<a class="c-link c-link-white" href="/medley" data-growth-action="setlist_learn_medley">See How Medley Works</a></div>'
            '<p class="sx-fine">Free on iPhone.</p></div>'
            '<div class="sx-card sx-card-line" id="show">'
            '<img class="sx-ic" src="/img/app-icon-256.png" width="56" height="56" alt="Concerto app icon" loading="lazy">'
            '<p class="sx-k">Going To The Show?</p><h2>Plan The Night In Concerto</h2>'
            '<p class="sx-b">Find your date, read the venue guide, and plan dinner and travel around the show.</p>'
            f'<div class="sx-row">{dates}{store_button("website-setlist-show")}</div>'
            '<p class="sx-fine">Free on iPhone and Android.</p></div>'
            '</div></div></section>')

def tour_page(t):
    """Same look as the app's tour screen: the artist photo card, the dates, then the setlist
    (or the cast for a show), each as a white card."""
    s = SETS.get(t['tourId']); songs = (s or {}).get('songs') or []
    sh = show_info(t['tourId'])
    site = cx_btn(t['tourWebsite'], 'Tour Site', 'globe', attrs=' target="_blank" rel="noopener"') if t.get('tourWebsite') else ''
    panels, chips = [], [('dates', 'Tour Dates')]
    if songs:
        first, last = songs[0], songs[-1]
        lead = f'<p class="cx-lead"><b>Setlist:</b> {songs_word(len(songs))}, opening with “{e(first)}” and closing with “{e(last)}”.</p>'
        panels.append(cx_panel('setlist', 'music', 'Setlist', setlist_stamp(s), tour_setlist(t, s), check=False))
        chips.append(('setlist', 'Setlist'))
    elif sh:
        lead = f'<p class="cx-lead">{e(sh["body"])}</p>'
        panels.append(cx_panel('the-show', 'info', sh.get('eyebrow') or 'The Show', f'Updated {pretty_date(sh.get("updated"))}' if sh.get('updated') else '',
            f'<p>{e(sh["body"])}</p><p>{e(sh["heading"])} Dates are above as they’re announced, with a guide to every arena.</p>'))
        if sh.get('cast'):
            panels.append(cx_panel('cast', 'users', sh.get('castTitle') or 'Cast', '', '<ul class="cx-cast">' + ''.join(f'<li>{e(x)}</li>' for x in sh['cast']) + '</ul>'
                + (f'<p class="cx-fine">{e(sh["castNote"])}</p>' if sh.get('castNote') else '')))
        if sh.get('troupe'):
            panels.append(cx_panel('troupe', 'users', sh.get('troupeTitle') or 'Troupe', '', '<ul class="cx-cast">' + ''.join(f'<li>{e(x)}</li>' for x in sh['troupe']) + '</ul>'))
        chips.append(('the-show', 'The Show'))
    elif t['tourId'] == 'jingle-ball-2026-tour':
        d = jingle_ball_data()
        lead = f'<p class="cx-lead">Every city has its own lineup. Dates, lineups, and a guide to every venue, from {e(d["source"])}.</p>'
        for i, c in enumerate(d['cities']):
            panels.append(cx_card(c['anchor'], 'music', c['city'], f'{c["date"]} · {c["time"]}',
                f'<p>Lineup order is not performance order. <a href="/venue/{c["venue"]}">{e(c["venueName"])} guide</a></p>' + cx_songs(c['lineup'], artist=''),
                open_=i == 0, check=False))
        chips.append((d['cities'][0]['anchor'] if d['cities'] else 'dates', 'Lineups'))
    elif s and (s.get('note') or '').startswith('Lineups vary'):
        lead = '<p class="cx-lead">Every night brings a different lineup. Tour dates and a guide to every venue on the tour.</p>'
        panels.append(cx_panel('lineups', 'music', 'Lineups', '', '<p>Each night brings a different mix of artists. Open a date in Concerto to see who is playing, then plan the night around the venue.</p>'))
    else:
        lead = '<p class="cx-lead">Tour dates and a guide to every venue on the tour. The setlist appears here once it’s confirmed.</p>'
        if s:
            panels.append(cx_panel('setlist', 'music', 'Setlist', 'Coming soon', '<p><b>Setlist Coming Soon!</b> Concerto is following this tour. Songs appear here when there is a usable current setlist, never a guessed one.</p>', check=False))
            chips.append(('setlist', 'Setlist'))
    panels.append(cx_panel('about', 'info', 'About The Tour', '', f'<p>{e(t["artist"])}: {e(t["tourName"])}. ' + ('For presales, VIP packages and announcements, visit the official tour site. ' if t.get('tourWebsite') else '') + 'In the Concerto app, favorite the artist to follow new dates when available.</p>'
        + (f'<div class="cx-links"><a href="{e(t["tourWebsite"])}" target="_blank" rel="noopener">Official Tour Site</a></div>' if t.get('tourWebsite') else '')))
    chips.append(('about', 'About'))
    more = related_tours(t)
    import datetime as _dt
    _until = HOLIDAY_TOURS.get(t['tourId'])
    _on = bool(_until) and _dt.date.today().isoformat() <= _until
    kicker = '✦ Holiday concert season' if _on else 'Tour'
    more_html = ''.join(f'<a class="cx-tile" href="/tour/{x["tourId"]}"><span class="cx-tile-ic">{icon("mic", 18)}</span><span><b>{e(x["artist"])}</b><small>{e(x["tourName"])}</small></span></a>' for x in more)
    if more: chips.append(('more', 'Also On The Road'))
    close_fine = ('Save your date in Concerto for your venue guide, concert details and a personal evening plan. Free on iPhone and Android.' if sh
                  else 'Save your date in Concerto for the setlist, venue essentials and a personal evening plan. Free on iPhone and Android.')
    return ('<main id="main-content" class="c-page cx">'
            # The artist and the tour lead. Two jump links: the dates, and the setlist (or the show).
            + f'<section class="c-hero c-hero-cream c-hero-page"><div class="c-wrap c-hero-inner"><nav class="c-crumbs" aria-label="Breadcrumb"><a href="/tours">Tours</a><span>/</span>{e(t["artist"])}</nav>'
            f'{eyebrow(kicker)}<h1>{e(t["artist"])}</h1><p class="tx-tour">{e(t["tourName"])}</p>'
            '<nav class="tx-jump" aria-label="On this page">' + ''.join(f'<a href="#{a}">{e(l)}</a>' for a, l in chips[:2]) + '</nav>'
            f'<div class="c-venue-photo c-artist-photo cx-hphoto" data-artist="{e(t["artist"])}"></div></div></section>'
            + tour_dates_shell(t)
            + '<section class="cx-sec cx-sec-tight"><div class="cx-wrap"><div class="tx-yn"><div><p class="tx-k">Your Night · Free In Concerto</p><h2>Your Evening, Thoughtfully Planned.</h2>'
            '<p class="tx-b">Save your date in Concerto for the venue guide, dining, travel and a personal plan.</p></div>'
            '<div class="tx-act">' + app_link('tour', t['tourId'], 'Plan Your Night', 'c-btn c-btn-navy').replace(' rel="noopener">', ' data-growth-action="tour_plan_night" rel="noopener">', 1)
            + '<a class="c-link c-link-white" href="/your-night" data-growth-action="learn_your_night">How Your Night Works</a></div></div></div></section>'
            + f'<section class="cx-sec"><div class="cx-wrap cx-stack">{"".join(panels)}</div></section>'
            + (f'<section class="cx-sec" id="more"><div class="cx-wrap"><div class="cx-sec-head"><h2 class="cx-h2">Also On The Road</h2></div><div class="cx-tiles">{more_html}</div></div></section>' if more else '')
            + close('Make It Your Night.', 'website-tour', close_fine) + '</main>')

def setlist_page(slug, s):
    """Medley's page: the artist and the tour, the facts, then every song at once. Medley keeps the
    setlist; Concerto has the dates and the night."""
    t = next((x for x in TOURS if x['tourId'] == slug), None)
    songs = s['songs']
    tour_line = f'<p class="sx-tour">{e(s.get("tour"))} Setlist</p>' if s.get('tour') else ''
    # The second button is the only one on Android, where there is no Medley to open.
    dates = f'<a class="c-btn c-btn-line sx-dates" href="/tour/{slug}" data-growth-action="setlist_to_tour">View Tour Dates</a>' if t else ''
    return ('<main id="main-content" class="c-page">' +
            f'<section class="c-hero c-hero-cream c-hero-page sx-hero"><div class="c-wrap c-hero-inner"><nav class="c-crumbs" aria-label="Breadcrumb"><a href="/setlists">Setlists</a><span>/</span>{e(s.get("artist"))}</nav>'
            f'<p class="sx-brand"><img src="{app_icon("medley")}" width="28" height="28" alt="">Medley, By Concerto</p>'
            f'<h1>{e(s.get("artist"))}</h1>{tour_line}{setlist_facts(s)}'
            f'<div class="c-actions">{medley_open(slug, action="setlist_open_medley")}{dates}</div></div></section>'
            '<section class="c-section c-white sx-list"><div class="c-wrap"><div class="sx-listhead"><h2>The Setlist</h2>'
            f'<p>{e(setlist_line(s))}</p></div>'
            f'<div class="c-songs c-songs-full"><ol class="song-list" data-music="{e(s.get("artist") or "")}">' + ''.join(f'<li>{e(x)}</li>' for x in songs) + '</ol></div></div></section>'
            + setlist_duo(slug, bool(t)) + '</main>')

def topic_page(key, kicker, h1, lead):
    rows = ''
    for v in sorted(VENUES, key=lambda x: x['name']):
        x = (INFO.get(v['id']) or {}).get(key) or {}
        body = x.get('summary') or x.get('note') or ''
        if not body: continue
        anchor = next(a for k, _, a in SECTIONS if k == key)
        rows += (f'<li class="c-entry c-topic"><div><a href="/venue/{v["id"]}#{anchor}">{e(v["name"])}</a><span>{e(place(v))}{" · checked " + e(pretty_date(x.get("verified"))) if x.get("verified") else ""}</span></div><p>{e(first_sentence(body))}</p></li>')
    return ('<main id="main-content" class="c-page">' + hub_intro(kicker, h1, lead, 'Search venues or cities', '.c-entry')
            + f'<section class="c-section c-white"><div class="c-wrap c-directory c-directory-one"><div class="c-group"><ul>{rows}</ul></div></div></section>' + close() + '</main>')

def bagcheck():
    steps = [('Pick the venue.', 'It starts from the same verified venue policy used everywhere in Concerto.'), ('Show Concerto the bag.', 'Size and type, against the venue’s published limits.'), ('Leave with context.', 'It names the rule it used. The venue still decides at the door.')]
    rows = ''.join(f'<li><span class="c-num">0{i+1}</span><h3>{e(h)}</h3><p>{e(t)}</p></li>' for i, (h, t) in enumerate(steps))
    return ('<main id="main-content" class="c-page">' +
            f'<section class="c-hero c-hero-type"><div class="c-wrap c-narrow">{eyebrow("Concerto+ · Bag Check")}<h1>Check the bag<br>before the door.</h1><p class="c-lead">Compare what you plan to bring with the venue’s published bag policy, before you leave the house.</p><div class="c-actions">{store_button("website-bagcheck")}<a class="c-link" href="/bags">Read bag policies</a></div></div></section>'
            f'<section class="c-section c-white" data-reveal><div class="c-wrap">{eyebrow("How it works")}<h2 class="c-h2">Three steps, one answer.</h2><ol class="c-rows">{rows}</ol></div></section>'
            + close('Pack once.', 'website-bagcheck') + '</main>')


# ---------------- V8.1: one hero system, and the remaining pages ----------------
def strip(items):
    return '<div class="c-wrap c-hero-strip">' + ''.join(f'<span>{x}</span>' for x in items) + '</div>' if items else ''


_TC_KEEP = None
def tc(text):
    """Title Case for headings: every word capitalized, the way the owner sets headlines. Tags and
    entities are left alone, and so is any artist, tour or venue name exactly as its source spells it."""
    global _TC_KEEP
    if not text: return text
    if _TC_KEEP is None:
        import json as _j
        names = set()
        try:
            rows_ = lambda p, k: (lambda d: d if isinstance(d, list) else d.get(k, []))(_j.loads((ROOT / 'data' / p).read_text()))
            for t in rows_('tours.json', 'tours'): names.update([t.get('artist') or '', t.get('tourName') or ''])
            for v in rows_('venues.json', 'venues'): names.add(v.get('name') or '')
        except Exception: pass
        _TC_KEEP = sorted({n for n in names if n and re.search(r'(^|[\s\-])[a-z]', n)} | {'From the Concert to the City', 'iPhone', 'iOS', 'concertocity.com'}, key=len, reverse=True)
    held = []
    def hold(m): held.append(m.group(0)); return f'\x00{len(held)-1}\x00'
    out = re.sub(r'<[^>]+>|&[#\w]+;', hold, text)
    for n in _TC_KEEP:
        for form in {n, e(n)}:
            if form in out: out = out.replace(form, hold(re.match(r'.*', form, flags=re.S)))
    out = re.sub(r"(?<![\w’'])([a-z])", lambda m: m.group(1).upper(), out)
    return re.sub(r'\x00(\d+)\x00', lambda m: held[int(m.group(1))], out)

def hero(kicker, h1, lead='', actions='', items=None, tone='cream', cls='', crumbs=''):
    return (f'<section class="c-hero c-hero-{tone} {cls}"><div class="c-wrap c-hero-inner">{crumbs}{eyebrow(kicker)}<h1>{tc(h1)}</h1>'
            + (f'<p class="c-lead">{lead}</p>' if lead else '') + (f'<div class="c-actions">{actions}</div>' if actions else '') + f'</div>{strip(items)}</section>')

def rows(items):
    return '<ol class="c-rows">' + ''.join(f'<li><span class="c-num">0{i+1}</span><h3>{tc(e(h))}</h3><p>{t}</p>{extra}</li>' for i, (h, t, extra) in enumerate(items)) + '</ol>'

def timeline(items):
    return '<ol class="c-timeline">' + ''.join(f'<li><span class="c-when">{e(w)}</span><h3>{e(h)}</h3><p>{e(t)}</p></li>' for w, h, t in items) + '</ol>'

def section(tone, kicker, title, inner, narrow=False, sid=''):
    return (f'<section class="c-section c-{tone}"{f" id={chr(34)}{sid}{chr(34)}" if sid else ""} data-reveal><div class="c-wrap{" c-narrow" if narrow else ""}">'
            + (eyebrow(kicker) if kicker else '') + (f'<h2 class="c-h2">{tc(title)}</h2>' if title else '') + inner + '</div></section>')

def mail(addr): return f'<a href="mailto:{addr}">{addr}</a>'

def ask_bar(home=False):
    """Concerto AI: one bar for search and questions. On the homepage it opens the search page,
    which asks right away; on the search page it searches as you type and asks on Enter."""
    hint = 'Try <span class="no-widow">“Where do I park for MSG?”</span> or <span class="no-widow">“Noah Kahan setlist”</span>'
    if home:
        return ('<form class="c-ask" action="/search" method="get" role="search" aria-label="Ask Concerto">'
                '<div class="c-ask-ring"><div class="c-ask-field"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.75" cy="10.75" r="6.75"/><path d="m16 16 4.5 4.5" stroke-linecap="round"/></svg>'
                '<input name="q" type="search" autocomplete="off" placeholder="Ask anything about your show" aria-label="Ask Concerto a question" required>'
                '<input type="hidden" name="ask" value="1"><button type="submit">Ask</button></div></div>'
                f'<p class="c-ask-hint">{hint}</p></form>')
    return ('<form class="c-ask" data-ask-form role="search" aria-label="Ask Concerto">'
            '<div class="c-ask-ring"><div class="c-ask-field"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.75" cy="10.75" r="6.75"/><path d="m16 16 4.5 4.5" stroke-linecap="round"/></svg>'
            '<input data-site-search type="search" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Ask anything, or search a venue or artist" aria-label="Ask Concerto or search">'
            '<button type="submit">Ask</button></div></div>'
            f'<p class="c-ask-hint">{hint}</p></form>')

def home():
    h = hero('From the Concert to the City', 'Your Concert Companion.',
             f'From discovering your next show to planning the evening and remembering it afterward. Your Night brings the details together, with free guides for {V_COPY} venues worldwide.',
             ask_bar(home=True) + store_button('website-home') + '<a class="c-link" href="#how">How It Works</a>',
             [f'{V_COPY} venue guides', f'{N_T} tours', f'{N_S} setlists', 'Free on iPhone and Android'], 'cream', 'c-hero-home')
    # The homepage walks through all three apps the same way: a row of phones, a line under each,
    # and a link to the page that goes deeper. The four Concerto stages are the same four as the
    # app's Help screen, so every place describes one journey.
    def phones(items, extra=''):
        fig = ''.join(
            f'<figure><img src="{src}" width="657" height="1353" loading="lazy" alt="{e(alt)}"><figcaption>'
            + (f'<span class="c-shot-num">{n}</span>' if n else '') + f'<b>{e(t)}</b>' + (f'<span>{e(d)}</span>' if d else '') + '</figcaption></figure>'
            for n, src, alt, t, d in items)
        return f'<div class="c-appshots {extra}">{fig}</div>'
    # The four stages of a concert. The same four lead the app's Help screen (app/help.tsx).
    steps = [('tours', 'The Tour Hub in Concerto, with tours near you', 'Discover', 'Explore artists, tours, venues and nearby concerts. Favorite the artists and venues you love, or ask Concerto about your show.'),
             ('pyn-night', 'Your Night in Concerto, laid out from dinner to the show', 'Prepare', 'Save your show for Your Night, a suggested evening with dining, stays, transportation, venue essentials and the music. Confirm your own arrangements.'),
             ('plus-home', 'Concerto Home on concert day, with doors and show times', 'Experience', 'On concert day, open your plan for timing, directions, venue essentials and your ticket details. Explore available Perks, with optional Concerto+ guidance.'),
             ('after-show', 'A past show in Passport', 'Remember', 'Keep your concert history in Passport, rediscover the music in Medley and preserve your favorite moments in Reprise on iPhone.')]
    four_free = [('Your Night', 'A personal plan from before the show to the journey home. Review and personalize each stop, with your venue essentials and concert details close at hand.', '/your-night', 'Explore Your Night'),
                 ('Venues', e(f'Guides for {V_COPY} venues worldwide: bag rules, parking, entry and nearby places, checked against official sources and dated.'), '/venues', 'Explore Venues'),
                 ('Tours & Setlists', e(f'Dates for {N_T} tours, current setlists where available, and music links. Find a show or favorite an artist.'), '/tours', 'Explore Tours'),
                 ('Near Me', 'Discover upcoming concerts near a chosen location. In the app, explore places around a venue and add them to a saved evening.', '/near-me', 'Discover Nearby'),
                 ('Ask Concerto', 'Ask about the venue, tour or show, with answers based on Concerto’s information. Free use has a daily allowance.', '/search', 'Ask Concerto'),
                 ('Passport', 'Keep concert history, personal records and Your Year In Concerts together, free.', '/your-night#passport', 'Explore Passport'),
                 ('Perks', 'Discover available hospitality benefits from clearly labeled Concerto Partners. A free account can access eligible offers.', '/perks', 'Explore Perks'),
                 ('My Shows & Favorites', 'Keep upcoming concerts and the artists and venues you follow in one account.', '/features#prepare', 'Explore Features')]
    how = ('<section class="c-section c-white" id="how" data-reveal><div class="c-wrap"><div class="c-row-head">' + eyebrow('The concert experience')
           + '<h2 class="c-h2">How Concerto Works.</h2><p class="c-body">One connected experience, from finding a show to remembering it.</p></div>'
           + phones([(i + 1, fx_src(k), alt, t, d) for i, (k, alt, t, d) in enumerate(steps)])
           + '<div class="c-freefour" id="what"><h3>Everything You Need, Together.</h3><div class="c-points c-points-4">'
           + ''.join(f'<div><h3>{e(t)}</h3><p>{d}</p><a class="c-link" href="{href}">{e(label)}</a></div>' for t, d, href, label in four_free)
           + '</div></div><div class="c-actions c-row-actions"><a class="c-link" href="/features">Explore All Features</a><a class="c-link" href="/help">Help Center</a></div></div></section>')
    def sister_row(app, name, tone, title, lead, shots, label):
        return (f'<section class="c-section c-{tone}" id="{app}" data-reveal><div class="c-wrap"><div class="c-row-head">'
                + f'<img class="c-applogo" src="/img/apps/{app}-wordmark.png" width="740" height="220" alt="{name}">' + eyebrow('By Concerto')
                + f'<h2 class="c-h2">{title}</h2><p class="c-body">{lead}</p></div>'
                + phones([(i + 1, f'/img/apps/{app}-{k}.webp', alt, t, d) for i, (k, alt, t, d) in enumerate(shots)])
                + f'<div class="c-actions c-row-actions c-row-store">{app_store_slot(app, name)}<a class="c-link" href="/{app}">{label}</a></div></div></section>')
    medley = sister_row('medley', 'Medley', 'cream', 'How Medley Works.', 'Closer to the music. Explore setlists, contribute with other fans and find streams. Free on iPhone.', [
        ('home', 'The Medley home screen with setlists for saved shows', 'Find A Setlist', 'Search an artist, a tour or a song. The shows you saved in Concerto are at the top.'),
        ('setlist', 'A setlist in Medley with a Save To Apple Music button', 'Open It', 'Every song in order. Tap a song to open it in Apple Music or Spotify, or save the whole setlist as an Apple Music playlist.'),
        ('community', 'Setlists added and confirmed by fans in Medley', 'Add What They Played', 'Were you there? Add the setlist. Three fans who were there confirm it.'),
        ('streams', 'Fans streaming shows, listed in Medley', 'See Who Is Streaming', 'Fans streaming a show are listed by invitation. Each one opens on its own platform.')],
        'See Medley')
    reprise = sister_row('reprise', 'Reprise', 'white', 'How Reprise Works.', 'Make the memories yours. Bring concert and travel photos together in albums, then create something personal to keep or share. Available on iPhone.', [
        ('home', 'The Reprise home screen with a concert album and a trip album', 'Start An Album', 'Choose your photos. Reprise files them under that show or trip.'),
        ('album', 'A concert album in Reprise with its date, venue, seat and photos', 'Open The Album', 'A show you saved in Concerto arrives with the artist, venue, seat and setlist filled in.'),
        ('studio', 'The Reprise card editor', 'Make A Card', 'Pick a layout, then change the photos, words and colors.'),
        ('finish', 'A finished Reprise card ready to share', 'Share Or Save', 'Send it to Instagram, TikTok or Messages, or keep it in Photos.')],
        'See Reprise')
    passes = [('Concerto+', f'{PLUS_YEAR} a year', 'Additional planning and concert-day guidance within Your Night. Includes Reprise+.', '/premium', 'Explore Concerto+'),
              ('Reprise+', 'Same membership', 'More lettering, stickers, and cards without the small Reprise line. Includes Concerto+.', '/reprise', 'See Reprise+'),
              ('Show Pass', f'{PLUS_PASS} once', 'Unlock supported Concerto+ services for one eligible show. It also unlocks that show’s album in Reprise.', '/premium', 'How a Show Pass works'),
              ('Album Pass', 'Price shown in Reprise', 'Unlock Reprise+ features for one album. For a show, it also counts as that show’s Show Pass.', '/reprise', 'How an Album Pass works')]
    plus = ('<section class="c-section c-navy" id="memberships" data-reveal><div class="c-wrap"><div class="c-row-head">' + eyebrow('Memberships and passes')
            + '<h2 class="c-h2">A Little More<br>Peace Of Mind.</h2>'
            '<p class="c-body">Venue guides, setlists, Your Night, Passport, Medley, and standard albums and cards in Reprise are free. One membership covers Concerto+ and Reprise+. Purchases currently available on iPhone.</p></div>'
            '<div class="c-passes">' + ''.join(f'<div class="c-pass"><h3>{e(t)}</h3><p class="c-pass-price">{e(pr)}</p><p>{e(d)}</p><a class="c-link" href="{href}">{e(label)}</a></div>' for t, pr, d, href, label in passes)
            + '</div></div></section>')
    return '<main id="main-content" class="c-page">' + season_strip() + h + how + plus + problem_section() + guide_index() + medley + reprise + testimonials() + close() + '</main>'


# ---------------- 2.7: Your Night and Concerto+ ----------------
# One source for the words both pages (and the homepage) use, so the price and the
# feature names can never drift apart between pages. Keep in step with app/plus.tsx.
PLUS_YEAR, PLUS_PASS = '$29.99', '$4.99'
PLUS_PRICE_LINE = f'{PLUS_PASS} for one show, or {PLUS_YEAR} a year.'
V_COPY = '1,000+'  # venues: say "1,000+ venues worldwide", not the exact count

def four(cols):
    """The four Your Night tabs, side by side: name, one line, and what lives there.
    A gold + marks the Concerto+ parts, the same way the app marks them."""
    out = ''
    for name, line, items in cols:
        li = ''.join(f'<li{" class=c-plus" if plus else ""}>{e(t)}{"<span class=c-sr> (Concerto+)</span>" if plus else ""}</li>' for t, plus in items)
        out += f'<div class="c-tab"><p class="c-tab-name">{e(name)}</p><h3>{e(line)}</h3><ul>{li}</ul></div>'
    return f'<div class="c-four">{out}</div>'

def your_night():
    h = hero('Your Night', 'Your Night,<br>Thoughtfully Planned.',
             'Save a show and bring the evening together, from dinner and getting there to the music and your way home. It is a suggested plan you can make your own. Reservations and rides are yours to confirm.',
             store_button('website-your-night', tone='white') + '<a class="c-link" href="#tabs">See a night</a>',
             ['Free in Concerto', 'Built when you save', 'Dinner to the ride home, in order'], 'navy')
    setup = rows([('Your ticket', 'Add your seat details manually or use a ticket screenshot when available.', ''),
                  ('Getting there', 'Driving, rideshare, transit, or walking, with the venue’s own pickup spot or garages.', ''),
                  ('Dinner, your bag, the way home', 'Pick a place nearby or add your own, with a time if you have a reservation. Check your bag against the rule, and say how you’re heading home. Skip anything.', '')])
    night = rows([('5:45 PM · Dinner nearby', 'When to leave and the walk to the venue. Tap for directions.', ''),
                  ('6:30 PM · Doors open', 'Published bag policy and entrance guidance.', ''),
                  ('Your seat', 'Section, row, and seat. One tap opens your ticket.', ''),
                  ('7:30 PM · The show', 'The setlist the tour has been playing.', ''),
                  ('After · The way home', 'The venue’s pickup spot, Uber and Lyft, and with Concerto+, additional guidance for leaving the venue.', '')])
    tabs_sec = section('white', 'Your Night', 'The night, in order.',
                       night + '<p class="c-note">Tap a stop to personalize it. Review suggested changes before accepting them. Confirm your arrangements separately.</p>', sid='tabs')
    memory = ('<section class="c-section c-cream" id="passport" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('After the show') +
              '<h2 class="c-h2">Passport.</h2>'
              '<p class="c-body">After a show, confirm you were there and it joins your Passport, your free concert history, with the setlist, your seat and your notes. On iPhone, Reprise turns the photos into an album and a card to share.</p>'
              '<p class="c-body">Passport keeps your totals: your shows, venues, artists and cities. Eligible past shows dated before 2027 remain recorded unless you confirm attendance or mark them not attended. Cancelled and postponed shows are excluded.</p></div>'
              '<p class="c-pull">The setlist.<br>Your seat.<br>Every show.</p></div></section>')
    ask = section('white', 'Concerto AI', 'Ask anything about your show.',
                  '<p class="c-body">Ask about your show, such as “Can I bring a portable charger?” Concerto AI uses the available venue and tour information. Check official guidance when details matter.</p>', narrow=True)
    free = ['Your Night for every show you save', 'Restaurants, hotels, and things to do near the venue', 'The setlist, weather, directions, parking, and rideshare',
            'Published venue bag policies', 'Show-day alerts, and concerts near you each Friday', 'Passport, your concert history', '3 Concerto AI answers a day']
    paid = ['Leave Time: when to leave, from the trip right now', 'Exit Plan', 'Bag Check', 'Re-plan My Night', '30 Concerto AI answers a day', 'More alerts: your Exit Plan and presale timing']
    cols = ('<div class="c-compare"><div><h3>Free</h3><ul>' + ''.join(f'<li>{e(x)}</li>' for x in free) + '</ul></div><div class="c-compare-plus"><h3>Concerto+</h3><ul>'
            + ''.join(f'<li>{e(x)}</li>' for x in paid) + f'</ul><p class="c-body">{e(PLUS_PRICE_LINE)}</p><a class="c-link" href="/premium">About Concerto+</a></div></div>')
    how = section('white', 'How it works', 'How Your Night Works', rows([
        ('Save a show', 'Find your show in Search, Tours or Near Me and save it. Concerto lays out the evening around the venue’s doors and the show time. It is free.', ''),
        ('Make it yours', 'Keep the suggestions, swap them, or add your own places with Add A Stop and choose when you want to go. Anything you reserve yourself can be marked, and Concerto asks before changing it.', ''),
        ('Let it guide you', 'On concert day, Home shows your doors and show times and your next stop. If you keep alerts on, you get a reminder that morning and about two hours before the show.', ''),
        ('Keep the memory', 'The morning after, Concerto asks whether you went. Confirm it and the show joins your Passport, with the setlist, your seat and your notes.', ''),
    ]) + '<div class="c-appshots" style="margin-top:56px">' + ''.join(
        f'<figure><img src="{fx_src(k)}" width="657" height="1353" loading="lazy" alt="{e(alt)}"><figcaption><span class="c-shot-num">{n}</span><b>{e(t)}</b></figcaption></figure>'
        for n, (k, alt, t) in enumerate([('home', 'Concerto Home with a saved show', 'Save A Show'), ('pyn-night', 'The evening in order in Your Night', 'Make It Yours'), ('plus-home', 'Concerto Home on concert day, with doors and show times', 'Let It Guide You'), ('after-show', 'A past show in Passport', 'Keep The Memory')], 1)) + '</div>', sid='how')
    return ('<main id="main-content" class="c-page">' + h + how + section('cream', 'Your night, already built', 'Change anything in one tap.', setup) + tabs_sec + memory + ask
            + section('cream', 'What it costs', 'Your Night is free.', cols) + close('Save your next show.', 'website-your-night') + '</main>')

def premium():
    h = hero('Concerto+', 'A Little More<br>Peace Of Mind.',
             'Concerto+ brings additional planning and concert-day guidance to Your Night. Your Night stays free for every show you save. Concerto+ adds four tools for the day itself: Leave Time, Bag Check, Exit Plan and Re-plan My Night. A Show Pass turns them on for one show.',
             store_button('website-premium') + '<a class="c-link" href="#pricing">See pricing</a>',
             [f'{PLUS_PASS} Show Pass for one show', f'{PLUS_YEAR} a year for every show', 'Billed through the App Store'], 'gold')
    compare = rows([('Free', 'Your night is built when you save a show: the ride, dinner near the doors, doors, your seat, the show and the way home. Review your plans, confirm your own arrangements and choose your alerts.', ''),
                    ('Concerto+', 'On show day, Concerto+ offers departure guidance based on available travel estimates, a photo-based Bag Check against published venue rules, and an Exit Plan. It can also suggest dining and transportation changes, which you review and approve before anything is updated.', '')])
    feats = rows([('Before the show: Re-plan My Night', 'Explore a more personalized evening with suggested dining and transportation changes, thoughtfully arranged around your concert. Review the recommendations, keep the arrangements you’ve already made, and approve any changes before they’re added to Your Night.', ''),
                  ('Leaving: Leave Time', 'On show day, Leave Time uses your location and available travel estimates to help you decide when to leave. Travel conditions can change; allow time for arrival and follow your own arrangements.', ''),
                  ('At the door: Bag Check', 'Take a photo of your bag and Concerto checks it against the venue’s published policy. It shows the rule it used, and the venue still makes the final call.', ''),
                  ('The end of the night: Exit Plan', 'Prepare for leaving the venue, including official pickup locations, exits and lots where available. Timing is guidance and may vary.', ''),
                  ('Anytime: More Concerto AI', '30 answers a day instead of 3, for every question about your show.', ''),
                  ('Anytime: More alerts', 'Presale timing for the shows you saved, and your Exit Plan alert. The show-day alert, the reminder two hours before the show, new dates for your favorite artists, the morning-after reminder, and This Weekend stay free.', '')])
    def pshot(k, alt):
        return f'<img class="c-fx-shot" src="{fx_src(k)}" width="{FX_W}" height="{FX_H}" alt="{e(alt)}" loading="lazy">'
    where = ('<section class="c-section c-navy c-fx-plusband" data-reveal><div class="c-wrap"><div class="c-fx-head">' + eyebrow('Where it lives')
             + '<h2 class="c-h2">Inside Your Night</h2><p class="c-lead">Open your show and each tool is on the page, next to the part of the night it helps with.</p></div>'
             + '<ul class="c-fx-tools">'
             + f'<li>{pshot("plus-planner", "Concerto+ Re-plan My Night")}<h3><span>Concerto+</span> Re-plan My Night</h3><p>Receive thoughtful suggestions for dining and transportation. Review each proposed change before updating your evening.</p></li>'
             + f'<li>{pshot("plus-bag", "Concerto+ Bag Check")}<h3><span>Concerto+</span> Bag Check</h3><p>Compare a photo of your bag with the venue’s published policy. Venue staff make the final decision.</p></li>'
             + f'<li>{pshot("plus-exit", "Concerto+ Exit Plan")}<h3><span>Concerto+</span> Exit Plan</h3><p>Prepare for the journey home using available exit and pickup guidance.</p></li>'
             + '</ul><div class="c-fx-add c-fx-add-dark">' + pshot('plus-locked', 'The Concerto+ page for one show, with Show Pass and the yearly plan')
             + '<div class="c-fx-ptext"><p class="c-eyebrow">See it before you buy</p><h3>What You Get, Up Front</h3><p>Tap any Concerto+ tool and one page shows what it adds to your night and what it costs: a Show Pass for that show, or Concerto+ for the year.</p></div></div></div></section>')
    pricing = ('<section class="c-section c-white" id="pricing" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Pricing') +
               '<h2 class="c-h2">Two ways in.</h2><p class="c-body">Try it on one show with a Show Pass. If you go to seven or more shows a year, the yearly plan costs less. Billed through the App Store. The yearly plan renews each year until you cancel in your Apple Account settings. The Show Pass is a one&#8209;time purchase. Concerto+ purchases are currently available on iPhone. Existing members can sign in on Android to check their membership; availability of individual services may vary.</p></div>'
               f'<div class="c-prices"><div><b>{PLUS_PASS}</b><span>Show Pass: everything in Concerto+ for one show, through the morning after. It also opens that show’s album in Reprise</span></div><div><b>{PLUS_YEAR}</b><span>a year, for every show you save. Includes Reprise+</span></div></div></div></section>')
    free = section('cream', 'Always free', '', '<p class="c-statement">Venue guides, places nearby, directions, the setlist, and your concert history in Passport.<br>Never behind Concerto+.</p>', narrow=True)
    return ('<main id="main-content" class="c-page">' + h + section('cream', 'Free or Concerto+', 'Your Night is the same page either way.', compare) + section('white', 'What is included', 'Thoughtful Assistance Throughout Your Night.', feats) + where + pricing + free
            + close('Start With Your Night.', 'website-premium', 'Free on iPhone and Android. Concerto+ purchases on iPhone.') + '</main>')

def about():
    h = hero('About Concerto', 'The Complete<br>Concert Experience.', 'Concerto brings concert discovery, venue intelligence and personal planning together, with a companion for each stage of the experience.',
             '', ['Founded 2025', 'Concerto LLC', 'Concerto, Reprise and Medley'], 'navy')
    founder = ('<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Our story') + '<h2 class="c-h2">It started with<br>one night in Toronto.</h2></div>'
               '<div><p class="c-body">Our founder, Jayce Wells, had tickets to the Eras Tour in Toronto. Planning the night meant bouncing between Google, Apple Maps and OpenTable just to figure out what was around the stadium.</p>'
               '<p class="c-body">So he designed one app for the exact show you are going to. It started with every NFL, NBA and MLB stadium, entered by hand, and now covers more than 1,000 venues worldwide.</p>'
               '<p class="c-body">Today you save a show and Concerto builds Your Night around it, with what you need to know about the venue and the tour, and what’s around you in the city. You can ask Concerto AI anything about your show. Afterward, Passport keeps your concert history. Reprise on iPhone is the dedicated place to turn your photos into albums and personal keepsakes.</p>'
               '<div class="c-actions"><a class="c-link" href="/your-night">See Your Night</a><a class="c-link" href="/founder">Read Jayce&#8217;s letter</a></div></div></div></section>')
    family = ('<section class="c-section c-cream" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('The family') + '<h2 class="c-h2">One Account,<br>Three Apps.</h2></div>'
              '<div><p class="c-body">Concerto is the concert experience. Medley is the music. Reprise is the creative memories. One account connects the three apps; Medley and Reprise are available on iPhone.</p>'
              '<p class="c-body"><b>Reprise</b> turns the photos from a show or a trip into an album and a card to share. <b>Medley</b> is the quick way to see what an artist is playing on tour, with setlists added by fans and fans streaming shows.</p>'
              '<div class="c-actions"><a class="c-link" href="/reprise">Reprise</a><a class="c-link" href="/medley">Medley</a></div></div></div></section>')
    asks = ('<section class="c-section c-cream" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('What fans ask') + '<h2 class="c-h2">The same questions,<br>before every show.</h2></div>'
            '<div><p class="c-body"><b>What bag can I bring? Where do I park? When do doors open? What will they play? Where should we eat?</b></p>'
            '<p class="c-body">Fans ask these before every concert, and the answers are usually spread across a venue’s website, a map, a setlist site and a few tabs of restaurants. Concerto answers all of them for the exact venue and tour, on one page, and Concerto AI helps guests find answers from available information.</p>'
            '<p class="c-body">Fans are already searching for these answers, and Google is sending them to Concerto. Once a fan knows what they can bring, the next thing they decide is where to eat and where to stay, so the same page answers that too.</p>'
            '<div class="c-actions"><a class="c-link" href="/search">Ask Concerto a question</a></div></div></div></section>')
    facts = [('Founded', 'March 2025'), ('Company', 'Concerto LLC'), ('Apps', 'Concerto, Reprise and Medley'), ('Coverage', f'{V_COPY} venues worldwide')]
    fx = '<section class="c-numbers" data-reveal><div class="c-wrap c-facts">' + ''.join(f'<div><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in facts) + '</div></section>'
    links = '<section class="c-section c-cream" data-reveal><div class="c-wrap c-links-row"><a class="c-link" href="/press">Press</a><a class="c-link" href="/investors">Investors</a><a class="c-link" href="/partners">Partners</a><a class="c-link" href="/contact">Contact</a></div></section>'
    return '<main id="main-content" class="c-page">' + h + founder + family + asks.replace('c-section c-cream', 'c-section c-white', 1) + proof_strip() + principles() + fx + links + close() + '</main>'

def hub_intro(kicker, h1, lead, placeholder, target, items=None, groups=None):
    btn = ('<button type="button" class="c-fbtn" aria-label="Filters" aria-expanded="false" aria-controls="c-fpanel" data-fbtn>'
           '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></svg>'
           '<span class="c-fdot" hidden></span></button>') if groups else ''
    filt = (f'<label class="c-filter"><span class="c-sr">{e(placeholder)}</span><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.75" cy="10.75" r="6.75"/><path d="m16 16 4.5 4.5" stroke-linecap="round"/></svg>'
            f'<input type="search" placeholder="{e(placeholder)}" data-filter-target="{target}" autocomplete="off">{btn}</label>')
    if groups: filt = f'<div class="c-filter-wrap">{filt}{filter_panel(groups)}</div>'
    return hero(kicker, h1, lead, filt, items, 'cream', 'c-hero-hub')

def bagcheck():
    h = hero('Concerto+ · Bag Check', 'Check the bag<br>before the door.', 'Your bag against the venue’s published policy, before you leave the house.',
             store_button('website-bagcheck') + '<a class="c-link" href="/bags">Read bag policies</a>', ['Part of Concerto+', 'The venue makes the final call'], 'gold')
    r = rows([('Pick the venue.', 'Bag Check starts from the same verified venue policy used throughout Concerto.', ''), ('Show Concerto the bag.', 'Compare the size and type of your bag against the venue’s published limits.', ''),
              ('Leave with context.', 'It explains the rule it used and what is uncertain. The venue always makes the final call.', '')])
    return '<main id="main-content" class="c-page">' + h + section('white', 'How it works', 'Three steps, one answer.', r) + close('Pack once.', 'website-bagcheck') + '</main>'

# ----- from the founder -----
# Modeled on the founder letter as its own page (Patagonia: signed, dated, first person) with the
# origin told in the company's voice on About (Warby Parker). The three Canva drafts are the one
# exception to "no app imagery": dated historical artifacts, labeled, on this page only.
def founder():
    h = hero('From the founder', 'It started with<br>one night in Toronto.', 'Why Concerto exists, and what it took to build it.',
             '', ['Jayce Wells', 'November 2026'], 'navy')
    P = lambda t: f'<p class="c-letter-p">{t}</p>'
    H = lambda t: f'<h2 class="c-letter-h">{t}</h2>'
    drafts = ('<figure class="c-drafts">'
              '<div class="c-drafts-row">'
              '<img src="/img/founder/first-design-your-event.jpg" width="560" height="724" loading="lazy" alt="First Concerto design: a Your Event screen for a show at AT&amp;T Stadium, with restaurants, hotels, shops and transportation">'
              '<img src="/img/founder/first-design-transportation.jpg" width="560" height="724" loading="lazy" alt="First Concerto design: transportation, with a rideshare pickup map around the venue">'
              '<img src="/img/founder/first-design-restaurants.jpg" width="560" height="724" loading="lazy" alt="First Concerto design: restaurants near the venue">'
              '</div><figcaption>The first designs, made in Canva in October 2024.</figcaption></figure>')
    letter = (
      '<section class="c-section c-white" data-reveal><div class="c-wrap c-letter">'
      + H('Where did the idea for Concerto come from?')
      + P("In November 2024, I had tickets to night six of the Eras Tour in Toronto. I&#8217;d lived in Toronto, but I didn&#8217;t know the area around the Rogers Centre, and I spent the weeks before the show bouncing between Google, Apple Maps and OpenTable, trying to figure out where to eat, where to stay and what to do around one specific night.")
      + P("I kept thinking: there should be one app for this. Not for the city in general, but for the exact show you&#8217;re going to. So on October 25, 2024, I opened Canva and started designing it. I was 21. The name Concerto and the line <em>From the Concert to the City</em> came right after.")
      + drafts
      + H('How did Concerto get built?')
      + P("I started with 112 venues, every NFL, NBA and MLB stadium in the country. I entered each venue&#8217;s policies and official links into a spreadsheet by hand, then went venue by venue finding the restaurants and hotels nearby. In March 2025 Concerto became a company, and in April the first version launched on the App Store and Google Play.")
      + P("By that summer the guide had grown to 346 venues. I&#8217;d love to say it got easier. It didn&#8217;t. I spent hours, days and weeks researching venues, entering data, sketching new features, redesigning screens and making social content, even while paying for a developer and a PR agency. When neither was moving the needle, I made the hardest call so far: I cut both, took Concerto back, and rebuilt it from the ground up myself.")
      + H('What was the hardest part of building it alone?')
      + P("I didn&#8217;t know how to code. My background is in marketing, not software, and anything technical was new to me. So I leaned on the tools I had, like Claude, and started over from scratch.")
      + P("I didn&#8217;t tell an AI to build an app and walk away. I took the time to learn what it was doing: why a screen broke, why a venue&#8217;s data didn&#8217;t load, why one fix caused a new problem somewhere else. I spent hours upon hours every week trying to get it right. Concerto is better for it, and so am I.")
      + P("It also means there is no agency and no outside developer to wait on. When a venue changes a rule, or a fan finds a problem, I can usually fix it the same day.")
      + H('How did people start finding Concerto?')
      + P("An app on its own was never going to be enough. Most people don&#8217;t go looking for a new app. They search for an answer. So I went all in on the website.")
      + P("Most people find something like Concerto by searching for a specific answer: a venue&#8217;s bag policy, where to park, what a tour has been playing. So I made concertocity.com answer those questions on its own, for free, with a guide to every venue and a page for every tour. Today the site has a guide for each of the 1,000+ venues in the app, a page for every state and country with three or more of them, and the setlists to go with them. It&#8217;s where I expect most people to meet Concerto first. If the website helps you once, the app is there for the next show.")
      + P(f"It is working. Concerto now shows up in Google about {PROOF_DAY} times a day, ten times as often as in July, and in one weekend this November Google sent more than 1,000 visits to the site.")
      + H('What does Concerto do today?')
      + P(f"Today Concerto covers more than 1,000 venues worldwide, from college arenas to stadiums and clubs across North America, the U.K. and Europe. Every guide is researched from the venue&#8217;s own official sources and dated, because the night deserves accuracy. It&#8217;s still built by one person.")
      + P("Concerto also does more than it did a year ago. Save a show and Your Night brings venue essentials, dining, travel, the music and the journey home into a personal plan. Passport keeps the concert history afterward. Tour pages show the setlist each tour has been playing. And at Madison Square Garden, Crypto.com Arena, American Airlines Center and Scotiabank Arena, House Map shows every food stand, restroom and entrance by section, with more arenas on the way.")
      + P("The response from first-time users has been the same almost every time: it&#8217;s a really helpful tool. That&#8217;s the whole point. Concerto should make the night easier, not give you one more thing to figure out.")
      + H('Why are there three apps now?')
      + P('This fall Concerto became a family of three. <a href="/reprise">Reprise</a> turns the photos from a show or a trip into an album and a card to share. <a href="/medley">Medley</a> is the quick way to see what an artist is playing on tour. One account works in all three, so a show you save in Concerto is already waiting in the other two.')
      + P("Concerto is the night itself. Reprise and Medley cover what comes around it: the songs before, and the photos after. I built all three, and they are meant to feel like one thing.")
      + H('What comes next?')
      + P('Where this goes next is bigger than one app. I want Concerto to know your night from the moment you buy the ticket to the moment you get home, and to share it with the people you&#8217;re going with. That means working with the people who make those nights happen: venues that want their guests to arrive knowing the rules, the restaurants and hotels around them, and <a href="/creators">creators</a> who live for live music. If that&#8217;s you, <a href="/contact">I&#8217;d love to talk</a>, and if you&#8217;d like to help build what comes next, <a href="/investors">start here</a>.')
      + P("If you&#8217;ve ever stood outside a venue wondering what you&#8217;re allowed to bring in, or how you&#8217;re getting home, Concerto is for you. Thank you for being here.")
      + '<p class="c-letter-sign">Jayce</p><p class="c-letter-role">Jayce Wells, Founder, Concerto</p>'
      + '<div class="c-actions"><a class="c-btn c-btn-navy" href="/contact">Write to Jayce</a><a class="c-link" href="https://www.linkedin.com/in/jayce-wells" target="_blank" rel="noopener">Jayce on LinkedIn</a><a class="c-link" href="/press">Press</a></div>'
      + '</div></section>')
    return '<main id="main-content" class="c-page">' + h + letter + close() + '</main>'


# ----- company -----
def press_coverage():
    """'In the news' on the press page, from data/press.json. Hidden until there is an article."""
    import datetime as _dt
    try: items = json.loads((ROOT / 'data' / 'press.json').read_text())
    except Exception: items = []
    if not items: return ''
    rows_html = ''
    for i in sorted(items, key=lambda x: x['date'], reverse=True):
        d = _dt.date.fromisoformat(i['date']).strftime('%B %-d, %Y')
        rows_html += (f'<li class="c-press-item"><p class="c-eyebrow">{e(i["outlet"])}</p>'
                      f'<a class="c-press-title" href="{e(i["url"])}" target="_blank" rel="noopener">{e(i["title"])}</a>'
                      f'<p class="c-press-date">{d}</p></li>')
    return section('white', 'In the news', 'Concerto in the press.', f'<ul class="c-press-list">{rows_html}</ul>')

def press():
    h = hero('Press and media', 'Concerto, in brief.', 'Concerto makes concert nights easier, with what fans need to know about the venue, the tour, and the city around it.', '<a class="c-btn c-btn-navy" href="/contact?topic=media">Media inquiry</a>', ['Founded 2025', 'iPhone, Android and the web'], 'cream')
    facts = [('Company', 'Concerto LLC'), ('Founder', 'Jayce Wells'), ('Founded', 'March 2025'), ('Product', 'Concerto for iPhone and Android, and concertocity.com'), ('Sister apps', 'Reprise (photo albums and cards) and Medley (setlists and streams), on the same account'), ('Coverage', f'{V_COPY} venues worldwide, {N_T} tours'), ('Pricing', f'Free. Concerto+ is {PLUS_YEAR} a year and includes Reprise+, or {PLUS_PASS} for one show'), ('Partners', 'Restaurants $99 a month, hotels $299 a month'), ('Search reach', f'About {PROOF_DAY} Google search appearances a day ({PROOF_AS_OF})'), ('Independence', 'Independent from artists, venues, teams, and promoters')]
    fact_list = '<dl class="c-facts-list">' + ''.join(f'<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>' for k, v in facts) + '</dl>'
    boiler = ('<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Company background') + '<h2 class="c-h2">What Concerto does.</h2></div><div>'
              '<p class="c-body">A concert companion for discovery, planning and the concert experience, on iPhone, Android and the web, founded by Jayce Wells in 2025. Fans save a show and Concerto builds Your Night: the venue’s policies, the tour and setlist, and restaurants and hotels nearby. Concerto AI answers fans’ questions about their show from Concerto’s own venue guides. After the show, Passport keeps the concert record, while Reprise on iPhone helps fans create albums and cards from their photos.</p>'
              '<p class="c-body">Concerto has two sister apps on the same account: Reprise, which turns the photos from a show or a trip into an album and a card to share, and Medley, for setlists and fans streaming shows.</p>'
              '<p class="c-body">Concerto is free. Concerto+ adds Leave Time, Exit Plan, Bag Check, and Re-plan My Night, and includes Reprise+. Through Concerto Partners, restaurants and hotels near a venue can appear first in its Nearby rows, always labeled Concerto Partner.</p>'
              f'<p class="c-body">Fans are searching for these answers: Concerto shows up in Google about {PROOF_DAY} times a day, ten times as often as in July.</p>'
              '<p class="c-body">Independent from artists, venues, teams, and promoters. A listed guide is not a partnership.</p></div></div></section>')
    kit = section('cream', 'Fact sheet', 'The essentials.', fact_list)
    bio = section('white', 'Founder bio', 'Jayce Wells.', '<p class="c-body">Jayce Wells founded Concerto at 22. It is a concert-night app covering 1,000+ venues worldwide. He started designing it at 21, while planning a night at the Eras Tour in Toronto in 2024 and juggling three apps to figure out the area around the stadium. He began with every NFL, NBA and MLB stadium, entering each venue&#8217;s policies by hand, and launched in 2025. In 2026, after parting ways with his PR agency and app platform, he rebuilt Concerto himself and then launched two sister apps, Reprise and Medley.</p><div class="c-actions"><a class="c-link" href="/founder">Read the letter from Jayce</a></div>')
    res = section('white', 'Media resources', 'Logos, interviews, and figures.', '<p class="c-body">Logo files, product images, interviews, confirmed figures. Ask and we will send them.</p><div class="c-actions"><a class="c-link" href="/contact?topic=media">Contact for media</a><a class="c-link" href="/about">Read the founder story</a></div>')
    return '<main id="main-content" class="c-page">' + h + press_coverage() + boiler + kit + bio + res + close() + '</main>'


def where_help():
    # Named plainly: what a partner would actually do, not what the company lacks. No amounts,
    # no terms, no "we are raising" — a public page stays about experience and introductions.
    items = [('Getting in front of fans.', 'Concerto is found by people who already have a ticket. Growth experience in consumer apps is what we would use fastest.', ''),
             ('The rooms.', 'Introductions to venues, promoters, and the teams who run buildings. That is how a guide becomes a partnership.', ''),
             ('The brands around the night.', 'Restaurants, hotels, and rideshare are already part of a concert night. We want the people who know how those deals get done.', ''),
             ('Operating in live music.', 'Anyone who has run a tour, a venue, or a ticketing product sees problems a fan-side app cannot.', '')]
    return section('white', 'Where help goes furthest', 'Four things, named plainly.', rows(items) +
                   '<p class="c-body">Concerto is founder-led, and the product is built. These are the areas where another set of hands or one good introduction moves the most.</p>'
                   '<div class="c-actions"><a class="c-link" href="/contact?topic=investor">Start a conversation</a></div>')

def investors():
    h = hero('Investors', 'The product is built.<br>Next is growth.', 'Concerto makes concert nights easier, with what fans need to know about the venue, the tour, and the city around it. We welcome people who know live music, hospitality, and consumer products.',
             '<a class="c-btn c-btn-navy" href="/contact?topic=investor">Contact the founder</a>', ['Founder-led', 'Since 2025'], 'navy')
    today = ('<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('The company today') + '<h2 class="c-h2">Built around one fan experience.</h2></div><div>'
             '<p class="c-body">Venue intelligence, tour information, nearby discovery and personal planning, built around the concert experience, with Concerto AI for questions and Passport for the concert record. The app and website are built, and two sister apps share its account: Reprise for photos after the show, and Medley for setlists.</p>'
             '<p class="c-body">Concerto makes money two ways. Concerto+ is ' + PLUS_PRICE_LINE[:-1] + ', and adds Leave Time, Exit Plan, Bag Check, and Re-plan My Night. The same membership covers Reprise+. Concerto Partners lets restaurants and hotels near a venue come first in its Nearby rows, at $99 and $299 a month.</p><div class="c-actions"><a class="c-link" href="/partners">Concerto Partners</a></div></div></div></section>')
    who = ('<section class="c-section c-cream" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('The founder') + '<h2 class="c-h2">Built by one person.</h2></div><div>'
           '<p class="c-body">Jayce Wells started designing Concerto at 21 and founded the company at 22. His background is in marketing, not software. In 2026 he took the product back from an outside developer, rebuilt it himself, and then launched two more apps on the same account.</p>'
           f'<p class="c-body">Concerto, Reprise, Medley and a website with a guide to each of {V_COPY} venues were built, and are run, by one person, with no agency and no engineering payroll. The next opportunity is expanding distribution and deepening the guest experience.</p>'
           '<div class="c-actions"><a class="c-link" href="/founder">Read Jayce&#8217;s letter</a></div></div></div></section>')
    demand = ('<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('The demand') + '<h2 class="c-h2">Fans are already<br>asking these questions.</h2></div><div>'
              '<p class="c-body">Before a show, fans search for the bag policy, parking, door times and the setlist. Google is sending those searches to Concerto’s venue and tour guides, and Concerto is still new, so it is climbing in the results every month.</p>'
              '<p class="c-body">The fan reading a venue’s bag policy is planning their night, and the next thing they decide is where to eat and stay. That is where Concerto Partners appear.</p>'
              '<p class="c-body">From November 20 to 22, 2026, Google sent more than 1,000 visits to those guides in one weekend.</p></div></div></section>')
    conv = section('cream', 'The conversation', 'Relevant experience and introductions.', '<p class="c-body">Connections across venues, hospitality, artists, and consumer products are welcome. Financials, priorities, and terms are discussed directly.</p><div class="c-actions"><a class="c-link" href="/contact?topic=investor">Start a conversation</a></div>')
    return '<main id="main-content" class="c-page">' + h + today + who + demand + proof_strip() + where_help() + conv + close() + '</main>'

def creators():
    h = hero('Creators', 'Help fans see<br>the whole night.', 'A useful point of view on a concert, a venue, or a city.<br>Music, food, travel, and local creators welcome.',
             '<a class="c-btn c-btn-navy" href="/contact?topic=creator">Pitch a collaboration</a>', ['Music', 'Food', 'Travel', 'Local'], 'cream')
    ideas = rows([('A pre-show dining guide.', 'Where to eat before a show at a specific venue, and why.', ''), ('An accessible venue walkthrough.', 'What arriving and moving through the building is actually like.', ''),
                  ('A concert-weekend itinerary.', 'The show as the center of a trip, from arrival to the last night out.', ''), ('A tip you wish you had known.', 'The practical thing that would have changed your night.', '')])
    how = section('cream', 'How it works', 'Clear terms before anything starts.', '<p class="c-body">Tell us the audience, the location or tour, the format, the timing, and your rates. Deliverables, rights, pay, and disclosures are agreed before work starts.</p><p class="c-body">An inquiry is not an invitation, a paid project, tickets, or travel.</p><div class="c-actions"><a class="c-link" href="/contact?topic=creator">Pitch a collaboration</a></div>', narrow=True)
    return '<main id="main-content" class="c-page">' + h + section('white', 'Ideas worth discussing', 'A real night. Your perspective.', ideas) + how + close() + '</main>'

# ----- partners -----
PARTNER = {
  'partner-restaurants': ('Restaurants and bars', 'Be part of their plans<br>before the show.', 'Help fans choose a meal or a drink that fits the venue and the evening.',
      'A concert menu, a reservation window, or a clearly defined dining benefit.', 'Introduce your business while fans are deciding where to eat. Agree on the venue, dates, placement, and action before launch.', 'Reservations, offer uses, or tracked visits to your booking page.'),
  'partner-hotels': ('Hotels', 'Give fans a reason<br>to stay the night.', 'Make a concert trip easier with a stay that works for the venue and the date.',
      'A concert rate, late checkout, or an included parking benefit with clear conditions.', 'Present a relevant stay to fans planning around nearby venues. Start with selected dates or one property, with scope agreed in advance.', 'Tracked booking-link visits; bookings only where your reporting supports attribution.'),
  'partner-venues': ('Venues', 'Help fans<br>arrive informed.', 'Put your published guidance within reach of fans planning their visit.',
      'Current entry rules, useful arrival information, or an optional parking or hospitality offer.', 'Improve the information fans find before arrival. Approved venue access supports guide updates and event timing; commercial placements are agreed separately.', 'Guide visits and arrival-link activity where tracking is available.'),
  'partner-artists': ('Artists and tours', 'Carry the connection<br>beyond the ticket.', 'Give fans useful information and a reason to engage around your tour dates.',
      'Confirmed tour information, a merch benefit, or an authorized fan-access offer.', 'Connect a benefit to your tour or selected venues. Work with Concerto on the relevant dates, source material, and fan action.', 'Tour-page activity and tracked offer-link visits where available.'),
}
STEPS = [('Step one', 'Tell us the fit.', 'Share your business, audience, location or tour, and an initial idea. An inquiry is not a commitment.'),
         ('Step two', 'Agree on the details.', 'We review the fan benefit, dates, placements, responsibilities, pricing if applicable, and what can be measured.'),
         ('Step three', 'Prepare and review.', 'Provide the approved copy, links, eligibility, and redemption instructions. The Partner Console lets you prepare an offer; publication follows review.'),
         ('Step four', 'Launch and learn.', 'Activate the agreed placement, keep the offer current, and review available results. Reach, bookings, and sales are not guaranteed.')]

def partners_hub():
    """Concerto Partners: a restaurant or hotel leads the Nearby row for its venue in the app,
    leads the same row on the venue page online, and is suggested first by Concerto AI and when Concerto plans a fan’s night.
    An optional Perk adds a star; tapping it shows the offer. Venues by conversation."""
    h = hero('Concerto Partners', 'Welcome Concertgoers<br>To Your Business.',
             'Connect with guests as they plan the evening around their concert. When fans save a show, Concerto shows them restaurants, hotels, and things to do near the venue, and paid partners are listed first.',
             '<a class="c-btn c-btn-navy" href="/partners/restaurants#join">For Restaurants</a><a class="c-btn c-btn-line" href="/partners/hotels#join">For Hotels</a>',
             ['Restaurants $99 a month', 'Hotels $299 a month', 'Live in minutes'], 'gold')
    why = partners_why('restaurants and hotels')
    what = section('white', 'What you get', 'First in the row<br>for your venue.', rows([
        ('First in Nearby Restaurants or Nearby Hotels.', 'Your place leads the row for your venue in the Concerto app, on the venue’s page and in Your Night for every show there. With more than one partner at a venue, the order rotates daily.', ''),
        ('First on the website and in answers.', 'Your place also leads its Nearby row on your venue’s page on concertocity.com, with its photo, and Concerto AI and Re-plan My Night suggest it first when fans ask where to eat or stay.', ''),
        ('The same card as every place around you.', 'Your photo from your Google listing, your price, and your distance from the venue. Tapping it opens directions.', ''),
        ('An optional Perk.', 'Add an offer, like a free dessert on show nights. A star appears on your card, and signed-in fans tap it to see the offer.', '')]))
    how = section('cream', 'How it works', 'Three steps.', rows([
        ('Pick your venue.', 'Search for your restaurant or hotel near any of Concerto’s 1,000+ venues worldwide. Your address, location, and photo fill in from Google.', ''),
        ('Add an offer if you want one.', 'Optional. Add an offer and your reservation or booking link. Fans who tap your star see the offer and can go straight to your link.', ''),
        ('Pay, and you’re live.', 'Restaurants are $99 a month and hotels $299 a month, with savings on annual plans and no commissions or booking fees. You’re live within minutes, and each month you see how many fans viewed and tapped your card.', '')]))
    note = section('white', 'Where it shows', '', '<p class="c-statement">In the app, on your venue’s page online, and in Concerto AI and fans’ planned nights.<br>Always labeled Concerto Partner.</p>', narrow=True)
    others = section('cream', 'Venues', 'Run a venue?',
                     '<p class="c-body">Venues can work with Concerto to keep their guide accurate and to share event-day updates with fans who saved a show. <a class="c-link" href="/partners/venues">Venue partnerships</a></p>', narrow=True)
    end = section('white', 'Questions', 'Questions about<br>Concerto Partners?',
                  '<p class="c-body">Email <a href="mailto:partners@concertocity.com">partners@concertocity.com</a>. Jayce, Concerto&#8217;s founder, answers every message himself.</p>'
                  '<p class="c-actions"><a class="c-btn c-btn-navy" href="/partners/restaurants#join">For restaurants</a> <a class="c-btn c-btn-line" href="/partners/hotels#join">For hotels</a></p>', narrow=True)
    return '<main id="main-content" class="c-page">' + h + why + proof_strip() + what + how + note + others + end + '</main>'

def partners_why(kind='restaurants and hotels'):
    """Why a partner spot is worth paying for, in the founder's terms: fans find Concerto by looking
    up their venue, and where to eat and stay is the very next decision. Shared by all partner pages."""
    nxt = {'restaurants and hotels': 'where to eat and where to stay', 'restaurants': 'where to eat', 'hotels': 'where to stay'}[kind]
    return ('<section class="c-section c-cream" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Why it works') +
            '<h2 class="c-h2">Fans come for the venue.<br>Then they <span class="no-widow">plan the night.</span></h2></div><div>'
            '<p class="c-body">Fans find Concerto when they look up their venue before a show: the bag policy, parking, when doors open. Those searches already bring Concerto about '
            f'{PROOF_DAY} Google search appearances a day, ten times as many as in July.</p>'
            f'<p class="c-body">Once a fan knows what they can bring, the next thing they decide is {nxt}. The same page answers it, and Concerto Partners come first.</p>'
            '</div></div></section>')

PARTNER_V2 = {
    'partner-venues': dict(kicker='Venues', h1='Work with Concerto<br>on your venue guide.',
        lead='Fans use Concerto to plan their visit to 1,000+ venues worldwide: bag rules, entry, parking and rideshare. Work with us to keep your guide accurate and to reach fans before they arrive.',
        chips=['Accurate venue guides', 'Fans before they arrive', 'Custom partnerships'],
        rows=[('Keep your guide accurate.', 'Send us your current bag policy, entry, parking and rideshare details, and we&rsquo;ll update your guide in the app and on concertocity.com.'),
              ('Reach fans before they arrive.', 'Share event-day updates, like doors, set times or parking changes, with fans who saved a show at your venue.'),
              ('Promote what you offer.', 'Feature parking, premium seating, food and drink or hospitality to fans planning their visit.')],
        form_title='Tell us about<br>your venue.'),
    'partner-artists': dict(kicker='Artists and tours', h1='Work with Concerto<br>on your tour.',
        lead='Fans use Concerto to follow tours, check setlists and plan their night at each venue. Work with us to keep your tour accurate and to reach fans going to your shows.',
        chips=['Accurate tour pages', 'Fans going to your shows', 'Custom partnerships'],
        rows=[('Keep your tour page accurate.', 'Send confirmed dates, set times and setlist details, and we&rsquo;ll keep your tour page current in the app and on concertocity.com.'),
              ('Reach fans going to your shows.', 'Share tour news, merch or VIP information with fans who saved one of your shows.'),
              ('Promote a fan offer.', 'Feature a merch discount, presale or fan experience for Concerto members on your tour page.')],
        form_title='Tell us about<br>your tour.'),
}

def partner_page(key, form_html):
    c = PARTNER_V2.get(key)
    if c:  # venues and artists: plain, conversation-based partnerships
        h = hero(c['kicker'], c['h1'], c['lead'], '<a class="c-btn c-btn-navy" href="#interest">Get in touch</a><a class="c-link" href="/partners">All partnerships</a>', c['chips'], 'gold')
        what = section('white', 'What we can do together', 'Three ways to work<br>with Concerto.', rows([(t, b, '') for t, b in c['rows']]))
        how = section('cream', 'How it works', 'A conversation first.',
                      '<p class="c-body">Send us a note with what you have in mind. We&rsquo;ll reply by email to talk through the details, including pricing if it applies. There&rsquo;s no commitment until we both agree.</p>', narrow=True)
        form = (f'<section class="c-section c-white" id="interest"><div class="c-wrap c-split"><div>{eyebrow("Get in touch")}<h2 class="c-h2">{c["form_title"]}</h2>'
                '<p class="c-body">Questions first? Email <a href="mailto:partners@concertocity.com">partners@concertocity.com</a>.</p></div>'
                f'<div class="c-form">{form_html}</div></div></section>')
        return '<main id="main-content" class="c-page">' + h + what + how + form + '</main>'
    kicker, h1, lead, fans, explore, success = PARTNER[key]
    h = hero(kicker, h1, lead, '<a class="c-btn c-btn-navy" href="#interest">Get in touch</a><a class="c-link" href="/partners">All partnerships</a>', [], 'gold')
    form = (f'<section class="c-section c-cream" id="interest"><div class="c-wrap c-split"><div>{eyebrow("Get in touch")}<h2 class="c-h2">Tell us what you have in mind.</h2>'
            f'<p class="c-body">We&rsquo;ll reply by email.</p></div><div class="c-form">{form_html}</div></div></section>')
    return '<main id="main-content" class="c-page">' + h + form + '</main>'

def contact_page(form_html):
    h = hero('Contact', 'Let’s get you to<br>the right place.', 'Questions about your concert night, an idea for a collaboration, or a company inquiry. Start here.', '', ['support@concertocity.com', 'partners@concertocity.com'], 'cream')
    routes = ('<dl class="c-facts-list">'
              f'<div><dt>App support</dt><dd>{mail("support@concertocity.com")} or the <a href="/help">Help Center</a></dd></div>'
              f'<div><dt>Business</dt><dd>Write to {mail("partners@concertocity.com")}</dd></div>'
              '<div><dt>Media, creators, investors</dt><dd>Use the form, and pick the topic that fits</dd></div></dl>')
    form = f'<section class="c-section c-white"><div class="c-wrap c-split"><div>{eyebrow("How can we help?")}<h2 class="c-h2">Three ways in.</h2>{routes}</div><div class="c-form">{form_html}</div></div></section>'
    return '<main id="main-content" class="c-page">' + h + form + '</main>'

# ----- product and utility -----
def near_me():
    h = hero('Near Me', 'Concerts near you<br>this week.', 'Explore music shows in the next seven days and their venue guides. Change the city to look somewhere else. In the Concerto app, Places also explores dining, hotels and things to do near a venue.',
             store_button('website-near-me', tone='white'), ['Venue guides linked'], 'navy')
    live = ('<section class="c-section c-white c-live" data-live-near aria-labelledby="near-h"><div class="c-wrap">'
            '<p class="c-eyebrow">This week</p><h2 class="c-h2 c-h2-sm" id="near-h">Shows near <span data-live-city>you</span></h2>'
            '<p class="c-body" data-live-sub>Music shows in the next seven days, sorted by date.</p>'
            '<form class="c-live-form" data-live-form role="search"><label class="c-sr" for="near-city">City</label>'
            '<input id="near-city" type="search" placeholder="Try another city" autocomplete="address-level2"><button type="submit">Find Shows</button></form>'
            '<div class="live-rail" data-live-rail aria-live="polite"><div class="live-skeleton"></div><div class="live-skeleton"></div><div class="live-skeleton"></div><div class="live-skeleton"></div></div>'
            '<noscript><p class="c-body">Turn on JavaScript to see shows near you, or open Near Me in Concerto.</p></noscript>'
            '<p class="c-qa-note">Tap a show to open it in Concerto, or open its venue guide for bag rules, doors, and parking.</p></div></section>')
    r = rows([('Find a show.', 'See what is on near you, by date.', '<a class="c-link" href="/tours">Browse tours</a>'),
              ('Save it.', 'Save your concert in the app for Your Night: a suggested evening with the venue’s rules, the setlist, dining and transportation.', '<a class="c-link" href="/your-night">How Your Night works</a>'),
              ('Know the venue.', 'Every venue guide is researched from official sources and dated.', '<a class="c-link" href="/venues">Browse venues</a>'), ('Explore Places In The App.', 'Choose a venue in Near Me to find dining, hotels and things to do. Add a place to Your Night when you have an upcoming saved show there.', '<a class="c-link" href="/download">Get Concerto</a>')])
    return '<main id="main-content" class="c-page">' + h + live + section('cream', 'How it works', 'From a show near you to Your Night.', r) + close() + '</main>'

def perks_page():
    h = hero('Concerto Perks', 'Something extra<br>for your night.', 'Discover available benefits from Concerto Partners, with the details to use them. Eligible signed-in guests can access Perks with a free account. Availability depends on the offer, venue, tour and dates.', '', ['Offered by Concerto Partners', 'Always labeled'], 'gold')
    live = section('white', 'Available Perks', 'What is on right now.', '<div class="c-perks" data-live-perks aria-live="polite"><p class="c-body">Loading current partner benefits…</p><noscript><p class="c-body">Enable JavaScript to check current availability, or open Concerto.</p></noscript></div>')
    before = section('cream', 'Before you use one', 'Know what is included.', '<p class="c-body">Read each offer’s eligibility, dates, conditions and redemption instructions. Paid partner listings are clearly labeled; not every partner has an active Perk.</p>', narrow=True)
    return '<main id="main-content" class="c-page">' + h + live + before + close() + '</main>'

def search_page():
    h = hero('Ask Concerto', 'Ask about<br>your show.', 'Search venues, tours, and setlists, or ask a question. Answers come from Concerto’s venue guides and tour data, with the source linked.', ask_bar(), None, 'cream', 'c-hero-hub')
    answer = '<div class="c-answer" data-ask-answer hidden aria-live="polite"></div>'
    return '<main id="main-content" class="c-page">' + h + '<section class="c-section c-white c-search-section"><div class="c-wrap">' + answer + '<div data-site-search-results class="site-search-results c-search-results" aria-live="polite"><p class="c-body">Try an artist, tour, venue, or city.</p></div></div></section></main>'

def credits_page():
    """One page for every source, credit and notice, so the guides themselves stay clean."""
    P = lambda *x: list(x)
    return ('<main id="main-content" class="c-page">'
            + hero('Company', 'Sources And Credits.', 'Where Concerto’s information comes from, and the notices that go with it.', '', None, 'cream', 'c-hero-simple')
            + app_doc('venues', 'Venue Guides', P('Bag policies, entry, parking, accessibility and other venue details are researched from each venue’s own official pages. Every guide shows the date it was last checked.',
                'Rules can change, and a venue’s staff make the final call at the door. If something looks wrong, use Report Wrong Info on that page and it will be checked.'))
            + app_doc('shows', 'Tour Dates And Tickets', P('Event dates, times and ticket links are provided by <a href="https://www.ticketmaster.com" rel="noopener" target="_blank">Ticketmaster</a>. The time shown is the show time unless a page says otherwise.',
                'Buying a ticket happens on the seller’s own site, under the seller’s terms. Concerto does not sell tickets.'))
            + app_doc('setlists', 'Setlists', P('Each setlist shows the show and date it was reported from, or says that it is an official tour playlist. Setlists in Medley’s Community are added and confirmed by fans who were there.',
                'Artists change songs and their order from night to night, so a setlist is a guide to what a tour has been playing, not a promise for your show.'))
            + app_doc('places', 'Places And Photos', P('Restaurants, hotels and things to do near a venue, and many venue photos, are powered by Google Maps. Walking and driving times are estimates.',
                'In some cities, nearby places come from OpenStreetMap: © OpenStreetMap contributors, available under the <a href="https://www.openstreetmap.org/copyright" rel="noopener" target="_blank">Open Database License</a>.',
                'Places marked as partners have added their own details.'))
            + app_doc('hotel-links', 'Hotel Links', P('The See Hotels link on a venue page opens a hotel search through Stay22. If you book, Concerto may earn a commission, at no extra cost to you. It is always labeled as a partner link.'))
            + app_doc('music', 'Music', P('Songs open in Apple Music or Spotify, whichever you choose. Saving a setlist as a playlist works with Apple Music and needs an Apple Music subscription. Concerto, Medley and Reprise are not affiliated with or endorsed by Apple or Spotify.'))
            + app_doc('independence', 'Independence', P('Concerto LLC is independent from artists, venues, teams, promoters and ticket sellers. Names of artists, tours and venues are used only to identify them.'))
            + app_doc('trademarks', 'Trademarks', P('Apple, the Apple logo, iPhone, App Store and Apple Music are trademarks of Apple Inc. Spotify is a trademark of Spotify AB. Google Play, the Google Play logo, Android and Google Maps are trademarks of Google LLC. Ticketmaster and all other names and marks belong to their owners.',
                'From the Concert to the City is a registered trademark of Concerto LLC.'))
            + app_doc('contact', 'Questions', P('For a correction or a rights question, write to <a href="mailto:support@concertocity.com">support@concertocity.com</a>.'))
            + '</main>')

BUSINESS_ADDR = 'Concerto LLC, 5473 Blair Rd Ste 100, Dallas, TX 75231'

def cookies_page():
    """/cookies: what the website stores in a browser, and the one choice a visitor has."""
    P = lambda *x: list(x)
    return ('<main id="main-content" class="c-page">'
            + hero('Legal', 'Cookie Policy.', 'What the Concerto website stores in your browser, and how to change your choice.', '', ['Effective November 30, 2026'], 'cream', 'c-hero-doc')
            + app_doc('choice', 'Your Choice', P('The first time you visit, Concerto asks whether it may use analytics cookies. Nothing is set for analytics until you choose Accept. If you choose Decline, the website works the same.',
                '<button type="button" class="c-link c-cookie-change" data-cookie-settings>Change My Cookie Choice</button>'))
            + app_doc('analytics', 'Analytics Cookies', P('If you accept, Google Analytics sets cookies named _ga and _ga_GBM2Z91QJX. They last up to two years and tell Concerto which pages are visited and roughly where visitors come from. Concerto does not use them for advertising.'))
            + app_doc('needed', 'What Is Stored Without Asking', P('Your cookie choice is saved in your browser so you are not asked on every page.',
                'If you sign in on the website, your sign-in is kept in your browser so you stay signed in.',
                'The website also counts page views and taps on app download buttons with a random ID kept in your browser. It is not a cookie, and it is not tied to your name, account or location.'))
            + app_doc('others', 'Other Websites', P('Links to Ticketmaster, Apple, Google Play, Spotify, Uber, Lyft and hotel search through Stay22 open those companies’ own websites, which set their own cookies under their own policies.',
                'Fonts are loaded from Google Fonts, which receives your IP address to deliver them and does not set cookies.'))
            + app_doc('apps', 'The Apps', P('The Concerto, Medley and Reprise apps do not use cookies. What they collect is described in the <a href="/privacy">Privacy Policy</a>.'))
            + app_doc('contact', 'Questions', P(f'Write to <a href="mailto:support@concertocity.com">support@concertocity.com</a>, or by mail to {BUSINESS_ADDR}.'))
            + '</main>')

def refunds_page():
    """/refunds: who refunds what, in one place. It restates the Terms; it does not add to them."""
    P = lambda *x: list(x)
    return ('<main id="main-content" class="c-page">'
            + hero('Legal', 'Refund Policy.', 'Who to ask for a refund, and what to expect.', '', ['Effective November 30, 2026'], 'cream', 'c-hero-doc')
            + app_doc('free', 'What Is Free', P('Concerto, Medley and Reprise are free to download and use. Venue guides, tours, setlists, Your Night, and albums and cards in Reprise cost nothing.'))
            + app_doc('apps', 'Paid Features In The Apps', P('These are bought inside the apps and billed by the app store you bought through, not by Concerto. The store decides refunds under its own rules, and Concerto cannot issue or deny one.',
                'On iPhone, request a refund from Apple at <a href="https://reportaproblem.apple.com" rel="noopener" target="_blank">reportaproblem.apple.com</a>. On Android, request one from Google Play in your order history.',
                'If something you paid for did not work, write to <a href="mailto:support@concertocity.com">support@concertocity.com</a> first. Most problems can be fixed the same day.'))
            + app_doc('cancel', 'Cancelling Concerto+', P('Concerto+ renews each year until you cancel. Cancel in your app store’s subscription settings. Cancelling stops the next renewal, and you keep Concerto+ until the end of the year you paid for.'))
            + app_doc('partners', 'Concerto Partners', P('Partner listings are billed on this website through Stripe. A Partner can cancel at any time from the link in its receipt or by writing to <a href="mailto:partners@concertocity.com">partners@concertocity.com</a>. The listing stays up through the period already paid for.',
                'Payments for a period that has started are not refunded, except where the <a href="/terms">Terms of Service</a> or the law say otherwise. If Concerto removes a listing, the unused part of that period is refunded.'))
            + app_doc('tickets', 'Tickets And Hotels', P('Concerto does not sell tickets or hotel rooms. A ticket or booking made through a link on Concerto is bought from that seller, and its refund rules apply.'))
            + app_doc('contact', 'Questions', P(f'Write to <a href="mailto:support@concertocity.com">support@concertocity.com</a>, or by mail to {BUSINESS_ADDR}.'))
            + '</main>')

def download_page():
    """/download: phones go straight to their store (js/public-v6.js); everyone else gets the QR code and both badges."""
    actions = (f'<div class="c-close-row c-dl-row">{store_button("website-download")}'
               '<img class="c-qr" src="/img/download-qr.png" width="120" height="120" alt="QR code: download Concerto for iPhone or Android"></div>'
               '<p class="c-dl-fine">On a computer? Point your phone camera at the code.</p>')
    return simple('Download', 'Concerto is free on<br>iPhone and Android.', 'Discover concerts, explore venue guides and setlists, plan your evening with Your Night and keep your concert history in Passport.', actions)

# ----- the sister apps: one page each, "by Concerto" -----
# Each page says what the app is, links to it, and carries that app's privacy notes (and, for
# Medley, its community rules) at the bottom, so the apps can link straight to those sections.
# The App Store link is a switch in data/family.json: empty means "Coming Soon", a real
# apps.apple.com address turns the badge on (js/public-v6.js). The apps read the same switch.
def app_icon(app):
    """Images under /img are cached for a year, so the icon's file name carries a fingerprint of
    its contents. A new icon gets a new name and shows up at once; delete the old file when you
    add one."""
    import glob as _g, os.path as _o
    hits = _g.glob(_o.join(_o.dirname(_o.dirname(_o.abspath(__file__))), 'img', 'apps', app + '-icon.*.png'))
    if len(hits) != 1:
        raise SystemExit(f'img/apps needs exactly one {app}-icon.*.png, found {len(hits)}: {sorted(_o.basename(h) for h in hits)}')
    return '/img/apps/' + _o.basename(hits[0])

def sister_link(app, name):
    return (f'<div class="c-applink" data-app="{app}">'
            f'<img class="c-appicon-sm" src="{app_icon(app)}" width="72" height="72" alt="{name} app icon">'
            + app_store_slot(app, name) + '</div>')

def app_points(items):
    return '<div class="c-points">' + ''.join(f'<div><h3>{e(h)}</h3><p>{t}</p></div>' for h, t in items) + '</div>'

def app_doc(anchor, title, paras):
    return (f'<section class="c-section c-white c-doc-section" id="{anchor}"><div class="c-wrap c-doc"><h2>{e(title)}</h2>'
            + ''.join(f'<p>{t}</p>' for t in paras) + '</div></section>')

def family_section(name, body):
    return ('<section class="c-section c-cream" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('From the creator of Concerto')
            + '<h2 class="c-h2">One Account,<br>Three Apps.</h2></div>'
            f'<div><p class="c-body">{body}</p>'
            '<div class="c-actions"><a class="c-link" href="/features">See Concerto</a><a class="c-link" href="/reprise">Reprise</a><a class="c-link" href="/medley">Medley</a></div></div></div></section>')

def app_logo(app, name, w):
    return f'<img class="c-applogo" src="/img/apps/{app}-wordmark.png" width="{w}" height="220" alt="{name}">'

def app_shots(app, shots):
    """A row of phones under the hero: the app itself, in the same frame the Features page uses."""
    return ('<section class="c-section c-white c-appshots-section" data-reveal><div class="c-wrap"><div class="c-appshots">'
            + ''.join(f'<figure><img src="/img/apps/{app}-{k}.webp" width="657" height="1353" loading="lazy" alt="{e(alt)}"><figcaption>{e(cap)}</figcaption></figure>' for k, cap, alt in shots)
            + '</div></div></section>')

def app_steps(title, steps):
    return section('cream', 'How it works', title, rows([(h, t, '') for h, t in steps]))

def app_accordion(title, questions, docs):
    """Questions first, then the policies, each closed until asked for. A policy keeps its own
    anchor (#privacy, #rules), and js/public-v6.js opens it when a link lands on that anchor,
    so the links inside the apps still go straight to the right place."""
    qa = ''.join(f'<details class="c-acc-item"><summary>{e(q)}</summary><div class="c-acc-body"><p>{a}</p></div></details>' for q, a in questions)
    pol = ''.join(f'<details class="c-acc-item c-acc-doc" id="{anchor}"><summary>{e(name)}</summary><div class="c-acc-body">'
                  + ''.join(f'<p>{t}</p>' for t in paras) + '</div></details>' for anchor, name, paras in docs)
    return ('<section class="c-section c-white" id="questions" data-reveal><div class="c-wrap c-narrow">' + eyebrow('Questions and policies')
            + f'<h2 class="c-h2">{title}</h2><div class="c-acc">{qa}</div>'
            + '<h3 class="c-acc-head">Policies</h3>' + f'<div class="c-acc">{pol}</div></div></section>')

def reprise_page():
    h = hero('By Concerto', 'Relive Your Shows<br>And Trips.',
             'Bring your photos together and make something personal to keep or share. Reprise turns the photos from a concert or a trip into an album. From there you can make a card to share, send the photos to friends, or publish them to your own website.',
             sister_link("reprise", "Reprise"), None, 'navy', crumbs=app_logo('reprise', 'Reprise', 737))
    shots = app_shots('reprise', [
        ('home', 'Your Albums', 'The Reprise home screen with a concert album and a trip album'),
        ('album', 'One Album Per Show Or Trip', 'An album for a concert with its date, venue, seat and photos'),
        ('studio', 'Make A Card', 'The card editor, with the card filling the screen and tools along the bottom'),
        ('finish', 'Share Or Save', 'A finished card ready to share to Instagram'),
    ])
    what = ('<section class="c-section c-white" data-reveal><div class="c-wrap">' + eyebrow('What it does') + '<h2 class="c-h2">Your Photos, Sorted<br>Into Albums.</h2>'
            + app_points([
                ('Albums For Every Show And Trip', 'Choose your photos and Reprise groups them into an album, with the place and the dates filled in from the photos themselves.'),
                ('A Card Worth Sharing', 'Pick a layout, then change the photos, words, colors and lettering. Cards are sized for Instagram, TikTok and Messages.'),
                ('Your Own Website', 'Have a WordPress site or travel blog? Send photos from any album straight to it, resized, with captions.'),
                ('Simple By Design', 'Everything starts from the album. Open one, choose what you want to do with it, and Reprise takes you to that step.'),
            ]) + '</div></section>')
    steps = app_steps('Five Steps,<br>Start To Finish.', [
        ('Start An Album', 'Tap New Album and choose your photos. Reprise reads where and when they were taken and makes an album for that show or trip.'),
        ('Open The Album', 'You see its details and photos, and what you can do with it: Create, Share The Photos, or Send To Your Website.'),
        ('Make A Card', 'Tap Create, pick what it is for (an Instagram Story, a post, TikTok or a square), then pick a layout.'),
        ('Make It Yours', 'The card fills the screen. Tap Layout, Photos, Words, Colors, Details or Stickers along the bottom to change it.'),
        ('Share Or Save', 'Tap Next, then Share to send the card to any app, or Save to keep it in Photos.'),
    ])
    fam = family_section('Reprise', 'Reprise uses the same account as Concerto and Medley. A show you saved in Concerto is ready in Reprise the morning after, with the artist, venue, date, your seat and the setlist already in place. A Concerto+ membership includes Reprise+, and Reprise+ includes Concerto+.')
    plus = ('<section class="c-section c-white" data-reveal><div class="c-wrap c-split"><div>' + eyebrow('Reprise+') + '<h2 class="c-h2">Free To Use.<br>More If You Want It.</h2></div>'
            '<div><p class="c-body">Albums, cards, sharing and website uploads are free. Reprise+ adds more lettering, stickers, and cards without the small Reprise line.</p>'
            '<p class="c-body">An Album Pass unlocks the same for one album. Prices are shown in the app before you buy.</p></div></div></section>')
    acc = app_accordion('Good To Know.', [
        ('Do I have to sign in?', 'No. Reprise works in full without an account. Signing in brings your Concerto shows and your membership, and keeps your albums’ details for a new phone.'),
        ('How does Reprise work with Concerto?', 'They share one account. A show you saved in Concerto appears on the Reprise home screen under Your Shows after it happens, with Start Album beside it. The artist, venue and date are filled in for you.'),
        ('Can I put the setlist on a card?', 'Yes. In a show’s album, tap Create and choose Setlist Poster. Reprise fills in the songs for the tours it knows, so there is nothing to type.'),
        ('How does Reprise work with Medley?', 'A show’s album has See The Setlist In Medley, which opens that setlist in Medley, where each song opens in Apple Music or Spotify.'),
        ('How do I post to Instagram or TikTok?', 'Make a card, tap Next, then Share, and choose Instagram or TikTok from the list. There is nothing to connect or sign in to: your iPhone hands the card to that app.'),
        ('Which websites can I send photos to?', 'WordPress sites, such as a travel blog. Open an album and tap Send To Your Website. Reprise resizes the photos, adds your watermark if you set one, and uploads them to your site’s media library with captions.'),
        ('Where are my photos kept?', 'On your iPhone. Reprise does not upload them anywhere unless you send them to your own website or share them yourself.'),
        ('I have Concerto+. Do I have Reprise+?', 'Yes. One membership covers both. Sign in with the same account in each app.'),
    ], [('privacy', 'Reprise Privacy', [
        'Effective Date: November 17, 2026',
        '<strong>Your photos stay on your iPhone.</strong> Reprise only opens the photos you choose, or the ones from a date you ask it to find. Albums and cards are made on your phone. Reprise does not upload your photos to Concerto.',
        '<strong>Place names.</strong> If a photo carries a location, Reprise asks Apple’s maps service for the name of that place so the album can be titled. Concerto does not receive or keep it.',
        '<strong>Your website.</strong> If you connect a WordPress site, photos you send go directly from your phone to that site, with the date, place and camera details saved in each photo. Your site password is kept in the iPhone keychain, on your phone only.',
        '<strong>Your account.</strong> Signing in is optional. If you do, Reprise uses the same account as Concerto and Medley: your email address, the shows you saved in Concerto, whether you are a member, and each album’s details (its name, dates, show details and card design, never the photos), so your albums are there on a new phone. An album made without signing in stays on your phone and joins an account only if you add it.',
        '<strong>Purchases.</strong> Reprise+ and the Album Pass are bought through Apple. We receive confirmation that a purchase was made, not your payment details.',
        '<strong>What Reprise does not do.</strong> No advertising, no selling of personal data, and no tracking across other apps or websites.',
        '<strong>Deleting your account.</strong> In Reprise, open Account and choose Delete My Account. That removes the account and everything on it for all three apps. Albums on your phone are removed when you delete the app.',
        'Everything else is covered by the <a href="/privacy">Concerto Privacy Policy</a> and the <a href="/terms">Concerto Terms of Service</a>. Questions: <a href="mailto:support@concertocity.com">support@concertocity.com</a>.',
    ])])
    return '<main id="main-content" class="c-page">' + h + shots + what + steps + fam + plus + acc + '</main>'

def medley_find():
    """Find A Setlist on the Medley page: a search over every setlist page on this site, the latest
    setlists by show date, and the full list. It links to the setlist pages; it does not copy them.
    The index is written into the page, so the search works without another request."""
    index = [[k, v.get('artist') or '', v.get('tour') or '', len(v['songs']), (v.get('source') or {}).get('eventDate') or '']
             for k, v in sorted(LIVE.items(), key=lambda kv: (kv[1].get('artist') or '').lower())]
    # Built outside the f-string below: older Pythons do not allow a backslash inside one.
    index_json = json.dumps(index, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    cards = ''.join(f'<a href="/setlist/{k}" data-growth-action="medley_latest_setlist"><b>{e(v.get("artist"))}</b><small>{e(v.get("tour"))}</small>'
                    f'<em>{songs_word(len(v["songs"]))} · {pretty_date(v["source"]["eventDate"])}</em></a>' for k, v in latest_setlists(6))
    return ('<section class="c-section c-white mx-find" id="find"><div class="c-wrap">' + eyebrow('Setlists') + '<h2 class="c-h2">Find A Setlist</h2>'
            f'<p class="c-body">{len(LIVE)} tours, every song in order. Read any setlist here, or open it in Medley.</p>'
            '<div class="mx-searchbox" data-setlist-find><label class="mx-label" for="mx-q">Search Artists And Tours</label>'
            '<div class="mx-field"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.75" cy="10.75" r="6.75"/><path d="m16 16 4.5 4.5" stroke-linecap="round"/></svg>'
            '<input id="mx-q" type="search" placeholder="Artist or tour" autocomplete="off" autocapitalize="off" spellcheck="false" aria-controls="mx-results"></div>'
            '<p class="mx-count" role="status" data-find-count hidden></p><ul class="mx-results" id="mx-results" data-find-results hidden></ul>'
            '<p class="mx-none" data-find-none hidden>No setlist matches that yet. Check the spelling, or <a href="/setlists">browse all setlists</a>.</p>'
            f'<script type="application/json" data-find-index>{index_json}</script></div>'
            f'<h3 class="mx-sub">Latest Setlists</h3><div class="mx-latest">{cards}</div>'
            '<a class="c-link" href="/setlists" data-growth-action="medley_browse_setlists">Browse All Setlists</a></div></section>')

def medley_page():
    h = hero('By Concerto', 'Setlists And Streams,<br>In One Place.',
             'Explore the songs, share what you heard, and find links to streams. Medley is the quick way to see what an artist is playing on tour. Search an artist, open the setlist, and play any song in Apple Music or Spotify.',
             sister_link("medley", "Medley") + '<a class="c-link" href="#find" data-growth-action="medley_find_setlist">Find A Setlist</a><p class="mx-android">Medley is an iPhone app. Every setlist is free to read here.</p>', None, 'navy', crumbs=app_logo('medley', 'Medley', 744))
    shots = app_shots('medley', [
        ('home', 'Your Shows First', 'The Medley home screen with setlists for saved shows and a list of tours'),
        ('setlist', 'Every Song, In Order', 'A setlist with a Save To Apple Music button'),
        ('community', 'Added By Fans', 'Setlists added and confirmed by fans who were at the show'),
        ('streams', 'Who Is Streaming', 'A list of fans streaming shows on TikTok, YouTube and Instagram'),
    ])
    what = ('<section class="c-section c-white" data-reveal><div class="c-wrap">' + eyebrow('What it does') + '<h2 class="c-h2">Setlists, Community<br>And Streams.</h2>'
            + app_points([
                ('Setlists', 'Search by artist, tour or song. Each setlist says where it came from and when it was last updated. Save the ones you want to keep.'),
                ('Community', 'Fans who were at the show add what was played. When three fans confirm a setlist, it is marked as confirmed.'),
                ('Streams', 'Fans who stream shows are listed by invitation. Each stream opens on the platform it is on. Medley does not host video.'),
                ('Apple Music Or Spotify', 'Tap a song and it opens in the music app you use. On Apple Music, one tap also saves the whole setlist to your library as a playlist.'),
            ]) + '</div></section>')
    steps = app_steps('Five Steps,<br>Start To Finish.', [
        ('Find A Setlist', 'On the Setlists tab, type an artist, a tour or a song. Or scroll: the newest setlists are first.'),
        ('Open It', 'You see every song in order, and a line saying where the setlist came from and when.'),
        ('Play A Song', 'Tap any song. The first time, choose Apple Music or Spotify, and every song opens there from then on. Hold a song to copy its title.'),
        ('Keep It', 'Tap the bookmark to save a setlist. Saved setlists stay at the top of the Setlists tab.'),
        ('Save It To Apple Music', 'Tap Save To Apple Music and the whole setlist is added to your library as a playlist, in the order it was played.'),
    ])
    fam = family_section('Medley', 'Medley uses the same account as Concerto and Reprise. The setlists for the shows you saved in Concerto are at the top of Medley, and from any setlist you can plan the night in Concerto or relive it in Reprise. Reading setlists needs no account.')
    acc = app_accordion('Good To Know.', [
        ('Is Medley free?', 'Yes.'),
        ('Do I need an account?', 'Not to search, read or save setlists. You need one to add or confirm a setlist, report one, or ask to be listed as a streamer.'),
        ('Where do the setlists come from?', 'Each setlist page says so under the artist’s name. Songs and their order can change from show to show.'),
        ('How does a fan setlist get confirmed?', 'When three fans who were there tap I Was There, This Is Right, the setlist is marked as confirmed. A confirmed setlist replaces the reported one for that tour on the Setlists tab.'),
        ('What if a setlist is wrong or abusive?', 'Open it and tap Report. Reports are reviewed within 24 hours. You can also tap Block This Person to stop seeing anything they add, and undo that under Account.'),
        ('How do I get listed as a streamer?', 'On the Streams tab, tap Ask To Be Listed and tell us your handle, the platform and the show. We review each request and reply to the contact you give us.'),
        ('Can I use Spotify?', 'Yes. Tap any song and choose Spotify, and songs open there from then on. You can switch under Account, and when you are signed in the same choice is used in Concerto. Saving a whole setlist as a playlist works with Apple Music.'),
        ('What happens on the day of my show?', 'Medley opens on that show’s setlist, so there is nothing to search for. This works for shows you saved in Concerto.'),
        ('Why does Medley ask Was This The Setlist?', 'The morning after a show you saved, Medley asks once. Tap Yes if it matched, or Something Changed to fix a song. Your answer is how a reported setlist becomes one fans have confirmed.'),
        ('Why did Save To Apple Music miss a song?', 'A few songs are not on Apple Music, such as unreleased songs and some covers. Medley adds the rest and tells you how many it found.'),
    ], [('rules', 'Community Rules And Terms', [
        'Effective Date: November 17, 2026',
        '<strong>Add what was really played.</strong> Only add a setlist for a show you were at. No made-up setlists, guesses, or jokes.',
        '<strong>Be decent.</strong> No abuse, hate, threats, spam, or anything unlawful, in a setlist, a name, or a stream listing.',
        '<strong>Reporting and blocking.</strong> Anyone signed in can report a setlist or block the person who added it. Reports are reviewed within 24 hours. A setlist that several people report is hidden until it has been reviewed. We remove content that breaks these rules and may close the account that added it.',
        '<strong>Streams.</strong> Streamers are listed by invitation after asking to be included. A listing is a link to a stream on another platform; Medley does not host, record, or control it. Streamers are responsible for following the rules of that platform, the venue and the artist.',
        '<strong>Rights holders.</strong> If you are an artist, venue, promoter or their representative and want a setlist or stream listing removed, email <a href="mailto:support@concertocity.com">support@concertocity.com</a> and it will be taken down.',
        '<strong>Where setlists come from.</strong> Medley credits the source of every setlist it shows. Songs and their order can change from show to show.',
        'By using Medley you also agree to the <a href="/terms">Concerto Terms of Service</a>.',
    ]), ('privacy', 'Medley Privacy', [
        'Effective Date: November 17, 2026',
        '<strong>No account needed to read.</strong> Searching and reading setlists, and seeing streams, works without signing in.',
        '<strong>Your account.</strong> Adding or confirming a setlist, reporting, and asking to be listed as a streamer need an account. It is the same account as Concerto and Reprise: your email address, the shows you saved in Concerto, and the setlists you saved in Medley.',
        '<strong>What you add.</strong> Setlists you add, your confirmations and your reports are stored with your account. A setlist you add is shown to everyone without your name or email. You can remove your own setlist at any time.',
        '<strong>Stream requests.</strong> If you ask to be listed, we keep your handle, the platform, and the contact detail you give us so we can reply. The contact detail is never shown in the app.',
        '<strong>Apple Music.</strong> With your permission, Medley adds a playlist to your library when you ask it to. It does not read your library or your listening history.',
        '<strong>What Medley does not do.</strong> No advertising, no selling of personal data, and no tracking across other apps or websites.',
        '<strong>Deleting your account.</strong> In Medley, open Account and choose Delete My Account. That removes the account and everything you added, for all three apps.',
        'Everything else is covered by the <a href="/privacy">Concerto Privacy Policy</a>. Questions: <a href="mailto:support@concertocity.com">support@concertocity.com</a>.',
    ])])
    return '<main id="main-content" class="c-page">' + h + medley_find() + shots + what + steps + fam + acc + '</main>'

def simple(kicker, h1, lead, actions):
    return '<main id="main-content" class="c-page">' + hero(kicker, h1, lead, actions, None, 'cream', 'c-hero-simple') + '</main>'

# ----- documents: Help, FAQ, Privacy, Terms keep their exact text -----
def legacy_body(src):
    m = src.split('<main', 1)[1]; m = m[m.find('>') + 1:]; m = m.split('</main>')[0]
    first = m.find('</section>')
    body = m[first + len('</section>'):] if first >= 0 else m
    body = re.sub(r'\sclass="[^"]*"', '', body); body = re.sub(r'\sstyle="[^"]*"', '', body)
    body = re.sub(r'<h1\b[^>]*>(.*?)</h1>', r'<h2>\1</h2>', body, flags=re.S)
    return body

def doc_page(src, kicker, h1, lead, tone='cream', legal=False):
    eff = re.search(r'Effective(?: Date:)?\s*([A-Z][a-z]+ \d{1,2}, \d{4})', src)
    items = [f'Effective {eff.group(1)}'] if (legal and eff) else None
    # Idempotent: Privacy, Terms, and Help are hand-written files, so on a rebuild the
    # source is our own previous output. Reuse its document body exactly instead of
    # wrapping it again (which nested one level deeper on every build).
    if 'c-doc-section' in src:
        body = src.split('<div class="c-wrap c-doc">', 1)[1].rsplit('</div></section></main>', 1)[0]
    else:
        body = legacy_body(src)
    return '<main id="main-content" class="c-page">' + hero(kicker, h1, lead, '', items, tone, 'c-hero-doc') + f'<section class="c-section c-white c-doc-section"><div class="c-wrap c-doc">{body}</div></section></main>'


def write_app_data():
    """Small data files the app reads instead of the 1.5 MB venue_info map.

    Home and the Venues hub only need a verified flag per venue; a venue page only needs its
    own record. Pulling the whole map for either blocks the JS thread while it parses.
    """
    out = ROOT / 'data'
    verified = {vid: ((rec.get('bagPolicy') or {}).get('verified') or '')
                for vid, rec in INFO.items() if (rec.get('bagPolicy') or {}).get('verified')}
    (out / 'venue_verified.json').write_text(json.dumps(verified, separators=(',', ':')) + '\n')
    per = out / 'venue_info'
    per.mkdir(exist_ok=True)
    for vid, rec in INFO.items():
        (per / f'{vid}.json').write_text(json.dumps(rec, separators=(',', ':'), ensure_ascii=False) + '\n')
    # Older app versions may still open a merged venue by its old slug; give them the current record.
    renames = ROOT / 'data' / 'venue_renames.json'
    for old_id, new_id in (json.loads(renames.read_text()).items() if renames.exists() else []):
        if new_id in INFO:
            (per / f'{old_id}.json').write_text(json.dumps(INFO[new_id], separators=(',', ':'), ensure_ascii=False) + '\n')
    kb = (out / 'venue_verified.json').stat().st_size // 1024
    print(f'app data: venue_verified.json ({kb} KB) and {len(INFO)} per-venue files')

def write_search_index():
    """search-index.json powers BOTH search bars: the website's and the app's. It was a hand-made
    snapshot of 346 venues and 165 tours, so everything added later was unfindable. Rebuild it
    from the real data on every build; keep existing venue types, infer them for new venues."""
    import re as _re
    path = ROOT / 'search-index.json'
    old = {}
    try: old = {v['slug']: v.get('type') for v in json.loads(path.read_text()).get('venues', [])}
    except Exception: pass
    def vtype(name):
        n = name.lower()
        for word, t in (('stadium','Stadium'),('field','Stadium'),('bowl','Stadium'),
                        ('amphithe','Amphitheater'),('pavilion','Amphitheater'),('music center','Amphitheater'),
                        ('arena','Arena'),('center','Arena'),('centre','Arena'),('coliseum','Arena'),('garden','Arena'),
                        ('theatre','Theater'),('theater','Theater'),('hall','Theater'),('ballroom','Club'),('club','Club'),
                        ('festival','Festival'),('fest','Festival')):
            if word in n: return t
        return 'Venue'
    venues = [{'name': v['name'], 'slug': v['id'], 'type': old.get(v['id']) or vtype(v['name'])} for v in VENUES]
    tours = [{'name': t['tourName'], 'slug': t['tourId'], 'artist': t['artist']} for t in TOURS]
    path.write_text(json.dumps({'venues': venues, 'tours': tours}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'search index: {len(venues)} venues, {len(tours)} tours')


def build():
    write_app_data()
    write_search_index()
    legacy = {f: (ROOT / f).read_text() for f in ['help.html', 'faq.html', 'privacy.html', 'terms.html', 'contact.html', 'partner-venues.html', 'partner-restaurants.html', 'partner-hotels.html', 'partner-artists.html']}
    form_of = lambda f: re.search(r'<form.*?</form>', legacy[f], re.S).group(0)
    rewrite('index.html', home()); rewrite('your-night.html', your_night()); rewrite('premium.html', premium());
    set_head('your-night.html', 'Your Night | Your Whole Show on One Page | Concerto', 'Plan a saved concert with Your Night: venue essentials, nearby dining, transportation, the music and the journey home. Free on iPhone and Android.')
    set_head('premium.html', 'Concerto+ | Make Your Night Live', 'Your Night is free. Concerto+ adds departure guidance, Bag Check, Exit Plan and personalized planning. $29.99 a year or $4.99 for one show.',
             [{'@type': 'Offer', 'price': '29.99', 'priceCurrency': 'USD', 'url': 'https://concertocity.com/premium', 'name': 'Yearly'},
              {'@type': 'Offer', 'price': '4.99', 'priceCurrency': 'USD', 'url': 'https://concertocity.com/premium', 'name': 'Show Pass'}])
    set_head('index.html', 'Concerto | Your Concert Night, on One Page', 'Concerto makes concert nights easier: guides to 1,000+ venues worldwide, tour dates and setlists, and things to do around every show. Free on iPhone and Android.')
    rewrite('about.html', about())
    rewrite('venues.html', venues_hub()); rewrite('tours.html', tours_hub()); rewrite('setlists.html', setlists_hub()); rewrite('bagcheck.html', bagcheck())
    rewrite('bags.html', topic_page('bagPolicy', 'Bag policies', 'Concert bag policies,<br>venue by venue.', f'The bag rule at {N_V} venues, from each venue’s published policy, dated.'))
    rewrite('parking.html', topic_page('parking', 'Parking', 'Concert parking,<br>venue by venue.', 'Lots, garages, and routes. From official sources, dated.'))
    rewrite('rideshare.html', topic_page('rideshare', 'Rideshare', 'Drop-off and pickup,<br>venue by venue.', 'Where rideshare goes, before and after. Unconfirmed says unconfirmed.'))
    rewrite('concessions.html', topic_page('concessions', 'Food and drink', 'What is inside,<br>venue by venue.', 'Food, drink, and payment. From official sources, dated.'))
    # Hub titles say what people search for, not a tagline.
    for _rel, _t, _d in [
        ('bags.html', 'Concert Bag Policies by Venue (2026) | Concerto', f'Clear bag rules, size limits, and what you can bring, for {V_COPY} concert venues worldwide. From each venue’s official policy, dated.'),
        ('parking.html', 'Concert Parking by Venue: Lots, Garages & Tips | Concerto', f'Where to park for a concert at {V_COPY} venues worldwide: official lots, garages, and routes, from each venue’s own sources.'),
        ('rideshare.html', 'Uber & Lyft Pickup at Concert Venues | Concerto', f'Rideshare drop-off and pickup spots for concerts at {V_COPY} venues worldwide, from each venue’s official guidance.'),
        ('concessions.html', 'Food & Drink at Concert Venues | Concerto', f'What food and drinks are inside {V_COPY} concert venues worldwide, and how to pay, from official sources.'),
        ('near-me.html', 'Concerts Near Me This Week | Concerto', 'Concerts near you this week, with a guide to every venue: what to bring, parking, and places to eat nearby. Free on iPhone and Android.'),
        ('bagcheck.html', 'Bag Check: Will My Bag Be Allowed? | Concerto', 'Take a photo of your bag and Concerto checks it against the venue’s published bag policy before you leave. Part of Concerto+.'),
        ('tours.html', 'Concert Tours: Dates & Setlists | Concerto', f'{N_T} concert tours with dates, the setlist each tour has been playing, and a guide to every venue.'),
        ('setlists.html', 'Concert Setlists 2026: Every Tour, Song By Song | Concerto', f'Setlists for {N_S} current concert tours, each with its show and date, so you know the songs before the show. Open any song in Apple Music or Spotify.'),
        ('venues.html', 'Concert Venue Guides: Bag Policy, Parking & Entry | Concerto', f'Guides to {V_COPY} concert venues worldwide: bag policy, entry, parking, rideshare, and what’s nearby, from official sources.'),
    ]:
        if (ROOT / _rel).exists(): set_head(_rel, _t, _d)
    for v in VENUES: rewrite(f'venue/{v["id"]}.html', venue_page(v))
    for t in TOURS: rewrite(f'tour/{t["tourId"]}.html', tour_page(t))
    for k, s in LIVE.items(): rewrite(f'setlist/{k}.html', setlist_page(k, s))
    build_area_pages()
    build_blog()
    ensure_page('features.html', 'Concerto Features: Your Night, Venues, Tours, Near Me', 'Discover concerts, explore venue guides, plan Your Night, find nearby places, keep your Passport and explore Concerto+ concert-day guidance.', '/features')
    rewrite('features.html', features())
    _f = (ROOT / 'features.html').read_text()
    (ROOT / 'features.html').write_text(re.sub(re.escape(HEADER_START) + r'.*?<!-- CONCERTO_CHROME_HEADER_END -->', lambda _: header_html('/features'), _f, flags=re.S))
    ensure_page('download.html', 'Download Concerto | Free on iPhone and Android', 'Get Concerto, the concert companion app: venue guides, tour dates and setlists, and your whole show night on one page. Free on iPhone and Android.', '/download')
    rewrite('download.html', download_page())
    ensure_page('reprise.html', 'Reprise by Concerto | Relive Your Shows and Trips', 'Reprise turns the photos from a concert or a trip into an album, a card to share, or photos for your own website. From the creator of Concerto.', '/reprise')
    rewrite('reprise.html', reprise_page())
    ensure_page('cookies.html', 'Cookie Policy | Concerto', 'What the Concerto website stores in your browser, which cookies are optional, and how to change your choice.', '/cookies')
    rewrite('cookies.html', cookies_page())
    ensure_page('refunds.html', 'Refund Policy | Concerto', 'How refunds work for Concerto+, the Show Pass, the Album Pass and Concerto Partners, and who to ask.', '/refunds')
    rewrite('refunds.html', refunds_page())
    ensure_page('credits.html', 'Sources And Credits | Concerto', 'Where Concerto’s venue guides, tour dates, setlists, places and photos come from, with trademark notices, on one page.', '/credits')
    rewrite('credits.html', credits_page())

    ensure_page('medley.html', 'Medley by Concerto | Setlists and Streams', 'Medley is the quick way to see what an artist is playing on tour: search a setlist, open any song in Apple Music or Spotify, and see fans streaming the show. From the creator of Concerto.', '/medley')
    rewrite('medley.html', medley_page())
    for _rel, _path in (('reprise.html', '/reprise'), ('medley.html', '/medley'), ('credits.html', '/about')):   # the shell came from About: give each its own header
        _s = (ROOT / _rel).read_text()
        # The shell also carried Concerto's Smart App Banner. On the Medley page Safari offers Medley.
        if _rel == 'medley.html': _s = _s.replace('<meta name="apple-itunes-app" content="app-id=6744903414">', '<meta name="apple-itunes-app" content="app-id=6835662934">', 1)
        (ROOT / _rel).write_text(re.sub(re.escape(HEADER_START) + r'.*?<!-- CONCERTO_CHROME_HEADER_END -->', lambda _: header_html(_path), _s, flags=re.S))
    _d = (ROOT / 'download.html').read_text()   # the shell came from About: give it its own header
    _d = re.sub(re.escape(HEADER_START) + r'.*?<!-- CONCERTO_CHROME_HEADER_END -->', lambda _: header_html('/download'), _d, flags=re.S)
    (ROOT / 'download.html').write_text(_d)
    ensure_page('founder.html', 'From the Founder | Concerto', 'Why Concerto exists: Jayce Wells on the Eras Tour night that started it, and what it took to build a concert guide to 1,000+ venues.', '/founder')
    rewrite('founder.html', founder());
    rewrite('press.html', press()); rewrite('investors.html', investors()); rewrite('creators.html', creators()); rewrite('partners.html', partners_hub())
    for k in PARTNER:
        # Hand-built pages (scripts/handbuilt/, e.g. the Oct 2026 restaurant partner page) are
        # copied in as written on every build instead of being generated.
        hb = ROOT / 'scripts' / 'handbuilt' / f'{k}.html'
        if hb.exists(): (ROOT / f'{k}.html').write_text(hb.read_text()); continue
        rewrite(f'{k}.html', partner_page(k, form_of(f'{k}.html')))
    rewrite('contact.html', contact_page(form_of('contact.html')))
    rewrite('near-me.html', near_me()); rewrite('search.html', search_page())
    rewrite('help.html', doc_page(legacy['help.html'], 'Help Center', 'Answers, in plain terms.', 'How Concerto works: Discover, Prepare, Experience and Remember. Find answers about membership, partners and your account.'))
    rewrite('faq.html', doc_page(legacy['faq.html'], 'FAQ', 'Questions, answered.', 'Find answers about discovery, Your Night, venue guides, Passport, Concerto+, Partners and Perks.'))
    rewrite('privacy.html', doc_page(legacy['privacy.html'], 'Legal', 'Privacy Policy.', 'What we collect, why, and the controls you have over it.', 'white', True))
    rewrite('terms.html', doc_page(legacy['terms.html'], 'Legal', 'Terms of Service.', 'The rules for using Concerto, in plain sections.', 'white', True))
    # Hand-built in Oct 2026 (paid-partner welcome after Stripe checkout): copied in as written.
    _hb = ROOT / 'scripts' / 'handbuilt' / 'partners-thank-you.html'
    if _hb.exists(): (ROOT / 'partners-thank-you.html').write_text(_hb.read_text())
    else:
        rewrite('partners-thank-you.html', simple('Inquiry received', 'Thank you for<br>reaching out.', 'Concerto will review the fit and contact you at the email you provided if there is a next step. This does not activate a partnership or publish an offer.', '<a class="c-link" href="/partners">Back to Partners</a>'))
    if (ROOT / 'contact-thank-you.html').exists():
        rewrite('contact-thank-you.html', simple('Message received', 'Thank You. We’ve Received Your Message.', 'Thanks for reaching out to Concerto. Your message is in the right place, and we will route it from the details you provided.', '<a class="c-link" href="/">Back to Concerto</a><a class="c-link" href="/about">About the company</a>'))
    ensure_page('night.html', 'A Night Planned with Concerto', 'A concert night planned in Concerto: dinner, doors, the show and the ride home, in one timeline.', '/night')
    _n = (ROOT / 'night.html').read_text()
    (ROOT / 'night.html').write_text(_n.replace('index,follow,max-image-preview:large', 'noindex,follow'))
    rewrite('night.html', night_page())
    rewrite('404.html', simple('Error 404', 'This Page Left<br>Before The Encore.', f'The page you are looking for does not exist or has moved. Everything else is still here, including guides for {V_COPY} venues worldwide.', '<a class="c-btn c-btn-navy" href="/">Return Home</a><a class="c-link" href="/venues">Venue Guides</a><a class="c-link" href="/search">Search</a>'))
    print(f'V8.1 site written: {N_V} venues, {N_T} tours, {len(LIVE)} setlists, and every company, partner, support, and legal page')



def night_page():
    """A night shared from the app. The plan travels inside the link (#...), so nothing is stored
    anywhere and there is nothing to index; js/night.js reads it and fills this page in. Never a
    seat or a ticket: the app leaves those out of the link."""
    return ('<main id="main-content" class="c-page">'
            '<section class="c-night" aria-live="polite"><div class="c-wrap c-narrow">'
            '<p class="c-eyebrow" id="n-eyebrow">A night planned with Concerto</p>'
            '<h1 id="n-artist">Your night</h1><p class="c-lead" id="n-when"></p>'
            '<ol class="c-night-list" id="n-stops"></ol>'
            '<p class="c-night-empty" id="n-empty" hidden>This link is missing its plan. Ask for it again, or plan your own night in Concerto.</p>'
            # Shown only when the link carries the show: one tap saves the same show in the app, or opens the store.
            '<p class="c-night-going" id="n-going" hidden><a class="c-link" id="n-save" href="' + STORE('website-night-save') + '" rel="noopener">Going too? Save this show in Concerto</a></p>'
                        '<div class="c-actions c-night-actions">' + store_button('website-night') + '<a class="c-link" href="/your-night">How Your Night works</a></div>'
            '<p class="c-night-note">Seats and tickets stay private to the person who shared this.</p>'
            '</div></section></main><script src="/js/night.js" defer></script>')


def set_head(rel, title, desc, offers=None):
    """Update a page's title, description, and social tags in place. The rest of the head stays byte for byte.
    offers: replaces the Product offers in the page's structured data (Concerto+ pricing)."""
    import re as _re, html as _h
    path = ROOT / rel
    src = path.read_text()
    t, d = _h.escape(title, quote=True), _h.escape(desc, quote=True)
    src = _re.sub(r'<title>.*?</title>', lambda m: f'<title>{t}</title>', src, count=1, flags=_re.S)
    for pat, val in ((r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{d}">'),
                     (r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{t}">'),
                     (r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{d}">'),
                     (r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{t}">'),
                     (r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{d}">')):
        src = _re.sub(pat, lambda m, v=val: v, src, count=1)
    if offers is not None:
        src = _re.sub(r'"offers": \[[^\]]*\]', lambda m: '"offers": ' + json.dumps(offers), src, count=1)
        src = _re.sub(r'("@type": "Product", "name": "Concerto\+", "description": )"[^"]*"', lambda m: m.group(1) + json.dumps(desc), src, count=1)
    path.write_text(src)

# ---------------- writer ----------------
def ensure_page(rel, title, desc, path):
    """A new page takes About's shell with its own head: title, description, canonical, social."""
    import re as _re, html as _h
    src = (ROOT / 'about.html').read_text()
    url = f'https://concertocity.com{path}'
    t, d = _h.escape(title, quote=True), _h.escape(desc, quote=True)
    src = _re.sub(r'<title>.*?</title>', f'<title>{t}</title>', src, count=1, flags=_re.S)
    src = _re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{d}">', src, count=1)
    src = _re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', src, count=1)
    src = _re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{t}">', src, count=1)
    src = _re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{d}">', src, count=1)
    src = _re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', src, count=1)
    (ROOT / rel).write_text(src)


def rewrite(rel, main):
    path = ROOT / rel
    src = path.read_text()
    i = src.find('<main'); j = src.find(FOOTER_START)
    if i < 0 or j < 0: raise SystemExit(f'{rel}: missing main or footer marker')
    main = re.sub(r'(<h2 class="c-h2"[^>]*>)(.*?)(</h2>)', lambda m: m.group(1) + tc(m.group(2)) + m.group(3), main, flags=re.S)
    src = src[:i] + main + src[j:]
    src = src.replace('<body class="public-site">', '<body class="public-site v8">', 1)
    path.write_text(src)

def restyle(rel):
    path = ROOT / rel
    if not path.exists(): return
    src = path.read_text()
    # No imitation app UI anywhere: drop any card a previous version inserted.
    src = re.sub(r'<figure class="night-card[^"]*"[^>]*>.*?</figure>', '', src, flags=re.S)
    if 'class="public-site v8"' not in src:
        src = src.replace('<body class="public-site">', '<body class="public-site v8 v8-legacy">', 1)
    path.write_text(src)

def _build_v8_0():
    rewrite('index.html', home()); rewrite('your-night.html', your_night()); rewrite('premium.html', premium()); rewrite('about.html', about())
    rewrite('venues.html', venues_hub()); rewrite('tours.html', tours_hub()); rewrite('setlists.html', setlists_hub()); rewrite('bagcheck.html', bagcheck())
    rewrite('bags.html', topic_page('bagPolicy', 'Bag policies', 'Concert bag policies,<br>venue by venue.', f'The bag rule at each of {N_V} venues, from the venue’s own published policy, with the date it was checked.'))
    rewrite('parking.html', topic_page('parking', 'Parking', 'Concert parking,<br>venue by venue.', 'Lots, garages, and routes for each venue, from official sources and dated.'))
    rewrite('rideshare.html', topic_page('rideshare', 'Rideshare', 'Drop-off and pickup,<br>venue by venue.', 'Where rideshare goes before and after the show, and where it is not confirmed, the page says so.'))
    rewrite('concessions.html', topic_page('concessions', 'Food and drink', 'What is inside,<br>venue by venue.', 'Food, drink, and payment at each venue, from official sources and dated.'))
    for v in VENUES: rewrite(f'venue/{v["id"]}.html', venue_page(v))
    for t in TOURS: rewrite(f'tour/{t["tourId"]}.html', tour_page(t))
    for k, s in LIVE.items(): rewrite(f'setlist/{k}.html', setlist_page(k, s))
    for f in ['near-me.html', 'partners.html', 'partner-restaurants.html', 'partner-hotels.html', 'partner-venues.html', 'partner-artists.html', 'creators.html', 'press.html',
              'investors.html', 'contact.html', 'faq.html', 'help.html', 'privacy.html', 'terms.html', 'partners-thank-you.html', 'search.html', '404.html']:
        restyle(f)
    print(f'V8 site written: home, your-night, premium, about, 3 hubs, 5 topic pages, {N_V} venues, {N_T} tours, {len(LIVE)} setlists')

if __name__ == '__main__':
    build()
