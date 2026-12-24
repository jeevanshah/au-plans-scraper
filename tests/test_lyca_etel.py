"""Values below were copied from lycamobile.com.au and etel.com.au on 2026-12-24."""
import json
import re

import pytest
from bs4 import BeautifulSoup

from scraper.providers.mobile import etel, lycamobile
from scraper.transform import mobile_plan_to_deal

LYCA = {
    "unlimited-plan-s": ("LycaPlan S", 30, 15, 28, "days", "LycaPlan S: 50GB Data + Unlimited Calls & Text + Rollover for $15/28 Days",
                         "<li>$15 for 6 Renewals. Activate Online</li><li>Enjoy a reliable 50GB of Data every 28 Days</li>"),
    "unlimited-plan-xl": ("LycaPlan L", 50, None, 28, "days", "LycaPlan L: 300GB Data + Unlimited Calls & Text, $50/28 Days",
                          "<li>Kick off with 300GB for 4 Renewals – then enjoy 150GB ongoing</li>"),
    "lycaplan-sm": ("LycaPlan SM", 35, None, 28, "days", "LycaPlan SM: 100GB Data + Unlimited Calls & Text for $35/28 Days",
                    "<li>Kick off with 100GB for 6 renewals—then enjoy a reliable 60GB every time after</li>"),
    "lyca-plan-xs-new": ("LycaPlan XS", 25, 12.5, 28, "days", "LycaPlan XS: 30GB Data + Unlimited Calls & Text for $12.50",
                         "<li>$12.50 for first renewal then $25 ongoing. Activate Online.</li><li>Enjoy reliable 30GB Data every 28 Days</li>"),
    "lyca-plan-m-new": ("LycaPlan M", 40, 13, 28, "days", "LycaPlan M: 140GB Data + Unlimited Calls & Text for $13",
                        "<li>$13 for first renewal then $40 ongoing. Activate Online.</li><li>Kick off with 140GB for 3 renewals, then enjoy a reliable 80GB every time after</li>"),
    "small": ("Long Term Plan - Small", 120, 90, 6, "renewals", "Long Term Small: 120GB Data + Unlimited Calls, $90/180 Days",
              "<li>Launch Price of $90 when you activate your service online</li>"),
    "medium-plan": ("Long Term Plan - Medium", 200, 169, 12, "renewals", "Long Term Medium: 220GB Data + Unlimited Calls, $169/360 Days",
                    "<li>Launch Price of $169 when you activate your service online</li><li>Kick off with 18.33GB for 12 renewals—every 30 days</li>"),
}


def _next(props):
    return BeautifulSoup(f'<script id="__NEXT_DATA__" type="application/json">{json.dumps({"props": {"pageProps": props}})}</script>', "lxml")


def _lyca_site(gone=(), text=None):
    def fetch(url, **_):
        if url == lycamobile.URL:
            return _next({"ssrPlans": [{"urlKey": k} for k in list(LYCA)[:5]]})
        slug = url.rstrip("/").split("/")[-1]
        if slug in gone:
            return _next({"pdpSeoData": None})
        name, base, promo, n, unit, title, desc = LYCA[slug]
        return _next({"pdpSeoData": {
            "productDisplayName": name, "title": title, "longDescription": text or desc, "promoOfferLine2": "Offer ends on 31.01.2027",
            "bundleGroupDetails": [{"productValidity": n, "productValidityUnit": unit, "basePrice": base, "promotionalPricing": promo}]}})
    return fetch


def test_lyca_plans(monkeypatch):
    monkeypatch.setattr(lycamobile, "fetch_static", _lyca_site())
    got = [(p.plan_name, p.data_allowance_gb, p.promo_price, p.promo_period_months, p.price_monthly, p.billing_cycle_days) for p in lycamobile.scrape()]
    assert got == [
        ("LycaPlan S", 50, 15, 6, 30, 28), ("LycaPlan L", 150, None, None, 50, 28), ("LycaPlan SM", 60, None, None, 35, 28),
        ("LycaPlan XS", 30, 12.5, 1, 25, 28), ("LycaPlan M", 80, 13, 1, 40, 28),
        ("Long Term Plan - Small", 120, 90, 6, 120, 180), ("Long Term Plan - Medium", 220, 169, 12, 200, 360)]


def test_lyca_drops_a_pack_that_is_no_longer_sold(monkeypatch):
    monkeypatch.setattr(lycamobile, "fetch_static", _lyca_site(gone={"medium-plan"}))
    assert "Long Term Plan - Medium" not in {p.plan_name for p in lycamobile.scrape()}


def test_lyca_refuses_an_intro_price_with_no_length(monkeypatch):
    monkeypatch.setattr(lycamobile, "fetch_static", _lyca_site(text="<li>Great value</li>"))
    with pytest.raises(RuntimeError, match="no length"):
        lycamobile.scrape()


def _card(gb, intro, after):
    return (f'<li class="ep-card" data-track="plans-card"><p class="ep-card__head">Smart choice</p><div class="ep-card__body">'
            f'<p class="ep-card__price"><span class="ep-card__amount">${intro}</span><span class="ep-card__unit">/month</span></p>'
            f'<p class="ep-card__note"><span>${intro}/m first 3 months</span> <span>${after}/month thereafter</span></p>'
            f'<ul class="ep-card__rows"><li class="ep-card__row"><span>Unlimited AU calls &amp; SMS</span></li></ul>'
            f'<div class="ep-card__actions"><a class="ep-card__buy" href="/buysim/value-plan-{gb}gb-5g">Buy now</a>'
            f'<a class="ep-card__details" href="/offer/value-promo-{gb}gb-5g">More details</a></div></div></li>')


def test_etel_plans(monkeypatch):
    html = "<ul>" + _card(30, "12.50", "26.90") + _card(55, "15.00", "30.90") + _card(120, "18.00", "39.90") + _card(120, "18.00", "39.90") + "</ul>"
    monkeypatch.setattr(etel, "fetch_static", lambda url: BeautifulSoup(html, "lxml"))
    plans = etel.scrape()
    assert [(p.data_allowance_gb, p.promo_price, p.promo_period_months, p.price_monthly) for p in plans] == [
        (30, 12.5, 3, 26.9), (55, 15.0, 3, 30.9), (120, 18.0, 3, 39.9)]
    deal = mobile_plan_to_deal(plans[0])
    assert deal["url"] == "https://t.cfjump.com/94613/t/93449?Url=https%3A%2F%2Fetel.com.au%2Foffer%2Fvalue-promo-30gb-5g"
    assert deal["directUrl"] == "https://etel.com.au/offer/value-promo-30gb-5g"


def test_no_provider_carries_typed_in_prices():
    """Every provider file has to fetch something."""
    from pathlib import Path
    root = Path(__file__).parent.parent / "scraper/providers"
    silent = [f.name for f in root.glob("*/*.py") if f.name != "__init__.py" and not re.search(r"fetch_|requests\.", f.read_text(encoding="utf-8"))]
    assert silent == []
