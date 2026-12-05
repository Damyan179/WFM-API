"""Which relics drop a Prime component.

warframe.market's own API has no drop information, so this uses the community-maintained copy of the
official Warframe drop tables published at drops.warframestat.us. The relic data is downloaded once,
reduced to a small index and cached for 24 hours.
"""
import json
import re
import threading
import time
from pathlib import Path

from . import client

RELICS_URL = "https://drops.warframestat.us/data/relics.json"
CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache"
RELICS_CACHE = CACHE_DIR / "relics.json"
TTL = 24 * 3600

_lock = threading.Lock()
_index = None
_loaded_at = 0.0


def normalise(name):
    """'Cobra & Crane Prime Blade' and 'cobra and crane prime blade' compare equal."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower().replace("&", "and"))


def rarity_from_chance(intact_chance):
    """The published rarity labels are unreliable, so use the intact drop chance instead:
    25.33% = Common, 11% = Uncommon, 2% = Rare."""
    if intact_chance >= 20:
        return "Common"
    if intact_chance >= 5:
        return "Uncommon"
    return "Rare"


def build_index(payload):
    """Reduce the raw drop table to {normalised item name: [relic rows]} (intact and radiant chances only)."""
    relics = payload["relics"]
    intact, radiant = {}, {}
    for relic in relics:
        if not all(relic.get(k) for k in ("tier", "relicName", "state", "rewards")):
            continue        # the feed has odd entries (e.g. a Requiem relic with no name): skip them
        key = (relic["tier"], relic["relicName"])
        if relic["state"] == "Intact":
            intact[key] = relic
        elif relic["state"] == "Radiant":
            radiant[key] = relic

    index = {}
    for key, relic in intact.items():
        radiant_rewards = {normalise(r["itemName"]): r["chance"]
                           for r in radiant.get(key, {}).get("rewards", [])}
        for reward in relic["rewards"]:
            if "itemName" not in reward or "chance" not in reward:
                continue
            item_key = normalise(reward["itemName"])
            chance = reward["chance"]
            index.setdefault(item_key, []).append({
                "relic": f"{key[0]} {key[1]}",
                "era": key[0],
                "rarity": rarity_from_chance(chance),
                "intact": chance,
                "radiant": radiant_rewards.get(item_key, chance),
            })
    return index


def _read_disk_cache():
    try:
        cached = json.loads(RELICS_CACHE.read_text(encoding="utf-8"))
        return cached["saved_at"], cached["index"]
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0, None


def get_index(force=False):
    """Memory cache -> disk cache (24h) -> download. An old cache is used when offline."""
    global _index, _loaded_at
    with _lock:
        now = time.time()
        if _index is not None and not force and now - _loaded_at < TTL:
            return _index
        saved_at, disk_index = _read_disk_cache()
        if disk_index and not force and now - saved_at < TTL:
            _index, _loaded_at = disk_index, saved_at
            return _index
        try:
            index = build_index(client.get(RELICS_URL))
        except (client.WfmError, KeyError, TypeError) as exc:
            if disk_index:
                _index, _loaded_at = disk_index, now
                return _index
            if isinstance(exc, client.WfmError):
                raise
            raise client.WfmError("Unexpected relic data format from drops.warframestat.us.") from exc
        _index, _loaded_at = index, now
        try:
            CACHE_DIR.mkdir(exist_ok=True)
            RELICS_CACHE.write_text(json.dumps({"saved_at": now, "index": index}), encoding="utf-8")
        except OSError:
            pass
        return _index


def relics_for(item_name):
    """Relics that can drop the given item, best intact chance first."""
    rows = get_index().get(normalise(item_name), [])
    return sorted(rows, key=lambda r: (-r["intact"], -r["radiant"], r["relic"]))
