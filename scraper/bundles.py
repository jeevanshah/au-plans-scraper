"""Telco Bundles comparison engine.

Models bundle discounts across Australian telcos when pairing NBN broadband
with Mobile SIMs, Energy plans, or Banking perks. Outputs structured bundle
records conforming to the exact jrsdigital-site front-end schema.

Every rule in RULES was read off the provider's own page on 2026-12-24 (the
`source` link). Don't add one from memory or a comparison site: Tangerine's
"CommBank 30% off" and Flip's "mobile discount" both turned out not to exist.
"""
from __future__ import annotations

import re
from typing import Literal
from pydantic import BaseModel, Field


class BundleRuleInfo(BaseModel):
    hasBundle: bool = True
    type: Literal["mobile", "energy", "bank_perk"]
    discountMonthly: float = Field(gt=0)
    shortLabel: str
    label: str
    description: str
    howToGet: str
    realityCheck: str
    cisUrl: str


class BundleDeal(BaseModel):
    id: str
    provider: str
    title: str
    tier: str
    serviceType: Literal["bundle"] = "bundle"
    broadbandName: str
    broadbandSpeed: str
    secondaryName: str
    secondaryType: Literal["mobile", "energy", "bank_perk"]
    promoPrice: float = Field(gt=0)
    regularPrice: float = Field(gt=0)
    promoMonths: int | None = Field(default=None, gt=0)
    totalFirstYear: float = Field(gt=0)
    totalSixMonth: float = Field(gt=0)
    annualSavings: float = Field(ge=0)
    discountMonthly: float = Field(gt=0)
    url: str
    bundleRule: BundleRuleInfo


_GB_RE = re.compile(r"(\d+(?:\.\d+)?)\s*GB", re.I)


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _normalize_tier(tier: str) -> str:
    """Normalize speed tier to standard format e.g. 'NBN 50/20' -> 'NBN 50'."""
    m = re.search(r"NBN\s*(\d+)", tier, re.IGNORECASE)
    if m:
        return f"NBN {m.group(1)}"
    return tier


def _broadband_speed(tier: str) -> str:
    """Extract standard speed representation e.g. 'NBN 50/20' -> '50/20 Mbps'."""
    m = re.search(r"(\d+(?:/\d+)?)", tier)
    if m:
        return f"{m.group(1)} Mbps"
    return tier


def _months(first: float, months: int | None, after: float) -> list[float]:
    """Twelve monthly prices: `first` for `months` months, then `after`."""
    n = min(12, months or 0)
    return [first] * n + [after] * (12 - n)


def _plan_months(plan: dict) -> list[float]:
    regular = plan["regularPrice"]
    promo = plan.get("promoPrice")
    if promo is None or promo >= regular:
        return [regular] * 12
    return _months(promo, plan.get("promoMonths"), regular)


