#!/usr/bin/env bash
# Alerte systemd (OnFailure) : couvre aussi les cas où Python n'a pas pu alerter lui-même
# (plantage, mémoire dépassée, délai TimeoutStartSec dépassé).
# Usage : alerte_systemd.sh <unité ou tâche en échec>
set -uo pipefail
APP=/opt/vigie/app
UNITE="${1:-inconnue}"
RESULTAT=$(systemctl show "$UNITE" -p Result --value 2>/dev/null || true)
MSG="$(date -Iseconds) [systemd] $(hostname) : échec de ${UNITE} (${RESULTAT:-?})"
mkdir -p "$APP/journaux"
echo "$MSG" >> "$APP/journaux/alertes.log"
printf '%s\n\nVoir : journalctl -u %s\n' "$MSG" "$UNITE" > "$APP/journaux/ALERTE.txt"
logger -p user.crit -t vigie "$MSG"
URL=$(grep -E '^VIGIE_ALERTE_URL=' "$APP/.env" 2>/dev/null | cut -d= -f2-)
if [[ -n "$URL" ]]; then
    curl -fsS -m 10 -H "Title: Alerte Vigie" -d "$MSG" "$URL" >/dev/null || logger -t vigie "webhook d'alerte injoignable"
fi
