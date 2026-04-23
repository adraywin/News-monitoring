#!/usr/bin/env bash
# Cron wrapper. Install with `crontab -e` and add lines like:
#
#   */30 * * * *  /path/to/News-monitoring/cron.sh cycle   >> /path/to/News-monitoring/logs/cron.log 2>&1
#   0 7   * * *   TZ=Asia/Singapore /path/to/News-monitoring/cron.sh digest >> /path/to/News-monitoring/logs/cron.log 2>&1
#   0 7   * * *   TZ=Asia/Dubai    /path/to/News-monitoring/cron.sh digest  >> /path/to/News-monitoring/logs/cron.log 2>&1

set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs

if [[ -d .venv ]]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
fi

cmd="${1:-cycle}"

case "$cmd" in
    cycle)
        python -m src.ingest --once
        python -m src.score
        python -m src.alert
        ;;
    digest)
        python -m src.digest
        ;;
    *)
        echo "Usage: $0 {cycle|digest}" >&2
        exit 2
        ;;
esac
