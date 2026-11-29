# Déploiement de la Vigie (volet ASI)

Cible : WSL Ubuntu 24.04 avec systemd, sur la machine de soutenance.

## Installation et vérification

```bash
# dans WSL
cd "/mnt/d/Cours_Keyce/M1/S1/Scrapping de Données/Projets/TP_Vigie/vigie-wouri"
sudo bash deploy/install_wsl.sh            # site de TP sur 127.0.0.1:8100 (PORT_SITE=... pour changer)
sudo bash deploy/verifier_deploiement.sh   # 11 vérifications + BILAN (lance une vraie exécution)
```

## Ce qui est installé

| Élément | Fichier | Rôle |
|---|---|---|
| Utilisateur `vigie` | `install_wsl.sh` | Utilisateur système, sans mot de passe, sans shell, sans sudo |
| `.env` en `600` | `install_wsl.sh` | Le secret n'est lisible que par `vigie` |
| `vigie.service` | `systemd/` | Une exécution complète, avec durcissement : système en lecture seule sauf `donnees/` et `journaux/`, aucune capacité noyau, 2 Go de mémoire au maximum |
| `vigie.timer` | `systemd/` | **Chaque jour à 6 h 00 (heure de Douala)**. Rattrapée au démarrage si la machine était éteinte. |
| `vigie-sauvegarde.service` + `.timer` | `systemd/`, `sauvegarde.sh` | **Chaque jour à 8 h 00** : copie cohérente de la base (API de sauvegarde SQLite), contrôle d'intégrité, archive `.tar.gz` avec empreinte SHA-256, conservation 14 jours, réseau coupé (`PrivateNetwork`) |
| Test de restauration | `test_restauration.sh` | Restaure la dernière archive à part et compare les lignes de chaque table avec la production |
| `vigie-alerte@.service` | `systemd/`, `alerte_systemd.sh` | Déclenché par `OnFailure=` : la Vigie ou la sauvegarde en échec écrit dans `journaux/alertes.log`, `journaux/ALERTE.txt` et syslog (`logger`), avec un webhook facultatif |
| Rotation des journaux | `logrotate/vigie` | Quotidienne, 30 jours, compressée |
| Version cron | `crontab.txt` | Même planification avec cron (l'énoncé accepte cron **ou** un timer), avec l'alerte appelée si la commande échoue |
| Site de TP | `install_wsl.sh` | Service `wouri-site` séparé, utilisateur `wouri` |

## Les deux niveaux d'alerte

1. **Python** (`vigie/exploitation/alerte.py`) : la collecte a échoué mais la Vigie tourne encore. Le message contient l'erreur exacte, puis le code de sortie vaut 1.
2. **systemd** (`OnFailure=`) : se déclenche sur le code 1, mais aussi quand Python n'a pas pu alerter lui-même (plantage, mémoire dépassée, délai de 2 h dépassé).

## Pourquoi les images ne sont pas sauvegardées

Elles sont volumineuses et **retéléchargeables** depuis le site (l'ETag évite même de les retransférer). Ce qu'on ne peut pas recréer est sauvegardé : la base (historique des collectes, vérifications, mesures), `reference.csv` (relevé manuel), les rapports et les mesures.
