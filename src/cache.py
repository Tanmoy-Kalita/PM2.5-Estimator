"""Small process-local TTL cache for upstream data requests."""

from functools import lru_cache, wraps
from time import monotonic


def ttl_cache(*, ttl: int, maxsize: int):
    def decorate(function):
        @lru_cache(maxsize=maxsize)
        def cached(bucket, args):
            return function(*args)

        @wraps(function)
        def wrapper(*args):
            return cached(int(monotonic() // ttl), args)

        return wrapper

    return decorate
