"""Starlink Australia home plans, from the price feed its own page reads.

Since late Nov 2026 the Residential page asks for an address before it shows a price
per plan, so there is nothing left on it to scrape. The feed still lists every plan:
customerFacingPrice is the standard price, adjustedPrice the current offer.

Offers are "in select areas" only, so plans are listed at the standard price and the
offer goes in how_to_get. The old scraper read the offer price as the ongoing one: the
$52.50, $77 and $105 it last saw were 30% off $75, $110 and $150.
"""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from scraper.base import DEFAULT_TIMEOUT, USER_AGENT
from scraper.schema import SatellitePlan, now_iso

logger = logging.getLogger("scraper")

PROVIDER = "Starlink"
URL = "https://www.starlink.com/au/residential"
FEED = "https://starlink.com/api/webagg/v1/public/marketing/availability?invitationTypeCode=1&isoCountryCode=AU"
REQUIRES_JS = False


def _feed_in_browser() -> dict:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(user_agent=USER_AGENT)
            page.goto("https://starlink.com/au/residential", wait_until="load", timeout=45000)
            return page.evaluate("url => fetch(url).then(r => r.json())", FEED)
        finally:
            browser.close()


def _feed() -> dict:
    try:
        resp = requests.get(FEED, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        logger.warning("Starlink: feed failed (%s), trying it in a browser", exc)
        return _feed_in_browser()


def _offer(sub: dict) -> str | None:
    offer, months = sub.get("adjustedPrice"), sub.get("durationInMonths")
    if not offer or not months or offer >= sub["customerFacingPrice"]:
        return None
    note = f"Offer in select areas: A${offer:.2f} a month for the first {months} months"
    if sub.get("promoEndDate"):
        ends = datetime.fromisoformat(sub["promoEndDate"]).astimezone(ZoneInfo("Australia/Sydney"))
        note += f", if you order by {ends.day} {ends:%B %Y}"
    return note + ". Enter your address on Starlink's page to see if you get it."


def scrape() -> list[SatellitePlan]:
    scraped_at = now_iso()
    plans = []
    for sub in _feed().get("subscriptions") or []:
        if "-residential" not in (sub.get("productId") or "") or not sub.get("customerFacingPrice"):
            continue
        if sub.get("isoCurrencyCode") != "AUD":
            raise RuntimeError(f"Starlink feed is in {sub.get('isoCurrencyCode')}, not AUD")
        plans.append(SatellitePlan(
            provider=PROVIDER,
            plan_name=sub["description"].strip(),
            price_monthly=float(sub["customerFacingPrice"]),
            is_unlimited_data=True,
            network="Starlink",
            contract_length="No lock-in contract",
            deal_channel="direct",
            deal_channel_label="Direct Public Offer",
            how_to_get=_offer(sub),
            direct_url=URL,
            source_url=URL,
            scraped_at=scraped_at,
        ))
    if not plans:
        raise RuntimeError("no home plans in the Starlink feed")
    return plans
