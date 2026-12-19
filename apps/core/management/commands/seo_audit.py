"""Crawls every indexable URL (both locales) with the Django test client and
reports on-page SEO issues: titles, meta descriptions, H1 count, canonical,
hreflang, robots meta, OG/Twitter tags, JSON-LD validity, image alt/dimensions,
broken internal links, thin content, and sitemap membership.

Writes a summary table to stdout and a CSV to ./seo_reports/.
"""

import csv
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.test import Client
from django.urls import NoReverseMatch, reverse
from django.utils import translation

from apps.processes.sitemaps import ProcessSitemap, StaticViewSitemap
from apps.tourism.sitemaps import DestinationSitemap

SITEMAPS = {"processes": ProcessSitemap, "tourism": DestinationSitemap, "static": StaticViewSitemap}

# Extra named routes worth auditing even if they aren't (yet) in the sitemap -
# e.g. transitionally-noindexed list pages, or account-gated pages we want to
# confirm are properly excluded rather than crawled as content.
EXTRA_PUBLIC_ROUTES = [
    "tourism:itinerary_list",
    "tourism:guide_list",
]

GATED_ROUTES = [
    "core:dashboard",
    "accounts:profile",
    "dashboard:deadlines",
    "dashboard:notifications",
    "wallet:home",
    "tourism:saved_places",
    "tourism:trip_list",
]

THIN_CONTENT_WORDS = 150


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = None
        self.h1_count = 0
        self.meta_description = None
        self.canonical = None
        self.hreflang = {}
        self.robots = None
        self.og = {}
        self.twitter = {}
        self.json_ld_blocks = []
        self.images = []
        self.links = []
        self.text_chunks = []
        self._in_title = False
        self._title_done = False
        self._in_script_ld = False
        self._skip_tags = {"script", "style"}
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self._skip_tags:
            self._skip_depth += 1
        if tag == "title":
            # Only the document's real <head><title> - an inline SVG can have
            # its own <title> elements (used here for hover tooltips) that
            # must not be concatenated into the page title.
            if not self._title_done:
                self._in_title = True
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "meta":
            name = (attrs.get("name") or "").lower()
            prop = (attrs.get("property") or "").lower()
            if name == "description":
                self.meta_description = attrs.get("content", "")
            elif name == "robots":
                self.robots = attrs.get("content", "")
            elif prop.startswith("og:"):
                self.og[prop] = attrs.get("content", "")
            elif name.startswith("twitter:"):
                self.twitter[name] = attrs.get("content", "")
        elif tag == "link":
            rel = (attrs.get("rel") or "").lower()
            if rel == "canonical":
                self.canonical = attrs.get("href")
            elif rel == "alternate" and attrs.get("hreflang"):
                self.hreflang[attrs["hreflang"]] = attrs.get("href")
        elif tag == "script" and (attrs.get("type") or "").lower() == "application/ld+json":
            self._in_script_ld = True
            self._ld_buffer = []
        elif tag == "img":
            self.images.append(
                {
                    "src": attrs.get("src") or attrs.get("data-src") or "",
                    "alt": attrs.get("alt"),
                    "width": attrs.get("width"),
                    "height": attrs.get("height"),
                }
            )
        elif tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag in self._skip_tags:
            self._skip_depth = max(0, self._skip_depth - 1)
        if tag == "title" and self._in_title:
            self._in_title = False
            self._title_done = True
        if tag == "script" and self._in_script_ld:
            self.json_ld_blocks.append("".join(self._ld_buffer))
            self._in_script_ld = False

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data
        if self._in_script_ld:
            self._ld_buffer.append(data)
        elif self._skip_depth == 0:
            self.text_chunks.append(data)

    def word_count(self):
        text = " ".join(self.text_chunks)
        return len(re.findall(r"\b\w+\b", text, flags=re.UNICODE))


