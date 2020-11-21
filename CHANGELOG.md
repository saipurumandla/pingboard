# Changelog

## 5.0.0, 2020-11-21

- Docker image and compose file
- up to 10 checks at the same time, 2 for one host
- a failed check is repeated once
- incident notes on the public page
- badge with uptime, CSV export, `/health`
- security headers
- Flask 1.1, Python 3.8
- gunicorn stops when the config is wrong, before it tried again without end

## 4.0.0, 2019-11-30

- Python 3.6, Python 2 is dropped
- port and dns checks
- warning before a certificate ends
- old checks are deleted after 90 days, daily totals stay
- JSON API with tokens
- `flask backup`

## 3.0.0, 2017-10-28

- the app runs the checks, cron is not needed
- own interval, status codes, text and alerts for each site
- Slack alerts, outages, maintenance, chart
- private addresses are blocked, see `allow_private`
- SQLAlchemy and migrations, run `flask db upgrade`

## 2.0.0, 2016-02-27

- web pages with login and a public status page
- uptime, sites are in the database

## 1.0.0, 2014-12-20

- script for cron with mail alerts
