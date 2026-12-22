# Human Limits

Nightly pipeline for the YouTube Shorts channel Human Limits (true survival stories): a Claude scheduled task researches and writes the story and commits it here, Chatterbox voices it, Python and ffmpeg render three vertical Shorts, and the YouTube Data API schedules them for 9:30, 10:30 and 11:30 PM ET.

- Workflow: `.github/workflows/human-limits.yml`
- Code: `youtube/pipeline/`
- Story log: `youtube/stories.json`
- Status for the hub: `youtube/status.json`
- Setup: `youtube/SETUP.md`
- Learning loop: after each render `youtube/pipeline/review.py` writes `batches/<date>/review.json`; `youtube/pipeline/lessons.py` adds public view counts from the channel feed and rebuilds `youtube/lessons.md`, which the nightly story task reads first. The task keeps its own notes in `youtube/lessons_notes.md`. `youtube/pipeline/trends.py` adds what is going viral in the niche (public YouTube search and channel feeds; searches in `youtube/lessons/watch.json`), and each night tests one small change (`experiment` in story.json), scored in lessons.md.
