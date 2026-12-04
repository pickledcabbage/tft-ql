
from enum import Enum
import json
from pathlib import Path
import attrs
import requests
import tft.ql.expr as ql
import multiprocessing
import re


class Rank(Enum):
    """
    Ranked tiers supported by MetaTFT's stat APIs.
    WRITTEN BY CLAUDE
    """
    IRON = 'IRON'
    BRONZE = 'BRONZE'
    SILVER = 'SILVER'
    GOLD = 'GOLD'
    PLATINUM = 'PLATINUM'
    EMERALD = 'EMERALD'
    DIAMOND = 'DIAMOND'
    MASTER = 'MASTER'
    GRANDMASTER = 'GRANDMASTER'
    CHALLENGER = 'CHALLENGER'
    RANKUNKNOWN = 'RANKUNKNOWN'


# Ranks used for stat queries when none are given to the client.
DEFAULT_RANKS: tuple[Rank, ...] = (
    Rank.PLATINUM,
    Rank.EMERALD,
    Rank.DIAMOND,
    Rank.MASTER,
    Rank.CHALLENGER,
)


# Number of days of games used for stat queries when none is given to the client.
DEFAULT_DAYS: int = 3
# Patch used for stat queries when none is given to the client. 'current' is the latest patch.
DEFAULT_PATCH: str = 'current'


@attrs.frozen
class MetaTFTMetadata:
    """
    Current set, queue and cluster IDs, as reported by the parameterless comps_data API.
    WRITTEN BY CLAUDE
    """
    tft_set: str
    queue_id: int
    cluster_id: int


class MetaTFTApis(Enum):
    COMPS_DATA = 'comps_data'
    COMP_STATS = 'comp_stats'
    COMP_DETAILS = 'comp_details'
    SET_DATA = 'set_data'
    CHAMP_ITEMS = 'champ_items'

class MetaTFTClientType(Enum):
    # Will not use the memory cache or the disk cache.
    NO_CACHE = 'no_cache' # Not support yet.
    # Will cache the data in memory but not the disk.
    ONLINE_ONLY = 'online'
    # Will only read data from disk.
    OFFLINE_ONLY = 'offline'
    # Will cache the data in memory and also propagate it to disk.
    ONLINE_AND_OFFLINE = 'online_and_offline'

URLS = {
    MetaTFTApis.COMPS_DATA: "https://api-hc.metatft.com/tft-comps-api/comps_data",
    # Formatted with the current set from MetaTFTMetadata.
    MetaTFTApis.SET_DATA: "https://data.metatft.com/lookups/{tft_set}_latest_en_us.json",
    MetaTFTApis.CHAMP_ITEMS: "https://api-hc.metatft.com/tft-stat-api/unit_detail",
    MetaTFTApis.COMP_DETAILS: "https://api-hc.metatft.com/tft-comps-api/comp_details"
}

# Default folder to cache data on disk, and the file name used inside it.
DEFAULT_CACHE_DIR = '/tmp/tft_data'
CACHE_FILE_NAME = 'metatft_cache.json'

# Alias CSV files generated into the cache folder, keyed by alias type.
ALIAS_FILE_NAMES: dict[str, str] = {
    'champ': 'champ_aliases.csv',
    'item': 'item_aliases.csv',
    'trait': 'trait_aliases.csv',
}

# Singletons for caching data in memory.
CACHE = {}
CHAMP_CACHE = {}
COMP_CACHE = {}
CLIENT = None

