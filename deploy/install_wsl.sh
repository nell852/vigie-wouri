#!/usr/bin/env bash
# Installation de la Vigie comme service planifié sous WSL (Ubuntu 24.04, systemd activé).
#
# Usage (dans WSL) :
#   cd "/mnt/d/Cours_Keyce/M1/S1/Scrapping de Données/Projets/TP_Vigie/vigie-wouri"
#   sudo bash deploy/install_wsl.sh               # site de TP sur le port 8100 (par défaut)
#   sudo PORT_SITE=8200 bash deploy/install_wsl.sh
#
# Ce que fait le script :
#   1. paquets système : Python, SQLite, logrotate, Tesseract (français), polices DejaVu ;
#   2. utilisateurs système « vigie » et « wouri » (sans mot de passe, sans shell, sans sudo) ;
#   3. copie de l'application dans /opt/vigie/app (sans données : 1re exécution sur base vide) ;
#   4. environnement Python et Chromium pour Playwright ;
#   5. .env lisible par le seul utilisateur vigie (droits 600) ;
#   6. site Wouri Marketplace de TP comme service séparé (utilisateur wouri) ;
#   7. services et timers systemd (Vigie 6 h, sauvegarde 8 h), alerte OnFailure, logrotate.
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "À lancer avec sudo"; exit 1; }

SRC="$(cd "$(dirname "$0")/.." && pwd)"                               # dossier vigie-wouri
SITE_SRC="$SRC/../TP_Groupe_site_etudiants/wouri_marketplace"          # site fourni par l'enseignant
BASE=/opt/vigie
APP=$BASE/app
# Le port 8000 de WSL est souvent pris (conteneur Docker Desktop) : 8100 par défaut.
PORT_SITE="${PORT_SITE:-8100}"
# Réinstallation : arrêter nos propres services avant de vérifier que le port est libre.
systemctl stop wouri-site.service vigie.service 2>/dev/null || true
if ss -ltn | grep -q ":$PORT_SITE "; then
    echo "Le port $PORT_SITE est déjà utilisé dans WSL : relancer avec PORT_SITE=<autre port>"; exit 1
fi
[[ -f "$SRC/.env" ]] || { echo "Fichier $SRC/.env absent (copier .env.example)"; exit 1; }
[[ -d "$SITE_SRC" ]] || { echo "Site introuvable : $SITE_SRC"; exit 1; }

echo "== 1. Paquets système"
# Un dépôt tiers cassé (ex. ancien dépôt Kubernetes fermé en 2024) fait échouer « apt-get update »
# alors que les dépôts Ubuntu, d'où viennent nos paquets, se sont bien mis à jour : on continue.
apt-get update -qq || echo "  ⚠ apt-get update signale des dépôts tiers en erreur : on continue avec les dépôts disponibles"
apt-get install -y -qq python3-venv sqlite3 logrotate tesseract-ocr tesseract-ocr-fra fonts-dejavu-core curl libatomic1 >/dev/null   # libatomic1 : requis par le pilote node de Playwright

echo "== 2. Utilisateurs dédiés (sans droits d'administration)"
id vigie &>/dev/null || useradd --system --home-dir "$BASE" --shell /usr/sbin/nologin vigie
id wouri &>/dev/null || useradd --system --home-dir /opt/wouri-site --shell /usr/sbin/nologin wouri

echo "== 3. Copie de l'application (sans données)"
mkdir -p "$APP"
tar -C "$SRC" --exclude=.git --exclude=donnees/vigie.db\* --exclude=donnees/images --exclude=donnees/captures \
    --exclude=donnees/commons --exclude=donnees/mesures --exclude=donnees/rapports --exclude=donnees/securite --exclude=donnees/cache --exclude=journaux \
    --exclude=__pycache__ --exclude=.pytest_cache --exclude=.venv --exclude=repetitions -cf - . | tar -C "$APP" -xf -
mkdir -p "$APP/donnees" "$APP/journaux"
chmod +x "$APP"/deploy/*.sh

echo "== 4. Environnement Python et Chromium"
[[ -d $BASE/venv ]] || python3 -m venv "$BASE/venv"
"$BASE/venv/bin/pip" install -q --upgrade pip
"$BASE/venv/bin/pip" install -q -r "$APP/requirements.txt"
PLAYWRIGHT_BROWSERS_PATH=$BASE/ms-playwright "$BASE/venv/bin/playwright" install --with-deps chromium

echo "== 5. Secrets : .env lisible par le seul utilisateur vigie"
install -m 600 -o vigie -g vigie "$SRC/.env" "$APP/.env"
sed -i "s|^WOURI_BASE_URL=.*|WOURI_BASE_URL=http://127.0.0.1:$PORT_SITE|" "$APP/.env"
sed -i "s|^TESSERACT_CMD=.*|TESSERACT_CMD=/usr/bin/tesseract|" "$APP/.env"
chown -R vigie:vigie "$BASE"
chmod 750 "$BASE"

echo "== 6. Site Wouri Marketplace de TP (service séparé, 127.0.0.1:$PORT_SITE)"
mkdir -p /opt/wouri-site
cp -r "$SITE_SRC"/. /opt/wouri-site/
[[ -d /opt/wouri-site/venv ]] || python3 -m venv /opt/wouri-site/venv
/opt/wouri-site/venv/bin/pip install -q aiohttp pillow
mkdir -p /opt/wouri-site/journal
chown -R wouri:wouri /opt/wouri-site
chmod 600 /opt/wouri-site/groupe.env 2>/dev/null || true
cat > /etc/systemd/system/wouri-site.service <<EOF
[Unit]
Description=Site de TP Wouri Marketplace (environnement de test)
[Service]
User=wouri
WorkingDirectory=/opt/wouri-site
Environment=WOURI_PORT=$PORT_SITE
ExecStart=/opt/wouri-site/venv/bin/python serveur.py
Restart=on-failure
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=/opt/wouri-site/journal
ProtectHome=yes
PrivateTmp=yes
[Install]
WantedBy=multi-user.target
EOF

echo "== 7. Services, timers, alerte, sauvegarde, rotation des journaux"
install -m 644 "$APP"/deploy/systemd/*.service "$APP"/deploy/systemd/*.timer /etc/systemd/system/
install -m 644 "$APP/deploy/logrotate/vigie" /etc/logrotate.d/vigie
install -d -m 700 -o vigie -g vigie /var/backups/vigie
systemctl daemon-reload
systemctl enable --now wouri-site.service vigie.timer vigie-sauvegarde.timer

cat <<EOF

Installation terminée. Vérification complète : sudo bash deploy/verifier_deploiement.sh
Commandes utiles :
  systemctl list-timers 'vigie*'                 # prochaines exécutions
  sudo systemctl start vigie.service             # lancer une exécution tout de suite
  journalctl -u vigie.service -f                 # suivre l'exécution
  systemd-analyze security vigie.service         # score d'exposition du service
  sudo systemctl start vigie-sauvegarde.service && ls -l /var/backups/vigie
  sudo -u vigie $APP/deploy/test_restauration.sh
EOF
