"""Behaviour features, computed only from payments made *before* the current one.

Training and live checks both use `FeatureBuilder`, so they cannot drift apart.
Call `compute(tx)` first and `add(tx)` afterwards, in time order. Labels
(`is_fraud`, `fraud_type`) are never read here.
"""
import math
from bisect import insort
from collections import defaultdict, deque
from datetime import timedelta

FEATURE_NAMES = [
    "log_amount",
    "log_amount_ratio",
    "payer_count_10min",
    "payer_count_1h",
    "new_device",
    "away_from_home",
    "is_night",
    "first_time_beneficiary",
    "beneficiary_payers_1h",
    "account_age_days",
]

_HOUR = timedelta(hours=1)
_TEN_MINUTES = timedelta(minutes=10)
_NEW_DEVICE_WINDOW = timedelta(hours=24)


def _median(ordered):
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


class FeatureBuilder:
    def __init__(self, home_cities):
        self.home_cities = home_cities  # payer_id -> city
        self._category_amounts = defaultdict(list)  # sorted
        self._payer_ratios = defaultdict(list)  # sorted amount / category median
        self._payer_times = defaultdict(deque)
        self._devices = defaultdict(dict)  # payer -> {device: first seen}
        self._beneficiaries = defaultdict(set)
        self._beneficiary_recent = defaultdict(deque)  # (time, payer)

    def usual_amount(self, payer_id, category, fallback):
        """What this payer would normally spend in this category."""
        amounts = self._category_amounts.get(category)
        if not amounts:
            return fallback
        ratios = self._payer_ratios.get(payer_id, [])
        factor = _median(ratios) if len(ratios) >= 3 else 1.0
        return _median(amounts) * factor

    def compute(self, tx):
        payer, now = tx["payer_id"], tx["timestamp"]
        amount = tx["amount_dzd"]
        times = self._payer_times.get(payer, ())
        devices = self._devices.get(payer, {})
        first_seen = devices.get(tx["device_id"], now)
        usual = self.usual_amount(payer, tx["merchant_category"], amount)

        recent_payers = {
            other
            for when, other in self._beneficiary_recent.get(tx["beneficiary_id"], ())
            if now - when <= _HOUR
        }
        recent_payers.add(payer)

        # A payer with no history has no "usual" device yet.
        has_history = bool(devices) and min(devices.values()) < first_seen

        return {
            "log_amount": math.log(amount),
            "log_amount_ratio": math.log(amount / usual),
            "payer_count_10min": sum(1 for t in times if now - t <= _TEN_MINUTES),
            "payer_count_1h": sum(1 for t in times if now - t <= _HOUR),
            "new_device": int(has_history and now - first_seen < _NEW_DEVICE_WINDOW),
            "away_from_home": int(tx["city"] != self.home_cities.get(payer, tx["city"])),
            "is_night": int(now.hour >= 22 or now.hour < 5),
            "first_time_beneficiary": int(
                tx["beneficiary_id"] not in self._beneficiaries.get(payer, ())
            ),
            "beneficiary_payers_1h": len(recent_payers),
            "account_age_days": tx["payer_account_age_days"],
        }

    def add(self, tx):
        payer, now = tx["payer_id"], tx["timestamp"]
        amounts = self._category_amounts[tx["merchant_category"]]
        if amounts:
            insort(self._payer_ratios[payer], tx["amount_dzd"] / _median(amounts))
        insort(amounts, tx["amount_dzd"])

        times = self._payer_times[payer]
        times.append(now)
        while now - times[0] > _HOUR:
            times.popleft()

        self._devices[payer].setdefault(tx["device_id"], now)
        self._beneficiaries[payer].add(tx["beneficiary_id"])

        recent = self._beneficiary_recent[tx["beneficiary_id"]]
        recent.append((now, payer))
        while now - recent[0][0] > _HOUR:
            recent.popleft()
