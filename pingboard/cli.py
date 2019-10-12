import sys

import click

from pingboard import app, auth, runner, store
from pingboard.backup import BackupError
from pingboard.backup import backup as make_backup
from pingboard.config import ConfigError, load_config, load_sites


@app.cli.command()
@click.option('-q', '--quiet', is_flag=True, help='Print only failed sites.')
def check(quiet):
    """Check all sites once. Needs no running server."""
    runner.setup_log()
    try:
        conf = load_config(app.config['CONFIG'])
    except ConfigError as e:
        raise click.ClickException(str(e))
    # keep the file open, lock is gone when it closes
    lock_file = runner.lock(app.config['DB'] + '.lock')
    if lock_file is None:
        raise click.ClickException('pingboard is running and does the checks')
    try:
        ok = check_all(conf, quiet)
    except Exception:
        app.logger.exception('run stopped')
        raise
    sys.exit(0 if ok else 1)


def check_all(conf, quiet):
    ok = True
    for site, last in runner.run(conf, store.active_sites()):
        if not last.ok:
            ok = False
            click.echo(f'{site.name:20} DOWN  {last.error}')
        elif not quiet:
            click.echo(f'{site.name:20} ok    {last.ms} ms')
    return ok


@app.cli.command()
@click.option('-n', '--count', default=10, type=click.IntRange(min=1),
              help='Checks for each site.')
def report(count):
    """Show the last checks."""
    for site, checks in store.last_checks(count):
        click.echo(site.name)
        if not checks:
            click.echo('  no checks yet')
        for c in checks:
            state = f'{c.ms} ms' if c.ok else f'DOWN  {c.error}'
            click.echo(f'  {store.to_local(c.at)}  {state}')


@app.cli.command('import')
@click.argument('filename')
def import_sites(filename):
    """Read sites from a yaml file."""
    try:
        sites = load_sites(filename)
    except ConfigError as e:
        raise click.ClickException(str(e))
    paused = store.import_sites(sites)
    click.echo(f'{len(sites)} sites imported')
    for name in paused:
        click.echo(f'not in file, paused: {name}')


@app.cli.command()
@click.argument('folder')
@click.option('--keep', type=click.IntRange(min=1),
              help='Delete older backups, keep this many.')
def backup(folder, keep):
    """Copy the database. Works while pingboard is running."""
    try:
        click.echo(make_backup(app.config['DB'], folder, keep))
    except BackupError as e:
        raise click.ClickException(str(e))


@app.cli.command()
@click.password_option()
def password(password):
    """Make the hash for config.yaml."""
    if len(password) < 8:
        raise click.ClickException('needs 8 or more characters')
    click.echo(f'admin_password_hash: "{auth.make_hash(password)}"')