# type      what the household adds to its NBN plan
# off       which bill the discount comes off
# amount    dollars a month
# starts    first month the discount applies (7 = after a 6-month intro)
# min_gb    smallest SIM that qualifies
RULES = [
    dict(provider="Aussie Broadband", type="mobile", amount=5.0,
         short="Save $5/mo with Mobile", label="$5/mo off NBN for each mobile SIM, up to five",
         description="$5 a month off your internet for every Aussie Broadband mobile SIM on the same account, up to five.",
         how="Add an Aussie Broadband SIM to your internet account. The discount shows on the next bill.",
         check="If the SIM came with a promo code, the $5 starts after that promo ends. A budget SIM elsewhere may still cost less overall.",
         source="https://www.aussiebroadband.com.au/bundles/"),
    dict(provider="Superloop", type="mobile", amount=5.0,
         short="Save $5/mo with Mobile", label="$5/mo off NBN with one extra service, up to $15/mo with five",
         description="$5 a month off your internet with one extra Superloop service, plus $2.50 for each one after that, up to $15 with five.",
         how="Add the SIM to the same Superloop account as your internet.",
         check="The discount starts on the first internet bill after the 1st of the next month.",
         source="https://files.superloop.com/terms/SL-Residential-Bundle-and-Save-Discount-TCs.pdf"),
    dict(provider="TPG", type="mobile", amount=5.0, starts=7, min_gb=50,
         short="Save $5/mo on Mobile from month 7", label="$5/mo off a Medium or Large SIM from month 7",
         description="$5 a month off a TPG Medium (50GB) or Large (100GB) SIM when it's linked to TPG internet. It starts in month 7.",
         how="Link the SIM and the internet plan in My Account.",
         check="The Small SIM doesn't qualify. TPG mobile runs on the Vodafone network, so check coverage first.",
         source="https://www.tpg.com.au/nbn"),
    dict(provider="iiNet", type="mobile", amount=5.0, starts=7, min_gb=50,
         short="Save $5/mo on Mobile from month 7", label="$5/mo off a Medium or Large SIM after the intro price",
         description="$5 a month off an eligible iiNet SIM when it's linked to iiNet internet. It can't be combined with the intro price, so it starts after that ends.",
         how="Link the SIM and the internet plan in Toolbox.",
         check="iiNet mobile runs on the Vodafone network, so check coverage first.",
         source="https://www.iinet.net.au/sim-only-plans"),
    dict(provider="Vodafone", type="mobile", amount=10.0,
         short="Save $10/mo with Postpaid", label="$10/mo off NBN with a postpaid mobile plan",
         description="$10 a month off your NBN plan while at least one Vodafone postpaid mobile plan is on the same account.",
         how="Put the NBN plan on the same account as your postpaid mobile plan.",
         check="Prepaid doesn't count. Lose the last postpaid plan and you lose the discount.",
         source="https://www.vodafone.com.au/plans/bundle"),
    dict(provider="Mate", type="mobile", amount=10.0,
         short="Save $10/mo with Mobile", label="$10/mo off NBN with any MATE SIM",
         description="$10 a month off your internet while you have a MATE SIM plan on the same account. It's one $10 discount, however many SIMs you add.",
         how="Add a MATE SIM to your internet account. The discount is automatic.",
         check="If you only need a few GB, a budget SIM elsewhere may still cost less overall.",
         source="https://www.letsbemates.com.au/mate/faq/how-does-your-mobile-bundle-discount-work/"),
    dict(provider="amaysim", type="mobile", amount=10.0, starts=7, cycle=28,
         short="Save $10/mo with Mobile from month 7", label="$10/mo off NBN from month 7 with an amaysim SIM",
         description="After the 6-month intro price ends, amaysim takes $10 a month off your NBN plan for as long as you keep an active amaysim SIM.",
         how="Sign up for the NBN plan with the same amaysim account as your SIM.",
         check="amaysim SIMs renew every 28 days, so you pay 13 times a year. That's included in these totals.",
         source="https://www.amaysim.com.au/bundles"),
    dict(provider="Dodo", type="energy", amount=5.0, add="Dodo Electricity", slug="electricity",
         short="Save $5/mo with Electricity", label="$5/mo off NBN with Dodo electricity",
         description="$5 a month off your Dodo internet when you also have Dodo electricity.",
         how="Sign up for Dodo electricity at the same address. Certain areas only.",
         check="These totals don't include your power bill. A slightly dearer energy rate can wipe out the $5, so compare on energymadeeasy.gov.au first.",
         source="https://www.dodo.com/sites/dodo/files/cis/Dodo_NBN_CIS.pdf"),
    dict(provider="Dodo", type="energy", amount=10.0, add="Dodo Electricity & Gas", slug="dual-energy",
         short="Save $10/mo with Power & Gas", label="$10/mo off NBN with Dodo electricity and gas",
         description="$10 a month off your Dodo internet when you have both Dodo electricity and gas. NSW and Victoria only.",
         how="Sign up for Dodo electricity and gas at the same address.",
         check="These totals don't include your power and gas bills. Compare energy rates on energymadeeasy.gov.au first.",
         source="https://www.dodo.com/sites/dodo/files/cis/Dodo_NBN_CIS.pdf"),
    dict(provider="More Telecom", type="bank_perk", amount=25.0, lasts=36, then=10.0,
         add="Commonwealth Bank Customer Perk", slug="cba-perk", title="CommBank $25 off",
         short="Save $25/mo with CommBank", label="$25/mo off NBN for 36 months for CommBank customers",
         description="CommBank customers get $25 a month off More's standard price for 36 months, then $10 a month off.",
         how="Sign up on More's website by 31 March 2027, verify with ConnectID, and pay with a CommBank card.",
         check="Stop paying with a CommBank card and the discount stops.",
         source="https://www.commbank.com.au/latest/partnerships/more-telecom.html"),
]


