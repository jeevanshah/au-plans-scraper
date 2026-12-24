"""Parser regression tests against saved HTML fixtures -- no live network calls."""
import json
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from scraper.providers.mobile import amaysim as mobile_amaysim
from scraper.providers.mobile import telstra as mobile_telstra
from scraper.providers.mobile import tpg as mobile_tpg
from scraper.providers.mobile import vodafone as mobile_vodafone
from scraper.providers.mobile import kogan as mobile_kogan
from scraper.providers.mobile import felix as mobile_felix
from scraper.providers.mobile import boost as mobile_boost
from scraper.providers.mobile import aldimobile as mobile_aldi
from scraper.providers.mobile import dodo_mobile
from scraper.providers.mobile import aussie_broadband_mobile as mobile_aussie_broadband
from scraper.providers.mobile import moose_mobile
from scraper.providers.mobile import mate
from scraper.providers.nbn import aussie_broadband, dodo, exetel, superloop, tangerine
from scraper.providers.nbn import spintel_nbn as nbn_spintel
from scraper.providers.nbn import telstra as nbn_telstra
from scraper.providers.nbn import iinet as nbn_iinet
from scraper.providers.nbn import vodafone_nbn as nbn_vodafone
from scraper.providers.nbn import tpg_nbn as nbn_tpg
from scraper.providers.nbn import flip_nbn as nbn_flip
from scraper.providers.nbn import swoop_nbn as nbn_swoop
from scraper.providers.nbn import neptune_nbn as nbn_neptune
from scraper.providers.nbn import more_nbn
from scraper.providers.nbn import purple_connect
from scraper.providers.nbn import arctel
from scraper.providers.nbn import optus
from scraper.providers.nbn import leaptel
from scraper.providers.nbn import amaysim_nbn
from scraper.providers.nbn import pentanet as nbn_pentanet
from scraper.providers.nbn import future_broadband as nbn_future
from scraper.providers.nbn import mint_telecom as nbn_mint
from scraper.providers.nbn import mate as nbn_mate
from scraper.providers.nbn import launtel as nbn_launtel
from scraper.providers.nbn import kogan_nbn
from scraper.providers.nbn import belong_nbn
from scraper.providers.nbn import southern_phone_nbn
from scraper.providers.nbn import skymesh_nbn
from scraper.providers.nbn import activ8me_nbn
from scraper.providers.nbn import buddy_telco_nbn
from scraper.providers.satellite import starlink as satellite_starlink
from scraper.providers.satellite import activ8me as satellite_activ8me
from scraper.transform import mobile_plan_to_deal, nbn_plan_to_deal, satellite_plan_to_deal

FIXTURES = Path(__file__).parent / "fixtures"


def _soup(filename: str) -> BeautifulSoup:
    html = (FIXTURES / filename).read_text(encoding="utf-8")
    return BeautifulSoup(html, "lxml")


# ========== NBN tests ==========

def test_aussie_broadband_nbn(monkeypatch):
    monkeypatch.setattr(aussie_broadband, "fetch_static", lambda url: _soup("aussie_broadband_nbn.html"))
    plans = aussie_broadband.scrape()
    assert len(plans) >= 5
    for p in plans:
        assert p.provider == "Aussie Broadband"
        assert p.price_monthly > 0
        assert p.speed_tier.startswith("NBN")


def test_tangerine_nbn(monkeypatch):
    monkeypatch.setattr(tangerine, "fetch_static", lambda url: _soup("tangerine_nbn.html"))
    plans = tangerine.scrape()
    assert len(plans) == 4
    names = {p.plan_name for p in plans}
    assert {"Value", "Value Plus", "Speedy Max", "UltraSpeedy"} <= names
    for p in plans:
        assert p.promo_price is not None
        assert p.promo_price < p.price_monthly


def test_telstra_nbn(monkeypatch):
    monkeypatch.setattr(nbn_telstra, "fetch_static", lambda url: _soup("telstra_nbn.html"))
    plans = nbn_telstra.scrape()
    assert len(plans) == 5
    names = {p.plan_name for p in plans}
    assert names == {"Basic", "Essential", "Premium", "Ultimate", "Ultrafast"}
    for p in plans:
        assert p.price_monthly > 0


def test_dodo_nbn(monkeypatch):
    monkeypatch.setattr(dodo, "fetch_static", lambda url: _soup("dodo_nbn.html"))
    plans = dodo.scrape()
    assert len(plans) == 6  # Fixed Wireless variants excluded
    names = {p.plan_name for p in plans}
    assert names == {"Everyday", "Value", "Fast", "Fast Plus", "Superfast", "Ultrafast"}
    for p in plans:
        assert p.promo_price < p.price_monthly
        assert p.promo_end_date == "2026-09-01"
        assert p.promo_period_months == 6
        assert p.tech_type in ("Fibre", "Fibre and FTTN")


def test_dodo_nbn_intro_length_survives_a_new_discount(monkeypatch):
    """Text of dodo.com/nbn on 2026-12-24, when "$30 MTH OFF" had become "$20 MTH OFF"."""
    html = """<div class="plan-tile">$20 MTH OFF FOR 12 MONTHS EVERYDAY NBN25/10 $73.99 $53 . 99 /mth Plan price may change
      Typical evening speeds (7–11pm): 25 Mbps download, 10 Mbps upload. Available connection types FTTN FTTC FTTB HFC FTTP
      Offer ends 23 Feb 2027</div>"""
    monkeypatch.setattr(dodo, "fetch_static", lambda url: BeautifulSoup(html, "lxml"))
    [plan] = dodo.scrape()
    assert (plan.promo_price, plan.promo_period_months, plan.price_monthly) == (53.99, 12, 73.99)


def test_intro_price_without_a_length_fails_the_provider():
    import run
    ok = {"title": "A", "promoPrice": 50.0, "regularPrice": 70.0, "promoMonths": 6}
    flat = {"title": "B", "promoPrice": 70.0, "regularPrice": 70.0, "promoMonths": None}
    run._check_intro_lengths([ok, flat])
    with pytest.raises(RuntimeError, match="C"):
        run._check_intro_lengths([ok, {**ok, "title": "C", "promoMonths": None}])


def test_superloop_nbn(monkeypatch):
    monkeypatch.setattr(superloop, "fetch_js", lambda url, **kw: _soup("superloop_nbn.html"))
    plans = superloop.scrape()
    assert len(plans) == 5
    names = {p.plan_name for p in plans}
    assert names == {"Everyday", "Extra Value", "Family Max", "Megaspeed", "Lightspeed"}
    for p in plans:
        assert p.promo_price < p.price_monthly


def test_exetel_nbn(monkeypatch):
    monkeypatch.setattr(exetel, "fetch_static", lambda url: _soup("exetel_nbn.html"))
    plans = exetel.scrape()
    assert len(plans) == 1
    assert plans[0].price_monthly == 80.0
    assert plans[0].promo_price is None
    assert plans[0].speed_tier == "NBN 500/50"


def test_iinet_nbn(monkeypatch):
    monkeypatch.setattr(nbn_iinet, "fetch_js", lambda url, **kw: _soup("iinet_nbn.html"))
    plans = nbn_iinet.scrape()
    assert len(plans) >= 3
    for p in plans:
        assert p.provider == "iiNet"
        assert p.price_monthly > 0
        assert p.speed_tier.startswith("NBN")


def test_more_nbn(monkeypatch):
    monkeypatch.setattr(more_nbn, "fetch_static", lambda url: _soup("more_nbn.html"))
    plans = more_nbn.scrape()
    # 4 real buy-cards (data-offer="false") -- the compare table's "Fast" and
    # "Fast Plus" tiers have no matching price/card in this address-free view
    assert len(plans) == 4
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {"Value", "Value Plus", "Fast Max", "Ultrafast"}
    assert by_name["Value"].price_monthly == 80.0
    assert by_name["Value"].speed_tier == "NBN 25/10"
    assert by_name["Value Plus"].price_monthly == 100.0
    assert by_name["Value Plus"].speed_tier == "NBN 50/20"
    assert by_name["Fast Max"].price_monthly == 105.0
    assert by_name["Fast Max"].speed_tier == "NBN 500/50"
    assert by_name["Ultrafast"].price_monthly == 125.0
    assert by_name["Ultrafast"].speed_tier == "NBN 1000/100"
    # Typical evening speed is the page's own busy-hour figure, which for
    # Ultrafast genuinely differs from its nominal 1000/100 tier label
    assert by_name["Ultrafast"].typical_evening_speed_mbps == 700.0
    for p in plans:
        assert p.provider == "More Telecom"
        assert p.promo_price is None
        assert p.contract_length == "No lock-in contract"


