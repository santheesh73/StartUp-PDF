# Deployment

`docker-compose.prod.yml` starts three programs: the API, the worker and the website.

`python scripts/check.py docker` builds the images, starts them with test keys, waits until they are
ready and removes them again. It needs the ports 3000 and 8000. GitHub runs it for every pull request
and every push to `main`. It does not process a document, so try some tools yourself before you publish the system.

## Settings

| Variable | Meaning |
| --- | --- |
| `AUTH_SECRET_KEY` | Signs sign-in tokens. Random, at least 32 characters. |
| `JOB_SECRETS_KEY` | Encrypts the settings of waiting jobs. Random, different from the other key. |
| `SITE_ORIGIN` | Address of the website, such as `https://pdf.example.com`. |
| `PUBLIC_API_URL` | Address of the API as browsers see it, ending in `/api/v1`. |
| `TRUSTED_PROXIES` | Networks of your own proxies, such as `["10.0.0.0/8"]`. Without it, everyone behind the proxy shares one rate limit. |
| `METRICS_TOKEN` | Optional, at least 32 characters. Turns on `/api/v1/metrics`. |
| `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL` | Optional. Without them, the two AI tools answer 503. |

Create each key with:

```bash
openssl rand -base64 48
```

The programs refuse to start if a key is missing, short or used twice, or if `AUTH_REQUIRED` is not
true. `backend/.env.example` lists all other settings.

## Rules for the installation

- Put a proxy with HTTPS in front of the API and the website. Do not publish the ports 3000 and 8000
  themselves.
- The website and the API must be parts of one domain, such as `www.example.com` and
  `api.example.com`. Otherwise the browser does not send the sign-in cookie.
- The API and all workers must share the storage volume and the database file in it. SQLite needs a
  local disk, so all of them run on one machine.
- The worker needs up to 2 GB of memory for each job, and runs 4 jobs at a time. Change
  `JOB_MEMORY_LIMIT_MB` and `MAX_CONCURRENT_JOBS` for a smaller machine.
- Block connections from the worker to your internal network if you can. The converters already refuse
  all requests, so this is a second barrier.

## Start and update

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

The database updates itself at the start. A worker that is stopped gives its jobs back, and the next
one runs them. To go back to an older version, check out its tag and run the same command. Before an
update, copy the storage volume while the programs are stopped, because an older version may not
understand a newer database.

## Watch it

| Address | Meaning |
| --- | --- |
| `/api/v1/health/live` | The API answers. |
| `/api/v1/health/ready` | 503 if the database, the storage, the PDF engine or every worker is down. The answer names what is missing. |
| `/api/v1/metrics` | Numbers in the Prometheus format, with `Authorization: Bearer <METRICS_TOKEN>`. |

The metrics count jobs by tool and outcome, their seconds, the queue and its oldest job, stored bytes,
free disk space, running workers and the last sign of life of a worker. Failure rate:

```text
sum(rate(startup_pdf_jobs_total{outcome!~"succeeded|cancelled"}[1h])) / sum(rate(startup_pdf_jobs_total[1h]))
```

Refusals that are the user's to fix, such as `PASSWORD_REQUIRED`, are outcomes of their own. The ones
to watch are `PROCESSING_FAILED`, `PROCESSING_TIMEOUT`, `OUT_OF_MEMORY`, `WORKER_LOST` and names that
end in `_UNAVAILABLE`.

## Mobile app

1. Create a key for the store once, and keep it and its password safe. Without it, the app can never be
   updated. The command is in `mobile/android/key.properties.example`.
2. Copy that file to `key.properties` and fill it in. Git ignores it.
3. Raise `version` in `mobile/pubspec.yaml` for every release.
4. Build:

```bash
cd mobile && flutter build appbundle --release
```

iOS needs a Mac with Xcode and an Apple developer account. The project is in `mobile/ios`, and has not
been built yet.
