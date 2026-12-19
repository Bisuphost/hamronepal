# SEO

How HamroNepal's SEO is wired, how to check it, and what's still manual.

## i18n note

This project does **not** use `{% t %}`/`messages/en.json`+`ne.json`. Translation is
Django's native `{% translate %}` / `{% blocktranslate %}` plus `.po`/`.mo` catalogs
(`locale/np/LC_MESSAGES/django.po`) and `django-modeltranslation` for DB fields
(`meta_description_en` / `meta_description_np`, etc.). The internal language code is
`np` (URL prefix `/np/`, `MODELTRANSLATION_LANGUAGES`); it is mapped to the correct
ISO code `ne` only where it's emitted externally (`<html lang>`, hreflang), via
`HREFLANG_OVERRIDES` in `apps/core/seo.py`. Renaming the internal code to `ne` would
mean a DB column migration — don't do it casually.

## Indexing policy

Set per-view via two context keys read by `templates/components/seo/meta_tags.html`:

| `noindex` | `nofollow` | Result | Used for |
|---|---|---|---|
| falsy | — | `index, follow` | Normal published pages |
| `True` | falsy/absent | `noindex, follow` | Filter/search-result/thin pages — crawlable so link equity still flows, just not indexed as a distinct URL |
| `True` | `True` | `noindex, nofollow` | Genuinely private/account pages |

- **INDEX**: home, destinations, provinces, processes, trek permits, tools, legal pages.
- **NOINDEX, FOLLOW**: destination list with any filter (`q`, `category`, `season`,
  `interest`, `province`, `month`), process search results, tool pages with query
  params, itinerary/guide list pages while they have 0 published items, untranslated
  destination/process/guide/itinerary detail pages on `/np/` (via
  `apps/core/translation_audit.noindex_for_untranslated`).
- **NOINDEX, NOFOLLOW**: dashboard, accounts, wallet, tasks, saved places (all
  `@login_required`, carry an `X-Robots-Tag` header, separate from the meta-tag
  mechanism above), and `tourism:trip_list` (anonymous-viewable by design, but
  personal/empty content with no durable search value).
- **Login-gated pages are never in the sitemap.** `licenses:check` was removed from
  `StaticViewSitemap` for exactly this reason — it was 200-rendering a login page to
  anonymous crawlers.
- **Thin-content guard**: `seo_audit` flags any indexable page under 150 words; none
  currently trip it.

## Sitemap

`config/urls.py` registers 3 sitemaps at `/sitemap.xml`, all with
`i18n=True, alternates=True, x_default=True` (Django's sitemap framework handles
reciprocal hreflang automatically for sitemap-listed URLs):

- `processes.sitemaps.ProcessSitemap` — published processes, `lastmod` = `updated_at`.
- `tourism.sitemaps.DestinationSitemap` — published destinations.
- `processes.sitemaps.StaticViewSitemap` — home, about, contact, legal pages (low
  priority, 0.3), process/destination/permit lists, all 4 tools + 5 currency
  subpages. `tourism:itinerary_list` / `tourism:guide_list` are appended **only**
  once at least one item is published — this flips automatically, no code change
  needed when real itineraries/guides go live.

`robots.txt` (`apps/core/views.robots_txt_view`) disallows `/admin/`, `/__debug__/`,
and `/*/accounts/`, `/*/dashboard/`, `/*/wallet/`, `/*/tasks/`, `/*/license/`,
`/*/tourism/saved/`, and any `?`-param URL — and references the sitemap via the new
`settings.SITE_URL` (see below), not a per-request `build_absolute_uri()`, so the
reference can't be spoofed by a forged `Host` header. `/*/tourism/trips/` is
deliberately **not** blocked: that page relies on its own `noindex, nofollow` meta
tag, and a robots.txt block would hide the page before that tag is ever read.

## `SITE_URL` setting

Added `SITE_URL` to `config/settings/base.py` (default `http://localhost:8000` for
dev) and required it (no default) in `config/settings/prod.py`. It's the one place
that needs an absolute URL with no request on hand (currently just the robots.txt
sitemap reference). Everywhere else keeps using `request.build_absolute_uri()`,
which already reflects the real scheme/host per-request. Set it in `.env` in
production, e.g. `SITE_URL=https://hamronepal.com`.

