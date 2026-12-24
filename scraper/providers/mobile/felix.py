"""Felix Mobile plans. Static HTML (Next.js, server-rendered).

Card text: "50GB $ 17.50 /month for 3 months , then $ 35". No end date ("until
withdrawn"). Until 24 Dec 2026 this file held typed-in prices, $5 a month too low by
then. Never put prices in here.

The page can disagree with itself: on 24 Dec 2026 the 25GB card said 3 months and the
promotion terms said 2. The shorter one is used, so nobody is told they'll pay less.
"""
import re

from scraper.base import fetch_static
from scraper.schema import MobilePlan, now_iso

PROVIDER = "Felix"
URL = "https://www.felixmobile.com.au/plan"
REQUIRES_JS = False

NAME = r"(\d+GB|Unlimited\+?)(?:\s+mobile data)?"
CARD_RE = re.compile(
    NAME + r"\s+\$\s*([\d.]+)\s*/month for (?:first )?(\d+) (?:months|mths)\s*,\s*then \$\s*(\d+(?:\.\d+)?)", re.I)
TERMS_RE = re.compile(NAME + r"\s+for \$([\d.]+)/mth for (\d+) months", re.I)


def scrape() -> list[MobilePlan]:
    text = re.sub(r"\s+", " ", fetch_static(URL).get_text(" ", strip=True))
    scraped_at = now_iso()
    terms = {(name.lower(), float(promo)): int(months) for name, promo, months in TERMS_RE.findall(text)}
    plans: dict[str, MobilePlan] = {}  # the carousel repeats every card
    for name, promo, months, regular in CARD_RE.findall(text):
        gb = None if name.lower().startswith("unlimited") else float(name[:-2])
        length = min(int(months), terms.get((name.lower(), float(promo)), int(months)))
        plans.setdefault(name, MobilePlan(
            provider=PROVIDER,
            plan_name=name,
            price_monthly=float(regular),
            promo_price=float(promo),
            promo_period_months=length,
            contract_length="Month-to-month",
            data_allowance_gb=gb,
            is_unlimited_data=gb is None,
            network="Vodafone",
            source_url=URL,
            scraped_at=scraped_at,
        ))
    if len(plans) < 3:
        raise RuntimeError(f"found {len(plans)} Felix plans, expected at least 3")
    return list(plans.values())
