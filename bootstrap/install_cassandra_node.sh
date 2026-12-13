#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' 'This unpinned APT installer is retired. Use the checksum-pinned TV1 platform playbook.' >&2
printf '%s\n' 'See bootstrap/live-platform.yml and bootstrap/README.md. No node changes were performed.' >&2
exit 2
