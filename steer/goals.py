"""The goal hierarchy: from board-level financial and regulatory outcomes down to delivery measures.

Five tiers (T0 enterprise, T1 business, T2 customer, T3 experience, T4 delivery and health). Every
lower node must reach the top through links, and each link is a claim: a mechanism, a predicted effect
range, a grade for how well it is known, an owner and a review date. The engine

  * refuses a tree with an orphan, a loop, a link that goes the wrong way, or a node with no data supply,
  * chains the predicted effect of an intent's outcome up to the financial tier and shows the weakest link,
  * tests each link against the readings, so the model of the business is itself checked.

The tree is a standard. The effect ranges are predictions, and a real reading is the test of them.
"""

from __future__ import annotations

import datetime
import statistics

from .util import load_toml, read_series

PATH = "goals/tree.toml"
GRADES = {"assumed": 0, "reported": 1, "observed": 2, "tested": 3}
ASSOCIATION = {"same", "inverse"}
HEART = {"happiness", "engagement", "adoption", "retention", "task success"}
TIER_WORDS = {0: "T0", 1: "T1", 2: "T2", 3: "T3", 4: "T4"}


def load(repo) -> dict:
    path = repo.root / PATH
    return load_toml(path) if path.exists() else {}


def nodes_by_id(tree: dict) -> dict[str, dict]:
    return {n["id"]: n for n in tree.get("node", []) if "id" in n}


def source_ids(repo) -> set[str]:
    path = repo.root / "connectors/registry.toml"
    return {s["id"] for s in load_toml(path).get("source", [])} if path.exists() else set()


def validate(repo, tree: dict | None = None) -> tuple[list[str], list[str]]:
    tree = load(repo) if tree is None else tree
    errors: list[str] = []
    warnings: list[str] = []
    if not tree:
        return [], []
    nodes = nodes_by_id(tree)
    links = tree.get("link", [])
    sources = source_ids(repo)
    seen = set()
    for n in tree.get("node", []):
        nid = n.get("id", "?")
        if nid in seen:
            errors.append(f"goals: duplicate node {nid}")
        seen.add(nid)
        for key in ("tier", "name", "unit", "direction", "owner"):
            if key not in n:
                errors.append(f"{nid}: missing '{key}'")
        if n.get("tier") not in TIER_WORDS:
            errors.append(f"{nid}: tier must be 0 to 4")
        if n.get("direction") not in {"lower_better", "higher_better"}:
            errors.append(f"{nid}: direction must be lower_better or higher_better")
        if not str(n.get("owner", "")).startswith("human:"):
            errors.append(f"{nid}: the owner must be a person (human:<name>)")
        if n.get("tier") == 3 and n.get("heart") and n["heart"] not in HEART:
            errors.append(f"{nid}: heart must be one of {sorted(HEART)}")
        supply = [k for k in ("measure", "reading", "source") if n.get(k)]
        if not supply:
            errors.append(f"{nid}: no data supply. Give it a measure card, a reading file or a registered source")
        if n.get("source") and n["source"] not in sources:
            errors.append(f"{nid}: source '{n['source']}' is not in connectors/registry.toml")
        if n.get("measure"):
            try:
                repo.measure_card(n["measure"])
            except KeyError:
                errors.append(f"{nid}: measure '{n['measure']}' has no card in measures/")
        if n.get("reading") and not repo.exists(n["reading"]):
            errors.append(f"{nid}: reading file {n['reading']} does not exist")
        if n.get("model_outcome"):
            mid, _, do = n["model_outcome"].partition(":")
            try:
                model = repo.model(mid)
                if do not in {d["id"] for d in model.get("desired_outcome", [])}:
                    errors.append(f"{nid}: {n['model_outcome']} is not a desired outcome in {mid}")
            except KeyError:
                errors.append(f"{nid}: model {mid} does not exist")
        if n.get("tier") == 2 and not n.get("model_outcome"):
            warnings.append(f"{nid}: a customer outcome should point at a desired outcome in a behaviour model")
    up: dict[str, list[dict]] = {}
    for lk in links:
        a, b = lk.get("from"), lk.get("to")
        label = f"link {a} -> {b}"
        if a not in nodes or b not in nodes:
            errors.append(f"{label}: both ends must be nodes")
            continue
        if nodes[a].get("tier", 0) <= nodes[b].get("tier", 0):
            errors.append(f"{label}: a link must go up the tiers, from a higher tier number to a lower one")
        for key in ("mechanism", "association", "grade", "basis", "owner", "review_by"):
            if not lk.get(key):
                errors.append(f"{label}: missing '{key}'")
        if lk.get("association") not in ASSOCIATION:
            errors.append(f"{label}: association must be same or inverse")
        if lk.get("grade") not in GRADES:
            errors.append(f"{label}: grade must be one of {sorted(GRADES, key=GRADES.get)}")
        if not str(lk.get("owner", "")).startswith("human:"):
            errors.append(f"{label}: the owner must be a person")
        if ("effect_low" in lk) != ("effect_high" in lk):
            errors.append(f"{label}: give both effect_low and effect_high, or neither")
        if "effect_low" in lk and "effect_high" in lk:
            if lk["effect_low"] > lk["effect_high"]:
                errors.append(f"{label}: effect_low is above effect_high")
            if not lk.get("effect_unit"):
                errors.append(f"{label}: an effect needs an effect_unit")
        if lk.get("review_by") and lk["review_by"] < repo.as_of:
            warnings.append(f"{label}: review_by {lk['review_by']} has passed; retest the claim")
        up.setdefault(a, []).append(lk)
    for nid, n in nodes.items():
        if n.get("tier", 0) > 0 and nid not in up:
            errors.append(f"{nid}: an orphan. It has no link towards a higher tier, so nothing says why it matters to the business")
        if n.get("tier") == 0 and nid in up:
            errors.append(f"{nid}: a T0 node has nowhere higher to go")
    for nid in nodes:
        if nodes[nid].get("tier", 0) > 0 and nid in up and not _reaches_top(nid, nodes, up, set()):
            errors.append(f"{nid}: does not reach a T0 enterprise outcome")
    # a measure card that no node mentions is a measure nobody can say why it exists
    mentioned = {n.get("measure") for n in nodes.values()}
    for path in sorted((repo.root / "measures").glob("*.toml")):
        mid = load_toml(path).get("id")
        if mid and mid not in mentioned:
            warnings.append(f"measure {mid} is not in the goal tree")
    return errors, warnings


