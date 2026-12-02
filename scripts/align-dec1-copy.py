"""December 1 release copy alignment. Run after SEO polish, before validators.
Content only: preserve data, routing, asset files, forms, styles and app bundles.
Partner availability language matches PARTNERS_VISIBLE=false in the supplied app.
Legal copy is a proposed factual correction and requires owner approval before release.
"""
from pathlib import Path
import re, html
ROOT = Path(__file__).resolve().parents[1]
changed = set()

def edit(rel, pairs):
    p=ROOT/rel
    before=p.read_text(); out=before
    for a,b in pairs:
        # Build output may encode ampersands/apostrophes, especially FAQs.
        variants=[(a,b)]
        for enc in (lambda x:html.escape(x,quote=False), lambda x:html.escape(x,quote=False).replace("'",'&#8217;'), lambda x:x.replace('’','&rsquo;')):
            aa,bb=enc(a),enc(b)
            if aa!=a and aa!=bb: variants.append((aa,bb))
        for aa,bb in variants:
            if aa!=bb:out=out.replace(aa,bb)
    if out!=before:p.write_text(out);changed.add(rel)

def meta(rel,title=None,desc=None):
    p=ROOT/rel;s=p.read_text();o=s
    if title:
        t=html.escape(title,quote=True)
        s=re.sub(r'(<title(?:\s[^>]*)?>).*?(</title>)',lambda m:m[1]+t+m[2],s,count=1,flags=re.S)
        for k in ('property="og:title"','name="twitter:title"'):
            s=re.sub(r'(<meta\s+'+re.escape(k)+r'\s+content=")[^"]*(")',lambda m:m[1]+t+m[2],s,count=1)
    if desc:
        d=html.escape(desc,quote=True)
        # Keep a single description; leave other head metadata and JSON-LD alone.
        pat=r'<meta\b(?=[^>]*\bname=["\']description["\'])[^>]*>'
        n=[0]
        def repl(m):
            n[0]+=1
            return '<meta name="description" content="'+d+'">' if n[0]==1 else ''
        s=re.sub(pat,repl,s,flags=re.I)
        if n[0]==0:s=s.replace('</title>','</title><meta name="description" content="'+d+'">',1)
        for k in ('property="og:description"','name="twitter:description"'):
            s=re.sub(r'(<meta\s+'+re.escape(k)+r'\s+content=")[^"]*(")',lambda m:m[1]+d+m[2],s,count=1)
    if s!=o:p.write_text(s);changed.add(rel)

