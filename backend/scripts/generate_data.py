"""Generate the synthetic Algerian QR-payment transaction dataset.

Usage (from the backend folder):

    python scripts/generate_data.py                      # 60,000 rows, seed 42
    python scripts/generate_data.py --transactions 5000  # smaller test file

Outputs (into backend/dataset/):
    merchants.csv, beneficiaries.csv, payers.csv, devices.csv,
    blacklisted_destinations.csv   (written by registry_data.py)
    transactions.csv               (this script)

Dataset target: ~60,000 transactions over 60 days, ~2.8% fraud, created from
the merchant registry plus ordinary payer behaviour and injected fraud
scenarios. The same seed always regenerates identical files.

IMPORTANT (blueprint §4.3/§4.6): `is_fraud` is the ground-truth label and
`fraud_type` only records which scenario produced a row, for analysis.
NEITHER is ever a model feature — see NON_FEATURE_COLUMNS below. Fraud is
generated from payer-relative behaviour (amount vs. the payer's usual spend,
velocity, device/city changes), never from absolute amounts or ID patterns,
and devices used by fraud also appear on legitimate rows of their owner.
"""
import argparse
import csv
import math
import random
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path

try:  # works both as `python scripts/generate_data.py` and as an import
    from scripts.registry_data import (
        CITIES,
        CITY_NAMES,
        START_DATE,
        generate_registry,
        write_registry_csvs,
    )
except ImportError:  # pragma: no cover
    from registry_data import (  # noqa: F401
        CITIES,
        CITY_NAMES,
        START_DATE,
        generate_registry,
        write_registry_csvs,
    )

# --- Dataset constants ------------------------------------------------------

DEFAULT_SEED = 42
TARGET_TRANSACTIONS = 60_000
NUM_DAYS = 60  # 2026-10-15 .. 2026-12-13 inclusive
FRAUD_RATE = 0.028  # ~2.8% fraud rows

# Columns written to transactions.csv, in order (blueprint §4.3 schema).
TRANSACTION_FIELDS = [
    "transaction_id",
    "payer_id",
    "merchant_id",
    "beneficiary_id",
    "qr_destination",
    "amount_dzd",
    "timestamp",
    "device_id",
    "city",
    "lat",
    "lon",
    "merchant_verification_status",
    "merchant_category",
    "payer_account_age_days",
    "payer_balance_dzd",
    "is_fraud",
    "fraud_type",
]

# Columns that must NEVER be fed raw into a model: identifiers and labels.
# The Phase 4 feature service builds engineered, relative features instead.
NON_FEATURE_COLUMNS = {
    "transaction_id",
    "payer_id",
    "merchant_id",
    "beneficiary_id",
    "qr_destination",
    "device_id",
    "is_fraud",
    "fraud_type",
}

# Fraud scenario names stored in `fraud_type` (analysis only).
FRAUD_QR_REPLACEMENT = "qr_replacement"
FRAUD_UNUSUAL_AMOUNT = "unusual_amount"
FRAUD_BURST = "burst"
FRAUD_MULE = "mule_fanin"
FRAUD_TAKEOVER = "account_takeover"
FRAUD_DEVICE_LOCATION = "device_location_anomaly"
FRAUD_TYPES = [
    FRAUD_QR_REPLACEMENT,
    FRAUD_UNUSUAL_AMOUNT,
    FRAUD_BURST,
    FRAUD_MULE,
    FRAUD_TAKEOVER,
    FRAUD_DEVICE_LOCATION,
]

# Share of fraud rows per scenario (sums to 1.0).
FRAUD_TYPE_SHARES = {
    FRAUD_QR_REPLACEMENT: 0.25,
    FRAUD_UNUSUAL_AMOUNT: 0.20,
    FRAUD_BURST: 0.20,
    FRAUD_MULE: 0.10,
    FRAUD_TAKEOVER: 0.15,
    FRAUD_DEVICE_LOCATION: 0.10,
}

