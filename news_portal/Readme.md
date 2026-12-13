# DailyUpdates 2.1

A Django news reader with publisher links, a multilingual AI assistant, city forecasts, live YouTube channels and community writing. The home edition merges Global Voices and Wikimedia Diff RSS headlines, newest first. Search filters that edition locally. Hero and Featured prioritize credited photos within 72 hours of the newest matching article. Featured gives each available publisher a slot before filling the rest in ranked order. Latest and ticker stay chronological.

## Run a local copy

Use Python 3.13 and Git. From Git Bash on Windows, substitute your own remote URL for REPOSITORY_URL. On another laptop, first make sure the branch and your intended changes have been pushed.

```bash
git clone --branch production-deployment REPOSITORY_URL DailyUpdates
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
| SITE_ID | Defaults to 2 for local development. Match the Sites record on a fresh installation. |
| NEWS_PROVIDER / NEWS_API_KEY | RSS is the default and needs no key. Only local DEBUG development can select newsapi with a key for a headline preview. |
| WEATHER_API_KEY | Get a key from [WeatherAPI](https://www.weatherapi.com/). Requests up to seven days. Available days depend on the plan. |
| GEMINI_API_KEY / GEMINI_MODEL | Use a private [Google AI Studio](https://aistudio.google.com/) key and the exact enabled model ID. The example uses gemini-3.5-flash-lite. There is no model fallback. |

For a **fresh database** run the following from news_portal. For an existing database back up first and review pending migrations with `python manage.py migrate --plan`. The deployment changes add no app migrations.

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
| news_app/services/ | RSS, optional development NewsAPI, WeatherAPI, Gemini, caches and request limits |
| Template/ | Shared Django templates, page layouts and components |
| news_app/static/global.css and global.js | Theme, responsive components, motion, native dialogs and interactions |
| Statics/ | Uploaded media |
| news_app/tests.py | Isolated Django regression suite |

## Moving data and deploying

GitHub synchronizes committed source. **It does not automatically synchronize local SQLite databases or ignored uploads.** Stop all writers before taking a consistent SQLite backup. Transfer the backup, matching Statics/ uploads and configuration separately through encrypted storage with restricted access. Check for existing files before restoring. Keep a rollback copy and verify media links and OAuth site settings. Some existing assets may already be tracked. Inspect git status before staging. Do not commit personal uploads, .env, credential JSON or databases.

Work on production-deployment. Check `git branch --show-current`, review the diff and run tests before staging selected files. Keep main and backup-original intact. Use a reviewed pull request when ready.

For public deployment, rotate previously exposed credentials, review dependency support and security updates, disable debug, configure HTTPS, secure proxy headers, trusted domains and CSRF origins. Run `python manage.py check --deploy`. Use a production WSGI or ASGI server, configure STATIC_ROOT and collectstatic, isolate uploaded files and back up a shared database. Review API redistribution rights and plan eligibility before launch.

Local memory cache is per process and disappears on restart. RSS is cached for one hour, weather for 15, article records for two hours, summaries and briefings for one hour, chat answers for five minutes and conversation context for ten. For multiple workers set CACHE_URL to a dedicated private Redis instance with TLS and access controls. Use a dedicated cache, monitor eviction and enforce provider-side quotas. Apply upstream request and upload limits, login throttling and abuse controls. Configure trusted proxy handling for REMOTE_ADDR. Cache counters are best-effort and are unsuitable for billing enforcement.

## Automatic live news

Enable YouTube Data API v3 in the Google Cloud project and set YOUTUBE_API_KEY in the private .env beside manage.py. Restrict the server key to this API and appropriate server IPs where available. Never place it in templates. Restart Django after changing environment values. No additional dependencies or schema changes are needed.

Open /live/ or scroll to the homepage channel guide. The browser sends a CSRF-protected POST to /live/update/. On a cold cache the first discovery may take several seconds. The homepage loads thumbnails only. The player does not request autoplay. Location, age and publisher policies can still prevent playback. Use Watch on YouTube when needed.

### Channel administration

Edit youtube_channels.txt beside manage.py. Each line contains an official channel ID, language (English, Hindi or Marathi) and display name separated by vertical bars. Prefix a line with # to disable it. Use a trusted publisher's own YouTube link and confirm the channel ID and identity with [channels.list](https://developers.google.com/youtube/v3/docs/channels/list) using forHandle and part=snippet,status. Check the returned public channel and publisher before adding it. Editing this file changes the server allowlist. Invalid entries are skipped. The discovery service searches only these IDs. Language is assigned per channel.

A search returns up to three candidates per channel. The server checks video ownership, public visibility, actual start, live status, absence of an end time and embedding permission in batches of up to 50. It displays one qualifying stream per channel. Discovery can miss a new broadcast until the next sweep. LIVE expires after 90 seconds. A saved guide gives the last check time and does not claim current availability. Listings older than 24 hours are hidden. If there are no usable rows, trusted manual YouTube embeds from LiveStream in Django admin are offered separately as unverified listings.

### Quota and storage

The default YOUTUBE_DAILY_SEARCHES is 78. YOUTUBE_DAILY_REQUESTS is 900 including searches. Verify both against your project's [YouTube quota](https://developers.google.com/youtube/v3/determine_quota_cost) and reduce them if other apps use the same project. The app cannot see external consumption. It does not enable billing.

The search allowance is capped at half the total request budget. Divide that allowance by the number of channels and round down to get full discovery rounds per day. With 13 channels this permits six rounds spaced four hours apart. The remaining budget determines the minimum batch verification interval (106 seconds by default). Checks are demand-driven. The manual button is limited to once per minute across visitors and respects the same schedule. A channel list too large for one round disables automatic discovery until the budget or list changes. Quota errors suspend further calls until the next Pacific calendar day. Transient failures use a five-minute cooldown. Requests are reserved before sending, so interrupted rounds may consume local budget conservatively.

When CACHE_URL is absent, the ignored .youtube/ directory holds the shared guide, counters and writer lock. Keep it private, writable and persistent between restarts. Do not delete it to refresh results. Workers need the same directory and reliable OS-level locking. Separate hosts with independent storage each enforce their own budget. Use a centralized quota store or a single discovery host before scaling horizontally. Automated tests isolate state and mock the API. Run python manage.py test news_app.test_youtube for the focused suite.

## Deploy the production-deployment branch

The Blueprint in the repository root defines one free Render Python web service. It creates no database, media account or paid add-ons. Keep the production environment separate from the development .env. Never paste secrets into YAML, screenshots, issues, shell history or Git. If a credential was ever committed, rotate it before deploying. Review media already tracked in Statics/ before sharing the repository.

### 1. Provision storage

1. Create a [Neon Free project](https://neon.com/pricing) near your Render region. Start with a new empty database and a role that can run Django migrations. In Connect choose the database, role and pooled PostgreSQL connection. Save the full URL, including its generated parameters, in Render as DATABASE_URL. Leave percent-encoded characters intact. The backend requires PostgreSQL in production, verifies the server name and certificate using system roots, disables server-side cursors for pooling and closes connections between requests. See [Neon TLS](https://neon.com/docs/connect/connect-securely).
2. In a [Cloudinary Free product environment](https://cloudinary.com/pricing) create an API key. Copy its private CLOUDINARY_URL value in the format `cloudinary://API_KEY:API_SECRET@CLOUD_NAME`. Paste just the value into Render. The server uploads validated images using unique blog_images public IDs, refuses overwrites and generates HTTPS links. No unsigned upload preset is needed. Published images are public. Test with a non-sensitive photo. Local development continues using Statics/.
3. Plan for quota counters. Without CACHE_URL the app uses one Gunicorn worker with a process-local Django cache and file-backed YouTube state. Render's local disk and memory are temporary. Restarts can reset limits. For persistence or multiple instances set CACHE_URL to a private, trusted, TLS Redis connection (`rediss://`) with persistence, enough capacity, no eviction and access restricted to this app. It holds chat context, rate limits and live guide state. A shared Redis provider can have separate costs. Enforce quotas at providers too. REMOTE_ADDR can represent a proxy, so viewers may share an IP limit. Do not blindly trust forwarded client addresses.