# Product and company voice: the four stages, not a post-purchase-only utility.
edit('about.html',[
('Concerto brings concert discovery, venue intelligence and personal planning together, with a companion for each stage of the experience.','Concerto is your concert companion, from discovering your next show to planning the evening, experiencing it and remembering it afterward.'),
('Today you save a show and Concerto builds Your Night around it, with what you need to know about the venue and the tour, and what’s around you in the city. You can ask Concerto AI anything about your show. Afterward, Passport keeps your concert history. Reprise on iPhone is the dedicated place to turn your photos into albums and personal keepsakes.','Today Concerto helps you discover artists, tours, venues and nearby concerts. Save a show to bring the venue essentials, dining, transportation and music together in Your Night, a suggested plan you can personalize. On concert day, keep the details close. Afterward, confirm attendance in Passport, explore the music in Medley or make an album in Reprise on iPhone.'),
('Concerto answers all of them for the exact venue and tour, on one page, and Concerto AI helps guests find answers from available information.','Concerto brings available guidance together for the venue and tour, and Concerto AI helps guests find answers from that information. When a detail is not confirmed, check the official source.'),
('with setlists added by fans and fans streaming shows.','with fan-contributed setlists and links to streams.')])
edit('founder.html',[
('Concerto also does more than it did a year ago. Save a show and Your Night brings venue essentials, dining, travel, the music and the journey home into a personal plan. Passport keeps the concert history afterward.','Concerto also does more than it did a year ago. It helps you find your next show, and when you save one, Your Night brings venue essentials, dining, travel, the music and the journey home into a plan you can make your own. On show day, the details are together. Afterward, Passport keeps your concert history, with a distinction between recorded shows and confirmed attendance.'),
('Concerto is the night itself. Reprise and Medley cover what comes around it: the songs before, and the photos after.','Concerto is the experience from discovery to the concert record. Medley brings you closer to the music, and Reprise is where you make the photos and memories your own. Both sister apps are available on iPhone.')])
edit('press.html',[
('Concerto makes concert nights easier, with what fans need to know about the venue, the tour, and the city around it.','Concerto connects concert discovery, personal planning, concert-day guidance and the memories afterward.'),
('A concert companion for discovery, planning and the concert experience, on iPhone, Android and the web, founded by Jayce Wells in 2025. Fans save a show and Concerto builds Your Night: the venue’s policies, the tour and setlist, and restaurants and hotels nearby. Concerto AI answers fans’ questions about their show from Concerto’s own venue guides. After the show, Passport keeps the concert record, while Reprise on iPhone helps fans create albums and cards from their photos.','Founded by Jayce Wells in 2025, Concerto is a concert companion on iPhone, Android and the web. Fans discover artists, tours and venues, then save a show to bring venue essentials, dining, transportation and music into a suggested personal plan, Your Night. Concert-day guidance keeps the details within reach, and Passport preserves the concert record afterward. Concerto AI helps answer questions using available venue and tour information.'),
('Concerto has two sister apps on the same account: Reprise, which turns the photos from a show or a trip into an album and a card to share, and Medley, for setlists and fans streaming shows.','Concerto has two sister apps available on iPhone, with a shared account: Medley for setlists, fan contributions and links to streams, and Reprise for concert and travel photo albums and personal cards.'),
('Reprise (photo albums and cards) and Medley (setlists and streams), on the same account','Reprise (photo albums and cards) and Medley (setlists and stream links), both on iPhone with the same account'),
('Through Concerto Partners, restaurants and hotels near a venue can appear first in its Nearby rows, always labeled Concerto Partner.','Concerto Partners is a program for restaurants and hotels near venues, with clearly labeled paid placement when enabled. Contact Concerto for current availability.'),
('Free. Concerto+ is $29.99 a year and includes Reprise+, or $4.99 for one show','Free. Concerto+ is $29.99 a year or $4.99 for one show; annual membership includes Reprise+. Purchases on iPhone.'),
('Restaurants $99 a month, hotels $299 a month','Restaurant listings: $99/month; hotel listings: $299/month. Confirm activation availability')])
edit('investors.html',[
('Concerto makes concert nights easier, with what fans need to know about the venue, the tour, and the city around it.','Concerto connects the concert journey: discovering a show, planning the evening, experiencing it and remembering it afterward.'),
('Concerto is found by people who already have a ticket.','Concerto reaches fans researching their next concert as well as fans planning a show they already have tickets for.'),
('Concerto makes money two ways.','Concerto has two monetization channels: optional consumer membership and passes, and paid hospitality partnerships.'),
('Concerto Partners lets restaurants and hotels near a venue come first in its Nearby rows, at $99 and $299 a month.','Concerto Partners is designed to connect nearby restaurants and hotels with concertgoers through clearly labeled paid placements, at $99 and $299 a month. In-app activation is subject to program availability.'),
('That is where Concerto Partners appear.','That is the opportunity for Concerto Partners when placements are enabled.'),
('two sister apps share its account: Reprise for photos after the show, and Medley for setlists.','two iPhone sister apps share its account: Reprise for creative keepsakes and Medley for setlists and stream links.')])
edit('your-night.html',[
('Ask Anything About Your Show.','Ask About Your Show.'),
('Ask anything about your show.','Ask about your show.'),
('Show-day alerts, and concerts near you each Friday','Available show-day reminders and nearby-concert alerts, when enabled'),
('After a show, confirm you were there and it joins your Passport, your free concert history, with the setlist, your seat and your notes.','After a show, confirm you were there to build your free Passport concert history. Revisit your original plan, available setlist, and seat and notes kept on your device.')])
edit('features.html',[
('A Welcome Made For Your Show.','A Home That Adapts To Your Night.'),
('Find an artist, venue or city, ask Concerto a question, or open your next saved concert. Favorite artists and venues for a more relevant discovery experience.','Discover artists, venues and cities, ask about a show or open your next saved concert. Home adapts from discovery to your upcoming show, concert day and the morning afterward. Favorite artists and venues to personalize discovery.'),
('Explore 228 tours and their upcoming dates, reveal the setlist when you are ready, and open songs in Apple Music or Spotify.','Explore 228 tours and their available dates. In the app, reveal the setlist when you are ready; on the web, setlists are open to browse. Open songs in Apple Music or Spotify.'),
('Explore available partner offers near a show. An eligible free account is enough to access Perks; read each offer’s terms before redeeming.','Perks is designed for eligible signed-in fans, including free accounts, when the program is enabled. In-app Perks are not enabled in this release.'),
('Restaurants and hotels with paid placement are clearly labeled. Partner offers are optional and availability varies.','Paid restaurant and hotel placements are clearly labeled when enabled. Partner offers are optional; contact Concerto for current program availability.'),
('<a class="c-link" href="/perks">Explore Perks</a>',''),
('Your Year In Concerts celebrates the calendar year.','Your Year In Concerts offers a seasonal look back; the eligible year-end reminder is scheduled for January 2 when enabled.')])
edit('index.html',[
('Explore available Perks, with optional Concerto+ guidance.','Explore concert-day details, with optional Concerto+ guidance.'),
('Discover available hospitality benefits from clearly labeled Concerto Partners. A free account can access eligible offers.','Hospitality offers are designed for eligible free accounts when the program is enabled. Check current program availability.'),
('<a class="c-link" href="/perks">Explore Perks</a>','<a class="c-link" href="/partners">About Concerto Partners</a>')])
edit('help.html',[
('Find answers about membership, partners and your account.','Find answers about planning, membership, alerts and your account.'),
('Find a date, save your show, reveal the setlist when you want to see it, or favorite the artist.','Find a date, save your show or favorite the artist. In the app, reveal the setlist when you want to see it; web setlists are open to browse.')])
faq_pairs=[
('Experience concert-day guidance, House Map at supported arenas, Perks and optional Concerto+ services.','Experience concert-day guidance, House Map at supported arenas and optional Concerto+ services.'),
('The star identifies a partner with an available offer for eligible signed-in guests. Paid partner placements are separately labeled even when no Perk is available.','When the program is enabled, the star identifies a partner with an available offer for eligible signed-in guests. Paid placements are separately labeled even without a Perk. In-app Perks are not enabled in this release.'),
('Concerto Partners are restaurants and hotels near a venue that pay to appear first in its Nearby Restaurants or Nearby Hotels row, and to be suggested first by Concerto AI and Re-plan My Night. They are always labeled. Every other place in the row is there because it’s nearby, not because it paid.','Concerto Partners is a paid placement program for nearby restaurants and hotels. When enabled, partner listings are labeled and prioritized in relevant Nearby rows and recommendations; planning suggestions must still fit your preferences and arrangements.'),
('Sign up at concertocity.com/partners. Pick your venue, find your business, add an optional offer, and pay: $99 a month for restaurants and $299 a month for hotels, with savings on annual plans. Your card is live within minutes. Questions go to partners@concertocity.com.','Visit concertocity.com/partners for program information. Restaurants are $99 a month and hotels $299 a month, with savings on annual plans. Confirm activation timing and current placement availability with partners@concertocity.com before paying.'),
('No. Eligible signed-in guests can use available partner offers with a free Concerto account. Check the offer’s dates, conditions and redemption instructions.','No. When Perks are enabled, eligible signed-in guests can use available offers with a free Concerto account. In-app Perks are not enabled in this release. Check each offer’s terms when available.')]
edit('faq.html',faq_pairs);edit('scripts/faq.json',faq_pairs)
# All generated tour and setlist pages share these promotional headings.
for folder in ('tour','setlist'):
    for p in (ROOT/folder).glob('*.html'):
        edit(p.relative_to(ROOT).as_posix(),[('Get Medley For Every Setlist','Explore Setlists In Medley'),('Favorite the artist to keep up with new dates.','In the app, favorite the artist to follow new dates when available.')])
