"""Slows down password guessing.

A failed sign-in is counted per (username, IP address) pair for WINDOW_SECONDS.
After MAX_FAILURES, that pair is refused until the window ends. Locking the pair,
not the username alone, means an attacker cannot lock a real user out from elsewhere.

The counter lives in Django's cache. The default cache is per process, so production
should set REDIS_URL, which switches the cache to Redis and shares the counter between workers.
"""

from django.core.cache import cache

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


def _key(username, ip):
    return f"login-failures:{username.strip().lower()}:{ip}"


def is_locked(username, ip):
    return (cache.get(_key(username, ip)) or 0) >= MAX_FAILURES


def record_failure(username, ip):
    key = _key(username, ip)
    # add() starts the window on the first failure; incr() keeps that expiry.
    if not cache.add(key, 1, WINDOW_SECONDS):
        try:
            cache.incr(key)
        except ValueError:  # the entry expired between add() and incr()
            cache.set(key, 1, WINDOW_SECONDS)


def reset(username, ip):
    cache.delete(_key(username, ip))