### 2. Set Render values

After reviewing and publishing the intended branch yourself, connect the repository in Render. Choose **New → Blueprint** and review render.yaml, or create a Web Service manually. Do not accept a paid plan if Free is unavailable.

| Field | Value |
| --- | --- |
| Branch | production-deployment |
| Runtime / instance | Python / Free |
| Root Directory | news_portal |
| PYTHON_VERSION | 3.13.18 |
| Build Command | `bash build.sh` |
| Start Command | `gunicorn news_portal.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 90` |
| Health Check Path | /healthz/ |
| Auto deploy | Off |

The build installs requirements, checks Django and dependencies, collects static assets with WhiteNoise and runs `migrate --noinput` against the configured PostgreSQL database. Review migration plans and back up Neon before future releases. Do not run build.sh as a local setup shortcut. The health endpoint checks the application process without spending API quota or opening a database connection.

| Variable | Production value |
| --- | --- |
| DEBUG | false. Render also forces debug off. |
| DJANGO_SECRET_KEY | Blueprint generates one. For manual setup use a unique random secret at least 50 characters long. Keep it stable and separate from local development. |
| DATABASE_URL / CLOUDINARY_URL | Private Neon and Cloudinary values from step 1 |
| ALLOWED_HOSTS / CSRF_TRUSTED_ORIGINS | Render supplies RENDER_EXTERNAL_HOSTNAME automatically. Its exact host and HTTPS origin are included. For custom domains add explicit comma-separated hostnames and corresponding HTTPS origins, without trailing slashes. |
| SITE_ID | 1 for a new production database. Verify the actual ID in admin. |
| WEATHER_API_KEY / YOUTUBE_API_KEY | Server keys restricted to the appropriate APIs. Provide during Blueprint setup. |
| NEWS_PROVIDER | Optional. Render always uses rss. Remove obsolete NEWSAPI_PRODUCTION_ALLOWED and NEWS_API_KEY from Render. |
| GEMINI_MODEL / GEMINI_API_KEY | gemini-3.5-flash-lite or your enabled model. Add the secret separately only for an eligible audience, region and content license. |
| CACHE_URL | Optional trusted Redis URL as described above |
| AI_SESSION / AI_IP / AI_DAILY | Defaults 4 / 8 per minute and 20 generation attempts per UTC day |
| AI_INPUT / AI_OUTPUT / AI_TIMEOUT | Defaults 500 characters / 600 tokens / 15000 ms |
| YOUTUBE_DAILY_SEARCHES / YOUTUBE_DAILY_REQUESTS | Defaults 78 / 900. Adjust to provider quota. |