def _pick_sim(sims: list[dict], rule: dict) -> dict | None:
    """The cheapest SIM on sale today that qualifies for the discount."""
    def gb(sim: dict) -> float:
        m = _GB_RE.search(sim.get("tier") or "")
        return float(m.group(1)) if m else 0.0

    ok = [s for s in sims
          if s.get("regularPrice") and gb(s) >= rule.get("min_gb", 0)
          and (not rule.get("cycle") or s.get("billingCycleDays") == rule["cycle"])]
    return min(ok, key=lambda s: (s["regularPrice"], -gb(s)), default=None)


def generate_bundles(all_deals: list[dict], month_key: str | None = None) -> list[dict]:
    """Price each rule against the NBN plans and SIMs in the feed. A SIM that
    isn't in the feed is never priced from a typed-in number."""
    live = [d for d in all_deals if not d.get("stale")]
    out: dict[str, dict] = {}

    for rule in RULES:
        provider = rule["provider"]
        add, slug, extra = rule.get("add"), rule.get("slug"), [0.0] * 12
        if rule["type"] == "mobile":
            sim = _pick_sim([d for d in live if d.get("provider") == provider and d.get("serviceType") == "mobile"], rule)
            if not sim:
                continue
            add = f"{sim['tier']} SIM"
            slug = _slugify(add)
            # Prepaid SIMs that renew every 28 days are paid 13 times a year
            scale = 13 / 12 if rule.get("cycle") == 28 else 1
            extra = [p * scale for p in _plan_months(sim)]

        starts, lasts, then = rule.get("starts", 1), rule.get("lasts"), rule.get("then", 0.0)
        discount = [rule["amount"] if m >= starts else 0.0 for m in range(1, 13)]
        ongoing_discount = then if lasts else rule["amount"]
        info = BundleRuleInfo(
            type=rule["type"], discountMonthly=rule["amount"], shortLabel=rule["short"], label=rule["label"],
            description=rule["description"], howToGet=rule["how"], realityCheck=rule["check"], cisUrl=rule["source"],
        )

        for nbn in live:
            if nbn.get("provider") != provider or nbn.get("serviceType") != "nbn":
                continue
            tier = _normalize_tier(nbn.get("tier", ""))
            # The bank offer comes off the standard price, not the intro price
            internet = [nbn["regularPrice"]] * 12 if rule["type"] == "bank_perk" else _plan_months(nbn)
            monthly = [round(i + e - d, 2) for i, e, d in zip(internet, extra, discount)]
            ongoing = round(nbn["regularPrice"] + extra[-1] - ongoing_discount, 2)
            same = next((n for n, p in enumerate(monthly) if p != monthly[0]), 12)
            bundle = BundleDeal(
                id=f"bundle-{_slugify(provider)}-{_slugify(tier)}-{slug}",
                provider=provider,
                title=f"{tier} + {rule.get('title', add)}",
                tier=tier,
                broadbandName=nbn.get("title") or tier,
                broadbandSpeed=_broadband_speed(nbn.get("tier", "")),
                secondaryName=add,
                secondaryType=rule["type"],
                promoPrice=monthly[0],
                regularPrice=ongoing,
                promoMonths=lasts or (same if same < 12 or ongoing != monthly[0] else None),
                totalFirstYear=round(sum(monthly), 2),
                totalSixMonth=round(sum(monthly[:6]), 2),
                annualSavings=round(sum(discount), 2),
                discountMonthly=rule["amount"],
                url=nbn.get("url") or rule["source"],
                bundleRule=info,
            )
            out.setdefault(bundle.id, bundle.model_dump())

    return list(out.values())
