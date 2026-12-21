"""One audit entry point: --control, --module or --all. No fault side effects."""

import sys
from cis_lab.commands import main

if __name__ == "__main__":
    arguments = sys.argv[1:]
    raise SystemExit(
        main(
            arguments
            if arguments
            and arguments[0]
            in {
                "report",
                "review",
                "review-manual",
                "review-reset",
                "finalize",
                "list",
                "explain",
            }
            else ["audit", *arguments]
        )
    )
