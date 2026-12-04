"""Concerto public web chrome: one header, one footer, baked into every page.

Both generators (build-public-site.py, build-public-features.py) and the
stamping script for hand-written pages (apply-public-chrome.py) import this,
so the navigation is real HTML in the initial response on every URL. The JS in
js/public-v6.js only wires up the menu button and never rebuilds the header.
"""
import html

# Apple App Analytics campaign attribution. pt is the account-level provider
# token (App Store Connect > Analytics > Campaigns); ct is a freeform string
# identifying where the click came from and does not need to be pre-created in
# the App Store Connect UI, Apple attributes any pt/ct pair it sees on install.
# Bare APP (no ct) is the fallback for places we haven't tagged individually;
# app_link_campaign() lets a specific page type report separately so we can
# see which pages actually drive installs.
_APP_BASE = 'https://apps.apple.com/us/app/concerto-show-go/id6744903414'
_PT = '127753814'
APP = f'{_APP_BASE}?pt={_PT}&ct=website-default&mt=8'
SITE = 'https://concertocity.com'
# Google Play (live Oct 21, 2026). On Android, js/public-v6.js sends every App Store link here,
# carrying the same campaign name in the install referrer.
PLAY_ID = 'com.v8ef92dbd0a8.www'
PLAY = f'https://play.google.com/store/apps/details?id={PLAY_ID}'


def play_link_campaign(ct):
    return f'{PLAY}&referrer=utm_source%3Dconcertocity%26utm_campaign%3D{ct}'


def app_link_campaign(ct):
    """App Store link tagged for a specific page type, e.g. 'website-venue',
    'website-tour', 'website-home'. Use on the primary "Get the App" CTA of a
    template; secondary/incidental links can keep using the bare APP constant."""
    return f'{_APP_BASE}?pt={_PT}&ct={ct}&mt=8'

NAV = [
    ('Features', '/features'),
    ('Venues', '/venues'),
    ('Tours', '/tours'),
    ('Setlists', '/setlists'),
    ('Concerto+', '/premium'),
    ('Reprise', '/reprise'),
    ('Medley', '/medley'),
    ('About', '/about'),
]
MENU_EXTRA = [('Search', '/search'), ('Help', '/help')]

HEADER_START = '<!-- CONCERTO_CHROME_HEADER_START -->'
HEADER_END = '<!-- CONCERTO_CHROME_HEADER_END -->'
FOOTER_START = '<!-- CONCERTO_CHROME_FOOTER_START -->'
FOOTER_END = '<!-- CONCERTO_CHROME_FOOTER_END -->'

HEAD_ASSETS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700;800'
    '&family=Playfair+Display:wght@500;700&display=swap" rel="stylesheet">'
    '<link rel="stylesheet" href="/css/public-v6.css">'
    '<script src="/analytics.js" defer></script>'
    # Home-screen name and icon, and the browser bar tinted to the page instead of white.
    '<link rel="manifest" href="/site.webmanifest">'
    '<meta name="theme-color" content="#F8F9F9">'
)


def _e(x):
    return html.escape(str(x or ''), quote=True)


def is_active(href, path):
    path = (path or '/').replace('.html', '').rstrip('/') or '/'
    if path == href:
        return True
    prefixes = {
        '/venues': '/venue/',
        '/tours': '/tour/',
        '/setlists': '/setlist/',
        '/partners': '/partners/',
    }
    p = prefixes.get(href)
    return bool(p and path.startswith(p))


# The phone menu: one plain list in the same order as the desktop header, then three small
# links, then the download button. It fits one screen, so nothing is cut off or scrolls.
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(__file__))
from app_icons import IONICONS as _IO, MDI_STADIUM as _STADIUM
MOBILE_SMALL = [('Near Me', '/near-me'), ('Help Center', '/help'), ('Search', '/search')]
def mobile_menu(path='/'):
    def row(label, href, cls):
        cur = ' aria-current="page"' if is_active(href, path) else ''
        return f'<a class="{cls}" href="{href}"{cur}>{_e(label)}</a>'
    return ('<div class="mn-list">' + ''.join(row(l, h, 'mn-link') for l, h in NAV) + '</div>'
            '<div class="mn-small">' + ''.join(row(l, h, 'mn-sm') for l, h in MOBILE_SMALL) + '</div>')

