"""Orchestrator: runs every provider scraper, transforms output into the public
deal-card shape, and writes data/deals.json (+ data/meta.json).

A single provider failing never kills the run -- its last-known-good deals
(from the existing deals.json) are kept, and the failure is tracked in
meta.json so staleness is visible instead of silently rotting.
"""
import json
import logging
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from scraper.price_history import build_price_events, write_history

from scraper.providers.mobile import aldimobile as mobile_aldi
from scraper.providers.mobile import amaysim as mobile_amaysim
from scraper.providers.mobile import aussie_broadband_mobile as mobile_aussiebb
from scraper.providers.mobile import boost as mobile_boost
from scraper.providers.mobile import dodo_mobile
from scraper.providers.mobile import etel as mobile_etel
from scraper.providers.mobile import felix as mobile_felix
from scraper.providers.mobile import kogan as mobile_kogan
from scraper.providers.mobile import mate as mobile_mate
from scraper.providers.mobile import moose_mobile
from scraper.providers.mobile import telstra as mobile_telstra
from scraper.providers.mobile import tpg as mobile_tpg
from scraper.providers.mobile import vodafone as mobile_vodafone
from scraper.providers.mobile import lycamobile as mobile_lyca
from scraper.providers.nbn import aussie_broadband, dodo, exetel, iinet, superloop, tangerine
from scraper.providers.nbn import spintel_nbn as nbn_spintel
from scraper.providers.nbn import telstra as nbn_telstra
from scraper.providers.nbn import tpg_nbn as nbn_tpg
from scraper.providers.nbn import flip_nbn as nbn_flip
from scraper.providers.nbn import swoop_nbn as nbn_swoop
from scraper.providers.nbn import neptune_nbn as nbn_neptune
from scraper.providers.nbn import more_nbn
from scraper.providers.nbn import purple_connect
from scraper.providers.nbn import arctel
from scraper.providers.nbn import optus as nbn_optus
from scraper.providers.nbn import leaptel
from scraper.providers.nbn import vodafone_nbn as nbn_vodafone
from scraper.providers.nbn import amaysim_nbn as nbn_amaysim
from scraper.providers.nbn import pentanet as nbn_pentanet
from scraper.providers.nbn import future_broadband as nbn_future
from scraper.providers.nbn import mint_telecom as nbn_mint
from scraper.providers.nbn import mate as nbn_mate
from scraper.providers.nbn import launtel as nbn_launtel
from scraper.providers.nbn import kogan_nbn as nbn_kogan
from scraper.providers.nbn import carbon_comms as nbn_carbon
from scraper.providers.nbn import belong_nbn
from scraper.providers.nbn import southern_phone_nbn
from scraper.providers.nbn import skymesh_nbn
from scraper.providers.nbn import activ8me_nbn
from scraper.providers.nbn import buddy_telco_nbn
from scraper.providers.opticomm import leaptel_opticomm, swoop_opticomm
from scraper.providers.satellite import starlink as satellite_starlink
from scraper.providers.satellite import activ8me as satellite_activ8me
from scraper.bundles import generate_bundles
from scraper.schema import now_iso
from scraper.transform import mobile_plan_to_deal, nbn_plan_to_deal, opticomm_plan_to_deal, satellite_plan_to_deal

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("run")

DATA_DIR = Path(__file__).parent / "data"