# Slight label noise (blueprint §4.6): this fraction of fraud rows is
# relabelled legitimate ("missed by analysts") and the same number of
# legitimate rows is relabelled fraud with fraud_type "unclassified".
# The overall fraud rate therefore stays exactly on target.
LABEL_NOISE_RATE = 0.005  # of the fraud rows

# Typical (median) basket size in DZD per merchant category.
CATEGORY_MEDIAN_DZD = {
    "bakery": 800,
    "grocery": 3_500,
    "pharmacy": 2_500,
    "restaurant": 3_000,
    "fuel_station": 4_000,
    "telecom_topup": 1_000,
    "clothing": 8_000,
    "electronics": 60_000,
}

# How often ordinary payments happen at each category (groceries/bakeries
# are everyday; electronics are rare big purchases).
CATEGORY_WEIGHTS = {
    "grocery": 22,
    "bakery": 18,
    "fuel_station": 12,
    "restaurant": 12,
    "pharmacy": 10,
    "telecom_topup": 10,
    "clothing": 9,
    "electronics": 7,
}

# Hour-of-day weights for legitimate payments (quiet at night).
HOUR_WEIGHTS = [
    1, 1, 1, 1, 1, 1,  # 00-05 night
    3, 6, 8, 8, 8, 8,  # 06-11 morning
    7, 7, 8, 8, 8, 8,  # 12-17 afternoon
    9, 9, 9, 9, 5, 2,  # 18-23 evening
]

# Account balance simulation (see _assign_balances).
# Fraud that empties an account hits accounts where the payment is a large share
# of the balance. Only some rows follow the pattern, so it stays a soft signal.
DRAIN_TYPES = {"account_takeover", "unusual_amount", "mule_fanin"}
DRAIN_SHARE = 0.75  # of those rows
DRAIN_FRACTION = (0.35, 0.95)  # payment as a share of the balance
PAYDAY = 25  # day of the month the payer's income arrives
INCOME_VS_SPEND = 1.15  # income per month, as a multiple of the payer's own monthly spend
OPENING_MONTHS_OF_SPEND = 0.6  # opening balance, in months of the payer's spend

CITY_COORDS = {name: (lat, lon) for name, lat, lon, _weight in CITIES}


# --- Small generation helpers -------------------------------------------------


def _random_timestamp(rng, night_bias=False):
    """A random timestamp inside the 60-day window.

    With `night_bias`, hours are picked mostly at night (used by takeover /
    device-location fraud so those rows look different in *time*, not in IDs).
    """
    day = START_DATE + timedelta(days=rng.randrange(NUM_DAYS))
    if night_bias and rng.random() < 0.6:
        hour = rng.choice([0, 1, 2, 3, 4, 22, 23])
    else:
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
    return datetime.combine(day, time(hour, rng.randrange(60), rng.randrange(60)))


def _jitter(rng, lat, lon, spread=0.03):
    return (
        round(lat + rng.uniform(-spread, spread), 4),
        round(lon + rng.uniform(-spread, spread), 4),
    )


def _city_coords(rng, city):
    lat, lon = CITY_COORDS[city]
    return _jitter(rng, lat, lon)


def _typical_amount(rng, category, payer):
    """A normal amount for this payer at this category (log-normal, clipped)."""
    median = CATEGORY_MEDIAN_DZD[category] * payer["_spend_factor"]
    amount = rng.lognormvariate(math.log(median), 0.45)
    # High clip on purpose: it should almost never bind, otherwise many rows
    # pile up at exactly the cap and the cap itself becomes a learnable signal.
    return max(100, min(500_000, int(round(amount))))


def _amount_with_multiplier(rng, category, payer, multiplier):
    """A normal amount scaled by `multiplier` (used for unusual-amount fraud
    and large-but-legitimate purchases)."""
    median = CATEGORY_MEDIAN_DZD[category] * payer["_spend_factor"] * multiplier
    amount = rng.lognormvariate(math.log(median), 0.35)
    return max(100, min(5_000_000, int(round(amount))))


