"""Basic protection for the API: request limits, a lockout for guessed phone endings, headers.

Limits are kept in memory, per server process. That is enough for one demo server. A real
deployment would keep them in a shared store (for example Redis) and in the gateway.
"""
import time
from collections import defaultdict, deque
from threading import Lock

from flask import jsonify, request

# The reason text the transfer rules give for a wrong phone ending.
WRONG_PHONE = "The phone number ending does not match the account holder."

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    # The API only returns JSON, so nothing on it may load scripts, styles or frames.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


class Window:
    """Counts events per key inside a sliding time window."""

    def __init__(self, limit, seconds):
        self.limit, self.seconds = limit, seconds
        self._events = defaultdict(deque)
        self._lock = Lock()

    def _trim(self, key, now):
        events = self._events[key]
        while events and events[0] <= now - self.seconds:
            events.popleft()
        return events

    def wait(self, key):
        """Seconds until one more event is allowed, or 0 when it is allowed now."""
        now = time.monotonic()
        with self._lock:
            events = self._trim(key, now)
            if len(events) < self.limit:
                return 0
            return int(events[0] + self.seconds - now) + 1

    def add(self, key):
        now = time.monotonic()
        with self._lock:
            self._trim(key, now).append(now)

    def take(self, key):
        """Count an event if allowed. Returns the seconds to wait, or 0 when counted."""
        now = time.monotonic()
        with self._lock:
            events = self._trim(key, now)
            if len(events) >= self.limit:
                return int(events[0] + self.seconds - now) + 1
            events.append(now)
            return 0


def too_many(seconds, message):
    response = jsonify(error="too_many_requests", message=message)
    response.status_code = 429
    response.headers["Retry-After"] = str(seconds)
    return response


class Guard:
    """Holds the limits for one app."""

    def __init__(self, config):
        self.reads = Window(config["RATE_LIMIT_PER_MINUTE"], 60)
        self.writes = Window(config["RATE_LIMIT_WRITES_PER_MINUTE"], 60)
        self.ai = Window(config["MAX_AI_ANSWERS_PER_CASE"], 600)
        self.phone = Window(config["MAX_WRONG_PHONE_ENDINGS"], config["PHONE_LOCKOUT_SECONDS"])

    @staticmethod
    def client():
        # Not X-Forwarded-For: any client can write that header.
        return request.remote_addr or "unknown"

    def check_request(self):
        """Run before every API call."""
        if not request.path.startswith("/api/") or request.path == "/api/health":
            return None
        who = self.client()
        wait = self.reads.take(who)
        if wait:
            return too_many(wait, f"Too many requests. Try again in {wait} seconds.")
        if request.method == "POST":
            wait = self.writes.take(who)
            if wait:
                return too_many(wait, f"Too many payments or checks. Try again in {wait} seconds.")
        return None

    def phone_key(self, data):
        """Who is guessing which account, when the request carries a phone ending."""
        if isinstance(data, dict) and data.get("recipient_phone_end") and isinstance(data.get("beneficiary_id"), str):
            return (self.client(), data["beneficiary_id"].strip())
        return None

    def check_phone(self, data):
        """Refuse more guesses for an account after too many wrong ones."""
        key = self.phone_key(data)
        wait = self.phone.wait(key) if key else 0
        if wait:
            minutes = max(1, round(wait / 60))
            return too_many(wait, f"Too many wrong phone endings for this account. Try again in {minutes} minutes.")
        return None

    def record_phone(self, data, reasons):
        key = self.phone_key(data)
        if key and WRONG_PHONE in reasons:
            self.phone.add(key)


def add_headers(response):
    for name, value in HEADERS.items():
        response.headers.setdefault(name, value)
    return response
