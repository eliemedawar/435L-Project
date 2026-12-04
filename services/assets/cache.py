"""Bounded per-process TTL cache of public asset snapshots. Developed by: Marc Bteich.

Authorization remains in routes. Never caches ORM objects, tokens, failures or owner verification.
Local mutations invalidate immediately; writes by other processes are visible after TTL expiry.
"""
from collections import OrderedDict
from copy import deepcopy
import os
from threading import RLock
from time import monotonic
from flask import current_app


class AssetCache:
    # Developed by: Marc Bteich
    def __init__(self, ttl=2.0, capacity=256, clock=monotonic):
        if not 0 <= ttl <= 60 or not 1 <= capacity <= 10000:
            raise ValueError('Cache TTL must be 0..60 seconds and capacity 1..10000')
        self.ttl, self.capacity, self.clock = ttl, capacity, clock
        self.entries = OrderedDict()
        self.lock = RLock()
        self.hits = self.misses = self.invalidations = self.evictions = 0

    # Developed by: Marc Bteich
    def get(self, key, loader):
        with self.lock:
            now = self.clock()
            if key in self.entries:
                expires, value = self.entries.pop(key)
                if expires > now:
                    self.entries[key] = (expires, value)
                    self.hits += 1
                    return deepcopy(value)
            self.misses += 1
            value = loader()  # Exceptions are never cached. Lock prevents stale fill after invalidation.
            if self.ttl > 0:
                self.entries[key] = (self.clock()+self.ttl, deepcopy(value))
                if len(self.entries) > self.capacity:
                    self.entries.popitem(last=False)
                    self.evictions += 1
            return deepcopy(value)

    # Developed by: Marc Bteich
    def invalidate(self):
        with self.lock:
            self.entries.clear()
            self.invalidations += 1

    # Developed by: Marc Bteich
    def stats(self):
        with self.lock:
            return dict(hits=self.hits, misses=self.misses, invalidations=self.invalidations,
                        evictions=self.evictions, entries=len(self.entries), ttl_seconds=self.ttl,
                        capacity=self.capacity, scope='one process; other-process writes bounded by TTL')


# Developed by: Marc Bteich
def asset_cache():
    cache = current_app.extensions.get('marc_asset_cache')
    if cache is None:
        cache = AssetCache(ttl=float(current_app.config.get('ASSET_CACHE_TTL', os.getenv('ASSET_CACHE_TTL', '2'))))
        cache = current_app.extensions.setdefault('marc_asset_cache', cache)
    return cache