@attrs.define
class MetaTFTClient:
    """
    A client for fetching data from metatft.com. It is heavily cached so that we don't constantly make
    expensive API requests. Here are the components:

    In-memory Cache: The is the `CACHE` global variable and the specific ones like `COMP_CACHE`. This
    stores the raw contents of requests made to the website in memory. ONLINE_ONLY and ONLINE_AND_OFFLINE
    make requests and store them in this cache. OFFLINE_ONLY reads a file and writes its contents into
    here and makes no API requests. NO_CACHE ignores this.

    Disk Cache: The file `CACHE_FILE_NAME` inside the `cache_dir` folder. This is loaded on start up by OFFLINE_ONLY, and written
    to if ONLINE_AND_OFFLINE is specified. 

    Alias Files: On start up the client generates champion, item and trait alias CSVs from the set
    data into `cache_dir` (see `generate_alias_files`).

    Set, queue and cluster IDs are not configured: they are read from the comps_data API (see
    `metadata`). Ranks, days and patch used for champion stats are passed in via `ranks`, `days`
    and `patch`.
    """

    client_type: MetaTFTClientType = attrs.field(
        default=MetaTFTClientType.ONLINE_AND_OFFLINE,
        validator=attrs.validators.instance_of(MetaTFTClientType),
    )
    ranks: tuple[Rank, ...] = attrs.field(default=DEFAULT_RANKS, converter=tuple)
    # Folder where the disk cache and alias files are read from and written to.
    cache_dir: Path = attrs.field(default=Path(DEFAULT_CACHE_DIR), converter=Path)
    # How many days of games, and which patch, champion stats are pulled from.
    days: int = attrs.field(default=DEFAULT_DAYS, validator=[attrs.validators.instance_of(int), attrs.validators.gt(0)])
    patch: str = attrs.field(default=DEFAULT_PATCH, validator=attrs.validators.instance_of(str))
    # Resolved lazily from comps_data and kept on the instance so it is pickled into pool workers.
    _metadata: MetaTFTMetadata | None = attrs.field(default=None, init=False)

    @property
    def cache_path(self) -> Path:
        """
        Returns the path of the disk cache file inside `cache_dir`.
        WRITTEN BY CLAUDE
        """
        return self.cache_dir / CACHE_FILE_NAME

    def alias_path(self, alias_type: str) -> Path:
        """
        Returns the path of the alias CSV for `alias_type` ('champ', 'item' or 'trait') inside `cache_dir`.
        WRITTEN BY CLAUDE
        """
        if alias_type not in ALIAS_FILE_NAMES:
            raise ValueError(f"Unknown alias type: {alias_type}")
        return self.cache_dir / ALIAS_FILE_NAMES[alias_type]

    @property
    def metadata(self) -> MetaTFTMetadata:
        """
        Returns the current set, queue and cluster IDs from the comps_data API, fetching it if needed.
        WRITTEN BY CLAUDE
        """
        if self._metadata is None:
            data = self.fetch(MetaTFTApis.COMPS_DATA)
            self._metadata = MetaTFTMetadata(
                tft_set=data['tft_set'],
                queue_id=int(data['queue_id']),
                cluster_id=int(data['cluster_id']),
            )
        return self._metadata

    def __attrs_post_init__(self) -> None:
        """
        Maybe load caches, then generate alias files. The disk cache is keyed by each API's
        string value, so lookups must use `.value` rather than the enum member.
        WRITTEN BY CLAUDE (fixed per-champ/per-comp cache restore, alias generation)
        """
        global CACHE
        global CHAMP_CACHE
        global COMP_CACHE
        path = self.cache_path
        if self.client_type in [MetaTFTClientType.OFFLINE_ONLY] and path.exists():
            with open(path, 'r') as f:
                CACHE = json.load(f)
            if MetaTFTApis.CHAMP_ITEMS.value in CACHE:
                CHAMP_CACHE = CACHE[MetaTFTApis.CHAMP_ITEMS.value]
            if MetaTFTApis.COMP_DETAILS.value in CACHE:
                COMP_CACHE = CACHE[MetaTFTApis.COMP_DETAILS.value]
        self.generate_alias_files()

    def generate_alias_files(self) -> None:
        """
        Writes champion, item and trait alias CSVs for the current set into `cache_dir`. Each row is
        `<api name>,<generated alias>[,<extra aliases>...]`. Extra aliases already in an existing file
        for an API name that is still in the set are kept, so hand-added aliases survive restarts.
        Skips writing if no set data is available (e.g. an offline client with no disk cache).
        WRITTEN BY CLAUDE (logic from scripts/new_aliases.py)
        """
        set_data = self.fetch(MetaTFTApis.SET_DATA)
        if not set_data:
            print("WARNING: No set data available, alias files were not generated.")
            return
        q = ql.query(set_data)

        # Champs.
        champions = q.idx('units').filter(ql.idx('traits').len().gt(0))
        champ_aliases = champions.map(ql.idx('apiName'), ql.idx('en_name')).eval()

        # Items: completed items, then the components they are built from.
        buildable_items = q.idx('items').filter(ql.idx('composition').len().eq(2))
        component_names = buildable_items.map(ql.idx('composition')).flatten().uniq().eval()
        component_items = q.idx('items').filter(ql.idx('apiName').in_set(component_names))
        item_aliases = {
            **buildable_items.map(ql.idx('apiName'), ql.idx('en_name')).eval(),
            **component_items.map(ql.idx('apiName'), ql.idx('en_name')).eval(),
        }

        # Traits.
        traits = q.idx('traits').filter(ql.contains('units'))
        trait_aliases = traits.map(ql.idx('apiName'), ql.idx('name')).eval()

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        for alias_type, name_to_api in (('champ', champ_aliases), ('item', item_aliases), ('trait', trait_aliases)):
            self._write_alias_file(self.alias_path(alias_type), name_to_api)

        # Make sure alias readers pick up the new files. Imported here to avoid a circular import.
        from tft.queries import aliases
        aliases.reset_aliases()

    @staticmethod
    def _write_alias_file(path: Path, name_to_api: dict[str, str]) -> None:
        """
        Writes one alias CSV from a {display name: api name} map, keeping extra aliases from the
        existing file at `path` for API names that are still present.
        WRITTEN BY CLAUDE
        """
        existing: dict[str, list[str]] = {}
        if path.exists():
            with open(path, 'r') as f:
                for row in f:
                    api_name, *row_aliases = row.strip().split(',')
                    if api_name:
                        existing[api_name] = [a for a in row_aliases if a]

        rows: dict[str, list[str]] = {}
        for name, api_name in name_to_api.items():
            rows[api_name] = [re.sub(r'\W+', '', name.lower())]
        used = {alias for row_aliases in rows.values() for alias in row_aliases}
        for api_name, row_aliases in rows.items():
            for alias in existing.get(api_name, [])[1:]:
                if alias not in used:
                    row_aliases.append(alias)
                    used.add(alias)

        with open(path, 'w') as f:
            for api_name, row_aliases in rows.items():
                f.write(api_name + ',' + ','.join(row_aliases) + '\n')

    def invalidate_cache(self, include_disk: bool = False) -> None:
        """
        Clears the in-memory caches and the resolved metadata so the next fetch starts cold.
        If `include_disk` is true, also deletes the cache file in `cache_dir`.
        WRITTEN BY CLAUDE
        """
        CACHE.clear()
        CHAMP_CACHE.clear()
        COMP_CACHE.clear()
        self._metadata = None
        if include_disk:
            self.cache_path.unlink(missing_ok=True)

    def fetch(self, api: MetaTFTApis) -> dict:
        global CACHE
        global CHAMP_CACHE
        """
        Fetches given API and returns a dict. Subsequent requests are cached.
        """
        # Check cache for value. No cache options means we never check memory cache.
        if api.value in CACHE and self.client_type not in [MetaTFTClientType.NO_CACHE]:
            return CACHE[api.value]
        
        # Offline only means a file must already exist, so thereforce if its not in the cache, then no file exists.
        if self.client_type in [MetaTFTClientType.OFFLINE_ONLY]:
            print("ERROR: Offline only client was not able to fetch data set.")
            return dict()

        # Perform appropriate lookup.
        if api == MetaTFTApis.CHAMP_ITEMS:
            champ_ids = ql.query(self.fetch(MetaTFTApis.SET_DATA)).idx('units').filter(ql.idx('traits').len().gt(0)).map(ql.idx('apiName')).eval()
            champ_ids = {champ_id for champ_id in champ_ids if champ_id not in CHAMP_CACHE}
            # Resolve metadata before forking so workers don't each re-fetch comps_data.
            self.metadata
            with multiprocessing.Pool(20) as pool:
                all_champ_data = pool.map(self.fetch_champ, champ_ids)
            for champ_id, champ_data in zip(champ_ids, all_champ_data):
                CHAMP_CACHE[champ_id] = champ_data
            data = CHAMP_CACHE
        elif api == MetaTFTApis.COMP_DETAILS:
            results_q = ql.query(self.fetch(MetaTFTApis.COMPS_DATA)).idx('results.data')
            cids = results_q.idx('cluster_details').map(ql.idx('Cluster')).values().eval()
            # internal_cid = results_q.idx('cluster_id').eval()
            # Need internal CID and cluster id to query.
            cids = {str(cid) for cid in cids if cid not in COMP_CACHE}
            # Resolve metadata before forking so workers don't each re-fetch comps_data.
            self.metadata
            with multiprocessing.Pool(20) as pool:
                all_comp_data = pool.map(self.fetch_comp, cids)
            for cid, comp_data in zip(cids, all_comp_data):
                COMP_CACHE[cid] = comp_data
            data = COMP_CACHE
        elif api == MetaTFTApis.SET_DATA:
            data = requests.get(URLS[api].format(tft_set=self.metadata.tft_set)).json()
        else:
            data = requests.get(URLS[api]).json()
        
        # Do not add to cache if you are running no cache set up. This ensures no staleness at the cost of speed.
        if self.client_type not in [MetaTFTClientType.NO_CACHE]:
            CACHE[api.value] = data
        
        # Online and offline option stores what we fetched back to disk.
        if self.client_type in [MetaTFTClientType.ONLINE_AND_OFFLINE]:
            path = self.cache_path
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, 'w') as f:
                json.dump(CACHE, f)
        return data
        
    
    def fetch_champ(self, champ_id: str) -> dict:
        """Fetches champ data for a particular champion."""
        global CHAMP_CACHE
        if champ_id not in CHAMP_CACHE:
            params = {
                "queue": self.metadata.queue_id,
                "patch": self.patch,
                "days": self.days,
                "rank": ','.join(rank.value for rank in self.ranks),
                "permit_filter_adjustment": True, # No clue here either.
                "unit": champ_id
            }
            CHAMP_CACHE[champ_id] = requests.get(URLS[MetaTFTApis.CHAMP_ITEMS], params=params).json()
        return CHAMP_CACHE[champ_id]
    
    def fetch_comp(self, comp_id: str, cluster_id: int | None = None) -> dict:
        """
        Fetches details for a single comp. `cluster_id` defaults to the current one from `metadata`.
        WRITTEN BY CLAUDE (cluster_id default)
        """
        global COMP_CACHE
        if comp_id not in COMP_CACHE:
            params = {
                'comp': comp_id,
                'cluster_id': str(cluster_id if cluster_id is not None else self.metadata.cluster_id),
            }
            res = requests.get(URLS[MetaTFTApis.COMP_DETAILS], params=params)
            COMP_CACHE[comp_id] = res.json()
        return COMP_CACHE[comp_id]

