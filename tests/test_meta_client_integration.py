"""
Integration tests for the MetaTFT client. These hit the live MetaTFT API and only check that
every query came back with data: no failed requests, error responses or empty JSON.

Run with:
    uv run pytest -m integration

WRITTEN BY CLAUDE
"""
import json
from pathlib import Path

import pytest

from tft.client import meta

pytestmark = pytest.mark.integration

# APIs the client queries. COMP_STATS is declared but never fetched by the client.
QUERIED_APIS: list[meta.MetaTFTApis] = [
    meta.MetaTFTApis.COMPS_DATA,
    meta.MetaTFTApis.SET_DATA,
    meta.MetaTFTApis.CHAMP_ITEMS,
    meta.MetaTFTApis.COMP_DETAILS,
]

# APIs whose cached value is a dict of one response per champion or comp.
PER_ENTRY_APIS: list[meta.MetaTFTApis] = [
    meta.MetaTFTApis.CHAMP_ITEMS,
    meta.MetaTFTApis.COMP_DETAILS,
]


def _assert_has_data(name: str, data: object) -> None:
    """
    Fails if `data` is empty or is an error response from MetaTFT.
    WRITTEN BY CLAUDE
    """
    assert data, f'{name} is empty'
    if isinstance(data, dict):
        assert 'error' not in data, f'{name} is an error response: {data["error"]}'


@pytest.fixture(scope='module')
def cache_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """
    Fresh temp directory the client caches data and writes alias files into.
    WRITTEN BY CLAUDE
    """
    return tmp_path_factory.mktemp('metatft_cache')


@pytest.fixture(scope='module')
def cached_json(cache_dir: Path) -> dict:
    """
    Runs every client query against `cache_dir` and returns the disk cache it wrote.
    WRITTEN BY CLAUDE
    """
    directory = cache_dir
    meta.create_client(meta.MetaTFTClientType.ONLINE_AND_OFFLINE, cache_dir=directory)
    # Start cold so nothing cached in memory by earlier code masks a failed request.
    meta.invalidate_cache()
    meta.get_comp_data()
    meta.get_set_data()
    meta.get_champ_item_data()
    meta.get_comp_details()

    path: Path = directory / meta.CACHE_FILE_NAME
    assert path.exists(), f'Client did not write a cache file to {path}'
    with open(path, 'r') as f:
        data = json.load(f)
    # Leave no in-memory state behind for other tests.
    meta.invalidate_cache()
    return data


@pytest.mark.parametrize('api', QUERIED_APIS, ids=lambda api: api.value)
def test_api_returned_data(cached_json: dict, api: meta.MetaTFTApis) -> None:
    """
    Each queried API should have non-empty, non-error data in the cache.
    WRITTEN BY CLAUDE
    """
    _assert_has_data(api.value, cached_json.get(api.value))


@pytest.mark.parametrize('api', PER_ENTRY_APIS, ids=lambda api: api.value)
def test_every_entry_returned_data(cached_json: dict, api: meta.MetaTFTApis) -> None:
    """
    Every per-champion and per-comp request should have returned non-empty, non-error data.
    WRITTEN BY CLAUDE
    """
    entries = cached_json.get(api.value) or {}
    failures = []
    for key, data in entries.items():
        try:
            _assert_has_data(f'{api.value}[{key}]', data)
        except AssertionError as e:
            failures.append(str(e))
    assert not failures, f'{len(failures)}/{len(entries)} requests failed:\n' + '\n'.join(failures)


@pytest.mark.parametrize('alias_type', list(meta.ALIAS_FILE_NAMES))
def test_alias_file_has_data(cache_dir: Path, cached_json: dict, alias_type: str) -> None:
    """
    The client should have generated a non-empty alias file in the cache folder on start up.
    WRITTEN BY CLAUDE
    """
    path = cache_dir / meta.ALIAS_FILE_NAMES[alias_type]
    assert path.exists(), f'{path} was not generated'
    rows = [row for row in path.read_text().splitlines() if row.strip()]
    assert rows, f'{path} is empty'
    empty_rows = [row for row in rows if len([a for a in row.split(',')[1:] if a]) == 0]
    assert not empty_rows, f'{path} has rows with no aliases: {empty_rows}'
