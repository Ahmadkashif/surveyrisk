"""Command line entry point."""

import argparse
import sys
import time
import zipfile

from . import __version__


def main(argv=None):
    parser = argparse.ArgumentParser(prog="surveyrisk", description="Rank US nursing homes by inspection risk.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("rank", help="rank homes, with reasons, as CSV")
    p.add_argument("--archive", required=True, help="a monthly CMS archive, 2015 to 2019 layout")
    p.add_argument("--state", help="two-letter code")
    p.add_argument("--top", type=int, default=20)
    p = sub.add_parser("demo", help="show the recorded test results and write a page, offline")
    p.add_argument("--out", default="demo/index.html")
    sub.add_parser("train", help="fit, tune and test from data/raw (needs the train extra)")
    args = parser.parse_args(argv)
    try:
        if args.command == "rank":
            from . import rank

            if args.top < 1:
                raise ValueError("--top must be 1 or more")
            rows = rank.from_archive(args.archive)
            rank.write(rank.rank(rows, args.state, args.top), sys.stdout)
        elif args.command == "demo":
            from . import demo

            start = time.time()
            print(demo.run(args.out))
            print(f"wrote {args.out} in {time.time() - start:.1f}s")
        else:
            from .train import run

            run()
    except zipfile.BadZipFile:
        print("surveyrisk: that file is not a CMS zip archive", file=sys.stderr)
        return 2
    except StopIteration:
        print("surveyrisk: the archive lacks the CMS files this tool reads", file=sys.stderr)
        return 2
    except (ValueError, OSError) as e:
        print(f"surveyrisk: {e}", file=sys.stderr)
        return 2
    return 0
