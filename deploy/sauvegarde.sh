#!/usr/bin/env bash
# Sauvegarde quotidienne de la Vigie : base SQLite (copie cohérente), reference.csv, rapports et mesures.
# Les images et captures ne sont pas sauvegardées : volumineuses et retéléchargeables depuis le site.
# Conservation : 14 jours. Lancé par vigie-sauvegarde.service (utilisateur vigie).
set -euo pipefail

APP=/opt/vigie/app
DEST=/var/backups/vigie
JOUR=$(date +%F)
CONSERVATION_JOURS=14
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$DEST"

# 1. Copie cohérente de la base avec l'API de sauvegarde de SQLite (une copie de fichier pourrait
#    capturer une écriture à moitié faite), puis contrôle d'intégrité de la copie.
/opt/vigie/venv/bin/python - "$APP/donnees/vigie.db" "$TMP/vigie.db" <<'FIN'
import sqlite3, sys
source, cible = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
with cible:
    source.backup(cible)
assert cible.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
FIN

# 2. Archive : base + jeu de référence + rapports + mesures.
cp "$APP/donnees/reference.csv" "$TMP/" 2>/dev/null || true
cp -r "$APP/donnees/rapports" "$TMP/rapports" 2>/dev/null || true
cp -r "$APP/donnees/mesures" "$TMP/mesures" 2>/dev/null || true
ARCHIVE="$DEST/vigie-$JOUR.tar.gz"
tar -czf "$ARCHIVE" -C "$TMP" .
sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"

# 3. Rotation : archives de plus de 14 jours supprimées.
find "$DEST" -name 'vigie-*.tar.gz*' -mtime +"$CONSERVATION_JOURS" -delete
echo "Sauvegarde OK : $ARCHIVE ($(du -h "$ARCHIVE" | cut -f1))"
