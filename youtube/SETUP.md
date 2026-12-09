# Human Limits on GitHub: one-time setup (all free)

Every night at 1:17 AM ET, GitHub writes a new story with Gemini's free tier (fact-checked with Google Search), voices it with Chatterbox ("voice G"), renders three Shorts, uploads them to YouTube scheduled for 9:30, 10:30 and 11:30 PM ET, and reports to your hub. If a step fails, the hub shows a red "Needs attention" alert and GitHub tries again at 4:17 AM.

**Why nothing costs money**
- It runs in a separate **public** repo, `human-limits`. GitHub Actions minutes are unlimited and free for public repos. The repo holds only the pipeline code and the story log. Your keys stay in encrypted GitHub secrets that nobody can read, and your hub data stays in the private `project-hub` repo.
- Gemini: free tier, with no billing turned on.
- YouTube Data API, Chatterbox, Whisper and ffmpeg are all free.
- The private repo only runs a small hourly sync of about 1 minute, which uses roughly 720 of its 2,000 free minutes a month.

## 1. The public repo
Done: https://github.com/buckdemetre-crypto/human-limits (Claude has access).

Add the secrets below at https://github.com/buckdemetre-crypto/human-limits/settings/secrets/actions (**human-limits → Settings → Secrets and variables → Actions → New repository secret**).

## 2. Gemini key (2 minutes)
1. Go to https://aistudio.google.com/apikey and create a key, or reuse the one you have for the hub.
2. Save it as the secret `GEMINI_API_KEY`.
3. Keep it free: make sure the key's Google Cloud project has **no billing account** linked. In AI Studio it should say "Free tier". If billing is linked, Google charges for use.

## 3. YouTube upload token (about 15 minutes)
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

## 4. Test, then switch it on
1. In human-limits, go to Actions → **Human Limits nightly Shorts** → Run workflow. Leave the date blank to post tonight, or enter tomorrow's date.
2. When it finishes (about an hour), check YouTube Studio for three scheduled Shorts. You can download the files from the run's Artifacts to listen.
3. To turn on the nightly schedule, go to Settings → Secrets and variables → Actions → **Variables** and add `HL_AUTO` = `on`.
4. Tell Claude to turn off the old "Human Limits nightly videos (cloud)" task, so you don't get two stories a night.

To pause the nightly runs, set `HL_AUTO` to `off`. Every story made so far is in `youtube/stories.json`. Each night's files and video IDs are in `youtube/batches/<date>/`.
