#!/bin/sh
cd "$(dirname "$0")"; . ./configs.sh
echo "$CONFIGS" | while read CFG; do [ -n "$CFG" ] && run_cfg 3; done