def test_purple_connect_nbn(monkeypatch):
    fixture_bytes = (FIXTURES / "purple_connect_cis.pdf").read_bytes()
    monkeypatch.setattr(purple_connect, "_fetch_pdf_bytes", lambda url: fixture_bytes)
    plans = purple_connect.scrape()
    # 7 fixed-line tiers -- the CIS's 4 Fixed Wireless tiers are excluded,
    # same convention as Dodo/Neptune
    assert len(plans) == 7


def test_purple_connect_nbn_details(monkeypatch):
    fixture_bytes = (FIXTURES / "purple_connect_cis.pdf").read_bytes()
    monkeypatch.setattr(purple_connect, "_fetch_pdf_bytes", lambda url: fixture_bytes)
    plans = purple_connect.scrape()
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {
        "Essentials", "Everyday", "Family", "Family Plus",
        "Superfast", "Superfast II", "Ultrafast",
    }
    assert by_name["Essentials"].speed_tier == "NBN 25/10"
    assert by_name["Essentials"].price_monthly == 72.0
    assert by_name["Essentials"].typical_evening_speed_mbps == 24.0
    assert by_name["Family Plus"].speed_tier == "NBN 100/40"
    assert by_name["Family Plus"].price_monthly == 99.0
    assert by_name["Ultrafast"].speed_tier == "NBN 1000/100"
    assert by_name["Ultrafast"].price_monthly == 109.0
    # "Maximum Speed Potential" tiers (the 3 newest fibre-only plans) have no
    # measured typical evening speed yet, per the CIS's own footnote
    assert by_name["Superfast"].typical_evening_speed_mbps is None
    assert by_name["Superfast II"].typical_evening_speed_mbps is None
    assert by_name["Ultrafast"].typical_evening_speed_mbps is None
    for p in plans:
        assert p.provider == "Purple Connect"
        assert p.promo_price is None
        assert p.contract_length == "No lock-in contract"
        assert p.tech_type in ("Fibre", "Fibre and FTTN")


def test_arctel_nbn(monkeypatch):
    monkeypatch.setattr(arctel, "fetch_static", lambda url: _soup("arctel_nbn.html"))
    plans = arctel.scrape()
    # 5 real broadband cards (product_cat-broadband) -- the "Select Your
    # Hardware" eero 7 modem upsell carousel further down the page uses the
    # same product-card markup but is tagged product_cat-modem instead
    assert len(plans) == 5
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {"Cruisy Lite", "Cruisy", "Super Fast", "Ultra Fast", "Hyper Sonic"}

    # Flat-priced plans -- no "then $X" promo text, headline price is regular
    assert by_name["Cruisy Lite"].price_monthly == 48.99
    assert by_name["Cruisy Lite"].promo_price is None
    assert by_name["Cruisy Lite"].speed_tier == "NBN 25/10"
    assert by_name["Cruisy"].price_monthly == 69.99
    assert by_name["Ultra Fast"].price_monthly == 98.99
    assert by_name["Ultra Fast"].speed_tier == "NBN 750/50"

    # Promo plans -- headline price is the promo price, "then $X" is regular
    assert by_name["Super Fast"].price_monthly == 84.99
    assert by_name["Super Fast"].promo_price == 59.99
    assert by_name["Super Fast"].promo_period_months == 6
    assert by_name["Super Fast"].speed_tier == "NBN 500/50"
    assert by_name["Hyper Sonic"].price_monthly == 112.99
    assert by_name["Hyper Sonic"].promo_price == 78.99
    assert by_name["Hyper Sonic"].promo_period_months == 6
    assert by_name["Hyper Sonic"].speed_tier == "NBN 1000/100"
    # Typical evening speed can differ from the advertised tier
    assert by_name["Hyper Sonic"].typical_evening_speed_mbps == 860.0

    for p in plans:
        assert p.provider == "Arctel"
        assert p.contract_length == "No lock-in contract"
        assert p.tech_type is None


def test_optus_nbn(monkeypatch):
    monkeypatch.setattr(optus, "fetch_js", lambda url, **kw: _soup("optus_nbn.html"))
    plans = optus.scrape()
    # 5 plan cards on the page, but 2 (Fast/Promo Plus) share the same 500Mbps
    # tier -- deduped to whichever is cheaper right now (Promo Plus's 6-month
    # $69 promo beats Fast's flat $89), leaving 4 distinct tiers
    assert len(plans) == 4
    by_tier = {p.speed_tier: p for p in plans}
    assert set(by_tier) == {"NBN 25/10", "NBN 50/20", "NBN 500/50", "NBN 1000/100"}

    assert by_tier["NBN 25/10"].plan_name == "Basic"
    assert by_tier["NBN 25/10"].price_monthly == 83.0
    assert by_tier["NBN 25/10"].promo_price == 73.0
    assert by_tier["NBN 25/10"].promo_period_months == 12
    assert by_tier["NBN 25/10"].tech_type == "Fibre and FTTN"

    assert by_tier["NBN 50/20"].plan_name == "Everyday"
    assert by_tier["NBN 50/20"].price_monthly == 97.0
    assert by_tier["NBN 50/20"].promo_price == 87.0

    # The winning 500Mbps card is "Promo Plus", not the flat-priced "Fast"
    # plan it beat out on price
    assert by_tier["NBN 500/50"].plan_name == "Promo Plus"
    assert by_tier["NBN 500/50"].price_monthly == 109.0
    assert by_tier["NBN 500/50"].promo_price == 69.0
    assert by_tier["NBN 500/50"].promo_period_months == 6
    assert by_tier["NBN 500/50"].tech_type == "Fibre"

    assert by_tier["NBN 1000/100"].plan_name == "Ultrafast"
    assert by_tier["NBN 1000/100"].price_monthly == 129.0
    assert by_tier["NBN 1000/100"].promo_price == 119.0
    assert by_tier["NBN 1000/100"].tech_type == "Fibre"

    for p in plans:
        assert p.provider == "Optus"
        assert p.promo_price < p.price_monthly
        assert p.contract_length == "No lock-in contract"


def test_leaptel_nbn(monkeypatch):
    monkeypatch.setattr(leaptel, "fetch_js", lambda url, **kw: _soup("leaptel_nbn.html"))
    plans = leaptel.scrape()
    # 13 real cards from the wp-block-leaptel-plan-list__ssr block -- the
    # page renders every card twice (a hidden SSR fallback + the live
    # Alpine-interactive carousel), scoping to the SSR block and matching
    # its exact "wp-block-leaptel-card" class token (not a substring, which
    # would also match nested sub-elements) avoids double-counting
    assert len(plans) == 13
    by_tier = {p.speed_tier: p for p in plans}
    assert set(by_tier) == {
        "NBN 25/10", "NBN 50/20", "NBN 100/20", "NBN 100/40", "NBN 250/100",
        "NBN 500/50", "NBN 500/200", "NBN 750/50", "NBN 1000/100",
        "NBN 1000/400", "NBN 2000/100", "NBN 2000/200", "NBN 2000/500",
    }
    assert by_tier["NBN 25/10"].plan_name == "Pronto"
    assert by_tier["NBN 25/10"].price_monthly == 75.0
    assert by_tier["NBN 25/10"].promo_price == 50.0
    assert by_tier["NBN 25/10"].promo_period_months == 6
    # No tech-eligibility text on Pronto/Accelerated (available on every
    # fixed-line tech) -- tech_type correctly stays None, not guessed
    assert by_tier["NBN 25/10"].tech_type is None
    assert by_tier["NBN 100/20"].tech_type == "Fibre and FTTN"
    assert by_tier["NBN 500/50"].tech_type == "Fibre"
    # Typical evening speed can differ from the nominal tier (Superfast's
    # real evening download is 700Mbps, not its 750 tier label)
    assert by_tier["NBN 750/50"].typical_evening_speed_mbps == 700.0
    for p in plans:
        assert p.provider == "Leaptel"
        assert p.promo_price < p.price_monthly
        assert p.promo_period_months in (6, 12)


