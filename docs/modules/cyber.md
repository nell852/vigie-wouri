# Volet cybersécurité (Nell, tâches reprises #22 et #23)

```bash
python -m vigie --etape securite                                   # tout le volet (après les téléchargements)
python -m vigie.securite.robot donnees/securite/acces-2026-11-14.log   # détection seule
python -m vigie.securite.nettoyage photo.jpg photo_propre.jpg      # retire toutes les métadonnées
```

Sorties dans `donnees/securite/`, **non versionné** : le journal contient des adresses IP.

## Robot du 14 novembre (`robot.py`)

Règle : **débit ≥ 60 requêtes en 60 s glissantes ET (≥ 50 % d'images OU au moins une adresse interdite)**. Les réglages sont en haut du fichier.

- **Pourquoi pas le débit seul ?** Il accuse aussi 41.202.91.16 (112 requêtes en 60 s). Ce visiteur charge à chaque clic la page, le CSS, le JavaScript et une image, toujours avec un référent : c'est un humain.
- **Pourquoi pas le User-Agent ?** Le robot a exactement celui de ce visiteur humain.
- **Interdites** : calculées avec le robots.txt du site. **Débit** : fenêtre glissante (une rafale à cheval sur deux minutes n'est pas coupée) et minute d'horloge, les deux sont donnés.
- Vérifiée sur trois codes fictifs (G97 à G99) : un seul robot signalé à chaque fois, et le même piège du visiteur rapide évité.

## Photos avec GPS (`etape.py`, `nettoyage.py`)

Liste dans `photos_gps.csv` : annonce, partenaire, latitude, longitude, appareil. Les copies propres vont dans `photos_propres/`.

Nettoyage : seuls les **pixels** sont recopiés dans une image neuve, donc EXIF, GPS, XMP, commentaires et miniatures disparaissent. L'orientation EXIF est appliquée avant, sinon la photo s'afficherait tournée. Limite : le JPEG est réencodé (qualité 95).

Tests : `pytest tests/test_cyber.py`.
