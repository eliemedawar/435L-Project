"""Cache correctness, bounds and access control. Developed by: Marc Bteich."""
import pytest
from services.assets.cache import AssetCache


# Developed by: Marc Bteich
def test_expiry_copy_and_capacity():
    clock = [0.0]
    cache = AssetCache(ttl=2, capacity=1, clock=lambda: clock[0])
    value = cache.get(1, lambda: {'name': 'A'})
    value['name'] = 'poison'
    assert cache.get(1, lambda: None) == {'name': 'A'}
    clock[0] = 2.0
    assert cache.get(1, lambda: {'name': 'B'}) == {'name': 'B'}
    cache.get(2, lambda: {})
    assert cache.stats()['evictions'] == 1
    assert list(cache.entries) == [2]


# Developed by: Marc Bteich
def test_errors_not_cached_and_disable():
    cache = AssetCache(ttl=0)
    for _ in range(2):
        with pytest.raises(ValueError):
            cache.get(1, lambda: int('bad'))
    assert cache.stats()['misses'] == 2
    cache.get(2, lambda: {})
    assert cache.stats()['entries'] == 0
    with pytest.raises(ValueError):
        AssetCache(ttl=-1)


# Developed by: Marc Bteich
def test_hit_update_delete_and_auth(client, headers):
    assert client.get('/assets/1', headers=headers).json['data']['asset_name'] == 'Fixture'
    client.get('/assets/1', headers=headers)
    counters = client.get('/assets/cache/stats', headers=headers).json['data']
    assert (counters['hits'], counters['misses']) == (1, 1)
    assert client.get('/assets/1').status_code == 401  # warm cache cannot bypass authentication
    assert client.put('/assets/1', headers=headers, json={'asset_name': 'Updated'}).status_code == 200
    assert client.get('/assets/1', headers=headers).json['data']['asset_name'] == 'Updated'
    assert client.delete('/assets/1', headers=headers).status_code == 200
    assert client.get('/assets/1', headers=headers).status_code == 404
    assert client.get('/assets/1', headers=headers).status_code == 404


# Developed by: Marc Bteich
def test_cache_is_per_application(app, tmp_path, recorder):
    from services.assets.cache import asset_cache
    from common.testing import make_test_app
    from services.assets.routes import assets_bp
    first = asset_cache()
    first.get(99, lambda: {})
    other = tmp_path/'other'
    other.mkdir()
    second = make_test_app('assets', assets_bp, tmp_path=other)
    with second.app_context():
        assert asset_cache().stats()['entries'] == 0
        from common.db import db
        db.session.remove()
        db.engine.dispose()