def test_amaysim_nbn(monkeypatch):
    monkeypatch.setattr(amaysim_nbn, "fetch_static", lambda url: _soup("amaysim_nbn.html"))
    monkeypatch.setattr(amaysim_nbn, "now_iso", lambda: "2026-08-15T00:00:00+00:00")
    plans = amaysim_nbn.scrape()
    assert len(plans) == 6
    by_tier = {p.speed_tier: p for p in plans}
    assert set(by_tier) == {
        "NBN 25/10", "NBN 50/20", "NBN 100/20", "NBN 500/50", "NBN 750/50", "NBN 1000/100"
    }

    assert by_tier["NBN 25/10"].plan_name == "NBN 25"
    assert by_tier["NBN 25/10"].price_monthly == 70.0
    assert by_tier["NBN 25/10"].promo_price == 60.0
    assert by_tier["NBN 25/10"].promo_period_months == 6
    assert by_tier["NBN 25/10"].tech_type == "Fibre and FTTN"

    assert by_tier["NBN 100/20"].plan_name == "NBN 100"
    assert by_tier["NBN 100/20"].price_monthly == 90.0
    assert by_tier["NBN 100/20"].promo_price == 50.0
    assert by_tier["NBN 100/20"].promo_period_months == 6
    assert by_tier["NBN 100/20"].promo_end_date == "2026-08-31"

    assert by_tier["NBN 500/50"].tech_type == "Fibre"
    assert by_tier["NBN 1000/100"].tech_type == "Fibre"

    for p in plans:
        assert p.provider == "amaysim"
        assert p.price_monthly > 0
        assert p.contract_length == "No lock-in contract"


# ========== Mobile tests ==========

def test_tpg_mobile(monkeypatch):
    monkeypatch.setattr(mobile_tpg, "fetch_js", lambda url, **kw: _soup("tpg_mobile.html"))
    plans = mobile_tpg.scrape()
    assert len(plans) == 3
    by_name = {p.plan_name: p for p in plans}
    assert by_name["Small Plan"].data_allowance_gb == 25.0
    assert by_name["Medium Plan"].data_allowance_gb == 50.0
    assert by_name["Large Plan"].data_allowance_gb == 100.0
    for p in plans:
        assert p.promo_price < p.price_monthly


def test_telstra_mobile(monkeypatch):
    monkeypatch.setattr(mobile_telstra, "fetch_static", lambda url: _soup("telstra_mobile.html"))
    plans = mobile_telstra.scrape()
    assert len(plans) == 3
    names = {p.plan_name for p in plans}
    assert names == {"Basic", "Essential", "Premium"}
    for p in plans:
        assert p.network == "Telstra"
        assert p.data_allowance_gb > 0


def test_amaysim_mobile(monkeypatch):
    monkeypatch.setattr(mobile_amaysim, "fetch_static", lambda url: _soup("amaysim_mobile.html"))
    plans = mobile_amaysim.scrape()
    assert len(plans) >= 9
    # 30GB/$25 and 100GB/$50 on this page are data-only SIMs, not phone plans
    assert not {"30GB", "100GB", "365GB"} & {p.plan_name for p in plans}
    for p in plans:
        assert p.provider == "amaysim"
        assert p.network == "Optus"
        assert p.price_monthly > 0
        assert p.data_allowance_gb is not None and p.data_allowance_gb > 0
        assert not p.is_unlimited_data

    by_name = {p.plan_name: p for p in plans}
    p42 = by_name["42GB"]
    assert p42.promo_price == 12.0
    assert p42.price_monthly == 35.0
    assert p42.promo_price < p42.price_monthly
    assert p42.contract_length == "28-day expiry"

    p10 = by_name["10GB"]
    assert p10.contract_length == "7-day expiry"
    assert p10.promo_price is None


def test_amaysim_no_promo_end_date_without_promo_price(monkeypatch):
    """Regression: a card can be flagged plan-hasflag-true and have "Ongoing
    is $X... Ends <date>" terms text (a signup-window deadline) without an
    actual "Save $X" discount badge -- promo_end_date must stay None in that
    case, not carry a real date on an otherwise flat-priced plan."""
    html = '''
    <article class="product-card product-card-plan plan-hasflag-true product-id-99999"
             data-base-data="50" data-base-price="35" data-plan-id="99999">
      <span data-mp-flag="">Bonus 10GB, ends soon</span>
      <span data-mp-data="">50</span>GB
      Ongoing is $35 for 50GB/28 days. Ends 30th July. New online services only.
          Unlimited standard national talk &amp; text
      <div class="product-card-renewal">28 day renewal</div>
    </article>
    '''
    soup = BeautifulSoup(html, "lxml")
    monkeypatch.setattr(mobile_amaysim, "fetch_static", lambda url: soup)
    plans = mobile_amaysim.scrape()
    assert len(plans) == 1
    plan = plans[0]
    assert plan.promo_price is None
    assert plan.promo_end_date is None
    assert plan.price_monthly == 35.0


def test_vodafone_mobile(monkeypatch):
    monkeypatch.setattr(mobile_vodafone, "fetch_static", lambda url: _soup("vodafone_mobile.html"))
    plans = mobile_vodafone.scrape()
    assert len(plans) == 3
    for p in plans:
        assert p.provider == "Vodafone"
        assert p.price_monthly > 0
        assert p.data_allowance_gb is not None and p.data_allowance_gb > 0
        assert p.contract_length == "Month-to-month"


def test_kogan_mobile(monkeypatch):
    monkeypatch.setattr(mobile_kogan, "fetch_static", lambda url: _soup("kogan_mobile.html"))
    plans = mobile_kogan.scrape()
    # Fixture: 11 card divs -> 7 distinct tiers.  Duplicates across
    # "Hot deals" + regular "365 days" sections collapse to one via
    # the (GB, price_monthly) dedup key.  (250/350/500GB appear in
    # both sections with identical GB+regular price.)
    assert len(plans) == 7
    for p in plans:
        assert p.provider == "Kogan Mobile"
        assert p.price_monthly > 0
        assert p.data_allowance_gb is not None and p.data_allowance_gb > 0

    by_name = {p.plan_name: p for p in plans}
    # 15GB monthly (flat $20, no promo)
    assert by_name["15GB"].price_monthly == 20.0
    assert by_name["15GB"].promo_price is None
    assert by_name["15GB"].contract_length == "Month-to-month"
    # 80GB monthly (flat $40, no promo)
    assert by_name["80GB"].price_monthly == 40.0
    assert by_name["80GB"].contract_length == "Month-to-month"
    # 60GB monthly (promo: $12 first month, $25 thereafter)
    assert by_name["60GB"].price_monthly == 25.0
    assert by_name["60GB"].promo_price == 12.0
    assert by_name["60GB"].promo_price < by_name["60GB"].price_monthly
    # 140GB 365-day -- no promo (the "$15.00" in card text is
    # "That's only $15.00 per month" annualized marketing blurb)
    assert by_name["140GB"].promo_price is None
    assert by_name["140GB"].price_monthly == 179.9
    # 250GB 365-day -- genuine promo via "Was $190" (member vs non-member)
    assert by_name["250GB"].promo_price == 159.0
    assert by_name["250GB"].price_monthly == 190.0
    assert by_name["250GB"].promo_price < by_name["250GB"].price_monthly
    # 350GB 365-day -- genuine promo via "Was $240"
    assert by_name["350GB"].promo_price == 179.0
    assert by_name["350GB"].price_monthly == 240.0
    assert by_name["350GB"].promo_price < by_name["350GB"].price_monthly
    # 500GB 365-day -- genuine promo via "Non-Member Price: $300"
    assert by_name["500GB"].promo_price == 205.0
    assert by_name["500GB"].price_monthly == 300.0
    assert by_name["500GB"].promo_price < by_name["500GB"].price_monthly


def test_kogan_same_gb_different_contract_kept(monkeypatch):
    """BUG 5 regression: same GB + different contract must produce two distinct plans."""
    from bs4 import BeautifulSoup
    html = """<html><body>
    <div class="tw-rounded-md tw-bg-white tw-shadow">
        <span>140 GB month $30 Unlimited standard calls and texts with data rollover eSIM</span>
    </div>
    <div class="tw-rounded-md tw-bg-white tw-shadow">
        <span>140 GB 365 Day $200 Was $250 Exclusive FIRST Member Offer Unlimited standard calls</span>
    </div>
    </body></html>"""
    soup = BeautifulSoup(html, "lxml")
    monkeypatch.setattr(mobile_kogan, "fetch_static", lambda url: soup)
    plans = mobile_kogan.scrape()
    # Both plans must appear — same GB, different contract_length
    assert len(plans) == 2
    by_contract = {p.contract_length: p for p in plans}
    assert "Month-to-month" in by_contract
    assert "365-day expiry" in by_contract
    assert by_contract["Month-to-month"].price_monthly == 30.0
    assert by_contract["365-day expiry"].price_monthly == 250.0
    assert by_contract["365-day expiry"].promo_price == 200.0


