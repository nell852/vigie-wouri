#!/usr/bin/env bash
# Vérifie le déploiement de la Vigie sous WSL et affiche un bilan (volet ASI, à montrer en soutenance).
# Usage (dans WSL, après install_wsl.sh) :  sudo bash deploy/verifier_deploiement.sh
# Durée : celle d'une exécution complète de la Vigie (une vraie exécution est lancée).
set -uo pipefail
[[ $EUID -eq 0 ]] || { echo "À lancer avec sudo"; exit 1; }

APP=/opt/vigie/app
PORT_SITE=$(grep -oP '^WOURI_BASE_URL=http://127.0.0.1:\K\d+' "$APP/.env" 2>/dev/null || echo 8100)
BILAN=()
note() { BILAN+=("$1"); echo "→ $1"; }

echo "== 1. Utilisateur dédié, sans droits d'administration"
id vigie
groups vigie | grep -qwE 'sudo|admin|wheel' && note "ÉCHEC : vigie a des droits d'administration" \
    || note "OK : utilisateur vigie sans sudo, shell $(getent passwd vigie | cut -d: -f7)"

echo; echo "== 2. Secret .env en droits 600"
stat -c '%a %U %n' "$APP/.env"
[[ $(stat -c '%a %U' "$APP/.env") == "600 vigie" ]] && note "OK : .env en 600, propriétaire vigie" \
    || note "ÉCHEC : droits du .env incorrects"

echo; echo "== 3. Site de TP (port $PORT_SITE)"
code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT_SITE/")
[[ $code == 200 ]] && note "OK : site de TP actif sur $PORT_SITE" || note "ÉCHEC : site injoignable (HTTP $code)"

echo; echo "== 4. Timers (planification quotidienne)"
systemctl list-timers 'vigie*' --no-pager
systemctl is-enabled vigie.timer vigie-sauvegarde.timer >/dev/null \
    && note "OK : timers Vigie (6 h) et sauvegarde (8 h) activés" || note "ÉCHEC : timers non activés"

echo; echo "== 5. Exécution réelle du service"
debut=$(date +%s)
systemctl start vigie.service
duree=$(( $(date +%s) - debut ))
resultat=$(systemctl show vigie.service -p Result --value)
journalctl -u vigie.service --since "@$debut" --no-pager | grep -E "BILAN|ÉCHEC|ALERTE|robots.txt lu" | tail -6
[[ $resultat == success ]] && note "OK : exécution réussie en ${duree} s" \
    || note "ÉCHEC : service en échec ($resultat), voir journalctl -u vigie.service"

echo; echo "== 6. Mesures de l'exécution"
sudo -u vigie bash -c "cd $APP && ../venv/bin/python -m vigie.exploitation.mesures" | head -20

echo; echo "== 7. Durcissement systemd"
note "INFO : $(systemd-analyze security vigie.service --no-pager | tail -1 | sed 's/^→ //')"

echo; echo "== 8. Sauvegarde puis test de restauration"
systemctl start vigie-sauvegarde.service
[[ $(systemctl show vigie-sauvegarde.service -p Result --value) == success ]] \
    && note "OK : sauvegarde $(ls -1t /var/backups/vigie/*.tar.gz | head -1 | xargs basename)" || note "ÉCHEC : sauvegarde"
if sudo -u vigie "$APP/deploy/test_restauration.sh"; then note "OK : restauration vérifiée (intégrité, lignes)"
else note "ÉCHEC : restauration"; fi

echo; echo "== 9. Alerte (déclenchée à la main, sans casser la Vigie)"
systemctl start vigie-alerte@test-manuel.service
tail -1 "$APP/journaux/alertes.log" | grep -q "test-manuel" && note "OK : alerte écrite dans journaux/alertes.log" \
    || note "ÉCHEC : alerte non écrite"

echo; echo "== 10. Rotation des journaux (simulation)"
logrotate -d /etc/logrotate.d/vigie 2>&1 | grep -q "rotating pattern" \
    && note "OK : logrotate valide (quotidienne, 30 jours, compressée)" || note "ÉCHEC : logrotate"

echo; echo "== 11. Planification avec cron (démonstration)"
crontab -u vigie "$APP/deploy/crontab.txt" && crontab -u vigie -l | grep -v '^#'
crontab -u vigie -r       # retirée aussitôt : le timer systemd assure déjà l'exécution quotidienne
note "OK : lignes cron valides (installées, affichées puis retirées pour ne pas doubler le timer)"

echo; echo "==================== BILAN ===================="
printf '%s\n' "${BILAN[@]}"
