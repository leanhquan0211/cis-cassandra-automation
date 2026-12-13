#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' 'This legacy installer is retired: it did not pin/verify the required Java baseline.' >&2
printf '%s\n' 'Use bootstrap/live-platform.yml from the controller; read bootstrap/README.md.' >&2
exit 2