def _medley_store(ct):
    """Medley's App Store page (data/family.json), tagged for the header. Empty until it is live."""
    import json as _json, pathlib as _pl
    try: store = (_json.loads((_pl.Path(__file__).resolve().parent.parent / 'data' / 'family.json').read_text()).get('medley') or {}).get('store') or ''
    except Exception: store = ''
    return f'{store}?pt={_PT}&ct={ct}&mt=8' if store.startswith('https://apps.apple.com/') else ''


def header_get(path='/'):
    """The header's download button. Setlist pages and the Medley page are Medley's, so the button
    is Get Medley there: on iPhone it opens Medley (this setlist, when there is one) or the App
    Store; on a computer it opens Medley's App Store page. Medley is an iPhone app, so on Android
    js/public-v6.js puts Get Concerto back. Everywhere else the button is Get Concerto."""
    medley = (path == '/medley' or path.startswith('/setlist/')) and _medley_store('x')
    if medley:
        slug = path[len('/setlist/'):] if path.startswith('/setlist/') else ''
        deep = f'medley://setlist/{_e(slug)}' if slug else 'medley://'
        play = play_link_campaign('website-header-mobile')
        return (f'<a class="header-get" href="{_medley_store("website-header-mobile")}" data-app-link="{deep}" data-growth-action="header_get_medley" data-android-get="{play}" rel="noopener">Get Medley</a>'
                f'<span class="dl-wrap"><a class="header-cta" href="{_medley_store("website-header")}" target="_blank" rel="noopener" data-growth-action="header_get_medley" data-android-get="{play_link_campaign("website-header")}">Get Medley</a></span>')
    return (
        f'<a class="header-get" href="{app_link_campaign("website-header-mobile")}" rel="noopener">Get Concerto</a>'
        f'<span class="dl-wrap"><a class="header-cta" href="{app_link_campaign("website-header")}" target="_blank" rel="noopener" data-dl-pop aria-haspopup="dialog">Get Concerto</a>'
        '<span class="dl-pop" role="dialog" aria-label="Get Concerto on your phone" hidden>'
        '<img class="dl-qr" src="/img/download-qr.png" width="132" height="132" alt="QR code: download Concerto">'
        '<span class="dl-copy"><b>Get Concerto on your phone</b><small>Point your phone camera at the code. Free on iPhone and Android.</small>'
        f'<span class="dl-badges"><a href="{app_link_campaign("website-header-pop")}" target="_blank" rel="noopener"><img src="/img/badges/app-store-black.svg" alt="Download on the App Store" width="120" height="40"></a>'
        f'<a href="{play_link_campaign("website-header-pop")}" target="_blank" rel="noopener"><img src="/img/badges/google-play.svg" alt="Get it on Google Play" width="135" height="40"></a></span></span>'
        '</span></span>')


def header_html(path='/'):
    def link(label, href):
        active = is_active(href, path)
        cur = ' class="active" aria-current="page"' if active else ''
        return f'<a href="{href}"{cur}>{_e(label)}</a>'
    main_links = ''.join(link(l, h) for l, h in NAV)
    menu_links = ''.join(link(l, h) for l, h in NAV + MENU_EXTRA)
    return (
        f'{HEADER_START}'
        '<a class="skip-link" href="#main-content">Skip to content</a><header class="site-header">'
        '<div class="hdr">'
        '<a class="site-logo" href="/" aria-label="Concerto home"><img src="/img/lockup.png" alt="Concerto" width="250" height="52"></a>'
        f'<nav class="site-nav" aria-label="Main">{main_links}</nav>'
        '<div class="header-actions">'
        '<a class="search-icon" href="/search" aria-label="Search Concerto"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.75" cy="10.75" r="6.75"/><path d="m16 16 4.5 4.5" stroke-linecap="round"/></svg></a>'
        + header_get(path) +
        '<button class="menu-btn" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="site-menu"><span class="menu-bar"></span><span class="menu-bar"></span></button>'
        '</div></div>'
        f'<nav class="mobile-nav" id="site-menu" aria-label="Menu" hidden><div class="mn">{mobile_menu(path)}'
        f'<a class="mn-cta" href="{app_link_campaign("website-menu")}" target="_blank" rel="noopener">Download Concerto</a><p class="mn-fine">Free on iPhone and Android</p></div></nav>'
        '</header>'
        f'{HEADER_END}'
    )


