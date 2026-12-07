"""Turn the addon's in-game harvest into proposed overrides.json entries.

    python tools/harvest_export.py "<WoW>\\_forever_\\WTF\\Account\\<ACCOUNT>\\SavedVariables\\ForeverProfessional.lua"

Reads ForeverProfessionalDB.harvested from a SavedVariables file, compares it with the baked data
(ForeverProfessional/Data) and tools/overrides.json, and prints:

1. a JSON object {"recipes": {...}, "npcs": {...}, "trainers": {...}} with addVendors / addDrops
   entries and trainer `teaches` lists for the sightings the data doesn't have yet, each with an
   _evidence line, ready to review and paste into overrides.json;
2. a summary line.

It never writes a file. Standard library only.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from fpdata.luaparse import find_assignments  # noqa: E402

REPO = os.path.dirname(HERE)
DATA_DIR = os.path.join(REPO, "ForeverProfessional", "Data")
OVERRIDES = os.path.join(HERE, "overrides.json")
SECTIONS = ("vendors", "drops", "trainers", "npcs")
NPC_NOTE = "Rebuild first; add only if the report still shows this NPC without a position"
USAGE = "usage: python tools/harvest_export.py <path to SavedVariables\\ForeverProfessional.lua>"


def _dict(v):
    return v if isinstance(v, dict) else {}


def load_harvest(path):
    """The harvested table of a SavedVariables file: {section: {id: ...}}, every section present."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    db = {}
    for _, value in find_assignments(text, r"(?m)^ForeverProfessionalDB"):
        db = _dict(value)
    harvested = _dict(db.get("harvested"))
    out = {}
    for sec in SECTIONS:
        out[sec] = {int(k): _dict(v) if sec == "npcs" else
                    {int(i): d for i, d in _dict(v).items()} for k, v in _dict(harvested.get(sec)).items()}
    return out


def load_catalog(data_dir):
    """(recipes {spellID: rec with "line"}, npcs {npcID: rec}) from the baked Lua data."""
    recipes = {}
    rdir = os.path.join(data_dir, "Recipes")
    for name in sorted(os.listdir(rdir)):
        if not name.endswith(".lua"):
            continue
        with open(os.path.join(rdir, name), encoding="utf-8") as f:
            text = f.read()
        for m, value in find_assignments(text, r"ns\.Data\.Recipes\[(\d+)\]"):
            for spell, rec in _dict(value).items():
                rec = dict(rec, line=int(m.group(1)))
                recipes[int(spell)] = rec
    with open(os.path.join(data_dir, "NPCs.lua"), encoding="utf-8") as f:
        text = f.read()
    npcs = {}
    for _, value in find_assignments(text, r"ns\.Data\.NPCs"):
        npcs = {int(k): v for k, v in _dict(value).items()}
    return recipes, npcs


def _teach(rec):
    t = rec.get("teach")
    if t is None:
        return []
    return [int(x) for x in t] if isinstance(t, list) else [int(t)]


def _ids(entries):
    return {int(e[0]) if isinstance(e, (list, tuple)) else int(e) for e in entries or []}


def _spells_by_item(recipes):
    index = {}
    for spell, rec in recipes.items():
        for item in _teach(rec):
            index.setdefault(item, []).append(spell)
    return {item: sorted(spells) for item, spells in index.items()}


