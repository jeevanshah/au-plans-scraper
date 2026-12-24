"""SpinTel NBN plans. Static HTML.

Card text: "$ 39 per month For 6 months, then $ 69.95 ongoing* 25 Mbps Download
8 Mbps Upload Typical evening speed". The speeds shown are typical evening ones, so
850/82 is the NBN 1000/100 plan.

SpinTel has a partner page (WhistleOut) that is cheaper than its own NBN page. Both
are read, so the "direct price" beside a partner deal is today's, not a typed-in one.
"""
import logging
import re

from scraper.base import classify_tech_type, fetch_static, normalize_nbn_speed_tier
from scraper.schema import NbnPlan, now_iso

logger = logging.getLogger("scraper.spintel_nbn")

PROVIDER = "SpinTel"
URL = "https://www.spintel.net.au/lp/home/nbn-wo"
DIRECT_URL = "https://www.spintel.net.au/nbn"
REQUIRES_JS = False

CARD_RE = re.compile(
    r"\$\s*(\d+(?:\.\d+)?)\s*per month\s*For (\d+) months?\s*,\s*then \$\s*(\d+(?:\.\d+)?)\s*ongoing\s*\*?\s*"
    r"(\d+)\s*Mbps Download\s*(\d+)\s*Mbps Upload", re.I)


def _cards(url: str) -> dict[str, tuple]:
    text = re.sub(r"\s+", " ", fetch_static(url).get_text(" ", strip=True))
    cards = {}
    for promo, months, regular, down, up in CARD_RE.findall(text):
        tier, _, _ = normalize_nbn_speed_tier(down, up)
        cards.setdefault(tier, (float(promo), int(months), float(regular), float(down)))
    return cards


def scrape() -> list[NbnPlan]:
    direct, partner = {}, {}
    for url, into in ((DIRECT_URL, direct), (URL, partner)):
        try:
            into.update(_cards(url))
        except Exception as exc:  # one page can be down while the other works
            logger.warning("SpinTel: couldn't read %s: %s", url, exc)
    if not direct and not partner:
        raise RuntimeError("no SpinTel plans found on either page")

    scraped_at = now_iso()
    plans = []
    for tier in {**partner, **direct}:
        own, deal = direct.get(tier), partner.get(tier)
        # only call it a partner deal when it beats SpinTel's own price
        is_partner = deal is not None and (own is None or deal[0] < own[0])
        promo, months, regular, evening = deal if is_partner else own
        has_promo = promo < regular
        how = None
        if is_partner:
            how = "Use the partner link. This price is on SpinTel's WhistleOut page"
            how += f", not its own NBN page, where the plan is ${own[0]:g} a month to start." if own else "."
        plans.append(NbnPlan(
            provider=PROVIDER,
            plan_name=tier,
            price_monthly=regular,
            promo_price=promo if has_promo else None,
            promo_period_months=months if has_promo else None,
            contract_length="No lock-in contract",
            speed_tier=tier,
            typical_evening_speed_mbps=evening,
            tech_type=classify_tech_type(tier),
            deal_channel="partner_exclusive" if is_partner else "direct",
            deal_channel_label="WhistleOut Special" if is_partner else "Direct Public Offer",
            direct_public_promo_price=own[0] if is_partner and own else None,
            how_to_get=how,
            direct_url=DIRECT_URL,
            source_url=URL if is_partner else DIRECT_URL,
            scraped_at=scraped_at,
        ))
    return plans
