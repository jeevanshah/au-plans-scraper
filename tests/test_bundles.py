"""Unit tests for the Telco Bundles comparison engine."""
import json
from pathlib import Path
import pytest

from scraper.bundles import RULES, BundleDeal, generate_bundles

DEALS_FILE = Path(__file__).parent.parent / "data" / "deals.json"


@pytest.fixture
def deals_data():
    if not DEALS_FILE.exists():
        pytest.skip("data/deals.json not found")
    return json.loads(DEALS_FILE.read_text(encoding="utf-8"))


def test_bundle_schema_validation(deals_data):
    bundles = generate_bundles(deals_data)
    assert len(bundles) > 0

    for b in bundles:
        # Validate through Pydantic schema
        validated = BundleDeal.model_validate(b)
        assert validated.serviceType == "bundle"
        assert validated.secondaryType in ("mobile", "energy", "bank_perk")
        assert validated.regularPrice >= validated.promoPrice
        assert validated.discountMonthly > 0
        assert validated.annualSavings >= 0
        assert validated.totalFirstYear > 0
        assert validated.totalSixMonth > 0

        # Validate bundleRule nested object
        rule = validated.bundleRule
        assert rule.hasBundle is True
        assert rule.type == validated.secondaryType
        assert rule.discountMonthly == validated.discountMonthly
        assert len(rule.shortLabel) > 0
        assert len(rule.label) > 0
        assert len(rule.description) > 0
        assert len(rule.howToGet) > 0
        assert len(rule.realityCheck) > 0
        assert rule.cisUrl.startswith("https://")


def _one(bundles, provider):
    return next(b for b in bundles if b["provider"] == provider)


def test_only_offers_that_exist(deals_data):
    """Tangerine has no CommBank offer, Flip sells no mobile, and Optus lists no bundle discount."""
    providers = {b["provider"] for b in generate_bundles(deals_data)}
    assert not providers & {"Tangerine", "Flip", "Optus"}
    assert {"Aussie Broadband", "Vodafone", "Mate", "Dodo", "More Telecom"} <= providers


def test_every_rule_has_a_source():
    for rule in RULES:
        assert rule["source"].startswith("https://"), rule["provider"]


def test_vodafone_is_ten_dollars_from_month_one():
    b = _one(generate_bundles([_deal("Vodafone", "nbn", "NBN 500/50", 99.0, 79.0, 12), _deal("Vodafone", "mobile", "65GB", 39.0)]), "Vodafone")
    assert (b["promoPrice"], b["regularPrice"], b["promoMonths"]) == (108.0, 128.0, 12)
    assert (b["totalFirstYear"], b["annualSavings"]) == (1296.0, 120.0)


def test_tpg_discount_skips_the_small_sim_and_starts_in_month_seven():
    b = _one(generate_bundles([_deal("TPG", "nbn", "NBN 50/20", 89.99, 69.99, 6), _deal("TPG", "mobile", "30GB", 30.0, 15.0, 6),
                               _deal("TPG", "mobile", "50GB", 35.0, 17.5, 6)]), "TPG")
    assert b["secondaryName"] == "50GB SIM"
    assert (b["promoPrice"], b["regularPrice"], b["promoMonths"]) == (87.49, 119.99, 6)
    assert (b["totalFirstYear"], b["annualSavings"]) == (round(6 * 87.49 + 6 * 119.99, 2), 30.0)


def test_amaysim_discount_starts_after_the_intro():
    sims = [{**_deal("amaysim", "mobile", "10GB", 14.0), "billingCycleDays": 7},
            {**_deal("amaysim", "mobile", "15GB", 30.0), "billingCycleDays": 28}]
    b = _one(generate_bundles([_deal("amaysim", "nbn", "NBN 25/10", 70.0, 60.0, 6), *sims]), "amaysim")
    assert b["secondaryName"] == "15GB SIM"
    assert (b["promoPrice"], b["regularPrice"], b["promoMonths"]) == (92.5, 92.5, None)
    assert (b["totalFirstYear"], b["annualSavings"]) == (1110.0, 60.0)


def test_more_is_25_off_for_36_months_then_10():
    b = _one(generate_bundles([_deal("More Telecom", "nbn", "NBN 25/10", 80.0, 60.0, 6)]), "More Telecom")
    assert (b["promoPrice"], b["regularPrice"], b["promoMonths"]) == (55.0, 70.0, 36)
    assert (b["totalFirstYear"], b["annualSavings"]) == (660.0, 300.0)


def test_dodo_energy(deals_data):
    amounts = {b["secondaryName"]: b["discountMonthly"] for b in generate_bundles(deals_data) if b["provider"] == "Dodo"}
    assert amounts == {"Dodo Electricity": 5.0, "Dodo Electricity & Gas": 10.0}


def test_bundle_id_uniqueness(deals_data):
    bundles = generate_bundles(deals_data)
    ids = [b["id"] for b in bundles]
    assert len(ids) == len(set(ids)), f"Duplicate IDs found: {[x for x in ids if ids.count(x) > 1]}"


def _deal(provider, service, tier, price, promo=None, months=None):
    return {"provider": provider, "serviceType": service, "tier": tier, "title": tier, "promoPrice": promo or price,
            "regularPrice": price, "promoMonths": months, "url": "https://example.test/"}


def test_no_bundle_without_a_sim_on_sale():
    """Typed-in SIM prices must never reach the site: a provider with no SIM in the feed gets no mobile bundle."""
    deals = [_deal("Superloop", "nbn", "NBN 50/20", 80.0), 
             _deal("Flip", "nbn", "NBN 50/20", 80.0),
             _deal("Vodafone", "nbn", "NBN 50/20", 80.0), _deal("Vodafone", "mobile", "65GB", 39.0)]
    assert {b["provider"] for b in generate_bundles(deals) if b["secondaryType"] == "mobile"} == {"Vodafone"}


def test_stale_plans_are_left_out():
    deals = [{**_deal("Vodafone", "nbn", "NBN 50/20", 80.0), "stale": True}, _deal("Vodafone", "mobile", "65GB", 39.0)]
    assert generate_bundles(deals) == []
