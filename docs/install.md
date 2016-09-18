# Install on a small server

Written for Debian 8.

## Packages and user

    apt-get install python2.7 python-dev python-virtualenv build-essential git nginx
    adduser --system --group --home /opt/pingboard pingboard

## Code

    cd /opt/pingboard
    sudo -u pingboard git clone <repo url> .
    sudo -u pingboard virtualenv env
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

Log in with your password and add the sites.

## Cron

In `/etc/cron.d/pingboard`:

    */5 * * * * pingboard cd /opt/pingboard && FLASK_APP=pingboard env/bin/flask check -q >/dev/null 2>&1

After five minutes the first results are on the page.

## If something is wrong

- `journalctl -u pingboard` for the web pages
- `/opt/pingboard/pingboard.log` for the checks and the mails
- State is "unknown" when the last check is older than one hour. Cron does not
  run, look in `/var/log/syslog`.

## Backup

It works while pingboard is running. Keep the copy on another machine:

    sqlite3 /opt/pingboard/pingboard.db ".backup /root/pingboard-copy.db"

## Update

    cd /opt/pingboard
    sudo -u pingboard git pull
    sudo -u pingboard env/bin/pip install -r requirements.txt
    sudo -u pingboard FLASK_APP=pingboard env/bin/flask db upgrade
    systemctl restart pingboard
