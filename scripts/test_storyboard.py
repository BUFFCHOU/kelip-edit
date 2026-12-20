"""Offline end-to-end test with disposable fixtures and no account or network."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from storyboard import inventory, export
from select_media import choose

S = Path(__file__).resolve().parent


def run(*cmd):
    return subprocess.check_output(cmd, text=True)


with tempfile.TemporaryDirectory() as d:
    base = Path(d)
    movie = base / "clip.mp4"
    run("ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=640x360:rate=12",
        "-t","1","-c:v","libx264",str(movie))
    cfg = base / "sources.json"
    cfg.write_text(json.dumps(dict(hosts=[], sources=[], clips=["clip.mp4"])))
    run(sys.executable,str(S/"collect.py"),str(cfg),str(base))
    m = json.loads((base/"manifest.json").read_text())
    assert m["pages"][0]["kind"] == "report", m
    cards = inventory(m, {})
    sha = next(iter(cards))
    shot = cards[sha]["shots"][0]
    shot.update(line="示例", caption="自制测试", tags=["sample"], seen=True,
                detail="测试图", layout="crop", foreign=True, original="Test",
                rights="owned",basis="generated", **{"in":0,"out":1})
    assert export(cards,base) == 1
    shot["zh"] = "测试"
    assert export(inventory(m, cards),base) == 0
    notes = json.loads((base/"notes.json").read_text())
    e = dict(id="test", t=0, end=1, asset=dict(need=dict(role="context",tags=["sample"])))
    choose(dict(events=[e]),m,notes,base)
    assert e["asset"]["visual"]["zh"] == "测试"
    assert e["asset"]["attribution"]["usage"] == "documented"
    shot.update(role="demo", match="exact", rights="unknown", basis="", evidence="Visible UI",
                original="Cat on Chair", name_only=True, zh="椅子上有猫")
    assert export(cards,base) == 1
    shot.update(zh="", line="Cat on Chair 是一款猫咪番茄钟。")
    assert export(cards,base) == 0
    notes = json.loads((base/"notes.json").read_text())
    e["asset"]["need"]["role"]="demo"
    log=choose(dict(events=[e]),m,notes,base)
    assert log[0]["action"]=="ready" and log[0]["attribution"]["usage"]=="editorial_review"
    assert e["asset"]["visual"]["original"]=="Cat on Chair"
    assert e["asset"]["attribution"]["rights"]=="unknown"
    notes[sha][0]["rights"]="denied"
    choose(dict(events=[e]),m,notes,base)
    assert all(k not in e["asset"] for k in ("visual","src","attribution"))
    for mode in ("crop","blur"):
        out = base / (mode+".mp4")
        run(sys.executable,str(S/"portrait.py"),str(movie),str(out),"--mode",mode,
            "--focus",".25",".5","--to",".75",".5","--seconds","1")
        assert run("ffprobe","-v","error","-select_streams","v:0","-show_entries",
                   "stream=width,height,nb_frames","-of","csv=p=0",str(out)).strip()=="1080,1920,12"
print("Catalog, translation, binding and two portrait renders passed")