# Partner pages: keep approved prices and forms; clarify activation and existing arrangements.
notice='In-app partner listings and Perks are not enabled in this release. Contact partners@concertocity.com to confirm current placement availability and activation timing before paying.'
partner_common=[('Live in minutes','Confirm activation timing'),('Your restaurant is suggested first.','Your restaurant is prioritized when it is a suitable match.'),('your restaurant is suggested first.','your restaurant is prioritized when it is a suitable match.'),('your hotel is suggested first.','your hotel is prioritized when it is a suitable match.'),('Suggested first by Concerto AI','Prioritized in relevant recommendations'),('a star appears on your card','A star appears on your card'),('Shown in the Concerto app with a sample partner at Crypto.com Arena.','Illustrative partner placement at Crypto.com Arena; availability depends on program activation.'),('Within about five minutes of paying. Setup takes about two minutes.','Confirm current activation timing with Concerto before payment.'),('You’re live within five minutes.','Confirm activation timing before payment.'),('You’re live within minutes, and each month you see how many fans viewed and tapped your card.','When the program is enabled, listings are activated on the agreed schedule, with monthly reporting as described in the partner terms.'),('Pay, And You’re Live.','Confirm And Activate.'),('First on the website and in answers','Priority on the website and in relevant answers'),('First On The Website And In Answers.','Priority On The Website And In Relevant Answers.'),('and Concerto AI and Re-plan My Night suggest it first when fans ask where to eat or stay.','and it may be prioritized in relevant Concerto AI and Re-plan My Night suggestions when it fits the fan’s needs.'),('Concerto AI suggests your restaurant first when they ask where to eat.','Concerto AI prioritizes relevant partner recommendations when they fit the fan’s needs.'),('Concerto AI suggests your hotel first when they ask where to stay.','Concerto AI prioritizes relevant partner recommendations when they fit the fan’s needs.')]
for rel in ('partners.html','partner-restaurants.html','partner-hotels.html','scripts/handbuilt/partner-restaurants.html','scripts/handbuilt/partner-hotels.html'):
    edit(rel,partner_common)
    p=ROOT/rel; s=p.read_text()
    if notice not in s:
        # Put availability at the first hero paragraph, ahead of any purchase action.
        s2=re.sub(r'(<p class="c-lead">.*?</p>)',lambda m:m[1]+'<p class="c-body">'+notice+'</p>',s,count=1,flags=re.S)
        if s2!=s:p.write_text(s2);changed.add(rel)