class Command(BaseCommand):
    help = "Crawl every indexable URL (en + ne) and report on-page SEO issues. Writes a CSV to ./seo_reports/."

    def add_arguments(self, parser):
        parser.add_argument("--quiet", action="store_true", help="Suppress the per-URL table, print only the summary.")

    def handle(self, *args, **options):
        client = Client(SERVER_NAME="localhost")
        languages = [code for code, _label in settings.LANGUAGES]

        urls_to_check = {}  # (path) -> {"in_sitemap": bool, "lang": code}
        sitemap_paths = set()

        for name, sitemap_cls in SITEMAPS.items():
            sm = sitemap_cls()
            for item in sm.items():
                for lang in languages:
                    with translation.override(lang):
                        loc = sm.location(item)
                    prefixed = loc if loc.startswith(f"/{lang}") else f"/{lang}{loc}"
                    sitemap_paths.add(prefixed)
                    urls_to_check[prefixed] = {"lang": lang, "source": f"sitemap:{name}"}

        for route in EXTRA_PUBLIC_ROUTES:
            for lang in languages:
                try:
                    with translation.override(lang):
                        path = reverse(route)
                    prefixed = path if path.startswith(f"/{lang}") else f"/{lang}{path}"
                except NoReverseMatch:
                    continue
                urls_to_check.setdefault(prefixed, {"lang": lang, "source": "extra_route"})

        # Non-sitemap static pages that should still be indexable.
        for route in ["core:about", "core:contact", "core:privacy_policy", "core:terms", "core:cookie_policy", "core:refund_policy", "tourism:trek_permit_list", "licenses:check"]:
            for lang in languages:
                try:
                    with translation.override(lang):
                        path = reverse(route)
                except NoReverseMatch:
                    continue
                urls_to_check.setdefault(path, {"lang": lang, "source": "extra_route"})

        results = []
        all_internal_links_seen = set()
        title_counter = Counter()
        description_counter = Counter()

        for path, meta in sorted(urls_to_check.items()):
            response = client.get(path, follow=False)
            redirect_chain = []
            current = response
            steps = 0
            while current.status_code in (301, 302) and steps < 5:
                redirect_chain.append((current.status_code, current.get("Location", "")))
                current = client.get(current.get("Location", path), follow=False)
                steps += 1
            final_status = current.status_code
            content = current.content.decode("utf-8", errors="replace") if hasattr(current, "content") else ""

            parser = PageParser()
            if final_status == 200 and content:
                try:
                    parser.feed(content)
                except Exception:  # noqa: BLE001
                    pass

            title = (parser.title or "").strip()
            description = (parser.meta_description or "").strip()
            word_count = parser.word_count() if final_status == 200 else 0

            json_ld_errors = []
            json_ld_types = []
            import json as _json

            for block in parser.json_ld_blocks:
                try:
                    data = _json.loads(block)
                    types = data.get("@type") if isinstance(data, dict) else None
                    if types:
                        json_ld_types.append(types)
                except Exception as exc:  # noqa: BLE001
                    json_ld_errors.append(str(exc))

            # alt="" is valid (decorative/duplicate-of-adjacent-text per WCAG); only a
            # wholly absent alt attribute is a real issue.
            images_missing_alt = sum(1 for img in parser.images if img.get("alt") is None)
            images_missing_dims = sum(1 for img in parser.images if not (img.get("width") and img.get("height")))

            for href in parser.links:
                if href.startswith("/") and not href.startswith("//"):
                    all_internal_links_seen.add(href.split("?")[0].split("#")[0])

            canonical_self = False
            if parser.canonical:
                canonical_path = re.sub(r"^https?://[^/]+", "", parser.canonical)
                canonical_self = canonical_path.rstrip("/") == path.rstrip("/")

            has_en = "en" in parser.hreflang
            has_ne = "ne" in parser.hreflang
            has_xdefault = "x-default" in parser.hreflang

            title_counter[title] += 1 if title else 0
            description_counter[description] += 1 if description else 0

            row = {
                "path": path,
                "lang": meta["lang"],
                "source": meta["source"],
                "status": final_status,
                "redirects": len(redirect_chain),
                "title": title,
                "title_len": len(title),
                "description": description,
                "description_len": len(description),
                "h1_count": parser.h1_count,
                "canonical": parser.canonical or "",
                "canonical_self": canonical_self,
                "hreflang_en": has_en,
                "hreflang_ne": has_ne,
                "hreflang_xdefault": has_xdefault,
                "robots": parser.robots or "",
                "og_title": bool(parser.og.get("og:title")),
                "og_image": bool(parser.og.get("og:image")),
                "twitter_card": bool(parser.twitter.get("twitter:card")),
                "json_ld_count": len(parser.json_ld_blocks),
                "json_ld_types": ",".join(str(t) for t in json_ld_types),
                "json_ld_errors": len(json_ld_errors),
                "images_total": len(parser.images),
                "images_missing_alt": images_missing_alt,
                "images_missing_dims": images_missing_dims,
                "word_count": word_count,
                "thin": final_status == 200 and word_count < THIN_CONTENT_WORDS,
                "in_sitemap": path in sitemap_paths,
            }
            results.append(row)

        # Verify sitemap doesn't contain noindex/redirecting/param URLs.
        sitemap_issues = []
        for row in results:
            if row["in_sitemap"]:
                if row["status"] != 200:
                    sitemap_issues.append(f"{row['path']} in sitemap but status={row['status']}")
                if "noindex" in row["robots"]:
                    sitemap_issues.append(f"{row['path']} in sitemap but robots={row['robots']}")

        # Broken internal link check (sample of links discovered during the crawl).
        broken_links = []
        checked_links = set(urls_to_check.keys())
        to_probe = [link for link in all_internal_links_seen if link not in checked_links][:150]
        for link in to_probe:
            resp = client.get(link, follow=False)
            if resp.status_code >= 400:
                broken_links.append((link, resp.status_code))

        # Orphan pages: sitemap/crawled pages never linked to from any crawled page.
        orphans = [p for p in urls_to_check if p not in all_internal_links_seen and urls_to_check[p]["source"] != "extra_route"]

        duplicate_titles = {t: c for t, c in title_counter.items() if c > 1}
        duplicate_descriptions = {d: c for d, c in description_counter.items() if c > 1}

        # Gated routes sanity check (should redirect to login, never 200 content).
        gated_report = []
        for route in GATED_ROUTES:
            for lang in languages:
                try:
                    with translation.override(lang):
                        path = reverse(route)
                except NoReverseMatch:
                    continue
                resp = client.get(path, follow=False)
                gated_report.append((path, resp.status_code))

        reports_dir = Path(settings.BASE_DIR) / "seo_reports"
        reports_dir.mkdir(exist_ok=True)
        csv_path = reports_dir / "seo_audit.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(results[0].keys()) if results else [])
            writer.writeheader()
            for row in results:
                writer.writerow(row)

        # ---- Summary ----
        issues = Counter()
        for row in results:
            if row["status"] != 200:
                issues["non_200_status"] += 1
            if row["status"] == 200:
                if not row["title"]:
                    issues["missing_title"] += 1
                elif row["title_len"] > 60:
                    issues["title_too_long"] += 1
                if not row["description"]:
                    issues["missing_description"] += 1
                elif not (120 <= row["description_len"] <= 155):
                    issues["description_wrong_length"] += 1
                if row["h1_count"] == 0:
                    issues["missing_h1"] += 1
                elif row["h1_count"] > 1:
                    issues["multiple_h1"] += 1
                if not row["canonical"]:
                    issues["missing_canonical"] += 1
                elif not row["canonical_self"]:
                    issues["canonical_not_self"] += 1
                if not (row["hreflang_en"] and row["hreflang_ne"]):
                    issues["missing_hreflang_pair"] += 1
                if not row["hreflang_xdefault"]:
                    issues["missing_hreflang_xdefault"] += 1
                if not row["og_title"] or not row["og_image"]:
                    issues["missing_og_tags"] += 1
                if not row["twitter_card"]:
                    issues["missing_twitter_card"] += 1
                if row["json_ld_errors"]:
                    issues["invalid_json_ld"] += 1
                if row["images_missing_alt"]:
                    issues["images_missing_alt"] += 1
                if row["images_missing_dims"]:
                    issues["images_missing_dims"] += 1
                if row["thin"]:
                    issues["thin_content"] += 1
        issues["duplicate_titles"] = len(duplicate_titles)
        issues["duplicate_descriptions"] = len(duplicate_descriptions)
        issues["sitemap_contains_bad_urls"] = len(sitemap_issues)
        issues["broken_internal_links"] = len(broken_links)
        issues["orphan_pages"] = len(orphans)

        if not options["quiet"]:
            self.stdout.write(f"\nCrawled {len(results)} URLs ({len(sitemap_paths)} from sitemaps).\n")
            for row in results:
                flag = "OK" if row["status"] == 200 and not row["thin"] else "!!"
                self.stdout.write(
                    f"[{flag}] {row['status']} {row['path']} | title={row['title_len']}c desc={row['description_len']}c "
                    f"h1={row['h1_count']} canon_self={row['canonical_self']} hreflang(en/ne/xd)="
                    f"{row['hreflang_en']}/{row['hreflang_ne']}/{row['hreflang_xdefault']} robots={row['robots']} "
                    f"words={row['word_count']}"
                )

        self.stdout.write("\n=== ISSUE SUMMARY ===")
        for key in sorted(issues):
            self.stdout.write(f"  {key}: {issues[key]}")

        if sitemap_issues:
            self.stdout.write("\n=== SITEMAP ISSUES ===")
            for s in sitemap_issues:
                self.stdout.write(f"  {s}")

        if broken_links:
            self.stdout.write("\n=== BROKEN INTERNAL LINKS (sample) ===")
            for link, status in broken_links:
                self.stdout.write(f"  {link} -> {status}")

        if orphans:
            self.stdout.write("\n=== ORPHAN PAGES (not linked from any crawled page) ===")
            for o in orphans:
                self.stdout.write(f"  {o}")

        self.stdout.write("\n=== GATED ROUTES (should redirect, never render content directly) ===")
        for path, status in gated_report:
            self.stdout.write(f"  {path} -> {status}")

        self.stdout.write(f"\nCSV written to {csv_path}")