## Structured data

All built via small helpers in `apps/core/seo.py` / `apps/tourism/seo.py` /
`apps/processes/seo.py`, rendered through the shared `to_json_ld_script()` (escapes
`</` so embedded JSON can't break out of the `<script>` tag):

| Type | Where | Source of every field |
|---|---|---|
| `Organization` | every page (context processor) | settings/static |
| `WebSite` + `SearchAction` | home | `processes:search` really supports `?q=` |
| `BreadcrumbList` | destination, guide, process detail | page's own breadcrumb trail |
| `TouristAttraction` | destination detail | DB: title, summary/description, region, image |
| `Article` + `dateModified` | guide detail | DB: title, updated_at, author |
| `WebPage` + `dateModified` | trek permit list (new this round) | latest published `TrekPermitFee.checked_on` |
| `WebApplication` | all 4 tools (permit calculator, date converter, currency converter, gold/silver) | name/description/url; `offers` is a flat `{price: "0", priceCurrency: "USD"}` — true for all 4, no paid tier exists |
| `FAQPage` | process detail (DB-backed FAQs), date converter (new this round) | exact same question/answer text already visible in the template — not duplicated content, just marked up |

No `Product`/`Offer` schema exists anywhere with invented pricing.

## On-page

- Home page title shortened from 64/61 chars to 53/46 (en/np); both now ≤60.
- Home page description trimmed from 162/185 chars to 145/within range.
- 6 "money page" view-level descriptions (tools hub, date converter, currency
  converter ×2 variants, process list, destination list, itinerary list, guide
  list, trek permit list, permit calculator) expanded into the 120–155 char target
  in both locales, with natural keywords, no filler.
- 6 destination detail pages' DB `meta_description` (en **and** np) expanded from
  70–84 chars to 119–155, reusing facts already present in each destination's own
  `summary` field (UNESCO year, elevation, etc.) — nothing invented.
- Legal/about/contact/license page descriptions (7 pages × 2 locales) deliberately
  left short — see "Scope decisions" below.
- `destination_list_view`'s `noindex` now considers every filter param
  (`category`, `season`, `interest`, `province`, `month`), not just `q`.
- `guide_list_view` now sets `noindex` while 0 guides are published, matching the
  itinerary list's existing behavior.
- `templates/tools/currency_converter.html` gained a "Popular conversions" block
  linking the 5 per-currency subpages, fixing an orphan-page finding.

## Scope decisions (disclosed, not hidden)

- **Legal/admin pages** (`about`, `contact`, `privacy`, `terms`, `cookies`,
  `refunds`, and the login-gated `license` page) were left with their existing
  short descriptions. Padding "How to reach HamroNepal." to 120+ chars would be
  unnatural filler with no real keyword to serve, and Phase 2 itself designates
  these low-priority. They account for 14 of the remaining 15
  `description_wrong_length` audit hits.
- **`processes:register-for-a-pan`'s Nepali description** (118 chars, 2 short of
  120) is pre-existing DB content untouched this round and out of scope for this
  pass — the 15th remaining hit. Trivial to top up later with 1–2 more words.
- **`canonical_not_self: 2`** is expected, not a bug: the login-gated
  `/en|np/license/` URL correctly 302-redirects to login, so its *rendered* page
  (the login page) has a different canonical than the URL requested. It's excluded
  from the real sitemap/indexing policy entirely; it's kept in `seo_audit`'s own
  hand-picked check list purely to keep verifying that redirect still happens.

## Running the audit

```
python manage.py seo_audit            # full per-URL table + summary
python manage.py seo_audit --quiet    # summary only
```

Crawls every sitemap URL plus a short hand-picked list of non-sitemap pages (about,
contact, legal, trek permit list, and the login-gated license page as a sanity
check), in both locales, via the Django test client. Writes
`seo_reports/seo_audit.csv` (gitignored) and prints: an issue-count summary,
gated-route sanity table (dashboard/accounts/etc. should 302, never 200), a broken
internal-link sample, orphan-page check, duplicate title/description check, and
sitemap purity (no non-200 or noindex URL should ever be in the sitemap).

## Before / after