def test_kogan_dedup_identical_gb_contract_removed(monkeypatch):
    """BUG 5 regression: identical (GB, contract) pairs must be deduplicated."""
    from bs4 import BeautifulSoup
    html = """<html><body>
    <div class="tw-rounded-md tw-bg-white tw-shadow">
        <span>80 GB month $40 Unlimited standard calls and texts with data rollover eSIM</span>
    </div>
    <div class="tw-rounded-md tw-bg-white tw-shadow">
        <span>80 GB month $40 Unlimited standard calls and texts with data rollover eSIM</span>
    </div>
    </body></html>"""
    soup = BeautifulSoup(html, "lxml")
    monkeypatch.setattr(mobile_kogan, "fetch_static", lambda url: soup)
    plans = mobile_kogan.scrape()
    assert len(plans) == 1
    assert plans[0].plan_name == "80GB"


def test_kogan_promo_context_does_not_leak_across_siblings(monkeypatch):
    """BUG 6 regression: a card's promo markers must NOT leak into sibling cards
    that share a parent container."""
    from bs4 import BeautifulSoup
    # Two sibling cards under a shared parent — only one has a "Was $X" promo
    html = """<html><body>
    <section>
        <div class="tw-rounded-md tw-bg-white tw-shadow">
            <span>15 GB month $20 Unlimited standard calls and texts with data rollover</span>
        </div>
        <div class="tw-rounded-md tw-bg-white tw-shadow">
            <span>60 GB month $25 Was $60 For the first month $12 thereafter Unlimited standard calls</span>
        </div>
    </section>
    </body></html>"""
    soup = BeautifulSoup(html, "lxml")
    monkeypatch.setattr(mobile_kogan, "fetch_static", lambda url: soup)
    plans = mobile_kogan.scrape()
    assert len(plans) == 2
    by_name = {p.plan_name: p for p in plans}
    # Card 1: 15GB, no promo
    assert by_name["15GB"].price_monthly == 20.0
    assert by_name["15GB"].promo_price is None
    # Card 2: 60GB, genuine promo from "Was $60" / $12 first month
    assert by_name["60GB"].price_monthly == 60.0
    assert by_name["60GB"].promo_price == 12.0
    assert by_name["60GB"].promo_price < by_name["60GB"].price_monthly


def test_felix_mobile(monkeypatch):
    monkeypatch.setattr(mobile_felix, "fetch_static", lambda url: _soup("felix_mobile.html"))
    plans = mobile_felix.scrape()
    assert len(plans) == 3
    names = {p.plan_name for p in plans}
    assert names == {"25GB", "50GB", "Unlimited"}
    for p in plans:
        assert p.provider == "Felix"
        assert p.price_monthly > 0
        assert p.promo_price is not None
        assert p.promo_end_date is None  # "until withdrawn"


def test_boost_mobile(monkeypatch):
    monkeypatch.setattr(mobile_boost, "fetch_static", lambda url: _soup("boost_mobile.html"))
    plans = mobile_boost.scrape()
    # Fixture: 9 distinct domestic plans across short (7/28-day) and
    # long-expiry (186/365-day) tiers (excluding international roaming), deduplicated by (GB, expiry_days)
    assert len(plans) == 9
    for p in plans:
        assert p.provider == "Boost Mobile"
        assert p.price_monthly > 0
        assert p.data_allowance_gb is not None and p.data_allowance_gb > 0
        assert p.network == "Telstra"

    by_key = {(p.data_allowance_gb, p.contract_length): p for p in plans}
    # 365-day long-expiry tiers (previously dropped by the old parser)
    assert (295.0, "365-day expiry") in by_key
    assert (375.0, "365-day expiry") in by_key
    assert by_key[(295.0, "365-day expiry")].price_monthly == 300.0
    assert by_key[(375.0, "365-day expiry")].price_monthly == 365.0
    # 186-day long-expiry
    assert (160.0, "186-day expiry") in by_key
    assert by_key[(160.0, "186-day expiry")].price_monthly == 180.0
    # 28-day short-expiry (same GB value as 186-day tier but different expiry)
    assert (160.0, "28-day expiry") in by_key


def test_boost_dedup_prevents_duplicate_cards(monkeypatch):
    """Regression: duplicate (GB, expiry) cards must produce only one plan."""
    # Two identical productCard divs (same GB, same expiry) — only one plan
    soup = _soup("boost_mobile.html")
    # Find an existing card and clone it
    cards = soup.find_all(class_=lambda c: c and "productCard" in c)
    assert len(cards) > 0
    # Clone the first card and append it, simulating a responsive duplicate
    clone = BeautifulSoup(str(cards[0]), "lxml").find(
        class_=lambda c: c and "productCard" in c
    )
    cards[0].parent.append(clone)

    monkeypatch.setattr(mobile_boost, "fetch_static", lambda url: soup)
    plans = mobile_boost.scrape()
    # The original 9 plans — the duplicated card must NOT add a 10th
    assert len(plans) == 9


def test_boost_id_disambiguates_same_gb_different_expiry(monkeypatch):
    """Regression: _make_id() must not collide for two distinct plans that
    share a data allowance but differ in contract length (e.g. Boost's
    160GB/28-day and 160GB/186-day tiers) -- see transform.py's id_key."""
    monkeypatch.setattr(mobile_boost, "fetch_static", lambda url: _soup("boost_mobile.html"))
    plans = mobile_boost.scrape()
    same_gb = [p for p in plans if p.data_allowance_gb == 160.0]
    assert len(same_gb) == 2
    ids = {mobile_plan_to_deal(p)["id"] for p in same_gb}
    assert len(ids) == 2, "160GB/28-day and 160GB/186-day must not collide on id"


def test_aldi_mobile(monkeypatch):
    monkeypatch.setattr(mobile_aldi, "fetch_static", lambda url: _soup("aldi_mobile.html"))
    plans = mobile_aldi.scrape()
    assert len(plans) >= 6
    for p in plans:
        assert p.provider == "ALDImobile"
        assert p.price_monthly > 0
        assert p.data_allowance_gb is not None and p.data_allowance_gb > 0
        assert p.network == "Telstra"
        assert p.contract_length in ("30-day expiry", "365-day expiry")


# ========== Wave 1 provider tests ==========

def test_dodo_mobile(monkeypatch):
    monkeypatch.setattr(dodo_mobile, "fetch_static", lambda url: _soup("dodo_mobile.html"))
    plans = dodo_mobile.scrape()
    assert len(plans) == 3
    by_name = {p.plan_name: p for p in plans}
    assert by_name["25GB"].price_monthly == 25.0
    assert by_name["25GB"].promo_price is None
    assert by_name["40GB"].price_monthly == 30.0
    assert by_name["40GB"].promo_price == 15.0
    assert by_name["40GB"].promo_period_months == 6
    assert by_name["80GB"].price_monthly == 40.0
    assert by_name["80GB"].promo_price == 20.0
    assert by_name["80GB"].promo_period_months == 6
    for p in plans:
        assert p.provider == "Dodo"
        assert p.network == "Optus"
        assert p.contract_length == "Month-to-month"


def test_dodo_mobile_ignores_decoy_price_before_gb_figure(monkeypatch):
    """Regression: a promo-tile's price extraction must anchor to the
    GB-figure...'/mth' window, not a blind scan of the whole tile's text --
    otherwise a decoy dollar amount elsewhere in the tile (e.g. an add-on
    fee mentioned before the plan's own price) could get picked up as the
    'regular' price instead of the real one."""
    html = '''
    <div class="plan-tile">
      $5 setup fee waived this month only
      30% OFF FOR FIRST 3 MONTHS 60GB $50.00 $35 /mth
      Network 5G Network Max 150Mbps Includes Unlimited Data
      banking $999 international call credit
    </div>
    '''
    soup = BeautifulSoup(html, "lxml")
    monkeypatch.setattr(dodo_mobile, "fetch_static", lambda url: soup)
    plans = dodo_mobile.scrape()
    assert len(plans) == 1
    plan = plans[0]
    assert plan.price_monthly == 50.0
    assert plan.promo_price == 35.0
    assert plan.promo_period_months == 3


def test_aussie_broadband_mobile(monkeypatch):
    monkeypatch.setattr(mobile_aussie_broadband, "fetch_static", lambda url: _soup("aussiebb_mobile.html"))
    plans = mobile_aussie_broadband.scrape()
    assert len(plans) == 4
    by_name = {p.plan_name: p for p in plans}
    assert by_name["20GB"].price_monthly == 30.0
    assert by_name["20GB"].promo_price == 15.0
    assert by_name["20GB"].promo_period_months == 3
    assert by_name["45GB"].price_monthly == 40.0
    assert by_name["45GB"].promo_price == 20.0
    assert by_name["100GB"].price_monthly == 50.0
    assert by_name["180GB"].price_monthly == 60.0
    for p in plans:
        assert p.provider == "Aussie Broadband"
        assert p.network == "Optus"
        assert p.contract_length == "Month-to-month"