# (module, category, transform_fn) -- category distinguishes same-name providers
# (e.g. "Telstra" appears in both NBN and mobile) when retaining last-known-good data.
PROVIDERS = [
    (aussie_broadband, "nbn", nbn_plan_to_deal),
    (tangerine, "nbn", nbn_plan_to_deal),
    (nbn_telstra, "nbn", nbn_plan_to_deal),
    (dodo, "nbn", nbn_plan_to_deal),
    (superloop, "nbn", nbn_plan_to_deal),
    (exetel, "nbn", nbn_plan_to_deal),
    (iinet, "nbn", nbn_plan_to_deal),
    (mobile_tpg, "mobile", mobile_plan_to_deal),
    (mobile_telstra, "mobile", mobile_plan_to_deal),
    (mobile_amaysim, "mobile", mobile_plan_to_deal),
    (mobile_vodafone, "mobile", mobile_plan_to_deal),
    (mobile_kogan, "mobile", mobile_plan_to_deal),
    (mobile_felix, "mobile", mobile_plan_to_deal),
    (mobile_boost, "mobile", mobile_plan_to_deal),
    (mobile_aldi, "mobile", mobile_plan_to_deal),
    (dodo_mobile, "mobile", mobile_plan_to_deal),
    (mobile_aussiebb, "mobile", mobile_plan_to_deal),
    (mobile_lyca, "mobile", mobile_plan_to_deal),
    (mobile_etel, "mobile", mobile_plan_to_deal),
    (nbn_vodafone, "nbn", nbn_plan_to_deal),
    (nbn_spintel, "nbn", nbn_plan_to_deal),
    (nbn_tpg, "nbn", nbn_plan_to_deal),
    (nbn_flip, "nbn", nbn_plan_to_deal),
    (moose_mobile, "mobile", mobile_plan_to_deal),
    (mobile_mate, "mobile", mobile_plan_to_deal),
    (nbn_swoop, "nbn", nbn_plan_to_deal),
    (nbn_neptune, "nbn", nbn_plan_to_deal),
    (more_nbn, "nbn", nbn_plan_to_deal),
    (purple_connect, "nbn", nbn_plan_to_deal),
    (arctel, "nbn", nbn_plan_to_deal),
    (nbn_optus, "nbn", nbn_plan_to_deal),
    (leaptel, "nbn", nbn_plan_to_deal),
    (nbn_amaysim, "nbn", nbn_plan_to_deal),
    (nbn_pentanet, "nbn", nbn_plan_to_deal),
    (nbn_future, "nbn", nbn_plan_to_deal),
    (nbn_mint, "nbn", nbn_plan_to_deal),
    (nbn_mate, "nbn", nbn_plan_to_deal),
    (nbn_launtel, "nbn", nbn_plan_to_deal),
    (nbn_kogan, "nbn", nbn_plan_to_deal),
            (nbn_carbon, "nbn", nbn_plan_to_deal),
    (belong_nbn, "nbn", nbn_plan_to_deal),
    (southern_phone_nbn, "nbn", nbn_plan_to_deal),
    (skymesh_nbn, "nbn", nbn_plan_to_deal),
    (activ8me_nbn, "nbn", nbn_plan_to_deal),
    (buddy_telco_nbn, "nbn", nbn_plan_to_deal),
    (leaptel_opticomm, "opticomm", opticomm_plan_to_deal),
    (swoop_opticomm, "opticomm", opticomm_plan_to_deal),
    (satellite_starlink, "satellite", satellite_plan_to_deal),
    (satellite_activ8me, "satellite", satellite_plan_to_deal),
]

CONSECUTIVE_FAILURE_ISSUE_THRESHOLD = 3

# Politeness delay range in seconds between provider requests.
# Several providers (Belong, Southern Phone -- see NOTES.md) show bot-mitigation
# behaviour; back-to-back requests from the same IP likely make it worse.
INTER_PROVIDER_DELAY_MIN = 1.0
INTER_PROVIDER_DELAY_MAX = 2.5

# Price-variance threshold: if a deal's promoPrice or regularPrice differs
# from the previous run's same provider+tier by more than this factor (in
# either direction), log a warning as potential parser drift.
PRICE_VARIANCE_WARN_FACTOR = 0.5

# changelog.json only ever needs to show the last few entries on-site, but
# keep some history in the file itself in case that ever changes.
CHANGELOG_MAX_ENTRIES = 40


# A price nobody has confirmed for this long isn't something to rank people's bills on.
STALE_AFTER_DAYS = 30


def _is_stale(last_success: str | None) -> bool:
    if not last_success:
        return True
    age = datetime.fromisoformat(now_iso()) - datetime.fromisoformat(last_success)
    return age.days >= STALE_AFTER_DAYS


def _check_intro_lengths(deals: list[dict]) -> None:
    """An intro price with no length can't be added up over a year, so the site
    would price the plan at its full rate. Dodo's plans did that from 9 to 24
    Dec 2026, after "$30 MTH OFF" on its page became "$20 MTH OFF". Fail the provider
    instead: its last good prices stay up and the failure shows in meta.json."""
    bad = [d["title"] for d in deals
           if d.get("promoPrice") is not None and d["promoPrice"] < d["regularPrice"] and not d.get("promoMonths")]
    if bad:
        raise RuntimeError(f"intro price but no intro length: {', '.join(bad)}")


