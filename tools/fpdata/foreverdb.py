"""Accessors for ForeverDB's master export (forever.json.gz, GPL-3.0).

Relevant tables (keys are strings in the JSON):
  item[id]   [name, quality, ..., class(4), subclass(5), ...]   recipes are class 9
  ieff[id]   [[spell, trigger, ...]]  trigger 6 = spell taught by using the item
  drop/odrop/idrop[item]  [[npc|object|container, chance per 10000]]  0 = unknown
  seen["c<npc>"]  {item: [drops, kills]}  observed loot counts (creatures only)
  vend[item] [npc, ...]       rew[item] [quest, ...]
  npc[id]    [name, subname, minLevel, maxLevel, rank]     nfac[id] "A" | "H" | "AH"
  obj[id]    [name]           quest[id] [name, level, minLevel]   qg[quest] ["c123", "o45"]
  spz["c<npc>" | "o<obj>"]  {uiMap: [x, y, x, y, ...]}  0-1000 map coordinates
  spw["c<npc>" | "o<obj>"]  [[instanceMap, x, y, ...]]   world coordinates
  umap[uiMap] [name, parentMap, ...]   a zone's or city's parent is its continent
  loc[locale][npc|obj|quest|item][id]  localized names
  area[id]   [name, mapID, parentArea, ...]   an area whose mapID is an instance map is that dungeon
  dng[area]  [name, parentArea, [uiMap, x*10, y*10, ...] | None]   dungeon entrances
"""
import gzip
import json

LEARN_TRIGGER = 6
RECIPE_ITEM_CLASS = 9
MIN_OBSERVED_DROPS = 5  # a rate worked out from fewer observed drops is baked as unknown
# Stormwind, Orgrimmar, Ironforge, Thunder Bluff, Darnassus, Undercity: a city NPC with as many
# spawn points on the zone map around it (Thunder Bluff / Mulgore) is placed on the city map.
CAPITAL_MAPS = {1453, 1454, 1455, 1456, 1457, 1458}


