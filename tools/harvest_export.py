"""Turn the addon's in-game harvest into proposed overrides.json entries.

    python tools/harvest_export.py "<WoW>\\_forever_\\WTF\\Account\\<ACCOUNT>\\SavedVariables\\ForeverProfessional.lua"

Reads ForeverProfessionalDB.harvested from a SavedVariables file, compares it with the baked data
(ForeverProfessional/Data) and tools/overrides.json, and prints:

1. a JSON object {"recipes": {...}, "npcs": {...}} with addVendors / addDrops entries for the sightings
   the data doesn't have yet, each with an _evidence line, ready to review and paste into overrides.json;
2. a trainer report (for issue #17, not overrides);
3. a summary line.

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

    Returns {"recipes", "npcs", "skipped", "vendorPairs", "dropPairs"}."""
    ov_recipes = _dict(overrides.get("recipes"))
    ov_npcs = _dict(overrides.get("npcs"))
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

    out_npcs = {}
    for npc in sorted(referenced):
        info = harvest["npcs"].get(npc)
        if npc in npcs or str(npc) in ov_npcs or not info:
            continue
        entry = {k: info[k] for k in ("name", "map", "x", "y") if info.get(k) is not None}
        entry["_evidence"] = "Harvested in game %s" % info.get("day", "")
        entry["_note"] = NPC_NOTE
        out_npcs[str(npc)] = entry

    return {"recipes": out_recipes, "npcs": out_npcs, "skipped": counts["skipped"],
            "vendorPairs": counts["vendors"], "dropPairs": counts["drops"]}


def trainer_report(harvest, recipes, npcs):
    """Plain text: each trainer seen, its position and how many catalog recipes it teaches."""
    lines = ["Trainers (for #17, not overrides):"]
    if not harvest["trainers"]:
        lines.append("  none recorded")
    for npc in sorted(harvest["trainers"]):
        spells = sorted(s for s in harvest["trainers"][npc] if s in recipes)
        info = harvest["npcs"].get(npc) or npcs.get(npc) or {}
        where = ("map %s (%s, %s)" % (info["map"], info.get("x"), info.get("y"))
                 if info.get("map") else "no position")
        lines.append("  NPC %d %s, %s: %d catalog spells" % (npc, info.get("name") or "?", where, len(spells)))
        not_trainer = [s for s in spells if "trainer" not in (recipes[s].get("src") or [])]
        if not_trainer:
            lines.append("    not baked as trainer recipes: " + ", ".join(str(s) for s in not_trainer))
    return "\n".join(lines)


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
    print(json.dumps({"recipes": result["recipes"], "npcs": result["npcs"]}, indent=2, ensure_ascii=False))
    print()
    print(trainer_report(harvest, recipes, npcs))
    print()
    print("Proposed %d vendor and %d drop pairs for %d recipes, %d NPCs; skipped %d pairs already covered."
          % (result["vendorPairs"], result["dropPairs"], len(result["recipes"]), len(result["npcs"]),
             result["skipped"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