def test_vodafone_nbn(monkeypatch):
    monkeypatch.setattr(nbn_vodafone, "fetch_static", lambda url: _soup("vodafone_nbn.html"))
    plans = nbn_vodafone.scrape()
    # 7 raw entries in the page's __NEXT_DATA__, but one is flagged
    # isDuplicatePlan and one isInterimPlan -- 5 real orderable tiers remain.
    assert len(plans) == 5
    by_name = {p.plan_name: p for p in plans}
    # Plan names read directly from the page's own plan data (customPlanName),
    # not derived/guessed from a Mbps value
    assert set(by_name) == {
        "nbn Home Ultrafast", "nbn Home Superfast", "nbn Home Fast+",
        "nbn Essential+", "nbn Essential",
    }
    # Speed tiers are the page's own maxConnectionSpeed field, not a
    # hardcoded Mbps->label map
    assert by_name["nbn Home Ultrafast"].speed_tier == "NBN 1000/100"
    assert by_name["nbn Home Superfast"].speed_tier == "NBN 750/50"
    assert by_name["nbn Home Fast+"].speed_tier == "NBN 500/50"
    assert by_name["nbn Essential+"].speed_tier == "NBN 50/20"
    assert by_name["nbn Essential"].speed_tier == "NBN 25/10"
    # Prices: regular (recurringCharge) vs promo (discountedRecurringCharge)
    assert by_name["nbn Home Ultrafast"].price_monthly == 114.0
    assert by_name["nbn Home Ultrafast"].promo_price == 99.0
    assert by_name["nbn Home Superfast"].price_monthly == 104.0
    assert by_name["nbn Home Superfast"].promo_price == 89.0
    assert by_name["nbn Essential"].price_monthly == 84.0
    assert by_name["nbn Essential"].promo_price == 74.0
    # Promo months genuinely differ per tier (proves per-tier scoping, not
    # one whole-page value applied to everything): the top 3 tiers have an
    # explicit "for 12 months" promo, Essential/Essential+ only have an
    # unconditional bundle discount with no stated duration.
    assert by_name["nbn Home Ultrafast"].promo_period_months == 12
    assert by_name["nbn Home Superfast"].promo_period_months == 12
    assert by_name["nbn Home Fast+"].promo_period_months == 12
    assert by_name["nbn Essential+"].promo_period_months is None
    assert by_name["nbn Essential"].promo_period_months is None
    for p in plans:
        assert p.provider == "Vodafone"
        assert p.promo_price < p.price_monthly
        assert p.contract_length == "Month-to-month"


def test_tpg_nbn(monkeypatch):
    monkeypatch.setattr(nbn_tpg, "fetch_static", lambda url: _soup("tpg_nbn.html"))
    plans = nbn_tpg.scrape()
    # 6 genuine NBN "_Bundle_" tiers -- wireless-alternative products (5G
    # Plus/Premium, "FTTB Max"/FTTB25/FTTB100, Home Wireless Broadband) and
    # duplicate tech-variant cards (FTTC/Fibre/FTTB/HFC/Wireless) are excluded
    assert len(plans) == 6
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {
        "NBN100", "NBN500", "NBN25", "NBN50",
        "NBN Home Superfast", "NBN Home Ultrafast",
    }
    # Prices read from the getDollars('promo') : getDollars('regular')
    # ternary embedded in the (unresolved) template source, not a plain
    # "$X/mth" text search -- that text pattern doesn't exist on this page
    assert by_name["NBN25"].price_monthly == 79.99
    assert by_name["NBN25"].promo_price == 59.99
    assert by_name["NBN25"].promo_period_months == 6
    assert by_name["NBN100"].price_monthly == 94.99
    assert by_name["NBN100"].promo_price == 69.99
    assert by_name["NBN100"].promo_period_months == 12
    assert by_name["NBN Home Ultrafast"].price_monthly == 114.99
    assert by_name["NBN Home Ultrafast"].promo_price == 84.99
    for p in plans:
        assert p.provider == "TPG"
        assert p.promo_price < p.price_monthly
        assert p.tech_type == "Fibre and FTTN"


def test_flip_nbn(monkeypatch):
    monkeypatch.setattr(nbn_flip, "fetch_js", lambda url, **kw: _soup("flip_nbn.html"))
    plans = nbn_flip.scrape()
    # 3 real cards from the plans-*-inner container (a precise DOM anchor --
    # not the old page-wide div/section/article scan). The container class
    # itself has already renamed once (plans-scroll-inner -> plans-wrap-
    # inner) since this fixture was first captured -- matched via a
    # plans-\w+-inner pattern so this test doesn't need updating again for
    # a similar future rename.
    assert len(plans) == 3
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {"Premium", "Family", "Fast Speed"}
    # Regular price comes from "then $X ongoing" text, not guessed from
    # number size -- promo price is always the SMALLER number here, but the
    # extraction doesn't rely on that coincidence
    assert by_name["Premium"].price_monthly == 65.9
    assert by_name["Premium"].promo_price == 48.0
    assert by_name["Premium"].promo_period_months == 6
    assert by_name["Premium"].speed_tier == "NBN 25/10"
    assert by_name["Family"].speed_tier == "NBN 50/20"
    assert by_name["Family"].price_monthly == 84.9
    assert by_name["Family"].promo_price == 68.0
    assert by_name["Fast Speed"].speed_tier == "NBN 500/50"
    assert by_name["Fast Speed"].price_monthly == 88.9
    assert by_name["Fast Speed"].promo_price == 69.0
    for p in plans:
        assert p.provider == "Flip"
        assert p.promo_price < p.price_monthly


def test_moose_mobile(monkeypatch):
    monkeypatch.setattr(moose_mobile, "fetch_js", lambda url, **kw: _soup("moose_mobile.html"))
    plans = moose_mobile.scrape()
    # 4 real cards from the Swiper.js carousel (card-mobile class) -- a
    # precise DOM anchor, not the old page-wide div/article/section scan
    assert len(plans) == 4
    by_gb = {p.data_allowance_gb: p for p in plans}
    assert set(by_gb) == {30.0, 50.0, 100.0, 250.0}
    assert by_gb[30.0].price_monthly == 24.8
    assert by_gb[30.0].network_tech == "4G"
    assert by_gb[50.0].price_monthly == 32.8
    assert by_gb[50.0].network_tech == "5G"
    assert by_gb[250.0].price_monthly == 49.8
    for p in plans:
        assert p.provider == "Moose Mobile"
        assert p.network == "Vodafone"
        # No promo structure on these plans -- flat pricing only
        assert p.promo_price is None


def test_mate_mobile(monkeypatch):
    monkeypatch.setattr(mate, "fetch_static", lambda url: _soup("mate_mobile.html"))
    plans = mate.scrape()
    # 4 real plan cards matched via the exact data-connection="5g"/data-plan-type="standard"
    # attribute pair -- the "4G Mobile Plans" tab and "DATA ONLY PLANS" filter are
    # JS-driven and not present in the static HTML at all.
    assert len(plans) == 4
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {"Good Mates", "Better Mates", "Best Mates", "Soul Mates"}
    assert by_name["Good Mates"].price_monthly == 30.0
    assert by_name["Good Mates"].data_allowance_gb == 15.0
    assert by_name["Better Mates"].price_monthly == 38.0
    assert by_name["Better Mates"].data_allowance_gb == 45.0
    assert by_name["Best Mates"].price_monthly == 42.0
    assert by_name["Best Mates"].data_allowance_gb == 60.0
    assert by_name["Soul Mates"].price_monthly == 58.0
    assert by_name["Soul Mates"].data_allowance_gb == 160.0
    for p in plans:
        assert p.provider == "Mate"
        assert p.network == "Telstra"
        assert p.network_tech == "5G"
        assert p.contract_length == "Month-to-month"
        # Each card advertises a "double/quadruple data for 6 months" bonus-data
        # promo, not a price discount -- promo_price must stay unset since the
        # $/month figure itself never changes (see module docstring).
        assert p.promo_price is None
        assert not p.is_unlimited_data