def footer_html():
    cols = [
        ('Product', [('Features', '/features'), ('Your Night', '/your-night'), ('Concerto+', '/premium'), ('Bag Check', '/bagcheck'), ('Download', '/download'), ('Reprise', '/reprise'), ('Medley', '/medley')]),
        ('Guides', [('Venues', '/venues'), ('Tours', '/tours'), ('Setlists', '/setlists'), ('Bag policies', '/bags'), ('Parking', '/parking'), ('Near Me', '/near-me')]),
        ('Company', [('About', '/about'), ('From the Founder', '/founder'), ('Press', '/press'), ('Investors', '/investors'), ('Creators', '/creators'), ('Partners', '/partners'), ('Contact', '/contact')]),
        ('Support', [('Help Center', '/help'), ('FAQ', '/faq'), ('Blog', '/blog')]),
    ]
    col_html = ''.join(
        f'<div class="ftr-col"><h2>{_e(t)}</h2><ul>' + ''.join(f'<li><a href="{h}">{_e(l)}</a></li>' for l, h in links) + '</ul></div>'
        for t, links in cols)
    return (
        f'{FOOTER_START}<footer class="site-footer"><div class="ftr">'
        '<div class="ftr-brand"><a class="site-logo" href="/" aria-label="Concerto home"><img src="/img/lockup.png" alt="Concerto" width="200" height="42" loading="lazy"></a>'
        '<p>From the Concert to the City®</p></div>'
        f'<div class="ftr-cols">{col_html}</div>'
        # Sources, credits and trademark notices live on one page, /credits, linked below. A page that
        # shows Google places keeps a small "Google Maps" label beside them.
        '<div class="ftr-base"><span>© 2026 Concerto LLC</span>'
        '<span class="ftr-legal"><a href="/privacy">Privacy</a><a href="/terms">Terms</a><a href="/cookies">Cookies</a><a href="/refunds">Refunds</a><a href="/credits">Sources And Credits</a>'
        '<a href="https://instagram.com/theconcertoapp" rel="noopener">Instagram</a><a href="https://www.tiktok.com/@theconcertoapp" rel="noopener">TikTok</a><a href="https://www.youtube.com/@theconcertoapp" rel="noopener">YouTube</a></span></div>'
        f'</div></footer>{FOOTER_END}'
    )

def product_screen(name):
    """Path to a cropped app capture, resolved through img/product/screens/manifest.json
    (content-hashed filenames, so a replaced capture is a new URL and never served stale).
    Falls back to the venue screen, then home, when a feature has no capture yet."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    try:
        manifest = json.loads((root / SCREENS_DIR / 'manifest.json').read_text())
    except Exception:
        manifest = {}
    for candidate in (name, 'venue', 'home'):
        if candidate in manifest:
            return f'/{SCREENS_DIR}/{manifest[candidate]}'
    return f'/{SCREENS_DIR}/{name}.webp'


PHOTO_DIR = 'img/photo'


def photo_slot(name, alt, cls='photo-band'):
    """Editorial photograph slot. Drop img/photo/<name>.jpg (or .webp) in place and
    rerun the build; until the file exists the slot renders nothing, so no page
    ever shows an empty placeholder."""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for ext in ('webp', 'jpg', 'jpeg', 'png'):
        f = root / PHOTO_DIR / f'{name}.{ext}'
        if f.exists():
            return f'<figure class="{cls}"><img src="/{PHOTO_DIR}/{name}.{ext}" alt="{_e(alt)}" loading="lazy" decoding="async"></figure>'
    return ''


def app_link(kind, slug, label='Open in Concerto', cls='btn-primary'):
    """Deep link that opens the app on this venue/tour when installed, else the App Store.
    Safari will not fire a universal link to the page you are already on, so the site
    tries the concerto:// scheme first (js/public-v6.js handles the fallback). The App
    Store fallback carries a kind-specific campaign tag (website-venue / website-tour)
    so App Store Connect shows which page type actually drives installs."""
    store_url = app_link_campaign(f'website-{kind}') if kind in ('venue', 'tour') else APP
    return (f'<a class="{cls}" href="{store_url}" data-app-link="concerto://{kind}/{_e(slug)}" '
            f'data-web-link="{SITE}/{kind}/{_e(slug)}" rel="noopener">{_e(label)}</a>')


def medley_banner(slug):
    """Setlist pages belong to Medley: on iPhone, Safari's own bar offers Medley (Get, or Open on
    this exact setlist when it is installed)."""
    return f'<meta name="apple-itunes-app" content="app-id=6835662934, app-argument=medley://setlist/{slug}">'


def smart_banner(kind=None, slug=None):
    arg = f', app-argument=concerto://{kind}/{slug}' if kind and slug else ''
    return f'<meta name="apple-itunes-app" content="app-id=6744903414{arg}">'


def page_end():
    return footer_html() + '<script src="/js/public-v6.js" defer></script></body></html>'
