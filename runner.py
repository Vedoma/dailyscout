#!/usr/bin/env python3
"""Daily Scout — CLI entry-point."""

import sys

from src.dailyscout.pipeline import main

if __name__ == "__main__":
    sys.exit(main())