def test_swoop_nbn(monkeypatch):
    monkeypatch.setattr(nbn_swoop, "fetch_static", lambda url: _soup("swoop_nbn.html"))
    plans = nbn_swoop.scrape()
    assert len(plans) == 4
    by_tier = {p.speed_tier: p for p in plans}
    assert set(by_tier) == {"NBN 25/10", "NBN 50/20", "NBN 500/50", "NBN 1000/100"}
    # Regular price comes from the genuinely-marked .strikethrough element,
    # promo from .discount-price -- not a positional/numeric guess
    assert by_tier["NBN 25/10"].price_monthly == 69.0
    assert by_tier["NBN 25/10"].promo_price == 54.0
    assert by_tier["NBN 25/10"].promo_period_months == 6
    assert by_tier["NBN 500/50"].price_monthly == 94.0
    assert by_tier["NBN 500/50"].promo_price == 72.0
    # Typical evening speed can differ from the nominal tier label (the
    # 1000/100 tier's real evening download is 890Mbps, not 1000)
    assert by_tier["NBN 1000/100"].typical_evening_speed_mbps == 890.0
    for p in plans:
        assert p.provider == "Swoop"
        assert p.promo_price < p.price_monthly


def test_neptune_nbn(monkeypatch):
    monkeypatch.setattr(nbn_neptune, "fetch_js", lambda url, **kw: _soup("neptune_cis.html"))
    plans = nbn_neptune.scrape()
    # 7 Standard + 5 FTTP-only = 12; the 4 Fixed Wireless and 5 Business
    # (eSLA, ABN-required) rows in the same table are excluded
    assert len(plans) == 12
    by_tier = {p.speed_tier: p for p in plans}
    assert set(by_tier) == {
        "NBN 25/10", "NBN 50/20", "NBN 100/20", "NBN 500/50", "NBN 750/50",
        "NBN 1000/100", "NBN 2000/100", "NBN 250/100", "NBN 500/200",
        "NBN 1000/400", "NBN 2000/200", "NBN 2000/500",
    }
    assert by_tier["NBN 25/10"].price_monthly == 60.0
    assert by_tier["NBN 25/10"].typical_evening_speed_mbps == 24.0
    # NBN 250/100 has no "(FTTP)" suffix on the live page (unlike its
    # neighbouring FTTP-only rows) but is still correctly included via the
    # section state-machine, not a fixed row count
    assert by_tier["NBN 250/100"].price_monthly == 105.0
    assert by_tier["NBN 500/200"].tech_type == "Fibre"
    for p in plans:
        assert p.provider == "Neptune Internet"
        assert p.promo_price is None


def test_spintel_nbn_partner_lp(monkeypatch):
    monkeypatch.setattr(nbn_spintel, "fetch_static", lambda url: _soup("spintel_nbn_wo.html"))
    plans = nbn_spintel.scrape()
    assert len(plans) == 6
    by_tier = {p.speed_tier: p for p in plans}
    assert by_tier["NBN 25/10"].price_monthly == 69.95
    assert by_tier["NBN 25/10"].promo_price == 41.0
    assert by_tier["NBN 25/10"].deal_channel == "partner_exclusive"
    assert by_tier["NBN 25/10"].deal_channel_label == "WhistleOut Special"
    assert by_tier["NBN 25/10"].direct_public_promo_price == 44.0
    assert by_tier["NBN 25/10"].direct_url == nbn_spintel.DIRECT_URL
    assert by_tier["NBN 750/50"].promo_price == 69.0
    assert by_tier["NBN 750/50"].direct_public_promo_price == 84.0
    assert "NBN 1000/400" not in by_tier
    from scraper.base import normalize_nbn_speed_tier
    assert normalize_nbn_speed_tier(750, 500) == ("NBN 750/50", 750.0, 50.0)
    for p in plans:
        assert p.provider == "SpinTel"
        assert p.promo_price < p.price_monthly
        assert p.promo_period_months == 6
        assert p.contract_length == "No lock-in contract"
        assert p.deal_channel == "partner_exclusive"
        assert p.direct_url == nbn_spintel.DIRECT_URL


def test_spintel_nbn_direct_fallback(monkeypatch):
    monkeypatch.setattr(nbn_spintel, "fetch_static", lambda url: _soup("spintel_nbn.html"))
    plans = nbn_spintel.scrape(url=nbn_spintel.DIRECT_URL)
    assert len(plans) == 4
    by_tier = {p.speed_tier: p for p in plans}
    assert by_tier["NBN 25/10"].price_monthly == 69.95
    assert by_tier["NBN 25/10"].promo_price == 59.0
    assert by_tier["NBN 25/10"].deal_channel == "direct"
    assert by_tier["NBN 100/20"].price_monthly == 89.95
    assert by_tier["NBN 100/20"].promo_price == 76.0
    assert by_tier["NBN 500/50"].price_monthly == 89.95
    assert by_tier["NBN 500/50"].promo_price == 79.0
    assert by_tier["NBN 750/50"].price_monthly == 94.95
    assert by_tier["NBN 750/50"].promo_price == 84.0
    for p in plans:
        assert p.provider == "SpinTel"
        assert p.promo_price < p.price_monthly
        assert p.promo_period_months == 6
        assert p.contract_length == "No lock-in contract"
        assert p.deal_channel == "direct"


def test_pentanet_nbn(monkeypatch):
    monkeypatch.setattr(nbn_pentanet, "fetch_static", lambda url: _soup("pentanet_nbn.html"))
    plans = nbn_pentanet.scrape()
    assert len(plans) == 7
    by_tier = {p.speed_tier: p for p in plans if p.plan_name.startswith("Family") or not p.plan_name.startswith("Pro+")}
    assert len(by_tier) == 6
    assert by_tier["NBN 25/10"].price_monthly == 83.0
    assert by_tier["NBN 25/10"].promo_price is None
    assert by_tier["NBN 25/10"].typical_evening_speed_mbps == 24.0

    assert by_tier["NBN 50/20"].price_monthly == 94.0
    assert by_tier["NBN 50/20"].promo_price is None
    assert by_tier["NBN 50/20"].typical_evening_speed_mbps == 44.0

    assert by_tier["NBN 100/20"].price_monthly == 99.0
    assert by_tier["NBN 100/20"].promo_price == 89.0
    assert by_tier["NBN 100/20"].promo_period_months == 12

    assert by_tier["NBN 500/50"].price_monthly == 99.0
    assert by_tier["NBN 500/50"].promo_price == 89.0
    assert by_tier["NBN 500/50"].promo_period_months == 12
    assert by_tier["NBN 500/50"].typical_evening_speed_mbps == 420.0

    assert by_tier["NBN 750/50"].price_monthly == 119.0
    assert by_tier["NBN 750/50"].promo_price == 99.0

    assert by_tier["NBN 1000/100"].price_monthly == 129.0
    assert by_tier["NBN 1000/100"].promo_price == 104.0
    assert by_tier["NBN 1000/100"].typical_evening_speed_mbps == 800.0

    for p in plans:
        assert p.provider == "Pentanet"
        assert p.contract_length == "No lock-in contract"


def test_future_broadband_nbn(monkeypatch):
    monkeypatch.setattr(nbn_future, "fetch_static", lambda url: _soup("future_broadband_nbn.html"))
    plans = nbn_future.scrape()
    assert len(plans) == 8
    by_tier = {p.speed_tier: p for p in plans if not p.plan_name.startswith("Lite")}
    assert len(by_tier) == 7
    assert by_tier["NBN 25/10"].price_monthly == 59.0
    assert by_tier["NBN 25/10"].typical_evening_speed_mbps == 25.0

    assert by_tier["NBN 50/20"].price_monthly == 85.0
    assert by_tier["NBN 50/20"].typical_evening_speed_mbps == 50.0

    assert by_tier["NBN 100/20"].price_monthly == 89.0
    assert by_tier["NBN 100/20"].typical_evening_speed_mbps == 94.0

    assert by_tier["NBN 500/50"].price_monthly == 89.0
    assert by_tier["NBN 500/50"].typical_evening_speed_mbps == 500.0

    assert by_tier["NBN 750/50"].price_monthly == 99.0
    assert by_tier["NBN 750/50"].typical_evening_speed_mbps == 700.0

    assert by_tier["NBN 1000/100"].price_monthly == 109.0
    assert by_tier["NBN 1000/100"].typical_evening_speed_mbps == 880.0

    assert by_tier["NBN 2000/100"].price_monthly == 165.0
    assert by_tier["NBN 2000/100"].typical_evening_speed_mbps == 1700.0

    for p in plans:
        assert p.provider == "Future Broadband"
        assert p.contract_length == "No lock-in contract"


