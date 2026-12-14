#!/usr/bin/env python3
"""Validate all client profiles before checking or replacing individual files."""

import argparse
import tempfile
from pathlib import Path

from builder import render_all


def build(check=False):
    for path, text in render_all().items():
        if path.exists() and path.read_bytes() == text.encode():
            continue
        if check:
            raise SystemExit(f"Stale or missing output: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as directory:
            temp = Path(directory) / path.name
            temp.write_bytes(text.encode())
            temp.replace(path)
    print("All profiles validated and up to date.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify outputs without writing")
    build(parser.parse_args().check)
