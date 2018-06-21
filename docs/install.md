# Install on a small server

Written for Ubuntu. Look first if `python3 --version` is 3.6 or newer.

## Packages and user

    apt-get install python3-venv python3-dev build-essential git nginx
    adduser --system --group --home /opt/pingboard pingboard

## Code

    cd /opt/pingboard
    sudo -u pingboard git clone <repo url> .
    sudo -u pingboard python3 -m venv env
    sudo -u pingboard env/bin/pip install -r requirements.txt

## Config

    sudo -u pingboard cp config.yaml.sample config.yaml
    chmod 600 config.yaml
    FLASK_APP=pingboard env/bin/flask password

Put the hash in `config.yaml`, also a `secret_key`, the mail server and
`https: yes`.

## Database

    sudo -u pingboard FLASK_APP=pingboard env/bin/flask db upgrade

## First check

    sudo -u pingboard FLASK_APP=pingboard env/bin/flask check

It says nothing when there are no sites yet.

## Web pages

    cp docs/pingboard.service /etc/systemd/system/
    systemctl enable pingboard
    systemctl start pingboard

Copy `docs/nginx.conf` to `/etc/nginx/sites-available/`, change the server name
and the certificate files, and link it in `sites-enabled`. Then:

    nginx -t
    systemctl reload nginx

Log in with your password and add the sites. The first
results are on the page in a minute.

## If something is wrong

- `journalctl -u pingboard` shows the errors
- State is "unknown" when the last check is too old. Then look if the service is
  running.

## Backup

It works while pingboard is running. Keep the copy on another machine:

    sqlite3 /opt/pingboard/pingboard.db ".backup /root/pingboard-copy.db"

## Update

If you have a line in `/etc/cron.d/pingboard` from an old version, remove it. The
service does the checks now.

    cd /opt/pingboard
    cp -p pingboard.db pingboard.db.old
    sudo -u pingboard git pull
    sudo -u pingboard env/bin/pip install -r requirements.txt
    sudo -u pingboard FLASK_APP=pingboard env/bin/flask db upgrade
    systemctl restart pingboard

From a version with Python 2, move the old `env` away first and make a new one:

    mv env env.old
    sudo -u pingboard python3 -m venv env
