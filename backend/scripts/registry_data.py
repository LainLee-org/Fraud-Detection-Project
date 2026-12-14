"""Generate the fictional merchant registry, payers and devices.

Everything here is synthetic demo data: invented Algerian names, cities with
approximate centre coordinates, and synthetic beneficiary identifiers such as
"SYN-ALG-0042-01". No real RIB/CCP numbers and no real people are used.

The output is a plain dict of lists of dicts so it can be written to CSV
(`generate_data.py`), loaded into SQLite (`seed_db.py`), or checked directly
by tests. Generation uses one seeded RNG, so the same seed always produces
exactly the same registry.

Run `python scripts/generate_data.py` to (re)write the CSV files.
"""
import csv
import hashlib
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

# --- Fixed demo constants -------------------------------------------------

DEFAULT_SEED = 42

# Merchant count per category (sums to 60 merchants).
CATEGORY_COUNTS = {
    "bakery": 10,
    "pharmacy": 8,
    "grocery": 12,
    "restaurant": 9,
    "fuel_station": 5,
    "telecom_topup": 6,
    "clothing": 6,
    "electronics": 4,
}

NUM_PAYERS = 300

# (city, latitude, longitude, selection weight) — approximate city centres,
# Algiers/Oran/Constantine weighted higher as in real payment volumes.
CITIES = [
    ("Algiers", 36.7538, 3.0588, 22),
    ("Oran", 35.6969, -0.6331, 12),
    ("Constantine", 36.3650, 6.6147, 12),
    ("Annaba", 36.9000, 7.6500, 9),
    ("Sétif", 36.1890, 5.4130, 9),
    ("Batna", 35.5550, 6.1740, 7),
    ("Blida", 36.4700, 3.0900, 8),
    ("Tlemcen", 34.8780, -1.3150, 7),
    ("Béjaïa", 36.7500, 5.0840, 7),
    ("Ouargla", 31.9500, 5.3250, 7),
]
CITY_NAMES = [c[0] for c in CITIES]

# The transaction history window. Registry accounts/beneficiaries all exist
# before this window starts, so the registry is static during the dataset.
START_DATE = date(2026, 10, 15)

FIRST_NAMES = [
    "Mohamed", "Fatima", "Yasmine", "Amine", "Sara", "Karim", "Lina",
    "Sofiane", "Meriem", "Walid", "Aicha", "Rachid", "Nadia", "Bilal",
    "Khadija", "Omar", "Salma", "Hicham", "Amina", "Ryad", "Wassila",
    "Mourad", "Samia", "Anis", "Lydia", "Hakim", "Rania", "Nabil",
    "Zahra", "Sofia",
]
LAST_NAMES = [
    "Benali", "Haddad", "Mansouri", "Cherif", "Benmoussa", "Khelifi",
    "Rahmani", "Saadi", "Belkacem", "Meziane", "Boudiaf", "Zerrouki",
    "Amrani", "Bouaziz", "Kaci", "Merabet", "Taleb", "Guendouz",
    "Bensalem", "Rachedi", "Mokrani", "Larbi", "Nezai", "Boulahia",
    "Ferhat", "Chabane", "Ould Ahmed", "Hammoudi", "Belhadj", "Messaoudi",
]

# Shop-name building blocks per category. Names are made unique by tracking
# the ones already used and adding the city when needed.
SHOP_NAME_PATTERNS = {
    "bakery": "Boulangerie {name}",
    "pharmacy": "Pharmacie {name}",
    "grocery": "Supérette {name}",
    "restaurant": "Restaurant {name}",
    "fuel_station": "Station Atlas {city}",
    "telecom_topup": "Kiosque Mobile {city}",
    "clothing": "Mode {name}",
    "electronics": "Électro {name}",
}

BLACKLIST_REASONS = [
    "Beneficiary promoted through fake QR stickers at market stalls",
    "Reported mule destination receiving transfers from many strangers",
    "Account linked to QR-replacement posts on social media",
    "Destination flagged by shopkeepers after a beneficiary-swap attempt",
]

# CSV column order for each registry file (mirrors the DB tables).
MERCHANT_FIELDS = [
    "merchant_id", "name", "city", "category", "verification_status", "hmac_key",
]
BENEFICIARY_FIELDS = ["beneficiary_id", "merchant_id", "status", "active_from"]
PAYER_FIELDS = [
    "payer_id", "name", "home_city", "latitude", "longitude",
    "account_created_at", "status",
]
DEVICE_FIELDS = [
    "device_id", "payer_id", "device_type", "label", "first_seen_at",
]
BLACKLIST_FIELDS = ["beneficiary_id", "reason", "status", "flagged_at"]


def _pick_city(rng):
    """Pick a city using the fixed weights above."""
    weights = [c[3] for c in CITIES]
    return rng.choices(CITIES, weights=weights)[0]


def _unique_shop_name(rng, category, city, used_names):
    """Build a fictional shop name that has not been used yet."""
    pattern = SHOP_NAME_PATTERNS[category]
    for _ in range(20):
        family = rng.choice(LAST_NAMES)
        name = pattern.format(name=family, city=city)
        if name not in used_names:
            used_names.add(name)
            return name
    # Fall back to name + city, then name + a number, so names stay unique.
    name = pattern.format(name=rng.choice(LAST_NAMES), city=city) + f" ({city})"
    suffix = 2
    while name in used_names:
        name = pattern.format(name=rng.choice(LAST_NAMES), city=city) + f" {suffix}"
        suffix += 1
    used_names.add(name)
    return name


