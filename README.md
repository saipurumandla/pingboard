# pingboard

Checks if your sites are up and sends an email or a Slack message when one goes
down.

- own interval for each site, from 1 minute to 1 hour
- checks web pages (status code, text in the page), open ports and dns records
- response time of every check, as a chart
- uptime of the last day, week, month and year, and a list of outages
- warning 14 days before a certificate ends
- maintenance without alerts
- public status page that shows only name and state, and your notes about
  incidents
- all checks of a site as CSV file
- JSON API to read the state from other programs

It is one Flask app with a SQLite file. The checks run inside the app, no cron.

## Install with Docker

The image has no config and no data in it. Both are in one folder, the user in
the container has the id 1000 and must be able to write there:

    git clone <this repo> pingboard
    cd pingboard
    mkdir data
    cp config.yaml.sample data/config.yaml
    docker-compose build
    docker-compose run --rm pingboard flask password

Edit `data/config.yaml`, then start it:

    docker-compose up -d

It runs on http://127.0.0.1:8000/. Put a proxy with https in front if others use
it. The pages are in UTC, write `TZ=Europe/Berlin` in a file `.env` for another
time zone.

The database is made and updated at every start. Other commands work like this:

    docker-compose exec pingboard flask backup /data

## Install without Docker

| Python | |
|---|---|
| 3.8 | works, the tests run on it |
| 3.6, 3.7 | should work, not tested any more |
| 3.5 and older | does not start |
| 2.7 | last version for it is the tag `v3.0.0` |

    git clone <this repo> pingboard
    cd pingboard
    python3 -m venv env
    . env/bin/activate
    pip install -r requirements.txt
    cp config.yaml.sample config.yaml
    chmod 600 config.yaml

    export FLASK_APP=pingboard
    flask db upgrade
    flask password

Put the hash from the last command in `config.yaml`, and any long random text as
`secret_key`. Then start it:

    python wsgi.py

Open http://127.0.0.1:5000/, log in and add your sites.

For a real server use gunicorn and nginx, all steps are in `docs/install.md`.

## Config

Everything is in `config.yaml`. It has passwords, so it is not in git.

| Name | What it is |
|---|---|
| `admin_password_hash` | made with `flask password` |
| `secret_key` | signs the login cookie, change it to log out everybody |
| `https` | `yes` when nginx has https |
| `allow_private` | `yes` to check sites in your own network |
| `keep_days` | how long every check is kept, normal is 90 |
| `mail` | mail server and who gets the mails |
| `slack` | url of an incoming webhook |

Without the `mail` or `slack` part these alerts are off. Restart after a change.

## How it works

- A web page is ok when it answers with status 200 in 10 seconds. Redirects are
  followed. You can choose other status codes.
- A port is ok when it can be opened. A dns record is ok when it exists, or when
  it has the value you want.
- A failed check is repeated once after 3 seconds. Only the second result counts.
- Up to 10 checks run at the same time, but never more than 2 on one host.
- You get one alert after two failed checks in a row, and one when the site is
  back. Every site can choose mail, Slack or nothing.
- In a maintenance the site is checked but sends no alerts. If it is still down
  at the end, the alert goes out then.
- If the mail server or Slack is down, the alert is sent on a later check.
- Private addresses like 10.0.0.5 or localhost are blocked, also after a
  redirect, until you set `allow_private`.
- Uptime is ok checks of all checks. Times without checks do not count.
- Old checks are deleted after `keep_days`. The total for each day stays, so you
  still see the uptime of the last 12 months.
- Times in the database, the mails and the log are UTC. The pages show server
  time.

## API

`/api/status` is the public status page as JSON. It needs no token:

    {"state": "down", "time": "2019-04-20T15:00:00Z",
     "sites": [{"name": "shop", "state": "up"}, {"name": "blog", "state": "down"}]}

A state is `up`, `down`, `maintenance`, `unknown` (no new check) or `paused`.
The first one is the worst state of all sites.

The rest needs a token. Make one on the page "API tokens" and send it as a header:

    curl -H "Authorization: Bearer TOKEN" https://status.example.com/api/sites

- `/api/sites` all sites with the last check
- `/api/sites/1/checks` the last 100 checks, `?before=ID` gives older ones

A token can only read.

`/badge/1.svg` is a small image with the uptime of the last 30 days. It works only
for public sites, the address is on the page of the site.

`/health` needs no token. It answers 200 when the database can be read and the
checks are running, if not 503. The Docker image uses it.

## Update from an old version

Make a copy of `pingboard.db` first, or run `flask backup`.

With Docker:

    git pull
    docker-compose up -d --build

Without Docker:

    git pull
    pip install -r requirements.txt
    export FLASK_APP=pingboard
    flask db upgrade

Then restart it. `CHANGELOG.md` has the list of changes. Things to know:

- To move to Docker, put `config.yaml` and `pingboard.db` in the folder `data`.

- Python 2 does not work any more. Make a new `env` with Python 3.8. The database
  and the config stay the same.
- Checks older than 90 days are deleted at the first start. Set `keep_days` in
  `config.yaml` before, if you want them longer.
- Remove the old cron line, the app does the checks now.
- `pingboard.py` and `web.py` are gone. Use the `flask` commands below and
  `wsgi.py`.
- If you check sites in your own network, set `allow_private: yes`.
- Sites from a very old `sites.yaml` can be imported with
  `flask import sites.yaml`. Move the `mail` part to `config.yaml`.

## Commands

    flask check            check all sites once, when the app is not running
    flask report -n 50     last checks of every site
    flask import FILE      read sites from a yaml file, others are paused
    flask backup FOLDER    copy the database, works while the app is running
    flask password         make a password hash
    flask db upgrade       update the database

## Tests

    pip install -r requirements-dev.txt
    pytest
    flake8

`tox` does the same in a clean environment.
