"""Plan, apply, or explicitly plan real safe faults. Never changes audit JSON."""

import sys
from cis_lab.commands import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