The app trusts the HTTPS proxy header only on Render. The one-hour HSTS policy covers the assigned host. Django deployment checks report security.W005 and security.W021 because HSTS subdomain coverage and browser preload are intentionally off. Review ownership and HTTPS support before expanding scope.

### 3. Admin and Google login

Render Free has no interactive shell. After the first successful build, create your administrator from a temporary **local Git Bash session** with the deployment packages installed. Replace the example hostname with the actual Render hostname. These commands prompt privately for the Neon URL. They create one production admin, without copying local records. A temporary settings secret is sufficient for this one-off CLI process.

```bash
(
  export RENDER_EXTERNAL_HOSTNAME=YOUR-SERVICE.onrender.com
  export DEBUG=false SITE_ID=1
  export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
  read -rsp 'Neon database URL: ' DATABASE_URL; echo
  read -rsp 'Cloudinary URL: ' CLOUDINARY_URL; echo
  export DATABASE_URL CLOUDINARY_URL
  python manage.py createsuperuser
)
```

1. Visit `https://YOUR-SERVICE.onrender.com/admin/`. In Sites update the existing site to domain `YOUR-SERVICE.onrender.com` and display name DailyUpdates. Check the numeric ID in the edit URL against SITE_ID.
2. In Google Cloud configure the OAuth consent screen and create a Web application client. Use the exact **Authorized JavaScript origin** `https://YOUR-SERVICE.onrender.com` and **Authorized redirect URI** `https://YOUR-SERVICE.onrender.com/accounts/google/login/callback/`. Keep the trailing slash on the callback. Register a separate origin and callback for each custom domain. Keep local entries if reusing the client.
3. In Django admin open Social applications, choose Google, enter the client ID and secret, and assign the production Site. Use one Google application per site. Protect database snapshots because this table contains credentials. Configure test users or publish the consent screen as applicable.
4. Test both login methods, POST logout, publishing, comments, secure image loading after a restart, admin CSS, weather, channel switching and eligible news and AI functionality.

