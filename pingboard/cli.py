import os
import sys

import click

from pingboard import app, auth, runner, store
from pingboard.config import ConfigError, load_config, load_sites


@app.cli.command()
@click.option('-q', '--quiet', is_flag=True, help='Print only failed sites.')
def check(quiet):
    """Check all sites."""
    runner.setup_log(os.path.join(os.path.dirname(app.config['DB']),
                                  'pingboard.log'))
    try:
        conf = load_config(app.config['CONFIG'])
    except ConfigError as e:
        app.logger.error(e)
        raise click.ClickException(str(e))
    # keep the file open, lock is gone when it closes
    lock_file = runner.lock(app.config['DB'] + '.lock')
    if lock_file is None:
        raise click.ClickException('last run is not finished')
    failed = 0
    try:
        for site, last in runner.run(conf):
            if not last.ok:
                failed += 1
                click.echo('%-20s DOWN  %s' % (site.name, last.error))
            elif not quiet:
                click.echo('%-20s ok    %d ms' % (site.name, last.ms))
    except Exception:
        app.logger.exception('run stopped')
        raise
    sys.exit(1 if failed else 0)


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
            state = '%d ms' % c.ms if c.ok else 'DOWN  %s' % c.error
            click.echo('  %s  %s' % (store.to_local(c.at), state))


@app.cli.command('import')
@click.argument('filename')
def import_sites(filename):
    """Read sites from a yaml file."""
    try:
        sites = load_sites(filename)
    except ConfigError as e:
        raise click.ClickException(str(e))
    paused = store.import_sites(sites)
    click.echo('%d sites imported' % len(sites))
    for name in paused:
        click.echo('not in file, paused: %s' % name)


@app.cli.command()
@click.password_option()
def password(password):
    """Make the hash for config.yaml."""
    if len(password) < 8:
        raise click.ClickException('needs 8 or more characters')
    click.echo('admin_password_hash: "%s"' % auth.make_hash(password))