class _Indexes:
    """Fast lookups over the registry dicts, built once per generation."""

    def __init__(self, registry):
        self.merchants = registry["merchants"]
        self.payers = registry["payers"]
        self.merchant_by_id = {m["merchant_id"]: m for m in self.merchants}
        self.payer_by_id = {p["payer_id"]: p for p in self.payers}
        self.blacklisted_ids = [b["beneficiary_id"] for b in registry["blacklisted"]]

        self.merchants_by_category = {}
        for merchant in self.merchants:
            self.merchants_by_category.setdefault(merchant["category"], []).append(merchant)

        # Active beneficiaries per merchant (inactive "-00" accounts excluded).
        self.active_beneficiaries_by_merchant = {}
        for ben in registry["beneficiaries"]:
            if ben["status"] == "active":
                self.active_beneficiaries_by_merchant.setdefault(
                    ben["merchant_id"], []
                ).append(ben["beneficiary_id"])
        self.all_active_beneficiaries = [
            ben["beneficiary_id"]
            for ben in registry["beneficiaries"]
            if ben["status"] == "active"
        ]
        self.beneficiary_owner = {
            ben["beneficiary_id"]: ben["merchant_id"]
            for ben in registry["beneficiaries"]
        }

        self.devices_by_payer = {}
        self.all_devices = registry["devices"]
        for device in self.all_devices:
            self.devices_by_payer.setdefault(device["payer_id"], []).append(device)

    def pick_merchant(self, rng):
        categories = list(CATEGORY_WEIGHTS.keys())
        weights = [CATEGORY_WEIGHTS[c] for c in categories]
        category = rng.choices(categories, weights=weights)[0]
        return rng.choice(self.merchants_by_category[category])

    def beneficiary_of(self, rng, merchant_id):
        return rng.choice(self.active_beneficiaries_by_merchant[merchant_id])

    def payer_device(self, rng, payer_id, prefer_second=False):
        """One of the payer's own devices (mostly the first/main one)."""
        devices = self.devices_by_payer[payer_id]
        if prefer_second and len(devices) > 1:
            return devices[1]["device_id"]
        if len(devices) > 1 and rng.random() < 0.15:
            return devices[1]["device_id"]
        return devices[0]["device_id"]

    def foreign_device(self, rng, payer_id):
        """Another payer's device (an attacker's device used in takeover).

        The device still belongs to its owner and appears on that owner's
        legitimate rows — it just has never been used by *this* payer before.
        """
        for _ in range(10):
            device = rng.choice(self.all_devices)
            if device["payer_id"] != payer_id:
                return device["device_id"]
        return self.all_devices[0]["device_id"]


def _base_row(idx, payer, merchant, beneficiary_id, amount, timestamp, device_id, city, lat, lon):
    # Campaigns that start late on the last day would spill past the window;
    # fold them back inside it.
    window_end = datetime.combine(START_DATE + timedelta(days=NUM_DAYS), time(0))
    if timestamp >= window_end:
        timestamp = window_end - (timestamp - window_end) - timedelta(seconds=1)
    return {
        "transaction_id": "",  # assigned after sorting (by date + sequence)
        "payer_id": payer["payer_id"],
        "merchant_id": merchant["merchant_id"],
        "beneficiary_id": beneficiary_id,
        # In this simulation the QR encodes the account that gets paid.
        "qr_destination": beneficiary_id,
        "amount_dzd": amount,
        "timestamp": timestamp,
        "device_id": device_id,
        "city": city,
        "lat": lat,
        "lon": lon,
        "merchant_verification_status": merchant["verification_status"],
        "merchant_category": merchant["category"],
        "payer_account_age_days": max(
            0, (timestamp.date() - payer["account_created_at"]).days
        ),
        "payer_balance_dzd": 0,  # filled in by _assign_balances
        "is_fraud": False,
        "fraud_type": None,
    }


# --- Legitimate rows -----------------------------------------------------------