def test_mint_telecom_nbn(monkeypatch):
    monkeypatch.setattr(nbn_mint, "fetch_static", lambda url: _soup("mint_telecom_nbn.html"))
    plans = nbn_mint.scrape()
    assert len(plans) == 5
    by_tier = {p.speed_tier: p for p in plans}
    assert by_tier["NBN 25/5"].price_monthly == 84.95
    assert by_tier["NBN 25/5"].typical_evening_speed_mbps == 15.0

    assert by_tier["NBN 50/20"].price_monthly == 94.95
    assert by_tier["NBN 50/20"].typical_evening_speed_mbps == 30.0

    assert by_tier["NBN 500/50"].price_monthly == 99.95
    assert by_tier["NBN 500/50"].typical_evening_speed_mbps == 300.0

    assert by_tier["NBN 750/50"].price_monthly == 109.95
    assert by_tier["NBN 750/50"].typical_evening_speed_mbps == 450.0

    assert by_tier["NBN 1000/100"].price_monthly == 119.95
    assert by_tier["NBN 1000/100"].typical_evening_speed_mbps == 600.0

    for p in plans:
        assert p.provider == "Mint Telecom"
        assert p.contract_length == "6-month contract"
        assert p.promo_price is None


def test_mate_nbn(monkeypatch):
    monkeypatch.setattr(nbn_mate, "fetch_static", lambda url: _soup("mate_nbn.html"))
    plans = nbn_mate.scrape()
    assert len(plans) == 8
    by_tier = {p.speed_tier: p for p in plans}
    assert by_tier["NBN 25/10"].price_monthly == 80.0
    assert by_tier["NBN 25/10"].promo_price == 55.0
    assert by_tier["NBN 25/10"].promo_period_months == 6
    assert by_tier["NBN 25/10"].typical_evening_speed_mbps == 25.0

    assert by_tier["NBN 50/20"].price_monthly == 90.0
    assert by_tier["NBN 50/20"].promo_price == 70.0
    assert by_tier["NBN 50/20"].promo_period_months == 6
    assert by_tier["NBN 50/20"].typical_evening_speed_mbps == 49.0

    assert by_tier["NBN 100/20"].price_monthly == 100.0
    assert by_tier["NBN 100/20"].promo_price == 75.0
    assert by_tier["NBN 100/20"].promo_period_months == 6
    assert by_tier["NBN 100/20"].typical_evening_speed_mbps == 97.0

    assert by_tier["NBN 100/40"].price_monthly == 110.0
    assert by_tier["NBN 100/40"].promo_price == 85.0
    assert by_tier["NBN 100/40"].promo_period_months == 6
    assert by_tier["NBN 100/40"].typical_evening_speed_mbps == 97.0

    assert by_tier["NBN 500/50"].price_monthly == 100.0
    assert by_tier["NBN 500/50"].promo_price == 75.0
    assert by_tier["NBN 500/50"].promo_period_months == 6
    assert by_tier["NBN 500/50"].typical_evening_speed_mbps == 485.0

    assert by_tier["NBN 750/50"].price_monthly == 125.0
    assert by_tier["NBN 750/50"].promo_price == 100.0
    assert by_tier["NBN 750/50"].promo_period_months == 6
    assert by_tier["NBN 750/50"].typical_evening_speed_mbps == 713.0

    assert by_tier["NBN 1000/100"].price_monthly == 126.0
    assert by_tier["NBN 1000/100"].promo_price == 101.0
    assert by_tier["NBN 1000/100"].promo_period_months == 6
    assert by_tier["NBN 1000/100"].typical_evening_speed_mbps == 913.0

    assert by_tier["NBN 2000/200"].price_monthly == 166.0
    assert by_tier["NBN 2000/200"].promo_price == 141.0
    assert by_tier["NBN 2000/200"].promo_period_months == 6
    assert by_tier["NBN 2000/200"].typical_evening_speed_mbps == 1831.0

    for p in plans:
        assert p.provider == "Mate"
        assert p.contract_length == "No lock-in contract"


def test_launtel_nbn():
    fixture_path = FIXTURES / "launtel_nbn.json"
    with open(fixture_path, "r", encoding="utf-8") as f:
        raw_json = json.load(f)

    plans = nbn_launtel.scrape(raw_json=raw_json)
    assert len(plans) == 11
    by_tier = {p.speed_tier: p for p in plans}

    assert by_tier["NBN 50/20"].price_monthly == 106.46
    assert by_tier["NBN 50/20"].promo_price == 86.69
    assert by_tier["NBN 50/20"].promo_period_months == 6
    assert by_tier["NBN 50/20"].typical_evening_speed_mbps == 48.0

    assert by_tier["NBN 100/20"].price_monthly == 109.50
    assert by_tier["NBN 100/20"].promo_price == 86.69
    assert by_tier["NBN 100/20"].promo_period_months == 6
    assert by_tier["NBN 100/20"].typical_evening_speed_mbps == 95.0

    assert by_tier["NBN 100/40"].price_monthly == 121.67
    assert by_tier["NBN 100/40"].promo_price is None
    assert by_tier["NBN 100/40"].typical_evening_speed_mbps == 95.0

    assert by_tier["NBN 250/100"].price_monthly == 121.67
    assert by_tier["NBN 250/100"].promo_price == 100.38
    assert by_tier["NBN 250/100"].typical_evening_speed_mbps == 238.0

    assert by_tier["NBN 500/50"].price_monthly == 109.50
    assert by_tier["NBN 500/50"].promo_price == 86.69
    assert by_tier["NBN 500/50"].typical_evening_speed_mbps == 475.0

    assert by_tier["NBN 500/200"].price_monthly == 144.48
    assert by_tier["NBN 500/200"].promo_price == 118.63
    assert by_tier["NBN 500/200"].typical_evening_speed_mbps == 475.0

    assert by_tier["NBN 750/50"].price_monthly == 127.75
    assert by_tier["NBN 750/50"].promo_price == 104.94
    assert by_tier["NBN 750/50"].typical_evening_speed_mbps == 713.0

    assert by_tier["NBN 1000/100"].price_monthly == 133.83
    assert by_tier["NBN 1000/100"].promo_price == 107.98
    assert by_tier["NBN 1000/100"].typical_evening_speed_mbps == 825.0

    assert by_tier["NBN 1000/400"].price_monthly == 176.42
    assert by_tier["NBN 1000/400"].promo_price == 136.88
    assert by_tier["NBN 1000/400"].typical_evening_speed_mbps == 825.0

    assert by_tier["NBN 2000/200"].price_monthly == 191.63
    assert by_tier["NBN 2000/200"].promo_price == 170.33
    assert by_tier["NBN 2000/200"].typical_evening_speed_mbps == 1650.0

    assert by_tier["NBN 2000/500"].price_monthly == 255.50
    assert by_tier["NBN 2000/500"].promo_price == 234.21
    assert by_tier["NBN 2000/500"].typical_evening_speed_mbps == 1650.0

    for p in plans:
        assert p.provider == "Launtel"
        assert p.contract_length == "No lock-in contract"


def test_kogan_nbn(monkeypatch):
    monkeypatch.setattr(kogan_nbn, "fetch_static", lambda url: _soup("kogan_nbn.html"))
    plans = kogan_nbn.scrape()
    # 6 real nbn speed tiers -- the page's unrelated "4G Internet" fixed-wireless
    # 90-day plan card uses the same bootstrapPlans JSON mechanism but has no
    # nbn(R) speed-tier <h3> in its speedDisclaimer, so it's excluded
    assert len(plans) == 6
    by_name = {p.plan_name: p for p in plans}
    assert set(by_name) == {
        "Bronze NBN 25", "Silver NBN 50", "Gold NBN 100",
        "Gold Plus NBN 500", "Platinum NBN 750", "Diamond NBN 1000",
    }

    bronze = by_name["Bronze NBN 25"]
    assert bronze.promo_price == 58.9
    assert bronze.price_monthly == 70.9
    assert bronze.promo_period_months == 12
    assert bronze.speed_tier == "NBN 25"
    assert bronze.typical_evening_speed_mbps == 25.0
    assert bronze.tech_type is None

    gold = by_name["Gold NBN 100"]
    assert gold.promo_price == 69.9
    assert gold.price_monthly == 85.9
    assert gold.typical_evening_speed_mbps == 98.0
    assert gold.tech_type == "Fibre and FTTN"

    diamond = by_name["Diamond NBN 1000"]
    assert diamond.promo_price == 94.9
    assert diamond.price_monthly == 108.9
    assert diamond.typical_evening_speed_mbps == 850.0
    assert diamond.tech_type == "Fibre"

    for p in plans:
        assert p.provider == "Kogan Internet"
        assert p.contract_length == "No lock-in contract"
        assert p.promo_price < p.price_monthly


# ========== Transform tests ==========

