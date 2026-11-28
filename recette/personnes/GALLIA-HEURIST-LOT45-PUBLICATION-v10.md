# Personnes — publication d'un lot Heurist de 45 autorités

**Visa éditorial obtenu le 28 novembre 2026** sur la préqualification privée v0.1, puis vérification détaillée de la projection contre la source Heurist, avant recette CI.

## Effectifs et conservation

| Indicateur | Avant | Ajout | Après |
|---|---:|---:|---:|
| Autorités `PER` | 1 432 | 45 | **1 477** |
| Contributions AdlFI | 1 980 | 0 | **1 980** |
| Notices AdlFI | 1 779 | 0 | **1 779** |
| Articles *Gallia* | 1 523 | 4 | **1 527** |
| Articles *Gallia Préhistoire* | 685 | 34 | **719** |
| Articles distincts | 2 208 | 38 | **2 246** |
| Relations « auteur » | 3 354 | 100 | **3 454** |
| Relations « collaborateur » | 424 | 15 | **439** |
| Relations bibliographiques | 3 778 | 115 | **3 893** |
| Autorités reliées aux articles | 1 423 | 45 | **1 468** |

Les 45 nouvelles autorités reçoivent les identifiants `PER-001433` à `PER-001477`. Les 115 relations bibliographiques concernent **105 articles distincts** : **67 déjà publiés**, réemployés sans duplication, et **38 nouveaux**. Les trois variantes de noms attestées dans Heurist sont conservées.

## Contrôle documentaire et périmètre

- Export Heurist du 27 novembre 2026, SHA-256 : `de44407287e2f85132338119354924458320b2dd90cfd4ac30b8b4ee6c44c051`.
- Base avant publication : commit `b7aefcac3fb958114af79ecfd70a716807a7bbad`. Blobs initiaux : personnes `3c6ac624410b016c8e9f58cfd7931154a429771e`, bibliographie `5c14ce81291809e53a390ef662e1370f067e1af7`.
- **45 PPN** nouveaux, valides modulo 11 et sans collision ; **45 alignements secondaires** nouveaux sans collision avec les 1 432 autorités antérieures.
- **115/115 relations** retrouvées dans les champs source Heurist 15 (« auteur ») et 1057 (« collaborateur »), avec contrôle du rang dans chaque rôle.
- Répartition : *Gallia* 34 auteurs / 8 collaborateurs ; *Gallia Préhistoire* 66 auteurs / 7 collaborateurs.
- **Aucune relation *Gallia Informations*** publiée. Deux profils initialement présélectionnés et neuf relations hors périmètre avaient été écartés.
- Les **38 nouveaux articles** conservent leur URL et leur pagination ; **10 DOI non renseignés dans Heurist restent absents**. Les 28 DOI renseignés et les 38 URL sont sans collision.
- **Correction du procès-verbal de préqualification :** trois compteurs par personne comportaient respectivement 2, 1 et 1 relations hors périmètre. Les 115 lignes de la matrice filtrée étaient exactes ; les compteurs dérivés ont été recalculés. Cette correction n'affecte ni la sélection des 45 personnes ni les 115 relations.
- Aucun identifiant local Heurist ni détail d'expertise éditoriale n'est ajouté au catalogue public. Aucune contribution AdlFI inventée.

## Contrôles permanents

`tests/test_personnes_lot45_heurist_publication.py` verrouille par SHA-256 canonique les 45 autorités, les 38 articles et les 115 relations, et contrôle les rôles, la provenance, la non-régression, les variantes, les DOI manquants documentés et les compteurs du manifeste.

Les tests des lots antérieurs restent actifs. Ne pas fusionner avant l'issue favorable des tests CI sur cette PR.

## Confidentialité

L'export Heurist intégral, les identifiants de fiches internes et les matrices privées de rapprochement ne sont pas joints à la PR. Seuls figurent les noms, identifiants et relations destinés au référentiel public.