def _legit_row(rng, idx):
    """One ordinary payment. ~4% carry one mild anomaly (travel, a newish
    device, or a large purchase) so legitimate customers are not all boring
    — this overlap is what makes the later model honest (blueprint §4.6)."""
    payer = rng.choice(idx.payers)
    merchant = idx.pick_merchant(rng)
    beneficiary_id = idx.beneficiary_of(rng, merchant["merchant_id"])
    category = merchant["category"]

    amount = _typical_amount(rng, category, payer)
    device_id = idx.payer_device(rng, payer["payer_id"])
    city = payer["home_city"]
    lat, lon = _city_coords(rng, city)
    timestamp = _random_timestamp(rng)

    anomaly = rng.random()
    if anomaly < 0.04:
        kind = rng.choice(["travel", "large", "second_device"])
        if kind == "travel":
            city = rng.choice([c for c in CITY_NAMES if c != payer["home_city"]])
            lat, lon = _city_coords(rng, city)
        elif kind == "large":
            amount = _amount_with_multiplier(
                rng, category, payer, rng.uniform(3, 5)
            )
        else:
            device_id = idx.payer_device(rng, payer["payer_id"], prefer_second=True)

    return _base_row(
        idx, payer, merchant, beneficiary_id, amount, timestamp, device_id, city, lat, lon
    )


# --- Fraud rows (one builder per scenario) ---------------------------------------


def _qr_replacement_row(rng, idx):
    """Fraud 1: legitimate merchant id in the QR, attacker's beneficiary.

    Behaviour looks completely normal — only the registry check (Phase 3)
    can catch this. The attacker account is another merchant's beneficiary,
    a blacklisted destination, or an unregistered synthetic account.
    """
    payer = rng.choice(idx.payers)
    merchant = idx.pick_merchant(rng)
    pick = rng.random()
    if pick < 0.35:
        beneficiary_id = rng.choice(idx.blacklisted_ids)
    elif pick < 0.80:
        # A beneficiary registered to a *different* merchant.
        for _ in range(10):
            candidate = rng.choice(idx.all_active_beneficiaries)
            if idx.beneficiary_owner[candidate] != merchant["merchant_id"]:
                beneficiary_id = candidate
                break
        else:  # pragma: no cover - extremely unlikely
            beneficiary_id = rng.choice(idx.blacklisted_ids)
    else:
        beneficiary_id = f"SYN-ALG-8{rng.randint(100, 999)}-01"

    lat, lon = _city_coords(rng, payer["home_city"])
    row = _base_row(
        idx,
        payer,
        merchant,
        beneficiary_id,
        _typical_amount(rng, merchant["category"], payer),
        _random_timestamp(rng),
        idx.payer_device(rng, payer["payer_id"]),
        payer["home_city"],
        lat,
        lon,
    )
    row["is_fraud"] = True
    row["fraud_type"] = FRAUD_QR_REPLACEMENT
    return row


def _unusual_amount_row(rng, idx):
    """Fraud 2: registered beneficiary, but far above the payer's usual spend
    for that category. A quarter of rows are only 2-4x (weak signal)."""
    payer = rng.choice(idx.payers)
    merchant = idx.pick_merchant(rng)
    beneficiary_id = idx.beneficiary_of(rng, merchant["merchant_id"])
    if rng.random() < 0.25:
        multiplier = rng.uniform(2, 4)  # weak-signal overlap case
    else:
        multiplier = rng.uniform(5, 30)
    lat, lon = _city_coords(rng, payer["home_city"])
    row = _base_row(
        idx,
        payer,
        merchant,
        beneficiary_id,
        _amount_with_multiplier(rng, merchant["category"], payer, multiplier),
        _random_timestamp(rng),
        idx.payer_device(rng, payer["payer_id"]),
        payer["home_city"],
        lat,
        lon,
    )
    row["is_fraud"] = True
    row["fraud_type"] = FRAUD_UNUSUAL_AMOUNT
    return row


