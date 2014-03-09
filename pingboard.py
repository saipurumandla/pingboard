#!/usr/bin/env python
import sys

from checks import check

SITES = [
    ('example', 'http://example.com/'),
    ('python', 'https://www.python.org/'),
]


def main():
    failed = 0
    for name, url in SITES:
        ok, info = check(url)
        print '%-20s %-5s %s' % (name, 'ok' if ok else 'DOWN', info)
        if not ok:
            failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
