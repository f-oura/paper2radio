#!/usr/bin/env python3
"""Standalone runner for paper2radio."""

import sys
from pathlib import Path

# Add package to path for standalone execution
sys.path.insert(0, str(Path(__file__).parent))

from paper2radio.main import main

if __name__ == "__main__":
    sys.exit(main())
