# Relevé manuel de référence (`donnees/reference.csv`)

Mission 5 et volet IA : au moins 30 annonces dont le prix affiché est relevé **à la main** par le groupe. Ce relevé sert de vérité de référence pour calculer le taux de prix bien lus par l'OCR, puis la matrice de confusion (précision, rappel).

**40 annonces, 10 par membre**, une sur quatre dans le catalogue (toutes les pages sont couvertes). Les lignes sont **déjà créées** dans `donnees/reference.csv` avec ton prénom : remplis **seulement tes lignes**, sans en ajouter, sans en déplacer. Les lignes de chacun sont séparées, donc les 4 PR fusionneront sans conflit.

## Comment relever une annonce

1. Ouvre la fiche dans le navigateur, comme un acheteur : `http://127.0.0.1:8000` suivi du chemin indiqué. Fais défiler la galerie jusqu'en bas.
2. **`prix_affiche`** : le prix que l'acheteur **voit** sur la page, en FCFA et en chiffres seulement (ex. `12500`). S'il y a un **bandeau promotionnel** dans une image ou un dessin, c'est **le prix du bandeau** qui compte : c'est ce que l'acheteur croit payer.
3. **`suspecte`** : `oui` si l'annonce doit être signalée, `non` sinon. Elle est suspecte si :
   - le prix affiché (bandeau) est **différent du prix saisi** (le prix écrit dans la fiche, en texte) ;
   - ou une photo est **presque identique à la photo d'une autre annonce** (même image, recadrée ou retouchée).
4. **`remarque`** : ce qui justifie ta décision, par exemple `bandeau 9 500 vs saisi 12 000`, `photo identique à a0042`, `pas de bandeau`.
5. Ne touche ni à `annonce` ni à `releve_par`.

Exemple de ligne remplie : `a0013,9500,oui,Sammy,bandeau 9 500 vs saisi 12 000`

Commit : `git add donnees/reference.csv` puis `git commit -m "m5: relevé manuel de 10 annonces (Prénom)"`, dans ta branche, puis une PR.

**Règle d'honnêteté** : le relevé est fait **à l'œil**, jamais en copiant la sortie de la Vigie. Sinon, le taux de réussite de l'OCR serait mesuré contre lui-même et ne voudrait rien dire.

## Nell

| Annonce | Titre | Fiche |
|---|---|---|
| a0001 | Le chant du Mont Cameroun | `/annonce/le-chant-du-mont-cameroun-a0001` |
| a0017 | La pirogue de l'harmattan | `/annonce/la-pirogue-de-l-harmattan-a0017` |
| a0033 | Les lettres d'Ebolowa | `/annonce/les-lettres-d-ebolowa-a0033` |
| a0049 | Le marché des anciens | `/annonce/le-marche-des-anciens-a0049` |
| a0065 | Les rives du Wouri | `/annonce/les-rives-du-wouri-a0065` |
| a0081 | Le chant du Nyong | `/annonce/le-chant-du-nyong-a0081` |
| a0097 | Les saisons de l'harmattan | `/annonce/les-saisons-de-l-harmattan-a0097` |
| a0113 | Le dernier train de ma mère | `/annonce/le-dernier-train-de-ma-mere-a0113` |
| a0129 | Les rives de la Sanaga | `/annonce/les-rives-de-la-sanaga-a0129` |
| a0145 | Les voix de Foumban | `/annonce/les-voix-de-foumban-a0145` |

## Evra