| Metric | Before | After |
|---|---|---|
| `title_too_long` | 2 (home, both locales) | 0 |
| `description_wrong_length` | 57 | 15 (14 deliberate legal-page, 1 pre-existing/out-of-scope, see above) |
| `canonical_not_self` | 2 | 2 (expected — see above) |
| `orphan_pages` | 5 (currency subpages) | 0 |
| `broken_internal_links` / `duplicate_titles` / `duplicate_descriptions` / `sitemap_contains_bad_urls` | 0 | 0 |
| Django tests | 580 | 591 (11 new: noindex policy coverage, FAQ/WebPage JSON-LD validity, sitemap purity, robots.txt) |

Note: the very first audit run had 3 bugs in the audit tool itself (test-client
`ALLOWED_HOSTS` 400s, a double-locale-prefix bug in URL construction, and an
SVG-`<title>`-tooltip contaminating the parsed page title) — all fixed before any
of the numbers above were taken, so none of this delta is tool noise.

## Performance

No Lighthouse CLI is installed in this environment and none was installed for this
pass (no network-install was attempted without asking). Proxy numbers instead, via
Playwright's Navigation/Paint Timing APIs against the local dev server (mobile
viewport, 390×844, localhost — **not** comparable to a real mobile/4G Lighthouse
run, and native `largest-contentful-paint` entries weren't reliably observable this
way, so LCP is omitted rather than guessed):

| Page | FCP | DOMContentLoaded | Transfer (page) | Total page weight (incl. sub-resources) |
|---|---|---|---|---|
| Home | 372 ms | 265 ms | 173 KB | 773 KB |
| Destination detail (Pokhara) | 128 ms | 115 ms | 46 KB | 598 KB |
| Permit calculator | 92 ms | 106 ms | 51 KB | 604 KB |
| Currency converter | 140 ms | 127 ms | 58 KB | 612 KB |

No true pre-round baseline exists (this fork didn't capture one before editing).
This round's changes are meta/content/sitemap/one new `<script>` tag — none of
which plausibly move these numbers — so treat this table as the first real
baseline for future rounds, not a before/after comparison.

Zero console errors and zero horizontal overflow confirmed via Playwright at
390×844 and 1440×900 on home, a destination page, and the currency converter
(the page with the new "Popular conversions" markup).

## Content gaps (report only — nothing written)

Based on normal Nepal-travel search intent not yet covered by a real page:

1. Everest Base Camp trek — day-by-day itinerary (itinerary model exists, 0 published)
2. Annapurna Circuit — day-by-day itinerary
3. Best time to visit Nepal by activity (trekking vs. wildlife vs. festivals)
4. Nepal visa on arrival — step-by-step with required documents
5. Kathmandu to Pokhara — transport options and costs
6. Nepal packing list by season
7. Nepal trekking difficulty comparison (EBC vs. ABC vs. Langtang)
8. Everest Base Camp without a guide — rules and TIMS requirements
9. Nepal festival calendar — a single real page (several festival facts already
   exist as structured data but no dedicated festival-calendar landing page)
10. Pokhara to Annapurna Base Camp itinerary
11. Nepal SIM card / data for tourists
12. Altitude sickness — prevention and symptoms for trekkers
13. Nepal trekking permit offices — locations and hours (currently fees only, no
    "where do I physically go" page)
14. Chitwan jungle safari — what to expect, cost ranges
15. Nepal currency and ATMs — a practical guide (distinct from the currency
    converter tool itself)

Too-thin existing pages: none currently trip the <150-word guard.

## Manual to-do (Search Console etc.)

1. Verify the property in Google Search Console for `hamronepal.com`.
2. Submit `https://hamronepal.com/sitemap.xml` (the index) in Search Console.
3. Request indexing for: home, destination list, the 6 destination detail pages,
   trek permit list, all 4 tool hub pages.
4. After ~2 weeks, check the Page Indexing and Core Web Vitals reports for real
   field data (the table above is lab-only, no CLS captured).
5. Set up Bing Webmaster Tools and submit the same sitemap.
6. Set `SITE_URL` in the production `.env` to the real `https://` origin before
   the next deploy (new setting this round, required with no default in
   `config/settings/prod.py` — deploy will fail fast if it's missing, which is
   intentional).
