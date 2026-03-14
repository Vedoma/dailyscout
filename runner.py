#!/usr/bin/env python3
"""Daily Scout — CLI entry-point (legacy shim; use `dailyscout` CLI instead)."""

import sys

from src.dailyscout.pipeline import main

if __name__ == "__main__":
    sys.exit(main())
