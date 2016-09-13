# pingboard

Checks if your sites are up and sends an email when one goes down.

It is a small Python script for cron. Results are saved in a SQLite file.

## Install

Needs Python 2.7.

    git clone <this repo> pingboard
    cd pingboard
    pip install -r requirements.txt
    cp config.yaml.sample config.yaml
    chmod 600 config.yaml

    export FLASK_APP=web.py
    flask db upgrade

The last command makes the database. Run it again after every update.

Edit `config.yaml` and put your mail server there. The file has a password, so
it is not in git. Without the `mail` part no mail is sent.

Sites are in the database. Write them in a yaml file and import it:

    cp sites.yaml.sample sites.yaml
    ./pingboard.py import sites.yaml

You can import again after a change. A site that is not in the file any more is
paused, the history stays.

Old version had sites and mail in `sites.yaml`. Rename it to `config.yaml` and
run `./pingboard.py import config.yaml` once.

Try it:

    ./pingboard.py

## Cron

Check every 5 minutes:

    */5 * * * * /home/you/pingboard/pingboard.py -q >/dev/null 2>&1

If the last run is not finished, the new one stops and does nothing.

## Web page

    ./web.py

Opens on http://127.0.0.1:5000/ and shows status, history and uptime. You can
add, edit and pause sites there. It needs two lines in `config.yaml`:

- `admin_password_hash`, run `python auth.py` to make it. Only the hash is saved.
- `secret_key`, any long random text. Change it to log out everybody.

For real use run it with gunicorn and put nginx in front, there is a config in
`docs/nginx.conf`:

    gunicorn -w 2 -b 127.0.0.1:8000 wsgi:app

`docs/install.md` has all steps for a small server.

`/status` needs no login. It shows only name and state of the sites you marked
as public, never the url or the error.

## How it works

- A site is ok when it answers with status 200 in 10 seconds. Redirects are
  followed.
- You get one mail after two failed checks in a row, and one mail when the site
  is back.
- If the mail server is down, the check is still saved and the mail is sent on
  a later run.
- Errors are in `pingboard.log`. Times in the log, the mails and the database
  are UTC.

## Report

    ./pingboard.py report
    ./pingboard.py report -n 50

Shows the last checks of every site in local time.

## Exit codes

- 0 all sites are ok
- 1 some site is down
- 2 bad config, or a file cannot be opened
- 3 last run is not finished

## Tests

    pip install -r requirements-dev.txt
    nosetests
