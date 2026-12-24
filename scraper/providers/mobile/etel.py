"""E.Tel monthly SIM-only plans. Static HTML, no JS rendering needed.

Each plan is one <li class="ep-card">: an intro price, "$X/m first N months" and
"$Y/month thereafter". The card text never states the data allowance, so it comes
from the plan links ("/offer/value-promo-30gb-5g"). The 5G page shows the same
three plans in a looping carousel with cloned cards, so this reads the plain list.

Links go through Commission Factory (affiliate 94613, merchant 93449).
"""
import re
import urllib.parse

from scraper.base import fetch_static
from scraper.schema import MobilePlan, now_iso

PROVIDER = "E.Tel"
URL = "https://etel.com.au/best-value-mobile-plans"
REQUIRES_JS = False
AFFILIATE_BASE = "https://t.cfjump.com/94613/t/93449"

PROMO_RE = re.compile(r"\$([\d.]+)/m(?:onth)?\s+first\s+(\d+)\s+months", re.I)
REGULAR_RE = re.compile(r"\$([\d.]+)/m(?:onth)?\s+thereafter", re.I)
DATA_RE = re.compile(r"-(\d+)gb", re.I)


def make_affiliate_url(direct_url: str) -> str:
    return f"{AFFILIATE_BASE}?Url={urllib.parse.quote(direct_url, safe='')}"


def scrape() -> list[MobilePlan]:
    soup = fetch_static(URL)
    scraped_at = now_iso()
    plans: dict[int, MobilePlan] = {}
    for card in soup.select("li.ep-card"):
        text = card.get_text(" ", strip=True)
        links = [a["href"] for a in card.select("a[href]") if DATA_RE.search(a["href"])]
        promo, regular = PROMO_RE.search(text), REGULAR_RE.search(text)
        if not links or not regular:
            continue
        # "/offer/..." explains the plan; "/buysim/..." drops people into a checkout
        link = next((h for h in links if "/offer/" in h), links[0])
        direct = urllib.parse.urljoin(URL, link.split("?")[0])
        gb = int(DATA_RE.search(link).group(1))
        plans.setdefault(gb, MobilePlan(
            provider=PROVIDER,
            plan_name=f"{gb}GB",
            price_monthly=float(regular.group(1)),
            promo_price=float(promo.group(1)) if promo else None,
            promo_period_months=int(promo.group(2)) if promo else None,
            contract_length="Month-to-month",
            billing_cycle_days=30,
            data_allowance_gb=float(gb),
            network="Optus",
            network_tech="5G",
            deal_channel="affiliate",
            deal_channel_label="E.Tel Partner Link",
            direct_url=direct,
            source_url=make_affiliate_url(direct),
            scraped_at=scraped_at,
        ))
    return [plans[gb] for gb in sorted(plans)]