for rel in ('partners-thank-you.html','scripts/handbuilt/partners-thank-you.html'):
    edit(rel,[(r'Your card goes live on your venue\u2019s page within a few minutes. We\u2019ll email you the link.',r'We\u2019ll email you to confirm placement availability, activation timing and your listing details.'),('Your card goes live on your venue’s page within a few minutes. We’ll email you the link.','We’ll email you to confirm placement availability, activation timing and your listing details.')])
# Further qualify promotional benefits rather than promising access that is currently disabled.
for rel in ('partners.html','partner-restaurants.html','partner-hotels.html','scripts/handbuilt/partner-restaurants.html','scripts/handbuilt/partner-hotels.html'):
    edit(rel,[
        ('When fans save a show, Concerto shows them restaurants, hotels, and things to do near the venue, and paid partners are listed first.','When fans plan a show, Concerto helps them explore nearby places. The partner program is designed to prioritize clearly labeled paid placements when enabled.'),
        ('As a Concerto Partner, your restaurant comes first in the Nearby Restaurants row for your venue.','When partner placements are enabled, your restaurant is prioritized in the Nearby Restaurants row for your venue.'),
        ('As a Concerto Partner, your hotel comes first in the Nearby Hotels row for your venue.','When partner placements are enabled, your hotel is prioritized in the Nearby Hotels row for your venue.'),
        ('Your place leads the row for your venue in the Concerto app, on the venue’s page and in Your Night for every show there.','With placement enabled, your business is prioritized in the relevant Nearby row for your venue, on supported surfaces.'),
        ('Your restaurant leads the Nearby Restaurants row in the Concerto app, on your venue’s page and in Your Night for every show there.','When placement is enabled, your restaurant is prioritized in Nearby Restaurants on supported surfaces for your venue.'),
        ('Your hotel leads the Nearby Hotels row in the Concerto app, on your venue’s page and in Your Night for every show there.','When placement is enabled, your hotel is prioritized in Nearby Hotels on supported surfaces for your venue.'),
        ('Your restaurant is the first one they see when they do.','An enabled restaurant placement gives your business priority among relevant options.'),
        ('Your hotel is the first one they see when they do.','An enabled hotel placement gives your business priority among relevant options.'),
        ('The same page answers it, and Concerto Partners come first.','The same page helps fans explore options, with priority for enabled partner placements.'),
        ('And first when a fan asks Concerto AI where to eat near your venue or lets Concerto plan their night.','Relevant partner recommendations can be prioritized when they fit the fan’s needs and confirmed arrangements.'),
        ('And first when a fan asks Concerto AI where to stay near your venue or lets Concerto plan their night.','Relevant partner recommendations can be prioritized when they fit the fan’s needs and confirmed arrangements.'),
        ('Set it up in about two minutes. Pick your venue, find your restaurant, add an offer if you want one, and pay. Confirm activation timing before payment.','Pick your venue, find your restaurant and add an optional offer. Confirm activation timing with Concerto before proceeding to payment.'),
        ('Set it up in about two minutes. Pick your venue, find your hotel, add an offer if you want one, and pay. Confirm activation timing before payment.','Pick your venue, find your hotel and add an optional offer. Confirm activation timing with Concerto before proceeding to payment.'),
        ('Those searches already bring Concerto about 14,000 Google search appearances a day, ten times as many as in July.','In November 2026, those searches accounted for about 14,000 Google search appearances a day, ten times the July figure.')])