def _burst_rows(rng, idx, count):
    """Fraud 3: bursts — 4-12 quick payments to (usually) a new beneficiary,
    in campaigns of a few minutes. Early rows may look harmless; later rows
    show the velocity. Every other campaign is the hard case: *small* payments
    from a device this payer does not normally use. Fills exactly `count` rows."""
    rows = []
    campaign_number = 0
    while len(rows) < count:
        campaign_size = min(rng.randint(4, 12), count - len(rows))
        payer = rng.choice(idx.payers)
        beneficiary_id = rng.choice(idx.all_active_beneficiaries)
        merchant = idx.merchant_by_id[idx.beneficiary_owner[beneficiary_id]]
        start = _random_timestamp(rng)
        lat, lon = _city_coords(rng, payer["home_city"])
        new_device = campaign_number % 2 == 0
        attacker_device = idx.foreign_device(rng, payer["payer_id"]) if new_device else None
        campaign_number += 1
        for _ in range(campaign_size):
            timestamp = start + timedelta(seconds=rng.randint(0, 900))
            row = _base_row(
                idx,
                payer,
                merchant,
                beneficiary_id,
                rng.randint(150, 900) if new_device
                else _typical_amount(rng, merchant["category"], payer),
                timestamp,
                attacker_device or idx.payer_device(rng, payer["payer_id"]),
                payer["home_city"],
                lat,
                lon,
            )
            row["is_fraud"] = True
            row["fraud_type"] = FRAUD_BURST
            rows.append(row)
    return rows


def _mule_rows(rng, idx, count, first_mule_number):
    """Fraud 4: mule fan-in — many different payers pay one new, unregistered
    beneficiary within an hour (cover merchant is legitimate; the beneficiary
    is not registered to it)."""
    rows = []
    mule_number = first_mule_number
    while len(rows) < count:
        group_size = min(rng.randint(6, 15), count - len(rows))
        mule_beneficiary = f"SYN-ALG-7{mule_number:03d}-01"
        mule_number += 1
        merchant = idx.pick_merchant(rng)  # cover merchant (unrelated to the mule account)
        window_start = _random_timestamp(rng)
        payers = rng.sample(idx.payers, group_size)
        for payer in payers:
            timestamp = window_start + timedelta(
                seconds=rng.randint(0, 3600)
            )
            row = _base_row(
                idx,
                payer,
                merchant,
                mule_beneficiary,
                rng.randint(2_000, 25_000),
                timestamp,
                idx.payer_device(rng, payer["payer_id"]),
                payer["home_city"],
                *_city_coords(rng, payer["home_city"]),
            )
            row["is_fraud"] = True
            row["fraud_type"] = FRAUD_MULE
            rows.append(row)
    return rows, mule_number


def _takeover_rows(rng, idx, count):
    """Fraud 5: account takeover — attacker's device, a far-away city, a
    first-time beneficiary, often at night and for a larger amount. Campaigns
    of 2-4 rows sometimes start with a small "test" payment."""
    rows = []
    while len(rows) < count:
        campaign_size = min(rng.randint(2, 4), count - len(rows))
        payer = rng.choice(idx.payers)
        device_id = idx.foreign_device(rng, payer["payer_id"])
        city = rng.choice([c for c in CITY_NAMES if c != payer["home_city"]])
        lat, lon = _city_coords(rng, city)
        beneficiary_id = rng.choice(idx.all_active_beneficiaries)
        merchant = idx.merchant_by_id[idx.beneficiary_owner[beneficiary_id]]
        start = _random_timestamp(rng, night_bias=True)
        for position in range(campaign_size):
            if position == 0 and campaign_size > 1 and rng.random() < 0.4:
                multiplier = rng.uniform(0.2, 0.5)  # small test payment first
            else:
                multiplier = rng.uniform(3, 10)
            row = _base_row(
                idx,
                payer,
                merchant,
                beneficiary_id,
                _amount_with_multiplier(rng, merchant["category"], payer, multiplier),
                start + timedelta(minutes=rng.randint(0, 180)),
                device_id,
                city,
                lat,
                lon,
            )
            row["is_fraud"] = True
            row["fraud_type"] = FRAUD_TAKEOVER
            rows.append(row)
    return rows