def _load_json(path: Path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _sanity_check_deals(all_deals: list[dict], previous_deals: list[dict]):
    """Log warnings for suspect price swings or duplicate IDs.

    This is a best-effort check, not a hard gate -- it logs warnings so
    parser drift is visible in the CI log without blocking the data update.
    """

    # 1. Check promoPrice <= regularPrice when promo exists
    for deal in all_deals:
        promo = deal.get("promoPrice")
        regular = deal.get("regularPrice")
        has_promo = deal.get("promoMonths") is not None
        if has_promo and promo is not None and regular is not None:
            if promo > regular:
                logger.warning(
                    "Price sanity: %s (%s): promoPrice $%.2f > regularPrice $%.2f",
                    deal["id"],
                    deal["provider"],
                    promo,
                    regular,
                )

    # 2. Build an index of previous deals: (provider, serviceType, tier) -> dict
    prev_index: dict[tuple[str, str, str], dict] = {}
    for d in previous_deals:
        key = (d.get("provider", ""), d.get("serviceType", ""), d.get("tier", ""))
        prev_index[key] = d

    # 3. Check for large price swings vs previous run
    for deal in all_deals:
        key = (deal.get("provider", ""), deal.get("serviceType", ""), deal.get("tier", ""))
        prev = prev_index.get(key)
        if prev is None:
            continue  # first-time entry, nothing to compare

        for price_field in ("promoPrice", "regularPrice"):
            new_val = deal.get(price_field)
            old_val = prev.get(price_field)
            if new_val is None or old_val is None:
                continue
            if old_val == 0:
                continue
            delta = abs(new_val - old_val) / old_val
            if delta > PRICE_VARIANCE_WARN_FACTOR:
                logger.warning(
                    "Price drift: %s %s: $%.2f -> $%.2f (%.0f%% change) -- "
                    "may indicate parser issue or genuine price change",
                    deal["id"],
                    price_field,
                    old_val,
                    new_val,
                    delta * 100,
                )

    # 4. Uniqueness check on generated IDs
    seen_ids: set[str] = set()
    for deal in all_deals:
        deal_id = deal.get("id", "")
        if deal_id in seen_ids:
            logger.error(
                "Duplicate deal id '%s' -- provider=%s tier=%s. "
                "This indicates a collision in _make_id(), likely a "
                "provider slug change or two tiers normalizing to the same id.",
                deal_id,
                deal.get("provider"),
                deal.get("tier"),
            )
        seen_ids.add(deal_id)


def build_changelog_entries(all_deals: list[dict], previous_deals: list[dict], today: str) -> list[dict]:
    """Describe what genuinely changed vs. the last run, for a public changelog.

    Keyed by (provider, serviceType, tier) -- same key as _sanity_check_deals,
    since `id` rotates monthly and isn't stable enough to diff against, and
    `postedAt`/`_source` change on every run regardless of real changes.
    """

    def key(d):
        return (d.get("provider", ""), d.get("serviceType", ""), d.get("tier", ""))

    prev_index = {key(d): d for d in previous_deals}
    prev_provider_categories = {(d.get("provider", ""), d.get("serviceType", "")) for d in previous_deals}

    seen_new_provider_categories: set[tuple[str, str]] = set()
    messages: list[str] = []

    for deal in all_deals:
        provider = deal.get("provider", "")
        service_type = deal.get("serviceType", "")
        tier = deal.get("tier", "")
        provider_category = (provider, service_type)
        prev = prev_index.get(key(deal))

        if prev is None:
            if provider_category not in prev_provider_categories:
                # Brand new provider -- one line for the whole batch of tiers,
                # not one per tier (a provider can launch with 7+ at once).
                if provider_category not in seen_new_provider_categories:
                    seen_new_provider_categories.add(provider_category)
                    label = {"nbn": "NBN", "opticomm": "OptiComm", "mobile": "mobile", "satellite": "satellite"}.get(
                        service_type, service_type
                    )
                    messages.append(f"Added {provider} {label} plans")
            else:
                messages.append(f"Added {provider} {tier} plan")
            continue

        changed = any(
            deal.get(f) != prev.get(f) for f in ("promoPrice", "regularPrice", "promoMonths")
        )
        if changed:
            messages.append(f"Updated {provider} {tier} pricing")

    seen: set[str] = set()
    deduped = [m for m in messages if not (m in seen or seen.add(m))]

    return [{"date": today, "message": m} for m in deduped]


def _write_changelog(new_entries: list[dict]) -> None:
    existing = _load_json(DATA_DIR / "changelog.json") or []
    combined = new_entries + existing
    (DATA_DIR / "changelog.json").write_text(
        json.dumps(combined[:CHANGELOG_MAX_ENTRIES], indent=2), encoding="utf-8"
    )


def _read_provider_list(path: str | None) -> set[str] | None:
    """One meta key per line, e.g. "Dodo (nbn)"; '#' starts a comment."""
    if not path:
        return None
    keys = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            keys.add(line)
    return keys


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Scrape AU NBN and mobile plans")
    parser.add_argument("--only-file", help="scrape only the providers listed in this file")
    parser.add_argument("--skip-file", help="skip the providers listed in this file (keep their last data)")
    args = parser.parse_args(argv)
    only = _read_provider_list(args.only_file)
    skip = _read_provider_list(args.skip_file) or set()

    DATA_DIR.mkdir(exist_ok=True)
    meta = _load_json(DATA_DIR / "meta.json") or {}
    if isinstance(meta, list):  # defensive: meta.json should always be a dict
        meta = {}
    previous_deals = _load_json(DATA_DIR / "deals.json")

    all_deals = []

    scraped_count = 0
    for i, (module, category, transform) in enumerate(PROVIDERS):
        provider_name = module.PROVIDER
        meta_key = f"{provider_name} ({category})"

        # Providers handled by another runner (see residential_providers.txt):
        # carry their last data and status through untouched.
        if (only is not None and meta_key not in only) or meta_key in skip:
            all_deals.extend(
                d for d in previous_deals
                if d.get("provider") == provider_name and d.get("serviceType") == category
            )
            continue

        previous_status = meta.get(meta_key, {})
        consecutive_failures = previous_status.get("consecutive_failures", 0)

        # Politeness delay between providers (skip before the first one)
        scraped_count += 1
        if scraped_count > 1:
            delay = INTER_PROVIDER_DELAY_MIN + random.random() * (
                INTER_PROVIDER_DELAY_MAX - INTER_PROVIDER_DELAY_MIN
            )
            logger.debug("Politeness delay: %.1fs before %s", delay, meta_key)
            time.sleep(delay)

        try:
            plans = module.scrape()
            if not plans:
                raise RuntimeError("scrape() returned no plans")
            deals = [transform(p) for p in plans]
            _check_intro_lengths(deals)
            all_deals.extend(deals)
            meta[meta_key] = {
                "status": "ok",
                "last_success": now_iso(),
                "consecutive_failures": 0,
                "plan_count": len(deals),
            }
            logger.info("%s: scraped %d plans", meta_key, len(deals))
        except Exception:
            logger.exception("%s: scrape failed, keeping last-known-good data", meta_key)
            kept = [
                d for d in previous_deals
                if d.get("provider") == provider_name and d.get("serviceType") == category
            ]
            stale = _is_stale(previous_status.get("last_success"))
            for d in kept:
                # the deals site leaves stale plans out of its rankings
                d.pop("stale", None)
                if stale:
                    d["stale"] = True
            all_deals.extend(kept)
            consecutive_failures += 1
            meta[meta_key] = {
                "status": "error",
                "last_success": previous_status.get("last_success"),
                "consecutive_failures": consecutive_failures,
                "plan_count": len(kept),
            }
            if consecutive_failures >= CONSECUTIVE_FAILURE_ISSUE_THRESHOLD:
                logger.warning(
                    "%s: %d consecutive failures -- stale data, needs attention",
                    meta_key,
                    consecutive_failures,
                )

    # Run sanity checks before writing
    _sanity_check_deals(all_deals, previous_deals)

    changelog_entries = build_changelog_entries(all_deals, previous_deals, now_iso()[:10])
    _write_changelog(changelog_entries)

    price_events = build_price_events(all_deals, previous_deals, now_iso()[:10])
    history_size = write_history(DATA_DIR / "price_history.json", price_events, now_iso()[:10])
    logger.info("Recorded %d price changes (%d in history)", len(price_events), history_size)

    (DATA_DIR / "deals.json").write_text(json.dumps(all_deals, indent=2), encoding="utf-8")
    (DATA_DIR / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    bundles = generate_bundles(all_deals)
    (DATA_DIR / "bundles.json").write_text(json.dumps(bundles, indent=2), encoding="utf-8")
    logger.info("Generated and wrote %d bundle deals to %s", len(bundles), DATA_DIR / "bundles.json")

    any_stale = any(
        m.get("consecutive_failures", 0) >= CONSECUTIVE_FAILURE_ISSUE_THRESHOLD for m in meta.values()
    )
    return 1 if any_stale else 0


if __name__ == "__main__":
    sys.exit(main())
