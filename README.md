# pingboard

Checks if your sites are up and sends an email or a Slack message when one
goes down.

It is a small Flask app that checks the sites and saves the results
in a SQLite file.

## Install

Needs Python 2.7.

    git clone <this repo> pingboard
    cd pingboard
    pip install -r requirements.txt
    cp config.yaml.sample config.yaml
    chmod 600 config.yaml

    export FLASK_APP=pingboard
    flask db upgrade

The last command makes the database. Run it again after every update.

Edit `config.yaml` and put your mail server there. The file has a password, so
it is not in git. Without the `mail` part no mail is sent. For Slack make an
incoming webhook and put the url in the `slack` part.

Sites are in the database. Write them in a yaml file and import it:

    cp sites.yaml.sample sites.yaml
    flask import sites.yaml

You can import again after a change. A site that is not in the file any more is
paused, the history stays.

Old version had sites and mail in `sites.yaml`. Rename it to `config.yaml` and
run `flask import config.yaml` once.

Try it:

    flask check

## Start

    python wsgi.py

Starts the checks and the web pages on http://127.0.0.1:5000/. There you see
status, history and uptime. You can
add, edit and pause sites there. It needs two lines in `config.yaml`:

- `admin_password_hash`, run `flask password` to make it. Only the hash is saved.
- `secret_key`, any long random text. Change it to log out everybody.

For real use run it with gunicorn and put nginx in front, there is a config in
`docs/nginx.conf`:

    gunicorn -w 2 -b 127.0.0.1:8000 wsgi:app

`docs/install.md` has all steps for a small server.

`/status` needs no login. It shows only name and state of the sites you marked
as public, never the url or the error.

## How it works

- A site is ok when it answers with status 200 in 10 seconds. Redirects are
  followed. You can choose other status codes, and a text that must be in the
  page.
- Private addresses like 10.0.0.5 or localhost are not checked, also not after a
  redirect. Put `allow_private: yes` in `config.yaml` if you need them.
- Every site has its own interval, from 1 minute to 1 hour.
- You get one alert after two failed checks in a row, and one when the site is
  back. Alerts go to mail and Slack, what you have in `config.yaml`.
  Every site can switch them off.
- You can plan a maintenance. In this time a site is checked but sends no alerts.
  If it is still down at the end, the alert goes out then.
- If the mail server or Slack is down, the check is still saved and the alert is
  sent on a later run.
- Errors are printed on stderr. Times in the log, the mails and the database are
  UTC.
- The checks run inside the web process. With more workers only one of them does
  the checks. Cron is not needed any more, remove the old line.

## Report

    flask report
    flask report -n 50

Shows the last checks of every site in local time.

## Tests

    pip install -r requirements-dev.txt
    pytest
