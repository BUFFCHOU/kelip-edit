"""Build an editable shot catalog, then validate/export reviewed rows to CSV."""
import argparse
import csv
import json
from pathlib import Path

FIELDS = "source author date url caption rights basis tags in out keyframe detail evidence original zh foreign name_only layout focus line history".split()
LAYOUTS = {"full", "crop", "split", "blur", "web", "detail"}
ROLES = {"proof", "demo", "context", "host", "graphic"}


def load(path):
    return path.read_text(encoding="utf-8")


def inventory(manifest, cards):
    pages = {p["source"]: p for p in manifest["pages"]}
    for item in manifest["items"]:
        if not item.get("file"):
            continue
        record = cards.setdefault(item["sha256"], {"sources": {}, "shots": []})
        record.update({k: item.get(k) for k in ("file", "preview", "width", "height", "duration")})
        for src in item["sources"]:
            p = pages[src]
            record["sources"][src] = {"url": p["url"], "kind": p["kind"]}
        if not record["shots"] and item["sources"]:
            src = item["sources"][0]
            shot = dict.fromkeys(FIELDS, "")
            shot.update(source=src, url=pages[src]["url"], rights="unknown",
                        tags=[], seen=False, type="unknown", match="related",
                        role="context", foreign=None, history=[])
            record["shots"].append(shot)
    return cards


def problems(record, shot):
    missing = []
    for key in ("line", "detail", "caption", "url", "source"):
        if not str(shot.get(key) or "").strip():
            missing.append(key)
    if shot.get("source") not in record["sources"]:
        missing.append("source_id")
    if shot.get("seen") is not True:
        missing.append("review")
    if not isinstance(shot.get("tags"), list) or not shot["tags"]:
        missing.append("tags")
    if shot.get("role") not in ROLES:
        missing.append("role")
    if shot.get("role") in ("proof", "demo") and not shot.get("evidence", "").strip():
        missing.append("evidence")
    if shot.get("layout") not in LAYOUTS:
        missing.append("layout")
    if shot.get("name_only") is True:
        if not str(shot.get("original") or "").strip() or shot.get("zh") not in ("", None, shot.get("original")):
            missing.append("proper_name")
    elif shot.get("foreign") is not False:
        if shot.get("foreign") is not True or not all(shot.get(k, "").strip() for k in ("original", "zh")):
            missing.append("translation")
    if record["duration"]:
        try:
            if not 0 <= float(shot["in"]) < float(shot["out"]) <= record["duration"] + 0.001:
                missing.append("range")
        except (ValueError, TypeError, KeyError):
            missing.append("range")
    return missing


def cell(v):
    v = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v)
    return "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v


def export(cards, folder):
    folder.mkdir(parents=True, exist_ok=True)
    notes = {}
    count = 0
    with (folder / "storyboard.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["sha256", "file", "role", "issues"] + FIELDS)
        for sha, record in cards.items():
            for shot in record["shots"]:
                gaps = problems(record, shot)
                writer.writerow([sha, cell(record["file"]), cell(shot.get("role", "")),
                                 "|".join(gaps)] + [cell(shot.get(k, "")) for k in FIELDS])
                if not gaps:
                    row = dict(shot)
                    for key in ("in", "out"):
                        row[key] = float(row[key] or 0)
                    notes.setdefault(sha, []).append(row)
                else:
                    count += 1
    write(folder / "notes.json", notes)
    return count


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cards = json.loads(load(args.catalog)) if args.catalog.exists() else {}
    inventory(json.loads(load(args.manifest)), cards)
    write(args.catalog, cards)
    print("Rows needing review:", export(cards, args.output))
