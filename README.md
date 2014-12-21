# pingboard

Checks if your sites are up and sends an email when one goes down.

It is a small Python script for cron. Results are saved in a SQLite file.

## Install

Needs Python 2.7.

    git clone <this repo> pingboard
    cd pingboard
    pip install -r requirements.txt
    cp sites.yaml.sample sites.yaml
    chmod 600 sites.yaml

Edit `sites.yaml`. Put your sites there and your mail server. The file has a
password, so it is not in git. Without the `mail` part no mail is sent.

Try it:

    ./pingboard.py

## Cron

Check every 5 minutes:

    */5 * * * * /home/you/pingboard/pingboard.py -q >/dev/null 2>&1

If the last run is not finished, the new one stops and does nothing.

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
