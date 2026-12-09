"""Start a standalone instrument terminal."""

import argparse
import sys

from .protocol import run


def main(argv=None):
    options = argparse.ArgumentParser(description='Publish a loading profile or inspect its late instrument witness.')
    options.add_argument('role',choices=('publisher','receiver'))
    args=options.parse_args(argv)
    run(args.role,sys.stdin.buffer,sys.stdout)


if __name__=='__main__':
    main()