def propose(harvest, recipes, npcs, overrides):
    """Proposed override entries for the harvested pairs the data and overrides don't cover.

    Returns {"recipes", "npcs", "trainers", "skipped", "vendorPairs", "dropPairs", "trainerPairs"}."""
    ov_recipes = _dict(overrides.get("recipes"))
    ov_npcs = _dict(overrides.get("npcs"))
    ov_trainers = _dict(overrides.get("trainers"))
    by_item = _spells_by_item(recipes)

    def known(spell):
        rec, entry = recipes[spell], _dict(ov_recipes.get(str(spell)))
        vendors = _ids(rec.get("vendors")) | _ids(entry.get("vendors")) | _ids(entry.get("addVendors"))
        drops = _ids(rec.get("drops")) | _ids(entry.get("drops")) | _ids(entry.get("addDrops"))
        return vendors, drops

    found = {}  # spell -> {"vendors": [(npc, item, day)], "drops": [...]}
    counts = {"vendors": 0, "drops": 0, "skipped": 0}
    for kind in ("vendors", "drops"):
        for npc in sorted(harvest[kind]):
            for item in sorted(harvest[kind][npc]):
                day = harvest[kind][npc][item]
                todo = []
                for spell in by_item.get(item, []):
                    vendors, drops = known(spell)
                    covered = npc in vendors if kind == "vendors" else (npc in drops or npc in vendors)
                    if not covered:
                        todo.append(spell)
                if not todo:
                    counts["skipped"] += 1
                    continue
                counts[kind] += 1
                for spell in todo:
                    found.setdefault(spell, {"vendors": [], "drops": []})[kind].append((npc, item, day))

    out_recipes, referenced = {}, set()
    for spell in sorted(found):
        f = found[spell]
        entry, evidence = {}, []
        if f["vendors"]:
            entry["addVendors"] = [npc for npc, _, _ in f["vendors"]]
            evidence += ["vendor %d sells item %d (%s)" % v for v in f["vendors"]]
        if f["drops"]:
            entry["addDrops"] = [[npc] for npc, _, _ in f["drops"]]
            evidence += ["NPC %d dropped item %d (%s)" % d for d in f["drops"]]
        referenced.update(npc for npc, _, _ in f["vendors"] + f["drops"])
        entry["_evidence"] = "Harvested in game: " + "; ".join(evidence)
        if str(spell) in ov_recipes:
            entry["_note"] = "Merge into the existing entry"
        out_recipes[str(spell)] = entry

    # Trainers: a pair is covered when the baked recipe lists the NPC in `trainers`, or the NPC's
    # override entry lists the spell in `teaches` (a cap entry covers its spells once rebuilt).
    out_trainers, trainer_pairs = {}, 0
    for npc in sorted(harvest["trainers"]):
        entry = _dict(ov_trainers.get(str(npc)))
        listed = {int(s) for s in entry.get("teaches") or []}
        todo, days = [], []
        for spell in sorted(harvest["trainers"][npc]):
            if spell not in recipes:
                continue
            if npc in _ids(recipes[spell].get("trainers")) or spell in listed:
                counts["skipped"] += 1
                continue
            todo.append(spell)
            days.append(harvest["trainers"][npc][spell])
        if not todo:
            continue
        trainer_pairs += len(todo)
        first, last = min(days), max(days)
        proposal = {"teaches": todo,
                    "_evidence": "Harvested in game %s" % (first if first == last else "%s to %s" % (first, last))}
        if str(npc) in ov_trainers:
            proposal["_note"] = "Merge into the existing entry"
        out_trainers[str(npc)] = proposal
        referenced.add(npc)

    out_npcs = {}
    for npc in sorted(referenced):
        info = harvest["npcs"].get(npc)
        if npc in npcs or str(npc) in ov_npcs or not info:
            continue
        entry = {k: info[k] for k in ("name", "map", "x", "y") if info.get(k) is not None}
        entry["_evidence"] = "Harvested in game %s" % info.get("day", "")
        entry["_note"] = NPC_NOTE
        out_npcs[str(npc)] = entry

    return {"recipes": out_recipes, "npcs": out_npcs, "trainers": out_trainers, "skipped": counts["skipped"],
            "vendorPairs": counts["vendors"], "dropPairs": counts["drops"], "trainerPairs": trainer_pairs}


def main(argv):
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 2
    path = argv[0]
    if not os.path.isfile(path):
        print("SavedVariables file not found: %s" % path, file=sys.stderr)
        return 1
    harvest = load_harvest(path)
    recipes, npcs = load_catalog(DATA_DIR)
    with open(OVERRIDES, encoding="utf-8") as f:
        overrides = json.load(f)
    result = propose(harvest, recipes, npcs, overrides)
    print(json.dumps({"recipes": result["recipes"], "npcs": result["npcs"], "trainers": result["trainers"]},
                     indent=2, ensure_ascii=False))
    print()
    print("Proposed %d vendor, %d drop and %d trainer pairs for %d recipes, %d trainers, %d NPCs; "
          "skipped %d pairs already covered."
          % (result["vendorPairs"], result["dropPairs"], result["trainerPairs"], len(result["recipes"]),
             len(result["trainers"]), len(result["npcs"]), result["skipped"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