def _device_location_row(rng, idx):
    """Fraud 6: suspicious device/location change only — new device and/or an
    unfamiliar city (often an "impossible" distance from home), amount only
    mildly unusual so the signal is the context, not the price."""
    payer = rng.choice(idx.payers)
    merchant = idx.pick_merchant(rng)
    beneficiary_id = idx.beneficiary_of(rng, merchant["merchant_id"])
    if rng.random() < 0.5:
        device_id = idx.foreign_device(rng, payer["payer_id"])
    else:
        device_id = idx.payer_device(rng, payer["payer_id"], prefer_second=True)
    city = rng.choice([c for c in CITY_NAMES if c != payer["home_city"]])
    lat, lon = _city_coords(rng, city)
    row = _base_row(
        idx,
        payer,
        merchant,
        beneficiary_id,
        _amount_with_multiplier(
            rng, merchant["category"], payer, rng.uniform(1, 3)
        ),
        _random_timestamp(rng, night_bias=True),
        device_id,
        city,
        lat,
        lon,
    )
    row["is_fraud"] = True
    row["fraud_type"] = FRAUD_DEVICE_LOCATION
    return row


# --- Account balances ---------------------------------------------------------------


def _assign_balances(rng, rows, payers):
    """Fill `payer_balance_dzd`: the payer's balance just *before* each payment.

    Walks the rows in time order. Each payer opens with a balance scaled to
    their spending level, receives income on the 25th of every month, and loses
    the amount of every payment (fraudulent ones too: the money leaves the
    account). If a payment is larger than the balance, the payer is assumed to
    have topped up first, so the balance is never below the amount. Uses its
    own random stream so no other column of the dataset changes.
    """
    # Income is sized to each payer's own ordinary spending, so balances stay
    # realistic: they rise towards payday and fall as the month goes on.
    spent = {}
    for row in rows:
        if not row["is_fraud"]:
            spent[row["payer_id"]] = spent.get(row["payer_id"], 0) + row["amount_dzd"]
    monthly = {
        p["payer_id"]: max(5_000, spent.get(p["payer_id"], 0) / NUM_DAYS * 30)
        for p in payers
    }
    balance, last_seen = {}, {}
    for row in rows:
        payer, today = row["payer_id"], row["timestamp"].date()
        if payer not in balance:
            balance[payer] = rng.lognormvariate(
                math.log(monthly[payer] * OPENING_MONTHS_OF_SPEND), 0.4
            )
            last_seen[payer] = today
        # Income for every payday in (last payment, today].
        for day in range((today - last_seen[payer]).days):
            if (last_seen[payer] + timedelta(days=day + 1)).day == PAYDAY:
                balance[payer] += rng.lognormvariate(
                    math.log(monthly[payer] * INCOME_VS_SPEND), 0.15
                )
        last_seen[payer] = today
        if row["fraud_type"] in DRAIN_TYPES and rng.random() < DRAIN_SHARE:
            # The victim's account was low, so this payment takes most of it.
            low = row["amount_dzd"] / rng.uniform(*DRAIN_FRACTION)
            balance[payer] = min(balance[payer], low)
        if balance[payer] < row["amount_dzd"]:
            balance[payer] = row["amount_dzd"] * rng.uniform(1.1, 3.0)  # topped up
        row["payer_balance_dzd"] = int(balance[payer])
        balance[payer] -= row["amount_dzd"]


# --- Dataset assembly -------------------------------------------------------------


