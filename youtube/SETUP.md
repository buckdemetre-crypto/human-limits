# Human Limits on GitHub: one-time setup (all free)

Every night at 1:17 AM ET, your Claude scheduled task "Human Limits nightly videos (cloud)" researches a new true survival story and writes the 3-part script. It commits the result to this repo as `youtube/batches/<date>/story.json`, using your Claude plan, so there's no API bill. That commit starts the GitHub Action. The Action voices the script with Chatterbox ("voice G"), renders three Shorts with captions and music, uploads them to YouTube scheduled for 9:30, 10:30 and 11:30 PM ET, and reports to your hub. If a step fails, the hub shows a red "Needs attention" alert. GitHub tries again at 4:47 AM, and the alert also fires if no story arrived that night.

**Why nothing costs money**
- This repo is public, so GitHub Actions minutes are unlimited and free. It holds only the pipeline code, the scripts and the story log. Your YouTube keys sit in encrypted GitHub secrets that nobody can read, and your hub data stays in the private `project-hub` repo.
- The scripts come from your existing Claude plan.
- The YouTube Data API, Chatterbox, Whisper and ffmpeg are all free.

## 1. The public repo
Done: https://github.com/buckdemetre-crypto/human-limits (Claude has access).

Add the secrets below at https://github.com/buckdemetre-crypto/human-limits/settings/secrets/actions (**human-limits → Settings → Secrets and variables → Actions → New repository secret**).

## 2. YouTube upload token (the only keys you add, about 15 minutes)
1. Go to https://console.cloud.google.com and create a project named "Human Limits uploader". It doesn't need billing.
2. APIs & Services → Library → **YouTube Data API v3** → Enable.
3. OAuth consent screen (Google Auth Platform): choose External, app name "Human Limits uploader", and your email. Under **Audience**, click **Publish app** so it's "In production". If you leave it in Testing, the token stops working after 7 days.
4. Clients → Create client → **Web application**. Add the redirect URI `https://developers.google.com/oauthplayground`, then Create. Copy the Client ID and Client secret.
5. Go to https://developers.google.com/oauthplayground → gear icon → tick "Use your own OAuth credentials" → paste the ID and secret.
6. Under "Input your own scopes", paste:
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl`
   Click Authorize APIs, sign in with the account that owns **Human Limits**, and pick that channel. Continue past the "unverified app" warning; it's your own app.
7. Click **Exchange authorization code for tokens** and copy the **Refresh token**.
8. Save three secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN`.

**Important:** YouTube keeps uploads from a new Google project private until the project passes a free API audit. Send the form at https://support.google.com/youtube/contact/yt_api_form (purpose: "scheduled uploads to my own channel"). Until it's approved, the videos still upload and the hub tells you to make them public in YouTube Studio.

## 3. Test
1. In human-limits, go to Actions → **Human Limits nightly Shorts** → Run workflow, and leave the date blank. It makes the newest story that isn't posted yet. Until the YouTube keys are added, every run still makes the videos: download them from the run's Artifacts and post them by hand.
2. When it finishes (about an hour), check YouTube Studio for three scheduled Shorts. You can download the files from the run's Artifacts to listen.
That's it. To pause everything, pause the Claude scheduled task. Every story made so far is in `youtube/stories.json`. Each night's files and video IDs are in `youtube/batches/<date>/`.
