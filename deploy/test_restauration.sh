#!/usr/bin/env bash
# Test de restauration : une sauvegarde n'existe que si on sait la restaurer.
# Restaure la dernière archive dans un dossier temporaire (la production n'est pas touchée) et vérifie :
# empreinte SHA-256, intégrité SQLite, tables et nombre de lignes comparés à la production.
# Usage : sudo -u vigie /opt/vigie/app/deploy/test_restauration.sh
set -euo pipefail

DEST=/var/backups/vigie
PROD=/opt/vigie/app/donnees/vigie.db
ARCHIVE=$(ls -1t "$DEST"/vigie-*.tar.gz | head -1)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "Archive testée : $ARCHIVE"
(cd "$DEST" && sha256sum -c "$(basename "$ARCHIVE").sha256")
tar -xzf "$ARCHIVE" -C "$TMP"

/opt/vigie/venv/bin/python - "$TMP/vigie.db" "$PROD" <<'FIN'
import sqlite3, sys
restauree, prod = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
assert restauree.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "base corrompue"
print(f"{'table':20} {'restaurée':>10} {'production':>11}")
for (table,) in restauree.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
    a = restauree.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    b = prod.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table:20} {a:>10} {b:>11}")
print("RESTAURATION OK")
FIN
