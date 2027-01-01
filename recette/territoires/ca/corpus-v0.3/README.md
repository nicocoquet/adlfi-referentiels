# CA v0.3 — corpus candidat consolidé

**Non publiable.** Suite de #246 et PR #247. La consolidation des 21 tables est versionnée, les couches CA04.0–CA04.7 d'origine demeurent dans `../corpus-v0.1/`. Les propositions vuNCv2 ne sont pas ajoutées une seconde fois aux données collationnées. Les corrections bibliographiques de numéro d'édition sont retenues avec provenance éditoriale ; les rubriques proposées restent identifiées. Les champs non documentés sont laissés vides.

## Contrôles effectués

- 46 sources, 38 actes, 58 signataires, 122 signatures ; unicité et intégrité des références.
- 40 fac-similés, 52 liens : les 40 empreintes SHA-256 du registre ont été confrontées aux fichiers physiques transmis, 40 concordances.
- 25 désignations institutionnelles candidates, 50 qualités, 52 relations d'émission/rubrique ; pas d'identité ORG/SER déduite automatiquement.
- 197 observations de ressort (157 archéologiques, 21 régionales, 19 académiques), 3 rattachements transitoires, 345 lignes de fonctions candidates.
- 57 événements/assertions, 61 occurrences de relations entre actes et renvois, 14 divergences, 21 lacunes, 15 attributions de directeurs. Voir les quatre manifestes de consolidation. Des relations peuvent être répétées par provenance.
- Dates d'effet non extrapolées, transcriptions non recollationnées intégralement, aucun identifiant PER/ORG/SER créé, aucune géométrie.

## Recette éditoriale

Un classeur de qualification v0.3 a été fourni dans la conversation, projection des tables de sources/signataires/institutions/qualités/signatures/émetteurs/fac-similés, avec le retour original Lacunes vuNCv2. Il ne contient pas les tables territoriales et critiques complètes. Les identifiants sont stables et les colonnes de complément distinctes. Les autorités sont candidates ; 54 signataires sans PPN directement documenté, 43 signatures sans forme imprimée saisie, 19 sans localisation précise. Les variantes exactes de qualité de chaque signature restent dans les JSON ; le classeur de qualification présente le vocabulaire commun.

## Export complet

`exporter_xlsx.py` produit le classeur maître des 21 tables (plus mode emploi) depuis les JSON du répertoire, sans ressaisie. Il nécessite `artifact_tool` dans l'environnement d'exécution. L'export intégral n'a pas été exécuté sur le corpus complet dans cet environnement (accès direct aux fichiers GitHub depuis le moteur XLSX non disponible). Il est proposé comme exporteur candidat à tester, pas comme preuve d'un XLSX complet déjà généré. La qualification éditoriale peut commencer avec le fichier fourni. Pas de publication ni fusion de PR.