def create_client(
    client_type: MetaTFTClientType = MetaTFTClientType.ONLINE_AND_OFFLINE,
    ranks: tuple[Rank, ...] = DEFAULT_RANKS,
    cache_dir: str | Path = DEFAULT_CACHE_DIR,
    days: int = DEFAULT_DAYS,
    patch: str = DEFAULT_PATCH,
) -> None:
    """
    Factory function for creating your own MetaTFT singleton. `client_type` controls caching,
    `ranks`, `days` and `patch` select which games champion stats are pulled from, and
    `cache_dir` is the folder the disk cache and alias files are stored in.
    WRITTEN BY CLAUDE (ranks, cache_dir, days and patch parameters)
    """
    global CLIENT
    CLIENT = MetaTFTClient(client_type=client_type, ranks=ranks, cache_dir=cache_dir, days=days, patch=patch)

def invalidate_cache(include_disk: bool = False) -> None:
    """
    Invalidates the MetaTFT client singleton's cache. See `MetaTFTClient.invalidate_cache`.
    WRITTEN BY CLAUDE
    """
    get_client().invalidate_cache(include_disk)

def get_client() -> MetaTFTClient:
    """
    Gets or creates a singleton of the MetaTFT client and returns it. The created client is
    stored so start up work (cache loading, alias generation) only happens once.
    WRITTEN BY CLAUDE (store created singleton)
    """
    global CLIENT
    if CLIENT is None:
        CLIENT = MetaTFTClient()
    return CLIENT