class ForeverDB:
    def __init__(self, data):
        self.d = data
        self.meta = data.get("meta", {})
        self._spell_items = None
        self.small_samples = set()  # (item, npc) pairs whose rate drops() set aside

    @classmethod
    def load(cls, path):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return cls(json.load(f))

    def _get(self, table, key):
        return self.d.get(table, {}).get(str(key))

    # items -------------------------------------------------------------
    def item(self, item_id):
        return self._get("item", item_id)

    def item_name(self, item_id):
        it = self.item(item_id)
        return it[0] if it else None

    def is_recipe_item(self, item_id):
        it = self.item(item_id)
        return bool(it) and len(it) > 4 and it[4] == RECIPE_ITEM_CLASS

    def spell_items(self):
        """spell -> sorted recipe item IDs that teach it (ItemEffect trigger 6)."""
        if self._spell_items is None:
            m = {}
            for item_id, effects in self.d.get("ieff", {}).items():
                for e in effects:
                    if len(e) > 1 and e[1] == LEARN_TRIGGER:
                        m.setdefault(int(e[0]), set()).add(int(item_id))
            self._spell_items = {k: sorted(v) for k, v in m.items()}
        return self._spell_items

    def teaching_items(self, spell):
        return [i for i in self.spell_items().get(int(spell), []) if self.is_recipe_item(i)]

    # sources -----------------------------------------------------------
    def vendors(self, item_id):
        return [int(n) for n in self._get("vend", item_id) or []]

    def drops(self, item_id):
        """[(npc, chance%|None)], excluding NPCs that also sell the item (merge artifact).

        A rate worked out from fewer than MIN_OBSERVED_DROPS observed drops is returned as
        None (unknown), so a lucky few kills can't outrank a measured rate.
        """
        sellers = set(self.vendors(item_id))
        out = []
        for npc, chance in self._get("drop", item_id) or []:
            if int(npc) in sellers:
                continue
            if chance and self._small_sample(item_id, npc, chance):
                self.small_samples.add((int(item_id), int(npc)))
                chance = None
            out.append((int(npc), chance / 100.0 if chance else None))
        return out

    def _small_sample(self, item_id, npc, chance):
        """True if the rate came from the observed count (to 0.01%) and that count is too small."""
        count = self.d.get("seen", {}).get("c%d" % int(npc), {}).get(str(item_id))
        if not count or not count[1]:
            return False
        dropped, kills = count[0], count[1]
        return abs(chance - 10000.0 * dropped / kills) <= 1 and dropped < MIN_OBSERVED_DROPS

    def object_drops(self, item_id):
        return [(int(o), c / 100.0 if c else None) for o, c in self._get("odrop", item_id) or []]

    def container_drops(self, item_id):
        return [(int(i), c / 100.0 if c else None) for i, c in self._get("idrop", item_id) or []]

    def quest_rewards(self, item_id):
        return [int(q) for q in self._get("rew", item_id) or []]

    # entities ----------------------------------------------------------
    def npc(self, npc_id):
        return self._get("npc", npc_id)

    def npc_faction(self, npc_id):
        return self._get("nfac", npc_id)

    def obj(self, obj_id):
        return self._get("obj", obj_id)

    def quest(self, quest_id):
        return self._get("quest", quest_id)

    def quest_givers(self, quest_id):
        return self._get("qg", quest_id) or []

    def localized(self, locale, kind, ident):
        return self.d.get("loc", {}).get(locale, {}).get(kind, {}).get(str(ident))

    def locales(self):
        return sorted(self.d.get("loc", {}))

    def position(self, kind, ident):
        """Best known position: {map, x, y, spawns} in percent (0-100), or {instance} or None.

        Picks the uiMap with the most spawn points and returns its first point. On a tie a capital's
        map wins over a map of the same continent (umap parent), else the lowest map ID: a capital
        spot on another continent is a projection artifact (Krusk, 2229). Falls back to the instance
        map of world coordinates (e.g. dungeon bosses, which have no uiMap spot).
        """
        key = "%s%d" % (kind, int(ident))
        for table in ("spz", "spm"):
            spots = self.d.get(table, {}).get(key)
            if spots:
                most = max(len(p) for p in spots.values())
                tied = [int(m) for m, p in spots.items() if len(p) == most]

                def city_tie(m):  # a capital tied with a map of its own continent (Thunder Bluff / Mulgore)
                    return m in CAPITAL_MAPS and any(
                        o != m and self._continent(o) is not None and self._continent(o) == self._continent(m)
                        for o in tied)
                ui_map = max(tied, key=lambda m: (city_tie(m), -m))
                pts = spots[str(ui_map)]
                if len(pts) >= 2:
                    return {"map": int(ui_map), "x": round(pts[0] / 10.0, 1), "y": round(pts[1] / 10.0, 1),
                            "spawns": len(pts) // 2}
        world = self.d.get("spw", {}).get(key)
        if world and world[0]:
            return {"instance": int(world[0][0])}
        return None

    def entrance(self, instance_map):
        """The first known entrance of the dungeon on an instance map: {map, x, y} (0-100) or None.

        The dungeon is the top-level area (no parent) whose map ID is the instance map; its entrances
        are dng[area]'s point list. Several areas can match: the lowest ID with a point wins.
        """
        areas = sorted(int(a) for a, rec in self.d.get("area", {}).items()
                       if len(rec) > 2 and rec[1] == int(instance_map) and not rec[2])
        for a in areas:
            dungeon = self._get("dng", a)
            pts = dungeon[2] if dungeon and len(dungeon) > 2 else None
            if pts and len(pts) >= 3:
                return {"map": int(pts[0]), "x": round(pts[1] / 10.0, 1), "y": round(pts[2] / 10.0, 1)}
        return None

    def _continent(self, ui_map):
        """The parent map of a uiMap (its continent for a zone or city), or None."""
        m = self._get("umap", ui_map)
        return m[1] if m and len(m) > 1 else None

    def ui_map_name(self, ui_map):
        m = self._get("umap", ui_map)
        return m[0] if m else None