def generate_registry(seed=DEFAULT_SEED):
    """Return the seeded merchant registry as lists of dicts.

    Keys: "merchants", "beneficiaries", "payers", "devices", "blacklisted".
    Payer dicts also carry a private `"_spend_factor"` (how much that payer
    typically spends vs. the category average). It is only used by the
    transaction generator — it is not written to CSV and not a DB column.
    """
    rng = random.Random(seed)
    used_shop_names = set()
    merchants = []
    beneficiaries = []

    # --- Merchants (60) ----------------------------------------------------
    categories = []
    for category, count in CATEGORY_COUNTS.items():
        categories.extend([category] * count)
    rng.shuffle(categories)

    for index, category in enumerate(categories, start=1):
        merchant_id = f"M{index:04d}"
        city_name, _, _, _ = _pick_city(rng)
        merchants.append(
            {
                "merchant_id": merchant_id,
                "name": _unique_shop_name(rng, category, city_name, used_shop_names),
                "city": city_name,
                "category": category,
                "verification_status": "verified",
                # Deterministic demo key (Phase 3 signs QR payloads with it).
                # Demo data only — never use this scheme with real secrets.
                "hmac_key": "demo-hmac-"
                + hashlib.sha256(f"{seed}:{merchant_id}".encode()).hexdigest()[:32],
            }
        )

    # A few merchants are still "pending" verification in the demo registry.
    for merchant in rng.sample(merchants, 3):
        merchant["verification_status"] = "pending"

    # --- Beneficiaries (1-2 active per merchant, a few old inactive ones) --
    for merchant in merchants:
        number = int(merchant["merchant_id"][1:])
        # Every merchant has one primary beneficiary.
        beneficiaries.append(
            {
                "beneficiary_id": f"SYN-ALG-{number:04d}-01",
                "merchant_id": merchant["merchant_id"],
                "status": "active",
                "active_from": START_DATE - timedelta(days=rng.randint(300, 900)),
            }
        )
        # About a third of merchants also accept payments to a second account.
        if rng.random() < 0.35:
            beneficiaries.append(
                {
                    "beneficiary_id": f"SYN-ALG-{number:04d}-02",
                    "merchant_id": merchant["merchant_id"],
                    "status": "active",
                    "active_from": START_DATE - timedelta(days=rng.randint(60, 300)),
                }
            )
    # A few merchants changed bank account: their "-00" account is inactive.
    for merchant in rng.sample(merchants, 6):
        number = int(merchant["merchant_id"][1:])
        beneficiaries.append(
            {
                "beneficiary_id": f"SYN-ALG-{number:04d}-00",
                "merchant_id": merchant["merchant_id"],
                "status": "inactive",
                "active_from": START_DATE - timedelta(days=rng.randint(900, 1400)),
            }
        )

    # --- Blacklisted attacker destinations (synthetic, SYN-ALG-9xxx) -------
    blacklisted = []
    for i in range(1, 13):
        blacklisted.append(
            {
                "beneficiary_id": f"SYN-ALG-{9000 + i}-01",
                "reason": rng.choice(BLACKLIST_REASONS),
                "status": "blacklisted",
                "flagged_at": START_DATE - timedelta(days=rng.randint(10, 60)),
            }
        )

    # --- Payers (300) --------------------------------------------------------
    # Unique fictional names: shuffle every first/last combination, take 300.
    name_combos = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
    rng.shuffle(name_combos)

    payers = []
    for index in range(1, NUM_PAYERS + 1):
        first, last = name_combos[index - 1]
        city_name, lat, lon, _ = _pick_city(rng)
        created = START_DATE - timedelta(days=rng.randint(30, 900))
        payers.append(
            {
                "payer_id": f"P{index:04d}",
                "name": f"{first} {last}",
                "home_city": city_name,
                "latitude": round(lat + rng.uniform(-0.03, 0.03), 4),
                "longitude": round(lon + rng.uniform(-0.03, 0.03), 4),
                "account_created_at": created,
                "status": "active",
                # Private generator parameter (see docstring), not exported.
                "_spend_factor": round(rng.uniform(0.6, 1.8), 3),
            }
        )

    # --- Devices (1 per payer, ~30% have a second device) -------------------
    devices = []
    device_counter = 0
    for payer in payers:
        n_devices = 2 if rng.random() < 0.30 else 1
        for device_index in range(n_devices):
            device_counter += 1
            first_seen = datetime.combine(
                payer["account_created_at"] + timedelta(days=rng.randint(0, 60)),
                time(9, 0),
            )
            devices.append(
                {
                    "device_id": f"D-{device_counter:04d}",
                    "payer_id": payer["payer_id"],
                    "device_type": rng.choices(
                        ["android_phone", "iphone", "web_browser"],
                        weights=[65, 25, 10],
                    )[0],
                    "label": "Main phone" if device_index == 0 else "Second phone",
                    "first_seen_at": first_seen,
                }
            )

    return {
        "merchants": merchants,
        "beneficiaries": beneficiaries,
        "payers": payers,
        "devices": devices,
        "blacklisted": blacklisted,
    }


def _csv_value(value):
    """Convert dates/datetimes/None to CSV-friendly values."""
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def write_registry_csvs(registry, out_dir):
    """Write merchants/beneficiaries/payers/devices/blacklist CSV files."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "merchants.csv": (MERCHANT_FIELDS, registry["merchants"]),
        "beneficiaries.csv": (BENEFICIARY_FIELDS, registry["beneficiaries"]),
        "payers.csv": (PAYER_FIELDS, registry["payers"]),
        "devices.csv": (DEVICE_FIELDS, registry["devices"]),
        "blacklisted_destinations.csv": (BLACKLIST_FIELDS, registry["blacklisted"]),
    }
    for filename, (fields, rows) in files.items():
        with open(out_dir / filename, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({f: _csv_value(row.get(f)) for f in fields})
