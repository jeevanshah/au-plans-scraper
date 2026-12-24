"""Page text below was copied from felixmobile.com.au and spintel.net.au on 2026-12-24."""
import ast
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from scraper.providers.mobile import felix
from scraper.providers.nbn import spintel_nbn as spintel
from scraper.transform import mobile_plan_to_deal

FELIX = """25GB $ 15 /month for 3 months , then $ 30 Unlimited talk and text Add 10GB for $10. Buy now
50GB $ 17.50 /month for 3 months , then $ 35 Unlimited talk and text Add 10GB for $10. Buy now
50% off for 3 mths Unlimited mobile data $ 20 /month for 3 months , then $ 40 Unlimited mobile data at speeds up to 40Mbps .
New plan Unlimited+ mobile data $ 25 /month for first 3 mths , then $ 50 Unlimited data at speeds up to 80Mbps
25GB $ 30 50GB $ 35 Unlimited $ 40 Unlimited+ $ 50 Previous 25GB $ 15 /month for 3 months , then $ 30
How much is unlimited data? Our unlimited data plan at speeds up to 40Mbps is $40 per month
50GB for $17.50/mth for 3 months, then $35/mth. Offer available only to new customers.
25GB for $15/mth for 2 months, then $30/mth. Offer available only to new customers."""


def _spintel(rows):
    return "Choose your nbn® plan " + " ".join(
        f"Save $185.70 over 6 months $ {promo} per month For 6 months, then $ {then} ongoing* {down} Mbps Download {up} Mbps Upload "
        f"Typical evening speed 7pm till 11pm Unlimited Data $0 Setup *Plan is $ {promo} /month for 6 months, then $ {then} /month ongoing"
        for promo, then, down, up in rows)


OWN = _spintel([(44, 69.95, 25, 8), (69, 89.95, 500, 42), (69, 94.95, 750, 42), (79, 104.95, 850, 82)])
PARTNER = _spintel([(39, 69.95, 25, 8), (59, 89.95, 500, 42), (64, 94.95, 750, 42), (74, 104.95, 850, 82)])


def _soup(text):
    return BeautifulSoup(f"<body><p>{text}</p></body>", "lxml")


def test_felix(monkeypatch):
    monkeypatch.setattr(felix, "fetch_static", lambda url: _soup(FELIX))
    plans = felix.scrape()
    assert [(p.plan_name, p.promo_price, p.promo_period_months, p.price_monthly) for p in plans] == [
        ("25GB", 15, 2, 30),  # card says 3 months, terms say 2: use the shorter
        ("50GB", 17.5, 3, 35), ("Unlimited", 20, 3, 40), ("Unlimited+", 25, 3, 50)]
    deals = [mobile_plan_to_deal(p) for p in plans]
    assert len({d["id"] for d in deals}) == 4
    assert [d["tier"] for d in deals] == [d["title"] for d in deals] == ["25GB", "50GB", "Unlimited", "Unlimited+"]


def test_felix_fails_when_the_wording_changes(monkeypatch):
    monkeypatch.setattr(felix, "fetch_static", lambda url: _soup("felix plans from $30"))
    with pytest.raises(RuntimeError):
        felix.scrape()


def test_spintel_reads_both_prices(monkeypatch):
    monkeypatch.setattr(spintel, "fetch_static", lambda url: _soup(PARTNER if url == spintel.URL else OWN))
    plans = {p.speed_tier: p for p in spintel.scrape()}
    assert {t: (p.promo_price, p.direct_public_promo_price, p.price_monthly) for t, p in plans.items()} == {
        "NBN 25/10": (39, 44, 69.95), "NBN 500/50": (59, 69, 89.95), "NBN 750/50": (64, 69, 94.95), "NBN 1000/100": (74, 79, 104.95)}
    assert plans["NBN 1000/100"].typical_evening_speed_mbps == 850
    assert all(p.promo_period_months == 6 and p.source_url == spintel.URL for p in plans.values())


def test_spintel_without_the_partner_page(monkeypatch):
    def fetch(url):
        if url == spintel.URL:
            raise RuntimeError("404")
        return _soup(OWN)
    monkeypatch.setattr(spintel, "fetch_static", fetch)
    plans = spintel.scrape()
    assert [p.promo_price for p in plans] == [44, 69, 69, 79]
    assert all(p.deal_channel == "direct" and p.source_url == spintel.DIRECT_URL for p in plans)


def test_no_typed_in_prices():
    """Lyca, Felix, Buddy Telco, Southern Phone and part of SpinTel all held typed-in
    prices that went wrong unnoticed. A provider file has no reason to hold one."""
    root = Path(__file__).parent.parent / "scraper/providers"
    found = {}
    for f in root.glob("*/*.py"):
        nums = [n.value for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
                if isinstance(n, ast.Constant) and isinstance(n.value, float) and n.value >= 5 and n.value != 30.4167]  # average days in a month
        if nums:
            found[f.name] = nums
    assert found == {}
