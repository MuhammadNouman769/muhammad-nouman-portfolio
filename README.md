# Muhammad Nouman — Portfolio

A production-focused personal portfolio and content-management system built with Django 5.2. It provides a public portfolio, a private dashboard, visitor analytics, email campaigns, bookings, estimates, book sales, and a local keyword chatbot.

## Highlights

- **Public portfolio** — home, about, experience, skills, services, projects/case studies, blog, books, testimonials, and contact pages
- **Custom dashboard** — no separate admin UI for day-to-day work; manage content, visitors, messages, subscribers, orders, bookings, finance, and settings
- **Portfolio CMS** — publish projects, skills, experience, services, education, blog posts, books, testimonials, and profile details
- **Community engagement** — asynchronous likes on projects, case studies, blog posts, books, book reviews and replies; comments and threaded replies on projects and articles
- **Visitor analytics** — page views, referrer and UTM data, device/browser/OS details, country, IP handling, live activity, filters, and CSV exports
- **Contact and lead capture** — validated contact form, honeypot protection, throttling, inbox replies, call bookings, and project estimates
- **Search and API** — site-wide search, API playground, and public read-only API v1 endpoints
- **Subscriber campaigns** — subscriber management, one-click unsubscribe, test emails, and automatic notification emails for new posts/case studies
- **Book store** — book catalogue, reviews, PDFs, payments, download links, and payment webhook support
- **SEO and sharing** — canonical URLs, Open Graph/Twitter metadata, JSON-LD, sitemap, robots.txt, privacy page, and custom error pages
- **Responsive experience** — desktop and mobile layouts, light/dark themes, reduced-motion support, and an animated lamp-themed landing experience
- **Production-ready delivery** — Docker, Gunicorn, WhiteNoise, nginx, systemd, and PythonAnywhere examples

## Technology

- Python 3.12+
- Django 5.2
- SQLite for the default setup; PostgreSQL supported through environment variables
- Pillow for image handling
- PyMuPDF for protected in-browser book previews
- ReportLab for PDF reports
- WhiteNoise for static assets
- Gunicorn for WSGI serving
- Docker and Docker Compose

## Project structure

```text
core/           Django settings, root URLs, middleware-adjacent context and core views
apps/           Django applications for the public site and dashboard features
templates/      Shared and public templates
static/         Source CSS, JavaScript, images, and web manifest
staticfiles/    Generated collected static files
media/          Uploaded public images and files
private_media/  Private PDFs and payment receipts (not exposed through MEDIA_URL)
deploy/         nginx, systemd, Gunicorn, and PythonAnywhere deployment helpers
docker-compose.yml
Dockerfile
requirements.txt
.env.example
```

## Main applications

| Application | Purpose |
| --- | --- |
| `home`, `about`, `experience`, `skills`, `services` | Public profile and résumé sections |
| `projects`, `blog`, `books` | Case studies, articles, and digital book catalogue |
| `testimonials`, `booking`, `estimator` | Social proof, call scheduling, and project pricing requests |
| `contact`, `subscribers`, `chatbot` | Lead capture, newsletter subscribers, and local keyword support |
| `analytics`, `dashboard` | Visitor tracking and private content operations |
| `sitesearch`, `playground` | Search and public API documentation/playground |
| `finance` | Dashboard income and expense tracking |
| `siteconfig` | Editable profile and website settings |

## Public routes

| Route | Feature |
| --- | --- |
| `/` | Portfolio home page |
| `/about/` | About page |
| `/experience/` | Work experience |
| `/projects/` | Project index and project detail pages |
| `/blog/` | Blog index and article pages |
| `/books/` | Books, book reviews, purchases, and downloads |
| `/services/` | Services |
| `/skills/` | Skills and tools |
| `/contact/` | Contact form |
| `/book-a-call/` | Call booking |
| `/estimate/` | Project estimator |
| `/playground/` | API playground |
| `/api/v1/` | Public read-only API |
| `/search/` | Search results |
| `/privacy/` | Privacy page |
| `/health/` | Health check endpoint |
| `/sitemap.xml`, `/robots.txt` | SEO endpoints |

