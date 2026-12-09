# Human Limits on GitHub: one-time setup (all free)

Every night at 1:17 AM ET, your Claude scheduled task "Human Limits nightly videos (cloud)" researches a new true survival story and writes the 3-part script. It commits the result to this repo as `youtube/batches/<date>/story.json`, using your Claude plan, so there's no API bill. That commit starts the GitHub Action. The Action voices the script with Chatterbox ("voice G"), renders three Shorts with captions and music, hands them to your uploader, which schedules them on YouTube for 9:30, 10:30 and 11:30 PM ET, and reports to your hub. If a step fails, the hub shows a red "Needs attention" alert. GitHub tries again at 4:47 AM, and the alert also fires if no story arrived that night.

**Why nothing costs money**
- This repo is public, so GitHub Actions minutes are unlimited and free. It holds only the pipeline code, the scripts and the story log. Your YouTube keys stay in the private uploader repo, and your hub data stays in the private `project-hub` repo.
- The scripts come from your existing Claude plan.
- The YouTube Data API, Chatterbox, Whisper and ffmpeg are all free.

## 1. The public repo
Done: https://github.com/buckdemetre-crypto/human-limits (Claude has access).

Add the secrets below at https://github.com/buckdemetre-crypto/human-limits/settings/secrets/actions (**human-limits → Settings → Secrets and variables → Actions → New repository secret**).

## 2. YouTube keys: already done
Your YouTube keys are saved in the private repo `human-limits-uploader`. Each night this repo publishes the videos as a release named `batch-<date>`. The uploader checks for new releases every hour from 2:15 to 8:15 AM ET and schedules them on YouTube for 9:30, 10:30 and 11:30 PM ET. The uploader's runs are short, so they fit easily in its free minutes.

(Optional: if you ever add `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN` to this repo too, it uploads directly and skips the release.)

**Note:** YouTube keeps uploads from a Google project that hasn't passed its free API audit private. If your Shorts show up private and unscheduled, send the form at https://support.google.com/youtube/contact/yt_api_form.

## 3. Test
Actions → **Human Limits nightly Shorts** → Run workflow, with the date left blank. It makes the newest story that hasn't been done yet. Pause everything by pausing the Claude scheduled task.