def test_transform_nbn_deal_shape(monkeypatch):
    monkeypatch.setattr(aussie_broadband, "fetch_static", lambda url: _soup("aussie_broadband_nbn.html"))
    plan = aussie_broadband.scrape()[0]
    deal = nbn_plan_to_deal(plan)
    expected_keys = {
        "id", "provider", "title", "category", "description", "promoPrice",
        "regularPrice", "promoMonths", "validUntil", "url", "serviceType",
        "tier", "typicalEveningSpeed", "techType", "postedAt", "_source",
    }
    assert set(deal.keys()) == expected_keys
    assert deal["serviceType"] == "nbn"
    assert deal["promoPrice"] < deal["regularPrice"]


def test_transform_mobile_deal_shape(monkeypatch):
    monkeypatch.setattr(mobile_telstra, "fetch_static", lambda url: _soup("telstra_mobile.html"))
    plan = mobile_telstra.scrape()[0]
    deal = mobile_plan_to_deal(plan)
    assert deal["serviceType"] == "mobile"
    assert deal["promoPrice"] == deal["regularPrice"]


# ========== Satellite tests ==========

def test_starlink_satellite(monkeypatch):
    monkeypatch.setattr(satellite_starlink, "fetch_js", lambda url, **kw: _soup("starlink_satellite.html"))
    plans = satellite_starlink.scrape()
    assert len(plans) == 3
    names = {p.plan_name for p in plans}
    assert names == {"Residential - 100 Mbps", "Residential - 200 Mbps", "Residential - Max"}
    for p in plans:
        assert p.provider == "Starlink"
        assert p.network == "Starlink"
        assert p.price_monthly > 0
        assert p.is_unlimited_data is True


def test_activ8me_satellite(monkeypatch):
    monkeypatch.setattr(satellite_activ8me, "fetch_js", lambda url, **kw: _soup("activ8me_satellite.html"))
    plans = satellite_activ8me.scrape()
    assert len(plans) == 3
    names = {p.plan_name for p in plans}
    assert names == {"Premium 25 (25/5)", "Premium 50 (50/5)", "Premium 100 (100/5)"}
    for p in plans:
        assert p.provider == "Activ8me"
        assert p.network == "Sky Muster"
        assert p.price_monthly > 0
        assert p.is_unlimited_data is True


def test_transform_satellite_deal_shape(monkeypatch):
    monkeypatch.setattr(satellite_starlink, "fetch_js", lambda url, **kw: _soup("starlink_satellite.html"))
    plan = satellite_starlink.scrape()[0]
    deal = satellite_plan_to_deal(plan)
    expected_keys = {
        "id", "provider", "title", "category", "description", "promoPrice",
        "regularPrice", "promoMonths", "validUntil", "url", "serviceType",
        "tier", "techType", "upfrontHardwareCost", "postedAt", "_source",
        "directUrl", "dealChannel", "dealChannelLabel",
    }
    assert set(deal.keys()) == expected_keys
    assert deal["serviceType"] == "satellite"
    assert deal["promoPrice"] == deal["regularPrice"]

def test_belong_nbn(monkeypatch):
    monkeypatch.setattr(belong_nbn, "fetch_static", lambda url: _soup("belong_nbn.html"))
    plans = belong_nbn.scrape()
    assert len(plans) == 5
    for p in plans:
        assert p.provider == "Belong"
        assert p.price_monthly > 0
        assert p.typical_evening_speed_mbps > 0
        assert p.direct_url == "https://www.belong.com.au/broadband/nbn"


def test_southern_phone_nbn(monkeypatch):
    monkeypatch.setattr(southern_phone_nbn, "fetch_static", lambda url: _soup("southern_phone_nbn.html"))
    plans = southern_phone_nbn.scrape()
    assert len(plans) == 5
    for p in plans:
        assert p.provider == "Southern Phone"
        assert p.price_monthly > 0
        assert p.typical_evening_speed_mbps > 0
        assert p.direct_url == "https://www.southernphone.com.au/personal/broadband"


def test_skymesh_nbn(monkeypatch):
    monkeypatch.setattr(skymesh_nbn, "fetch_js", lambda url, **kw: _soup("skymesh_nbn.html"))
    plans = skymesh_nbn.scrape()
    assert len(plans) == 4
    for p in plans:
        assert p.provider == "SkyMesh"
        assert p.price_monthly > 0
        assert p.typical_evening_speed_mbps > 0
        assert p.direct_url == "https://www.skymesh.net.au/nbn-services/nbn-fibre"


def _prices(plans):
    return {p.speed_tier: (p.promo_price, p.promo_period_months, p.price_monthly) for p in plans}


def test_activ8me_nbn(monkeypatch):
    monkeypatch.setattr(activ8me_nbn, "fetch_js", lambda url, **kw: _soup("activ8me_nbn_fibre.html"))
    plans = activ8me_nbn.scrape()
    assert _prices(plans) == {
        "NBN 25/10": (44.95, 6, 74.95),
        "NBN 50/20": (54.95, 6, 84.95),
        "NBN 100/20": (69.95, 6, 99.95),
        "NBN 500/50": (69.95, 6, 99.95),
        "NBN 750/50": (84.95, 6, 114.95),
    }
    assert {p.speed_tier: p.typical_evening_speed_mbps for p in plans}["NBN 100/20"] == 93


def test_activ8me_nbn_refuses_satellite_plans(monkeypatch):
    # the old URL served Sky Muster cards, which were published as fixed-line NBN
    monkeypatch.setattr(activ8me_nbn, "fetch_js", lambda url, **kw: _soup("activ8me_satellite_promo.html"))
    with pytest.raises(RuntimeError):
        activ8me_nbn.scrape()


def test_activ8me_satellite_reads_the_ongoing_price(monkeypatch):
    monkeypatch.setattr(satellite_activ8me, "fetch_js", lambda url, **kw: _soup("activ8me_satellite_promo.html"))
    plans = satellite_activ8me.scrape()
    assert [(p.promo_price, p.promo_period_months, p.price_monthly) for p in plans] == [
        (39.0, 6, 69.0), (54.0, 6, 84.0), (79.0, 6, 109.0)]


def test_neptune_nbn_split_dollar_sign(monkeypatch):
    monkeypatch.setattr(nbn_neptune, "fetch_js", lambda url, **kw: _soup("neptune_cis_dec2026.html"))
    assert {p.speed_tier: p.price_monthly for p in nbn_neptune.scrape()} == {
        "NBN 25/10": 60, "NBN 1000/100": 110, "NBN 250/100": 105, "NBN 1000/400": 135}


def test_arctel_plans_page(monkeypatch):
    monkeypatch.setattr(arctel, "fetch_static", lambda url: _soup("arctel_resi_nbn.html"))
    assert _prices(arctel.scrape()) == {
        "NBN 25/10": (45.99, 6, 51.99), "NBN 500/50": (59.99, 6, 84.99),
        "NBN 750/50": (74.99, 6, 99.99), "NBN 1000/100": (84.99, 6, 112.99)}


def test_dodo_mobile_new_tiles(monkeypatch):
    monkeypatch.setattr(dodo_mobile, "fetch_static", lambda url: _soup("dodo_mobile_dec2026.html"))
    plans = dodo_mobile.scrape()
    assert [(p.plan_name, p.promo_price, p.promo_period_months, p.price_monthly) for p in plans] == [
        ("25GB", None, None, 25.0), ("40GB", 15.0, 4, 30.0), ("80GB", 20.0, 4, 40.0)]
    assert plans[1].promo_end_date == "2027-02-02"


def test_tpg_mobile_price_without_cents(monkeypatch):
    monkeypatch.setattr(mobile_tpg, "fetch_js", lambda url, **kw: _soup("tpg_mobile_dec2026.html"))
    assert [(p.data_allowance_gb, p.promo_price, p.price_monthly) for p in mobile_tpg.scrape()] == [
        (30, 15.0, 30.0), (50, 17.5, 35.0), (100, 22.5, 45.0)]


def test_tpg_mobile_refuses_a_half_loaded_page(monkeypatch):
    monkeypatch.setattr(mobile_tpg, "fetch_js", lambda url, **kw: _soup("tpg_mobile_before_discount.html"))
    with pytest.raises(RuntimeError, match="before the discount loaded"):
        mobile_tpg.scrape()


def test_buddy_telco_nbn(monkeypatch):
    monkeypatch.setattr(buddy_telco_nbn, "fetch_static", lambda url: _soup("buddy_telco_nbn.html"))
    plans = buddy_telco_nbn.scrape()
    assert len(plans) == 4
    for p in plans:
        assert p.provider == "Buddy Telco"
        assert p.price_monthly > 0
        assert p.typical_evening_speed_mbps > 0
        assert p.direct_url == "https://www.buddytelco.com.au/"