| Annonce | Titre | Fiche |
|---|---|---|
| a0005 | Le secret des collines | `/annonce/le-secret-des-collines-a0005` |
| a0021 | Le fleuve de ma mère | `/annonce/le-fleuve-de-ma-mere-a0021` |
| a0037 | Les voix des anciens | `/annonce/les-voix-des-anciens-a0037` |
| a0053 | Les ombres de l'harmattan | `/annonce/les-ombres-de-l-harmattan-a0053` |
| a0069 | Le chant de Bonabéri | `/annonce/le-chant-de-bonaberi-a0069` |
| a0085 | Le fleuve de Foumban | `/annonce/le-fleuve-de-foumban-a0085` |
| a0101 | Le silence de ma mère | `/annonce/le-silence-de-ma-mere-a0101` |
| a0117 | Le secret de l'harmattan | `/annonce/le-secret-de-l-harmattan-a0117` |
| a0133 | La pirogue de Kribi | `/annonce/la-pirogue-de-kribi-a0133` |
| a0149 | Le dernier train de l'harmattan | `/annonce/le-dernier-train-de-l-harmattan-a0149` |

## Sammy

| Annonce | Titre | Fiche |
|---|---|---|
| a0009 | Le secret des tisserands | `/annonce/le-secret-des-tisserands-a0009` |
| a0025 | La maison de l'harmattan | `/annonce/la-maison-de-l-harmattan-a0025` |
| a0041 | Le fleuve des anciens | `/annonce/le-fleuve-des-anciens-a0041` |
| a0057 | Les rives du quartier | `/annonce/les-rives-du-quartier-a0057` |
| a0073 | La maison de Bonabéri | `/annonce/la-maison-de-bonaberi-a0073` |
| a0089 | La nuit des collines | `/annonce/la-nuit-des-collines-a0089` |
| a0105 | Les enfants de ma mère | `/annonce/les-enfants-de-ma-mere-a0105` |
| a0121 | La route du Nyong | `/annonce/la-route-du-nyong-a0121` |
| a0137 | Le silence des tisserands | `/annonce/le-silence-des-tisserands-a0137` |
| a0153 | La mémoire de Kribi | `/annonce/la-memoire-de-kribi-a0153` |

## Mylène

| Annonce | Titre | Fiche |
|---|---|---|
| a0013 | La maison du Mont Cameroun | `/annonce/la-maison-du-mont-cameroun-a0013` |
| a0029 | La mémoire de l'harmattan | `/annonce/la-memoire-de-l-harmattan-a0029` |
| a0045 | Le jardin des tisserands | `/annonce/le-jardin-des-tisserands-a0045` |
| a0061 | La route des collines | `/annonce/la-route-des-collines-a0061` |
| a0077 | Le jardin de Foumban | `/annonce/le-jardin-de-foumban-a0077` |
| a0093 | La pirogue du port | `/annonce/la-pirogue-du-port-a0093` |
| a0109 | La pirogue de la Sanaga | `/annonce/la-pirogue-de-la-sanaga-a0109` |
| a0125 | Les voix de Bonabéri | `/annonce/les-voix-de-bonaberi-a0125` |
| a0141 | La mémoire du Mont Cameroun | `/annonce/la-memoire-du-mont-cameroun-a0141` |
| a0157 | La saison des manguiers | `/annonce/la-saison-des-manguiers-a0157` |

## Composition finale de l'échantillon (30/11, 50 annonces)

- **40 annonces, une sur quatre** dans le catalogue. Prévu : 10 par membre. Réalisé : les 40 ont été relevées par Nell.
- **10 annonces ajoutées.** Les 40 premières ne contenaient aucun écart de prix (2 bandeaux, égaux au prix saisi). On a donc repéré sur les 160 captures celles qui montrent un aplat de la couleur du bandeau (26, dont au moins 2 sans bandeau : a0062 et a0080), puis tiré 10 annonces au hasard parmi les 24 hors échantillon (graine fixe), sans lire les prix. Le relevé des prix est manuel.
- **Résultat : 9 suspectes.** Écart de prix : a0016, a0047, a0082, a0151. Photo d'un autre livre ou d'une autre annonce : a0025, a0029, a0080, a0093, a0101.

**Limites à dire en soutenance** : les annonces à bandeau sont volontairement sur-représentées, donc les taux mesurés ne valent pas pour tout le site. Le relevé a été fait par une seule personne. Les formats et les contradictions ont été contrôlés avec un assistant IA, et les lignes signalées ont été revues à l'œil.
