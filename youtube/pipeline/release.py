"""Hand tonight's videos to the private human-limits-uploader repo (which holds the YouTube keys).

Writes work/metadata.json in the uploader's format and publishes a GitHub release batch-<date> in this public
repo with Part1-3.mp4, Part1-3.srt, post_text.txt and metadata.json. The uploader checks for new releases every
hour from 2:15 to 8:15 AM ET and schedules the Shorts for 9:30, 10:30 and 11:30 PM ET.
"""
import json, os, pathlib, subprocess

WORK = pathlib.Path(os.environ.get("WORK", "work"))
DATE = os.environ["BATCH_DATE"]
story = json.loads((WORK / "story.json").read_text())
slots = {1: "21:30", 2: "22:30", 3: "23:30"}
parts = []
for p in story["parts"]:
    n = p["part"]; tags = [t.lstrip("#") for t in p.get("hashtags", [])]
    parts.append({"file": f"Part{n}.mp4", "captions": f"Part{n}.srt", "publish_at": f"{DATE} {slots[n]}",
                  "title": p["titles"][0][:100], "description": p.get("description", "") + "\n\n" + " ".join("#" + t for t in tags),
                  "tags": tags})
(WORK / "metadata.json").write_text(json.dumps({"story": story["story"], "parts": parts}, indent=1, ensure_ascii=False))
tag = f"batch-{DATE}"
files = [str(WORK / f) for f in ["Part1.mp4", "Part2.mp4", "Part3.mp4", "Part1.srt", "Part2.srt", "Part3.srt", "post_text.txt", "metadata.json"]]
subprocess.run(["gh", "release", "delete", tag, "--yes", "--cleanup-tag"], capture_output=True)  # a retry replaces it
subprocess.run(["gh", "release", "create", tag, *files, "--title", f"{DATE}: {story['story']}",
                "--notes", "Nightly Human Limits batch. The uploader posts these at 9:30, 10:30 and 11:30 PM ET."], check=True)
print("released", tag)