The dashboard URL defaults to `/dashboard/` and can be changed with `DASHBOARD_URL`.

## Local setup

### 1. Create an environment

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
py -3.12 -m venv venv
venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy the example file:

```bash
cp .env.example .env
```

Set at least `SECRET_KEY`, `ALLOWED_HOSTS`, `SITE_URL`, and `CSRF_TRUSTED_ORIGINS`. For local development, `DEBUG=True` and `SECURE_SSL_REDIRECT=False` are normally suitable.

Generate a Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

A complete list of supported settings is available in [.env.example](.env.example).

### 3. Initialize the database

For an existing SQLite database:

```bash
python manage.py migrate
python manage.py runserver
```

For a new database:

```bash
python manage.py migrate
python manage.py seed_data
python manage.py createsuperuser
python manage.py runserver
```

Open:

- Site: http://127.0.0.1:8000/
- Dashboard: http://127.0.0.1:8000/dashboard/
- Health: http://127.0.0.1:8000/health/

## Environment settings

| Variable | Purpose | Default |
| --- | --- | --- |
| `DEBUG` | Django debug mode | `False` |
| `SECRET_KEY` | Django signing key | Required in production |
| `ALLOWED_HOSTS` | Comma-separated allowed hosts | `127.0.0.1,localhost` |
| `SITE_URL` | Public origin, no trailing slash | `http://127.0.0.1:8000` |
| `CSRF_TRUSTED_ORIGINS` | HTTPS origins allowed for CSRF | Derived from `SITE_URL` |
| `DASHBOARD_URL` | Hidden/custom dashboard path | `dashboard/` |
| `ENABLE_DJANGO_ADMIN` | Expose Django admin | `False` |
| `DJANGO_ADMIN_URL` | Django admin path | `django-admin/` |
| `DB_ENGINE` | Django database backend | `django.db.backends.sqlite3` |
| `DB_NAME` | SQLite file or database name | `db.sqlite3` |
| `BEHIND_PROXY` | Trust reverse-proxy headers | `False` |
| `ANALYTICS_ENABLED` | Enable visitor tracking | `True` |
| `ANALYTICS_USE_COOKIE` | Use the anonymous visitor cookie | `True` |
| `ANALYTICS_ANONYMIZE_IP` | Store truncated IP addresses | `False` |
| `ANALYTICS_RETENTION_DAYS` | Default analytics retention period | `400` |

When using PostgreSQL, set `DB_ENGINE=django.db.backends.postgresql` plus `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`.

## Email and campaign setup

SMTP is optional. With no SMTP host, Django uses the console email backend, which prints outgoing email in the server process.

```dotenv
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=you@gmail.com
EMAIL_HOST_PASSWORD=<app-password>
DEFAULT_FROM_EMAIL=Muhammad Nouman <you@gmail.com>
EMAIL_USE_TLS=True
```

The dashboard supports test emails, subscriber campaigns, and campaign unsubscribe links.

## Analytics and privacy

Visitor middleware records pages, referrers, UTM parameters, browser/device/OS information, country, and IP-derived data. Staff visits are excluded by default. Bots are marked separately and excluded from normal charts.

Privacy controls:

- `ANALYTICS_USE_COOKIE=False` disables the anonymous visitor cookie
- `ANALYTICS_ANONYMIZE_IP=True` stores truncated IP addresses
- `python manage.py prune_analytics` removes old analytics records

The retention period can be configured through `ANALYTICS_RETENTION_DAYS` or the management command's `--days` argument.

## Content seeding

Seed commands are intended for local setup or demo environments:

```bash
python manage.py seed_data       # base profile and initial content
python manage.py seed_projects   # sample/resume projects
python manage.py seed_blog       # sample blog posts
python manage.py seed_books      # sample books
python manage.py seed_features   # features such as testimonials and booking/estimate options
python manage.py seed_dummy      # larger design and QA dataset
```

Some seed commands support `--remove` or `--force`; inspect `python manage.py help <command>` before running them against existing data.

