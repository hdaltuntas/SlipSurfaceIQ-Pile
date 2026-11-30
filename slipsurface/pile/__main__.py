"""`python -m slipsurface.pile` opens the desktop application (or runs a CLI command)."""
import sys

from .cli import main

sys.exit(main())