def generate_dataset(registry, seed=DEFAULT_SEED, target_transactions=TARGET_TRANSACTIONS,
                     fraud_rate=FRAUD_RATE):
    """Return the full list of transaction dicts for `registry`.

    Exactly `target_transactions` rows: legitimate rows plus fraud rows on
    target (FRAUD_RATE), then the symmetric label-noise swap. Rows are sorted
    by timestamp and given ids TXN-YYYYMMDD-NNNNNN.
    """
    rng = random.Random(seed + 1)  # separate stream from registry generation
    idx = _Indexes(registry)

    fraud_target = int(round(target_transactions * fraud_rate))
    legit_target = target_transactions - fraud_target

    rows = [_legit_row(rng, idx) for _ in range(legit_target)]

    # Fraud rows per scenario (adjusted so they sum exactly to fraud_target).
    counts = {
        fraud_type: int(round(fraud_target * share))
        for fraud_type, share in FRAUD_TYPE_SHARES.items()
    }
    counts[FRAUD_QR_REPLACEMENT] += fraud_target - sum(counts.values())

    rows.extend(_qr_replacement_row(rng, idx) for _ in range(counts[FRAUD_QR_REPLACEMENT]))
    rows.extend(_unusual_amount_row(rng, idx) for _ in range(counts[FRAUD_UNUSUAL_AMOUNT]))
    rows.extend(_burst_rows(rng, idx, counts[FRAUD_BURST]))
    mule_rows, _next = _mule_rows(rng, idx, counts[FRAUD_MULE], first_mule_number=1)
    rows.extend(mule_rows)
    rows.extend(_takeover_rows(rng, idx, counts[FRAUD_TAKEOVER]))
    rows.extend(
        _device_location_row(rng, idx) for _ in range(counts[FRAUD_DEVICE_LOCATION])
    )

    # Symmetric label noise: keeps the fraud rate exactly on target.
    n_noise = int(round(fraud_target * LABEL_NOISE_RATE))
    if n_noise:
        fraud_rows = [r for r in rows if r["is_fraud"]]
        legit_rows = [r for r in rows if not r["is_fraud"]]
        for row in rng.sample(fraud_rows, n_noise):
            row["is_fraud"] = False
            row["fraud_type"] = None  # "missed by analysts"
        for row in rng.sample(legit_rows, n_noise):
            row["is_fraud"] = True
            row["fraud_type"] = "unclassified"

    # Sort chronologically and assign ids (TXN-YYYYMMDD-000001 per day).
    rows.sort(key=lambda r: r["timestamp"])
    _assign_balances(random.Random(seed + 2), rows, registry["payers"])
    per_day_counter = {}
    for row in rows:
        day_key = row["timestamp"].strftime("%Y%m%d")
        per_day_counter[day_key] = per_day_counter.get(day_key, 0) + 1
        row["transaction_id"] = f"TXN-{day_key}-{per_day_counter[day_key]:06d}"
    return rows


def write_transactions_csv(rows, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "transactions.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=TRANSACTION_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "timestamp": row["timestamp"].isoformat(timespec="seconds"),
                    "is_fraud": 1 if row["is_fraud"] else 0,
                    "fraud_type": row["fraud_type"] or "",
                }
            )


def print_stats(rows):
    fraud_rows = [r for r in rows if r["is_fraud"]]
    per_type = Counter(r["fraud_type"] for r in fraud_rows)
    print(f"Transactions : {len(rows):,}")
    print(f"Fraud rows   : {len(fraud_rows):,} ({len(fraud_rows) / len(rows):.2%})")
    for fraud_type, count in sorted(per_type.items()):
        print(f"  {fraud_type:<28} {count:,}")
    print(f"Period       : {rows[0]['timestamp']} .. {rows[-1]['timestamp']}")
    print(f"Amount range : {min(r['amount_dzd'] for r in rows):,} .. "
          f"{max(r['amount_dzd'] for r in rows):,} DZD")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--transactions", type=int, default=TARGET_TRANSACTIONS,
        help="how many transaction rows to generate (default 60000)",
    )
    parser.add_argument(
        "--fraud-rate", type=float, default=FRAUD_RATE,
        help="share of fraud rows (default 0.028; 0.5 gives a balanced file)",
    )
    parser.add_argument(
        "--out-dir",
        default=str(Path(__file__).resolve().parent.parent / "dataset"),
        help="where to write CSV files (default: backend/dataset)",
    )
    args = parser.parse_args(argv)

    registry = generate_registry(seed=args.seed)
    write_registry_csvs(registry, args.out_dir)
    rows = generate_dataset(
        registry, seed=args.seed, target_transactions=args.transactions,
        fraud_rate=args.fraud_rate,
    )
    write_transactions_csv(rows, args.out_dir)

    print(f"Wrote registry + {len(rows):,} transactions to {args.out_dir} (seed={args.seed})")
    print_stats(rows)
    print("All data is synthetic demo data.")


if __name__ == "__main__":
    main()
