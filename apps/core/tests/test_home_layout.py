import os
import unittest

from django.core.management import call_command
from django.test import LiveServerTestCase

# Playwright's sync API runs its driver on a loop in the current thread, which
# trips Django's "no async-unsafe ORM access" guard even though nothing here
# is actually async. Harmless for a test process.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - exercised only when the dep is missing
    sync_playwright = None


class HomeLayoutInvariantTests(LiveServerTestCase):
    """Guards the home-page section rhythm established in the CTA/footer-seam
    and spacing-token polish pass: no overlapping sections, a clean CTA-to-footer
    seam, consistent left-edge alignment, alternating backgrounds, no horizontal
    scroll, and real (not just claimed) 44px tap targets."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if sync_playwright is None:
            raise unittest.SkipTest("playwright is not installed")
        try:
            cls._playwright = sync_playwright().start()
            cls._browser = cls._playwright.chromium.launch()
        except Exception as exc:  # pragma: no cover - environment-dependent
            raise unittest.SkipTest(f"Chromium is not available: {exc}")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "_browser"):
            cls._browser.close()
        if hasattr(cls, "_playwright"):
            cls._playwright.stop()
        super().tearDownClass()

    def setUp(self):
        call_command("seed_destinations")
        call_command("seed_tourism_content")

    def _check_at_width(self, width):
        page = self._browser.new_page(viewport={"width": width, "height": 900})
        try:
            page.goto(f"{self.live_server_url}/en/")
            page.wait_for_selector("footer")

            # No horizontal scroll.
            overflow = page.evaluate(
                "document.documentElement.scrollWidth - window.innerWidth"
            )
            self.assertLessEqual(overflow, 1, f"horizontal scroll at {width}px: {overflow}px overflow")

            sections = page.evaluate(
                """
                () => Array.from(document.querySelectorAll('main section[id]')).map((el) => {
                    const rect = el.getBoundingClientRect();
                    return {
                        id: el.id,
                        top: rect.top + window.scrollY,
                        bottom: rect.bottom + window.scrollY,
                        left: rect.left,
                        bg: getComputedStyle(el).backgroundColor,
                    };
                })
                """
            )

            # No two adjacent sections overlap, and no two adjacent sections
            # share a background color.
            for prev, cur in zip(sections, sections[1:]):
                self.assertLessEqual(
                    prev["bottom"], cur["top"] + 1,
                    f"{width}px: #{prev['id']} overlaps #{cur['id']}",
                )
                self.assertNotEqual(
                    prev["bg"], cur["bg"],
                    f"{width}px: #{prev['id']} and #{cur['id']} share background {prev['bg']}",
                )

            # Every section's h2 shares the same left gutter edge (390px only;
            # at 1440px the container is centered with wide margins, not a
            # fixed 16px gutter). The CTA now lives inside the footer, not as
            # a `main section[id]`, so it no longer needs an exception here.
            if width <= 480:
                heading_lefts = page.evaluate(
                    """
                    () => Array.from(document.querySelectorAll('main section[id] h2')).map(
                        (el) => el.getBoundingClientRect().left
                    )
                    """
                )
                for left in heading_lefts:
                    self.assertAlmostEqual(left, 16, delta=1)

            # The CTA card is the footer's first block: it must not overlap
            # the section above, must sit comfortably inside the footer (not
            # pinned to its very top edge), and the link columns must clear
            # its bottom by a real gap - not just visually, but structurally
            # (no negative margins on the seam elements themselves creating a
            # false sense of spacing; a few unrelated links elsewhere in the
            # footer use a small negative margin for optical alignment and
            # are not part of this check).
            layout = page.evaluate(
                """
                () => {
                    const main = document.querySelector('main');
                    const footer = document.querySelector('footer');
                    const cta = document.querySelector('[data-testid="plan-your-trip-card"]');
                    const firstColumn = footer.querySelector(':scope > div > div:nth-of-type(2)');
                    const seamElements = [footer, footer.firstElementChild, cta, firstColumn];
                    const negativeMargins = seamElements.filter((el) => {
                        const style = getComputedStyle(el);
                        return [style.marginTop, style.marginBottom, style.marginLeft, style.marginRight].some(
                            (v) => v.startsWith('-')
                        );
                    }).length;
                    return {
                        mainBottom: main.getBoundingClientRect().bottom,
                        footerTop: footer.getBoundingClientRect().top,
                        ctaTop: cta.getBoundingClientRect().top,
                        ctaBottom: cta.getBoundingClientRect().bottom,
                        columnsTop: firstColumn.getBoundingClientRect().top,
                        negativeMargins,
                    };
                }
                """
            )
            self.assertLessEqual(
                layout["mainBottom"], layout["footerTop"] + 1,
                f"{width}px: the section above overlaps the footer",
            )
            self.assertGreaterEqual(
                layout["ctaTop"] - layout["footerTop"], 48 - 1,
                f"{width}px: CTA card sits only {layout['ctaTop'] - layout['footerTop']:.1f}px below the footer top, wanted >= 48px",
            )
            self.assertGreaterEqual(
                layout["columnsTop"] - layout["ctaBottom"], 48 - 1,
                f"{width}px: link columns sit only {layout['columnsTop'] - layout['ctaBottom']:.1f}px below the CTA card, wanted >= 48px",
            )
            self.assertEqual(
                layout["negativeMargins"], 0,
                f"{width}px: {layout['negativeMargins']} footer seam element(s) use a negative margin",
            )

            # Elements that claim a 44/56px tap target actually render at
            # that size.
            tap_targets = page.evaluate(
                """
                () => Array.from(document.querySelectorAll('a, button, summary')).filter((el) => {
                    const cls = el.className && el.className.toString();
                    return cls && /min-h-\\[(44|56)px\\]|min-h-11/.test(cls);
                }).map((el) => {
                    const cls = el.className.toString();
                    const want = cls.includes('56') ? 56 : 44;
                    const rect = el.getBoundingClientRect();
                    return [want, rect.height, rect.width > 0];
                })
                """
            )
            for want, height, visible in tap_targets:
                if not visible:
                    continue
                self.assertGreaterEqual(height, want - 1, f"{width}px: tap target rendered at {height}px, wanted >= {want}px")
        finally:
            page.close()

    def test_home_layout_invariants_at_390(self):
        self._check_at_width(390)

    def test_home_layout_invariants_at_1440(self):
        self._check_at_width(1440)
