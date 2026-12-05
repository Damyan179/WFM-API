"""Relic index tests with canned drop-table data (no network). Run:  python -m unittest discover tests"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wfm import client, relics


def relic(tier, name, state, rewards):
    return {"tier": tier, "relicName": name, "state": state,
            "rewards": [{"itemName": n, "chance": c, "rarity": "Uncommon"} for n, c in rewards]}


PAYLOAD = {"relics": [
    relic("Lith", "A1", "Intact", [("Rhino Prime Systems Blueprint", 25.33), ("Cobra & Crane Prime Blade", 11), ("Forma Blueprint", 2)]),
    relic("Lith", "A1", "Radiant", [("Rhino Prime Systems Blueprint", 16.67), ("Cobra & Crane Prime Blade", 20), ("Forma Blueprint", 10)]),
    relic("Meso", "B2", "Intact", [("Rhino Prime Systems Blueprint", 2)]),
    relic("Meso", "B2", "Flawless", [("Rhino Prime Systems Blueprint", 6)]),   # other refinements are ignored
]}


class RelicTests(unittest.TestCase):
    def setUp(self):
        self._get, self._cache, self._dir = client.get, relics.RELICS_CACHE, relics.CACHE_DIR
        relics.RELICS_CACHE, relics.CACHE_DIR = Path("/tmp/wfm-test-relics.json"), Path("/tmp")
        relics.RELICS_CACHE.unlink(missing_ok=True)
        relics._index, relics._loaded_at = None, 0.0
        self.calls = 0
        def fake_get(url, token=None):
            self.calls += 1
            return PAYLOAD
        client.get = fake_get

    def tearDown(self):
        client.get, relics.RELICS_CACHE, relics.CACHE_DIR = self._get, self._cache, self._dir
        relics._index = None

    def test_rarity_comes_from_the_chance(self):
        self.assertEqual([relics.rarity_from_chance(c) for c in (25.33, 11, 2)], ["Common", "Uncommon", "Rare"])

    def test_lookup_sorted_best_chance_first_with_radiant_chance(self):
        rows = relics.relics_for("Rhino Prime Systems Blueprint")
        self.assertEqual([(r["relic"], r["rarity"], r["intact"], r["radiant"]) for r in rows],
                         [("Lith A1", "Common", 25.33, 16.67), ("Meso B2", "Rare", 2, 2)])

    def test_names_match_despite_case_and_ampersand(self):
        self.assertEqual(relics.relics_for("cobra and crane prime blade")[0]["relic"], "Lith A1")
        self.assertEqual(relics.relics_for("Nothing Prime Here"), [])

    def test_malformed_entries_in_the_feed_are_skipped(self):
        bad = {"tier": "Requiem", "state": "Intact", "rewards": [{"itemName": "Lohk", "chance": 11}]}   # no relicName
        client.get = lambda url, token=None: {"relics": [bad] + PAYLOAD["relics"]}
        self.assertEqual(len(relics.relics_for("Rhino Prime Systems Blueprint")), 2)

    def test_downloaded_once_then_cached_on_disk(self):
        relics.relics_for("Rhino Prime Systems Blueprint")
        relics._index, relics._loaded_at = None, 0.0          # new app start: disk cache is used
        relics.relics_for("Rhino Prime Systems Blueprint")
        self.assertEqual(self.calls, 1)

    def test_stale_cache_used_when_offline(self):
        relics.relics_for("Rhino Prime Systems Blueprint")
        import json
        saved = json.loads(relics.RELICS_CACHE.read_text()); saved["saved_at"] = 0
        relics.RELICS_CACHE.write_text(json.dumps(saved))
        relics._index, relics._loaded_at = None, 0.0
        def offline(url, token=None): raise client.WfmError("Network error")
        client.get = offline
        self.assertEqual(len(relics.relics_for("Rhino Prime Systems Blueprint")), 2)

    def test_offline_without_cache_raises_a_readable_error(self):
        def offline(url, token=None): raise client.WfmError("Network error")
        client.get = offline
        with self.assertRaises(client.WfmError): relics.relics_for("x")

    def test_unexpected_format(self):
        client.get = lambda url, token=None: {"unexpected": []}
        with self.assertRaises(client.WfmError) as ctx: relics.relics_for("x")
        self.assertIn("format", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
