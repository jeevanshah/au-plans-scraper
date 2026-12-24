"""Lyca Mobile prepaid plans, read from the JSON its pages carry (__NEXT_DATA__).

The SIM-only page lists the 28-day plans. Each plan's own page has the standard
price (basePrice), the intro price (promotionalPricing) and, in the text, how many
renewals the intro lasts. The long-term packs load later in the browser, so their
pages are named here; a pack Lyca has stopped selling comes back empty and is left out.

Until 24 Dec 2026 this file held typed-in prices that nobody was checking. The site
kept naming a "360GB for $150" pack as Australia's cheapest SIM after Lyca dropped it.
Never put prices in here.

Bonus data on the first few renewals isn't counted: the plan is listed at the
allowance it settles on. All plans run on the Vodafone network. Links go through
Commission Factory (affiliate 94613, merchant 45861).
"""
import json
import logging
import re
import urllib.parse
from datetime import date

from bs4 import BeautifulSoup

from scraper.base import fetch_static
from scraper.schema import MobilePlan, now_iso

logger = logging.getLogger("scraper")

PROVIDER = "Lyca Mobile"
SITE = "https://www.lycamobile.com.au/en"
URL = f"{SITE}/bundles/sim-only-plans/"
LONG_TERM = ("small", "medium-plan")
REQUIRES_JS = False
AFFILIATE_BASE = "https://t.cfjump.com/94613/t/45861"

DATA_RE = re.compile(r"(\d+(?:\.\d+)?)\s*GB", re.I)
ONGOING_DATA_RE = re.compile(r"then enjoy (?:a reliable )?(\d+(?:\.\d+)?)\s*GB", re.I)
FIRST_RE = re.compile(r"\$[\d.]+ for (?:the )?first renewal", re.I)
RENEWALS_RE = re.compile(r"\$[\d.]+ for (\d+) renewals", re.I)
ENDS_RE = re.compile(r"ends (?:on )?(\d{1,2})[.-](\d{1,2})[.-](\d{4})", re.I)


def make_affiliate_url(direct_url: str) -> str:
    return f"{AFFILIATE_BASE}?Url={urllib.parse.quote(direct_url, safe='')}"


def _page_props(url: str) -> dict:
    tag = fetch_static(url).find("script", id="__NEXT_DATA__")
    if tag is None:
        raise RuntimeError(f"no plan data on {url}")
    return json.loads(tag.string)["props"]["pageProps"]


def _plan(slug: str, scraped_at: str) -> MobilePlan | None:
    url = f"{SITE}/bundle/{slug}/"
    info = _page_props(url).get("pdpSeoData") or {}
    if not info.get("bundleGroupDetails"):
        logger.warning("Lyca Mobile: %s is no longer sold", slug)
        return None
    group = info["bundleGroupDetails"][0]
    text = re.sub(r"\s+", " ", BeautifulSoup(info.get("longDescription") or "", "lxml").get_text(" "))
    regular = float(group["basePrice"])
    promo = float(group.get("promotionalPricing") or 0) or None
    if promo is not None and promo >= regular:
        promo = None

    count, unit = int(group["productValidity"]), group["productValidityUnit"].lower()
    long_term = unit.startswith("renewal")  # a pack of 30-day renewals, paid once
    days = count * 30 if long_term else count

    months = None
    if promo is not None:
        if long_term:
            months = count
        elif FIRST_RE.search(text):
            months = 1
        elif m := RENEWALS_RE.search(text):
            months = int(m.group(1))
        else:
            raise RuntimeError(f"{slug}: intro price ${promo:g} but no length in: {text[:120]}")

    data = ONGOING_DATA_RE.search(text) or DATA_RE.search(info.get("title") or "")
    if not data:
        raise RuntimeError(f"{slug}: no data allowance found")
    ends = ENDS_RE.search(info.get("promoOfferLine2") or "")
    return MobilePlan(
        provider=PROVIDER,
        plan_name=info["productDisplayName"].strip(),
        price_monthly=regular,
        promo_price=promo,
        promo_period_months=months,
        promo_end_date=date(int(ends[3]), int(ends[2]), int(ends[1])).isoformat() if ends and promo else None,
        contract_length=f"{days}-day expiry",
        billing_cycle_days=days,
        data_allowance_gb=float(data.group(1)),
        network="Vodafone",
        network_tech="5G",
        deal_channel="affiliate",
        deal_channel_label="Lyca Partner Link",
        direct_url=url,
        source_url=make_affiliate_url(url),
        scraped_at=scraped_at,
    )


def scrape() -> list[MobilePlan]:
    scraped_at = now_iso()
    slugs = [p["urlKey"] for p in _page_props(URL).get("ssrPlans") or [] if p.get("urlKey")]
    if not slugs:
        raise RuntimeError("no plans listed on the SIM-only page")
    return [p for slug in [*slugs, *LONG_TERM] if (p := _plan(slug, scraped_at))]