def get_set_data():
    """
    Fetches raw JSON set data via MetaTFT client singleton.
    """
    return get_client().fetch(MetaTFTApis.SET_DATA)

def get_comp_data():
    """
    Fetches raw JSON comp data via MetaTFT client singleton.
    """
    return get_client().fetch(MetaTFTApis.COMPS_DATA)

def get_champ_item_data(champ_id: str | None = None):
    """
    Fetches raw JSON chamption specific data via MetaTFT client singleton.
    """
    client = get_client()
    if champ_id is None:
        return client.fetch(MetaTFTApis.CHAMP_ITEMS)
    else:
        return {champ_id: client.fetch_champ(champ_id)}

def get_metadata() -> MetaTFTMetadata:
    """
    Fetches the current set, queue and cluster IDs via MetaTFT client singleton.
    WRITTEN BY CLAUDE
    """
    return get_client().metadata

def get_comp_details(comp_id: str | int | None = None, cluster_id: int | None = None) -> dict:
    """
    Fetches raw JSON composition (or cluster) data via MetaTFT client singleton.
    `cluster_id` defaults to the current cluster from the comps_data API.
    WRITTEN BY CLAUDE (cluster_id default)
    """
    client = get_client()
    if comp_id is None:
        return client.fetch(MetaTFTApis.COMP_DETAILS)
    else:
        return {str(comp_id): client.fetch_comp(str(comp_id), cluster_id)}