edit('console/index.html', [('gold star','star'),('the listing goes live on payment.','activation timing must be confirmed before payment.'),('What you publish here appears in the app and on concertocity.com within five minutes, stamped','Approved venue updates may appear in the app and on concertocity.com, stamped'),('A Perk adds a star to your card, first in the Nearby row for your venue.','When partner placements are enabled, a Perk adds a star to your card in the Nearby row for your venue.')])
edit('partner-venues.html',[('Share event-day updates, like doors, set times or parking changes, with fans who saved a show at your venue.','Discuss event-day updates, like doors, set times or parking changes, for fans planning a visit. Confirm available delivery channels together.')])
edit('partner-artists.html',[('Share tour news, merch or VIP information with fans who saved one of your shows.','Discuss ways to share tour news, merch or VIP information with fans who saved one of your shows.'),('Feature a merch discount, presale or fan experience for Concerto members on your tour page.','Explore a merch discount, presale or fan experience, subject to agreement and program availability.')])
# Privacy: only the corrections confirmed in the app and server code (approved Dec 2, 2026).
# 1) The app adds a calendar event when the guest asks (Calendar.createEventAsync in src/night/actions.ts).
# 2) Device push tokens are stored with the account (the push_tokens table).
# Every other proposed privacy change is held for verification and owner approval.
edit('privacy.html',[
('It never writes to your calendar and never stores your events; the match happens on your phone.','The match happens on your phone, and Concerto does not store your other calendar events. Concerto adds a concert to your calendar only when you ask it to.'),
('account sign-in and your saved shows, favorites, and preferences.','account sign-in and your saved shows, favorites, and preferences, along with the device push tokens used to deliver the notifications you turn on.'),
])
# Terms: update the descriptive product sentence, not the operative terms.
edit('terms.html',[
('Concerto is a concert companion for fans who already have a ticket. It provides venue guides (including bag policies, entry, parking, and rideshare), tour pages and setlists, shows near you, Your Night for a saved show, places to eat and stay near each venue, and Concerto AI, which answers questions from Concerto’s own guides.','Concerto is a concert companion for discovery, preparation, concert-day guidance and concert history. It provides venue guides (including bag policies, entry, parking, and rideshare), tour pages and setlists, nearby shows and places, Your Night for a saved show, Passport and Concerto AI, which uses available venue and tour information.')])
# Refunds: no changes. The proposed edits are held for owner approval.
edit('press.html',[
    ('Restaurant listings: $99/month; hotel listings: $299/month. Confirm activation availability; confirm activation availability; confirm activation availability','Restaurant listings: $99/month; hotel listings: $299/month. Confirm activation availability'),
    ('Restaurant listings: $99/month; hotel listings: $299/month. Confirm activation availability; confirm activation availability','Restaurant listings: $99/month; hotel listings: $299/month. Confirm activation availability'),
    ('Fans are searching for these answers: Concerto shows up in Google about 14,000 times a day, ten times as often as in July.','In November 2026, Concerto recorded about 14,000 Google search appearances a day, ten times the July figure.')])