Do not run demo seed commands on a live database unless you reviewed and accept the imported content.

## Tests

Run the Django test suite:

```bash
python manage.py test apps
```

Run all tests, including core tests:

```bash
python manage.py test
```

Useful focused test commands:

```bash
python manage.py test apps.blog
python manage.py test apps.booking
python manage.py test apps.books
python manage.py test apps.chatbot
python manage.py test apps.dashboard
python manage.py test apps.estimator
python manage.py test apps.playground
```

## Docker

Build and start the stack:

```bash
cp .env.example .env
# Edit .env before starting
python manage.py migrate
# Or let Docker perform migrations automatically:
docker compose up -d --build
```

Docker Compose exposes the application on port `8000`, mounts `db.sqlite3` and `media/`, and uses `.env` for configuration.

Manual container start:

```bash
docker build -t noumanportfolio .
docker run --env-file .env -p 8000:8000 \
  -v "$PWD/db.sqlite3:/app/db.sqlite3" \
  -v "$PWD/media:/app/media" \
  noumanportfolio
```

## Production deployment

### Linux VPS with nginx

1. Clone the project and install dependencies.
2. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`, real `ALLOWED_HOSTS`, HTTPS `SITE_URL`, and CSRF origins.
3. Set `DEBUG=False` and `BEHIND_PROXY=True` when serving behind nginx or a CDN.
4. Run migrations and collect static files:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

5. Configure Gunicorn using `deploy/gunicorn.conf.py`.
6. Use `deploy/portfolio.service` for systemd.
7. Use `deploy/nginx.conf` as the nginx base configuration.
8. Enable HTTPS with your certificate provider (for example, Certbot).
9. Submit `/sitemap.xml` to Google Search Console and complete dashboard SEO settings.

Example command:

```bash
gunicorn core.wsgi:application -c deploy/gunicorn.conf.py
```

### PythonAnywhere

The repository includes `deploy/pa_update.sh` for pull, dependency install, migration, static collection, and web-app reload.

Typical first setup:

```bash
cd ~/muhammad-nouman-portfolio
git pull origin main
python manage.py migrate
python manage.py collectstatic --noinput
```

Configure the PythonAnywhere Web tab with:

- Source directory: repository directory
- Virtual environment: project virtualenv
- WSGI module: `core.wsgi`
- Static URL `/static/`: repository `staticfiles/`
- Media URL `/media/`: repository `media/`

## Maintenance

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py prune_analytics --days 400
python manage.py check --deploy
```

Before production deployment, run:

```bash
python manage.py test
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
```

## Payment webhook

The books application exposes a webhook endpoint for payment-forwarding integrations:

```text
POST /books/payments/webhook/
Header: X-Webhook-Secret: <your secret>
```

Example JSON using a transaction ID and amount:

```json
{"transaction_id":"ABC123456","amount":200}
```

Or SMS-style text:

```json
{"message":"Payment received: ABC123456, Rs. 200"}
```

Configure the webhook secret and automatic approval option in dashboard Site settings. The endpoint accepts only matching, valid payment notices and should be protected with a strong secret.

## Chatbot

The chatbot uses lightweight local keyword retrieval over published portfolio content. It requires no AI API or external package. Results are cached for a short period and responses include relevant internal links. It can also collect subscriber names and email addresses after answering questions.

## Security notes

- Keep `SECRET_KEY` private and unique per environment.
- The Django admin is disabled by default.
- The dashboard URL is configurable and should be kept private, but it is not a substitute for authentication.
- Uploaded public files are limited in the application settings; private book PDFs and receipts remain outside `MEDIA_URL`.
- Contact and booking endpoints include validation and abuse controls.
- Production HTTPS settings are activated when `DEBUG=False` and `SITE_URL` uses HTTPS.
- Never commit `.env`, database credentials, private media, or real analytics data.

## Contributing

1. Create a feature branch.
2. Keep changes focused and Django-compatible.
3. Add or update migrations for model changes.
4. Add tests for new behavior.
5. Run migrations, checks, and tests before opening a pull request.
