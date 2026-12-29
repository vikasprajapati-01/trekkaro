"""Optional, explicitly authorized model-only trial on fictional descriptions."""
import argparse

from evaluation.questions import WORDS, name
from types import SimpleNamespace


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, choices=range(1, 13), default=1)
    parser.add_argument("--allow-provider", action="store_true")
    args = parser.parse_args()
    if not args.allow_provider:
        print(f"Dry run. Up to {args.limit} model selections with three fictional descriptions each.")
        print("Obtain pricing, model access and separate approval before enabling calls.")
        return

    from app.ml.rag.generator import _generate
    rows = [SimpleNamespace(name=name(i), description=f"A {word} grove.") for i, word in enumerate(WORDS)]
    for i in range(args.limit):
        options = [rows[(i + j) % len(rows)] for j in (-1, 0, 1)]
        options = options[i % 3:] + options[:i % 3]
        match = _generate(options, f"Describe a trail with {WORDS[i]}")
        print(i, match is rows[i])


if __name__ == "__main__":
    main()
