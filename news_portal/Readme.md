# DailyUpdates

A Django news reader with publisher links, a multilingual AI assistant, city forecasts, live YouTube channels and community writing. The home edition uses US top headlines from NewsAPI. Search filters that edition locally. Featured order reflects the feed and does not measure popularity.

## Run a local copy

Use Python 3.13 and Git. From Git Bash on Windows, substitute your own remote URL for REPOSITORY_URL. On another laptop, first make sure the branch and your intended changes have been pushed.

```bash
git clone --branch frontend-redesign REPOSITORY_URL DailyUpdates
cd DailyUpdates/news_portal
py -3.13 -m venv venv
source venv/Scripts/activate
python -m pip install -r requirement.txt
```

In PowerShell use `.\venv\Scripts\Activate.ps1` or invoke `.\venv\Scripts\python.exe` directly. On macOS or Linux create the environment with python3.13 and activate with `source venv/bin/activate`.

Use .env.example as a guide. Create .env beside manage.py **only if absent**. Preserve any existing private values. Process variables override the file. Restart Django after changes.

| Setting | How to configure |
| --- | --- |
| DJANGO_SECRET_KEY | Generate a unique random value locally with Django's get_random_secret_key. Keep it stable. The debug fallback changes on restart and invalidates sessions. Required in production. |
| DEBUG / ALLOWED_HOSTS | Use true only for local development. Comma-separated host names without spaces. |
| SITE_ID | Defaults to 2 for the existing project. Match the Sites record on a fresh installation. |
| NEWS_API_KEY | Obtain a key from [NewsAPI](https://newsapi.org/register). Enables the edition, categories and AI grounding. Politics uses keyword filtering. |
| WEATHER_API_KEY | Get a key from [WeatherAPI](https://www.weatherapi.com/). Requests up to seven days. Available days depend on the plan. |
| GEMINI_API_KEY / GEMINI_MODEL | Use a private [Google AI Studio](https://aistudio.google.com/) key and the exact enabled model ID. The example uses gemini-3.5-flash-lite. There is no model fallback. |

For a **fresh database** run the following from news_portal. For an existing database back up first and review pending migrations with `python manage.py migrate --plan`. The redesign needs no new schema.

```bash
python manage.py migrate
python manage.py createsuperuser
```

Start development or verify the application with the environment active.

```bash
python manage.py check
python manage.py test
python manage.py runserver
```

Visit http://127.0.0.1:8000/. Tests create a separate database and mock external API calls. Missing keys leave the relevant feature offline.

## Accounts and publishing

Custom email accounts store Django password hashes. Their session name and email must match an existing user. Google uses django-allauth and the Django user session. Both can publish. Log out with the CSRF-protected form.

For Google sign-in create a web OAuth client in Google Cloud, configure the consent screen and authorize the exact callback, for example `http://127.0.0.1:8000/accounts/google/login/callback/`. In /admin/ set the Sites domain to the matching host and port, check SITE_ID and add one Google Social Application with the client ID and secret assigned to that site. Use HTTPS for deployed domains. Google sign-in requires that setup. Store secrets outside source control.

Publish a blog with a JPEG, PNG or WebP image up to 5 MB and 20 megapixels. Existing title URLs remain available. New links use post IDs. Comments display the submitted name and message. Manage live channels in the admin with trusted YouTube embed codes. Only recognized YouTube embed sources render.

## AI and privacy

- Ask about available reports, select English, Hindi or Hinglish, or ask for a simpler follow-up. The assistant uses up to five relevant headlines or a single cached story ID. It has no browsing tools. Dates and publisher links come from server records. Check the originals before relying on summaries.
- The daily briefing is opt-in. GET /api/ai/briefing/ reads cache only. POST /api/ai/briefing/refresh/ generates a briefing with a ten-minute refresh cooldown. POST /api/ai/chat/ and /api/ai/summarize/ accept JSON and require CSRF. Summary inputs are limited excerpts. The app does not retrieve full articles or bypass publisher controls.
- Google receives question text, selected excerpts and up to two prior exchanges. No Django account or session fields are included. Sensitive-pattern filters are incomplete. Never type private data. Clear resets the visible discussion and starts the next chat without previous turns. Prior server entries can remain until expiry. Review provider data terms before use. Location lookup is optional. Rounded coordinates go through the weather URL and can appear in access logs.
- Defaults allow four requests per session and eight per IP per minute, with twenty generation attempts per day per cache. AI_SESSION, AI_IP, AI_DAILY, AI_INPUT (500 characters), AI_OUTPUT (600 tokens) and AI_TIMEOUT (15000 ms) tune these limits. No automatic SDK retry loop. Check [pricing](https://ai.google.dev/gemini-api/docs/pricing) and project quota in AI Studio. Free access depends on project, region and model. App limits cannot guarantee zero charges on a billed account.

## Project map

| Path | Purpose |
| --- | --- |
| news_portal/settings.py and urls.py | Environment, middleware and routing |
| news_app/models.py and migrations/ | SQLite-backed accounts, posts, comments and streams |
| news_app/views.py | Page views, forms, session checks and weather display |
| news_app/services/ | NewsAPI, WeatherAPI, Gemini, caches and request limits |
| Template/ | Shared Django templates, page layouts and components |
| news_app/static/global.css and global.js | Theme, responsive components, motion, native dialogs and interactions |
| Statics/ | Uploaded media |
| news_app/tests.py | Isolated Django regression suite |

## Moving data and deploying

GitHub synchronizes committed source. **It does not automatically synchronize local SQLite databases or ignored uploads.** Stop all writers before taking a consistent SQLite backup. Transfer the backup, matching Statics/ uploads and configuration separately through encrypted storage with restricted access. Check for existing files before restoring. Keep a rollback copy and verify media links and OAuth site settings. Some existing assets may already be tracked. Inspect git status before staging. Do not commit personal uploads, .env, credential JSON or databases.

Work on frontend-redesign. Check `git branch --show-current`, review the diff and run tests before staging selected files. Keep main and backup-original intact. Use a reviewed pull request when ready.

For public deployment, rotate previously exposed credentials, review dependency support and security updates, disable debug, configure HTTPS, secure proxy headers, trusted domains and CSRF origins. Run `python manage.py check --deploy`. Use a production WSGI or ASGI server, configure STATIC_ROOT and collectstatic, isolate uploaded files and back up a shared database. Review API redistribution rights and plan eligibility before launch.

Local memory cache is per process and disappears on restart. News is cached for 30 minutes, weather for 15, article records for two hours, summaries and briefings for one hour, chat answers for five minutes and conversation context for ten. For multiple workers install the redis Python package and set CACHE_URL to a private Redis instance with access controls. Use a dedicated cache, monitor eviction and enforce provider-side quotas. Apply upstream request and upload limits, login throttling and abuse controls. Configure trusted proxy handling for REMOTE_ADDR. Cache counters are best-effort and are unsuitable for billing enforcement.

## Automatic live news

Enable YouTube Data API v3 in the Google Cloud project and set YOUTUBE_API_KEY in the private .env beside manage.py. Restrict the server key to this API and appropriate server IPs where available. Never place it in templates. Restart Django after changing environment values. No additional dependencies or schema changes are needed.

Open /live/ or scroll to the homepage channel guide. The browser sends a CSRF-protected POST to /live/update/. On a cold cache the first discovery may take several seconds. The homepage loads thumbnails only. The player does not request autoplay. Location, age and publisher policies can still prevent playback. Use Watch on YouTube when needed.

### Channel administration

Edit youtube_channels.txt beside manage.py. Each line contains an official channel ID, language (English, Hindi or Marathi) and display name separated by vertical bars. Prefix a line with # to disable it. Use a trusted publisher's own YouTube link and confirm the channel ID and identity with [channels.list](https://developers.google.com/youtube/v3/docs/channels/list) using forHandle and part=snippet,status. Check the returned public channel and publisher before adding it. Editing this file changes the server allowlist. Invalid entries are skipped. The discovery service searches only these IDs. Language is assigned per channel.

A search returns up to three candidates per channel. The server checks video ownership, public visibility, actual start, live status, absence of an end time and embedding permission in batches of up to 50. It displays one qualifying stream per channel. Discovery can miss a new broadcast until the next sweep. LIVE expires after 90 seconds. A saved guide gives the last check time and does not claim current availability. Listings older than 24 hours are hidden. If there are no usable rows, trusted manual YouTube embeds from LiveStream in Django admin are offered separately as unverified listings.

### Quota and storage

The default YOUTUBE_DAILY_SEARCHES is 78. YOUTUBE_DAILY_REQUESTS is 900 including searches. Verify both against your project's [YouTube quota](https://developers.google.com/youtube/v3/determine_quota_cost) and reduce them if other apps use the same project. The app cannot see external consumption. It does not enable billing.

The search allowance is capped at half the total request budget. Divide that allowance by the number of channels and round down to get full discovery rounds per day. With 13 channels this permits six rounds spaced four hours apart. The remaining budget determines the minimum batch verification interval (106 seconds by default). Checks are demand-driven. The manual button is limited to once per minute across visitors and respects the same schedule. A channel list too large for one round disables automatic discovery until the budget or list changes. Quota errors suspend further calls until the next Pacific calendar day. Transient failures use a five-minute cooldown. Requests are reserved before sending, so interrupted rounds may consume local budget conservatively.

The ignored .youtube/ directory holds the shared guide, counters and writer lock. Keep it private, writable and persistent between restarts. Do not delete it to refresh results. Workers need the same directory and reliable OS-level locking. Separate hosts with independent storage each enforce their own budget. Use a centralized quota store or a single discovery host before scaling horizontally. Automated tests isolate state and mock the API. Run python manage.py test news_app.test_youtube for the focused suite.
