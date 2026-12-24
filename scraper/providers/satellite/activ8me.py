"""Activ8me nbn Sky Muster Plus Premium satellite plans scraper. The plan cards are
rendered client-side (Next.js) even before an address is entered, so fetch_js is
needed -- fetch_static only sees the pre-hydration shell with no plan prices."""
import re

from scraper.base import fetch_js
from scraper.schema import SatellitePlan, now_iso

PROVIDER = "Activ8me"
URL = "https://www.activ8me.net.au/internet/skymuster"
DIRECT_URL = "https://www.activ8me.net.au/internet/skymuster"
REQUIRES_JS = True

CARD_RE = re.compile(
    r"(?P<name>Premium \d+)\s*nbn\s*.?\s*(?P<speed>\d+/\d+)\s*Unlimited Data Allowance\*\s*"
    r"\$\s*(?P<price>[\d.]+)\s*/month"
    r"(?:\s*for the first\s*(?P<months>\d+)\s*months\W*then\s*\$\s*(?P<ongoing>[\d.]+))?"
)


def scrape() -> list[SatellitePlan]:
    soup = fetch_js(URL, wait_until="load", settle_ms=4000)
    text = soup.get_text(" ", strip=True)

    plans = []
    scraped_at = now_iso()
    seen_names = set()

    for match in CARD_RE.finditer(text):
        plan_name = match.group("name")
        if plan_name in seen_names:
            continue
        seen_names.add(plan_name)

        speed_tier = match.group("speed")
        headline = float(match.group("price"))
        ongoing = match.group("ongoing")
        price_monthly = float(ongoing) if ongoing else headline

        plans.append(
            SatellitePlan(
                provider=PROVIDER,
                plan_name=f"{plan_name} ({speed_tier})",
                price_monthly=price_monthly,
                promo_price=headline if ongoing else None,
                promo_period_months=int(match.group("months")) if ongoing else None,
                upfront_hardware_cost=None,
                data_allowance_gb=None,
                is_unlimited_data=True,
                network="Sky Muster",
                contract_length="Month-to-month contract",
                deal_channel="direct",
                deal_channel_label="Direct Public Offer",
                direct_url=DIRECT_URL,
                source_url=URL,
                scraped_at=scraped_at,
            )
        )
    return plans