def _reaches_top(nid, nodes, up, seen) -> bool:
    if nid in seen:
        return False
    seen = seen | {nid}
    for lk in up.get(nid, []):
        parent = lk["to"]
        if nodes[parent].get("tier") == 0 or _reaches_top(parent, nodes, up, seen):
            return True
    return False


def paths_to_top(tree: dict, start: str) -> list[list[dict]]:
    """Every chain of links from a node up to a T0 node."""
    nodes = nodes_by_id(tree)
    up: dict[str, list[dict]] = {}
    for lk in tree.get("link", []):
        up.setdefault(lk["from"], []).append(lk)
    out: list[list[dict]] = []

    def walk(nid, chain):
        if nodes.get(nid, {}).get("tier") == 0:
            out.append(chain)
            return
        for lk in up.get(nid, []):
            if lk["to"] in {c["from"] for c in chain} | {nid}:
                continue
            walk(lk["to"], chain + [lk])

    walk(start, [])
    return out


def node_for_measure(tree: dict, measure_id: str) -> dict | None:
    for n in tree.get("node", []):
        if n.get("measure") == measure_id:
            return n
    return None


def line_of_sight(repo, intent: dict, tree: dict | None = None) -> list[dict]:
    """For an intent's outcome: each chain up to the board, with the predicted effect and its weakest link."""
    tree = load(repo) if tree is None else tree
    if not tree:
        return []
    out_measure = intent["outcome"]["measure"]
    start = node_for_measure(tree, out_measure)
    if start is None:
        return []
    nodes = nodes_by_id(tree)
    change = intent["outcome"]["target"] - intent["outcome"]["baseline"]
    result = []
    for chain in paths_to_top(tree, start["id"]):
        weakest = min(chain, key=lambda lk: GRADES.get(lk["grade"], 0))
        low = high = None
        if all("effect_low" in lk for lk in chain):
            lo, hi = change, change
            for lk in chain:
                a, b = lo * lk["effect_low"], lo * lk["effect_high"]
                c, d = hi * lk["effect_low"], hi * lk["effect_high"]
                lo, hi = min(a, b, c, d), max(a, b, c, d)
            low, high = lo, hi
        top = nodes[chain[-1]["to"]]
        result.append({
            "top": top, "chain": chain, "start": start, "change": change,
            "effect_low": low, "effect_high": high,
            "weakest": weakest, "weakest_grade": weakest["grade"],
            "steps": [start["id"]] + [lk["to"] for lk in chain],
        })
    return result