edit('founder.html',[('Concerto now shows up in Google about 14,000 times a day, ten times as often as in July,','In November 2026, Concerto was appearing in Google about 14,000 times a day, ten times the July figure,')])
# Head and share copy: preserve canonical URLs and indexing settings.
meta('index.html','Concerto | Your Concert Companion','Discover concerts, explore 1,000+ venue guides and setlists, plan Your Night and keep your concert history in Passport. Free on iPhone and Android.')
meta('premium.html','Concerto+ | Concert-Day Planning & Guidance')
meta('about.html',desc='Meet Concerto, the concert companion connecting discovery, planning, the concert experience and memories. Learn why founder Jayce Wells built it.')
meta('press.html',desc='Concerto media resources: company background, founder Jayce Wells, the concert companion and its product family, coverage and media inquiries.')
meta('download.html',desc='Download Concerto on iPhone or Android to discover concerts, explore venue guides and setlists, plan Your Night and keep your concert history in Passport.')
meta('search.html',desc='Search Concerto for venues, artists, tours and available setlists, or ask about your show using venue and tour information.')
meta('faq.html',desc='Answers about discovering concerts, Your Night, venue guides, Passport, Concerto+, accounts, and the Concerto product family.')
meta('404.html',desc='This page isn’t here. Explore Concerto’s venue guides, tour dates and setlists, or return home to find your next concert.')
meta('privacy.html',desc='How Concerto collects, uses and protects information across its app and website, and the choices you have about your data.')
meta('terms.html',desc='The terms for using Concerto’s app and website, including your account, membership, venue information and partner services.')
meta('cookies.html',desc='What the Concerto website stores in your browser, which cookies are optional, and how to change your choice.')
meta('refunds.html',desc='How refunds work for Concerto+, the Show Pass, the Album Pass and Concerto Partners, and who to ask.')
for rel,title in [('account.html','Account | Concerto'),('settings.html','Settings | Concerto'),('plan.html','Your Night | Concerto'),('show/[id].html','Your Show | Concerto')]:
    meta(rel,title)
print(f'Dec 1 copy alignment: {len(changed)} files updated')
for rel in sorted(changed):print(rel)