### 4. Optional content migration

GitHub does not synchronize local SQLite records. This release starts with empty production content. First obtain permission to transfer personal data and image rights. Back up both databases. Run these commands only on a trusted machine in local development mode, from news_portal, with no concurrent edits. Use a fresh private directory and never commit its contents.

```bash
mkdir private-export && python manage.py dumpdata news_app.user news_app.blogpost news_app.comment --output private-export/content.json
python manage.py import_content private-export/content.json
```

The second command validates locally. The file contains password hashes, email addresses and comments. Transfer it only using encrypted storage. Upload the corresponding Statics/blog_images files privately through the Cloudinary console before import. Match each public ID to the stored path without the extension, e.g. blog_images/photo for blog_images/photo.jpg. Avoid overwriting existing assets. Check sample delivery URLs.

Rehearse on a separate empty Neon branch. In the production CLI subshell above replace createsuperuser with `import_content private-export/content.json --apply` only after verifying the target. The command requires PostgreSQL, locks the three app tables, refuses nonempty tables and inserts in a transaction. It excludes Google identities, Django admin users, OAuth credentials, sessions and live channels. Google users can sign in again. Check counts, relationships and images before enabling traffic. Securely retire temporary exports following your retention policy.

### Free-use limits and troubleshooting

- [Render Free](https://render.com/docs/free) can sleep after 15 minutes of inactivity. Expect cold starts. Neon can suspend idle compute. Free storage, network and API allowances are finite.
- [NewsAPI Developer](https://newsapi.org/pricing) is for development only. Production ignores legacy overrides. Gemini is disabled for the development NewsAPI preview.
- [Gemini API terms](https://ai.google.dev/gemini-api/terms) include age, audience, territory and data-use conditions. Unpaid usage is unsuitable for a world-accessible AI client where paid service is required, including the EEA, Switzerland and UK. Do not enable Gemini on a site likely to be used by minors. Keep the key unset unless the audience and use comply. Verify WeatherAPI and YouTube attribution and permitted use before publishing.
- For missing static assets, check build logs and the exact Linux filename case. For 400/403 errors check host and CSRF lists and the browser origin. For OAuth redirect mismatch compare the complete URI and site ID. For failed uploads verify the Cloudinary environment, image type and 5 MB limit. For database failures check Neon hostname, credentials, URL encoding and certificate trust. Never disable TLS verification.
- Run `python check_production.py` locally in the deployment environment for offline production settings, redirect, static delivery, database driver and mocked image checks. This writes generated staticfiles/ only. Never run Django tests with real production database settings.

## RSS sources and reuse

The allowlist and rights registry live in news_app/services/publishers.py. All 12 English RSS endpoints yielded usable records in a local check on 13 December 2026. Homepage, Topics and General use Global Voices worldwide and India plus Wikimedia Diff worldwide. India and International each combine both publishers' relevant feeds. The International page covers worldwide feeds, which may include India. Global Voices supplies technology, business, sport, film and music (Entertainment), science, health and politics. These editorial and community stories can be weeks apart. All dates are UTC.

| Publisher | Permission and implementation |
| --- | --- |
| [Global Voices](https://globalvoices.org/about/global-voices-attribution-policy/) | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) allows attributed adaptations of original text except where marked otherwise. Credit author, link the original and license, and label excerpts. The general adaptation right is the basis for Gemini processing, with no separate AI endorsement. |
| [Wikimedia Diff](https://diff.wikimedia.org/editorial-guidelines/) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) covers original text unless otherwise noted. Excerpts retain this license and link to author credit, source and license. AI is disabled for Diff in this application. |

### Article photos

[Photo audit and source links](PHOTO_REVIEW.md) cover 29 distinct Global Voices stories. A photo URL never conveys permission by itself. Global Voices uses automated per-image checks. The reader uses the publisher-hosted lead rendition with its original aspect ratio. It checks WordPress captions against the linked Wikimedia Commons file's artist, CC BY or BY-SA license, and restrictions via the fixed MediaWiki API. Explicit Global Voices photo credits under CC BY 3.0 can also qualify. Resizing and possible publisher crops are disclosed. Follow the photographer link to the file record or the credited original post. A separate file credit is required even when the article text is open. For Wikimedia Diff the manually reviewed registry in news_app/services/diff_photos.json pairs an exact article URL with its exact lead image URL and a verified credit. See [the live review](LIVE_REVIEW.md). New or changed pairs stay text-only until a reviewer matches the article photo credit to the Commons file and confirms the specific license and attribution. No extra page fetches are needed at runtime. Diff AI processing remains off.

RSS media:content, media:thumbnail, image enclosures and embedded HTML are inspected. Bare URLs without verifiable caption evidence remain ineligible. When no usable RSS image URL exists, the reader can check a public, dated Global Voices article for og:image and a matching caption. This is limited to one candidate per cold feed and a shared eleven-second page cooldown. Recheck robots.txt before changing access. One Commons metadata request can check up to twelve files per cold feed. Successful checks cache for 24 hours and negative Commons checks for 15 minutes. The existing edition cache also applies. Server-side requests reject redirects, oversized responses and unapproved origins. Browsers request approved images directly with no referrer. Publisher availability, browser caching, and hotlink policies affect delivery.

The reader cannot guarantee the publisher's caption is correct or catch every rights exception. Unverified, unavailable and failed photos render as text-only stories. The service retains the fallback field for compatibility but templates require verified photo metadata before emitting an image. The old category SVGs are unused by article cards. The general article license and Gemini review are separate. Neither captions, image bytes nor article bodies are sent to Gemini. Only eligible RSS metadata and excerpts, chat history and user questions are used. Publisher attribution is assembled on the server.

PIB's tested RSS endpoint redirected to an error page. Mongabay India provided XML, but [Mongabay's no-derivatives terms](https://news.mongabay.com/copyright/creative-commons/) require a separate review for this excerpt workflow. NASA returned a mixed feed, and the [media guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/) did not establish blanket clearance for all text. UN News and The Conversation were left out because their current feed and excerpt permissions could not both be verified.

### Caching

Each page uses one to three feeds. Per process, three threads handle cold misses with a shared ten-second wait budget and no scheduled tasks. Each response is capped at 768 KiB. Read timeouts and a streaming deadline limit downloads, although DNS and ongoing socket reads can outlast the page wait. Successful feeds cache for one hour, failures for five minutes and last good rows for six hours. Article references cache for two hours subject to eviction and restart. Publisher filtering and search run over the current edition only. Canonical links and normalized headlines catch exact duplicates, not independently worded reports.

### Local verification and release

- Use a local DEBUG SQLite environment with CACHE_URL unset and no production services. Run `python manage.py test news_app` and `python check_production.py`. The production smoke script uses placeholders and writes collected files locally.
- Optional layout QA uses local Edge and Playwright in the development venv only. Run `python check_layout.py` to render fixture pages with an in-memory SQLite database and intercepted browser requests. The live screenshots in preview/ were collected separately from a local Django server with live feeds. Preview files do not belong in static storage.
- For a read-only live publisher check use the following command from the local environment.

```sh
python manage.py shell -c "from news_app.services.rss import ALLOWED, download; print([(url, len(download(url))) for url in sorted(ALLOWED)])"
```

After approval, record the current successful Render deploy and commit. Review the branch diff and tests, then merge only the approved changes into production-deployment and manually deploy the approved commit. Use the existing build and start commands with RSS and DEBUG=false. No new variables, services or database migrations are needed. Verify healthz, hashed fallback, original photo URLs and credits, both regions, search, publisher links, and eligible AI results. If checks fail, restore the recorded successful Render deploy using Rollback, verify health and static assets, and revert the release in Git before the next deploy. No database restoration is required for this change.