def _series_for(repo, node: dict) -> list[tuple[str, float]]:
    if node.get("reading") and repo.exists(node["reading"]):
        return read_series(repo.path(node["reading"]))
    if node.get("measure"):
        try:
            return repo.series(repo.measure_card(node["measure"]))
        except KeyError:
            return []
    return []


def pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    sx, sy = statistics.pstdev(xs), statistics.pstdev(ys)
    if sx == 0 or sy == 0:
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) * sx * sy)


def test_links(repo, tree: dict | None = None, min_points: int = 8, min_r: float = 0.5) -> list[dict]:
    """Compare each link's claimed direction with what the readings say. Support is a clue, never proof."""
    tree = load(repo) if tree is None else tree
    nodes = nodes_by_id(tree)
    rows = []
    for lk in tree.get("link", []):
        a, b = nodes[lk["from"]], nodes[lk["to"]]
        sa, sb = dict(_series_for(repo, a)), dict(_series_for(repo, b))
        dates = sorted(set(sa) & set(sb))
        row = {"link": f"{lk['from']} -> {lk['to']}", "claim": lk["association"], "grade": lk["grade"], "n": len(dates), "r": None, "verdict": ""}
        if len(dates) < min_points:
            row["verdict"] = "untestable: readings missing" if not sa or not sb else f"untestable: {len(dates)} shared points"
        else:
            r = pearson([sa[d] for d in dates], [sb[d] for d in dates])
            row["r"] = r
            if r is None:
                row["verdict"] = "untestable: a series does not vary"
            else:
                sign_ok = (r > 0) == (lk["association"] == "same")
                if sign_ok and abs(r) >= min_r:
                    row["verdict"] = "supported by the readings"
                elif not sign_ok and abs(r) >= min_r:
                    row["verdict"] = "CONTRADICTED: the readings move the other way"
                else:
                    row["verdict"] = "not supported: the readings show no clear link"
        rows.append(row)
    return rows


def tree_text(repo, tree: dict | None = None) -> str:
    tree = load(repo) if tree is None else tree
    nodes = nodes_by_id(tree)
    children: dict[str, list[dict]] = {}
    for lk in tree.get("link", []):
        children.setdefault(lk["to"], []).append(lk)
    lines: list[str] = []

    def show(nid, depth, via=None):
        n = nodes[nid]
        tag = f"{TIER_WORDS[n['tier']]} {n['name']}  [{n['unit']}, {n['owner']}]"
        mark = f"  <- {via['association']}, {via['grade']}" if via else ""
        lines.append("  " * depth + tag + mark)
        for lk in sorted(children.get(nid, []), key=lambda l: l["from"]):
            show(lk["from"], depth + 1, lk)

    for n in tree.get("node", []):
        if n["tier"] == 0:
            show(n["id"], 0)
            lines.append("")
    return "\n".join(lines).rstrip()


def money(v: float) -> str:
    return f"{abs(v):,.0f}"


def sight_lines(repo, intent: dict, tree: dict | None = None) -> list[str]:
    """Plain-English lines for the one-page summary."""
    out = []
    for s in line_of_sight(repo, intent, tree):
        top, start = s["top"], s["start"]
        path = ", which moves ".join(f"{repo_node(tree or load(repo), i)['name']}" for i in s["steps"])
        line = f"{path}."
        if s["effect_low"] is not None:
            a, b = sorted((abs(s["effect_low"]), abs(s["effect_high"])))
            verb = "lower" if s["effect_high"] <= 0 else "higher"
            line += (f" If the target is met, the predicted effect on '{top['name']}' is between {a:,.1f} and "
                     f"{b:,.1f} {top['unit']} {verb}")
            line += f". The weakest link is graded '{s['weakest_grade']}'."
        else:
            line += f" No effect range is claimed yet, and the weakest link is graded '{s['weakest_grade']}': it is an assumption to test."
        out.append(line)
    return out


def repo_node(tree: dict, nid: str) -> dict:
    return nodes_by_id(tree)[nid]
