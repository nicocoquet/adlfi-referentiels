# G12 — bilan transversal du jalon G11

Date : 30 novembre 2026. Jalon audité : `01fdad9e3ec64986b88b01404454955b50b7fc78`.

## Résultats

Recette [46421313671](https://github.com/nicocoquet/adlfi-referentiels/actions/runs/46421313671), commit 0fe6e405c00c42f07ee4ca1ff71354c8d3361746 ; trois workflows réussis. Synthèse versionnée dans rapport-g12-synthese.json.

- 24 fonds administratifs, 13 produits de commissions ; 1 417 géométries administratives et 66 de commissions, 215 unions régionales exactes, aucune anomalie signalée. Les unions de commissions sont recalculées indépendamment. Les trois versions ultramarines ne sont pas une partition simultanée.
- 84 états au 1er janvier ; 202 couples actifs, 64 concordances de millésime : métropole 2015–2026 63/63, outre-mer 2015–2026 1/12, métropole 1995–2014 0/120, outre-mer 2008–2014 0/7.
- 66 associations dont deux repères de 2026 attachés aux versions CIRA outre-mer, hors de leurs intervalles documentaires ; ce ne sont pas des concordances.
- 24 sessions Chromium réussies ; [17 captures](https://github.com/nicocoquet/adlfi-referentiels/actions/runs/46421313671/artifacts/15379356625) examinées sous forme de planches. Continuité des dispositions et transition CIRA/CTRA cohérentes à cette échelle ; textes explicatifs longs sur mobile, point d'ergonomie à discuter. Pas de test sur téléphone physique ni de tuiles OSM réelles. La revue des planches n'est pas une validation exhaustive pixel par pixel.
- La parité du site GitHub Pages avec main reste à vérifier : les URL publiques de Lieux et du manifeste n'ont pas pu être ouvertes depuis l'environnement de consultation. Ce constat ne démontre pas une panne du site.

## Inventaire documentaire préliminaire et propositions (non arbitrées)

Sources consultées le 30 novembre 2026 :

- [GEOFLA, IGN, catalogue data.gouv.fr](https://www.data.gouv.fr/datasets/geofla-r) : produit arrêté, licence ouverte, remplacé par ADMIN EXPRESS.
- [Données géographiques, data.gouv.fr](https://www.data.gouv.fr/pages/donnees-geographiques) : éditions historiques signalées en 1997, 2002 puis régulièrement entre 2010 et 2016. L'accès aux archives individuelles, dates, périmètres et géométries n'est pas vérifié. Le [catalogue IGN](https://cartes.gouv.fr/rechercher-une-donnee/dataset/IGNF_GEOFLA) n'a pas fourni de liste lisible dans cet environnement.
- [Contours administratifs, data.gouv.fr](https://www.data.gouv.fr/datasets/contours-administratifs) : source incluant DROM et COM, géométries de plusieurs niveaux de généralisation ; la disponibilité d'éditions historiques des trois COM reste à instruire, aucune extrapolation depuis 2026.
- [Exports départementaux OSM](https://www.data.gouv.fr/datasets/contours-des-departements-francais-issus-d-openstreetmap) : éditions documentées de décembre 2013 et mars 2014, piste secondaire à qualifier, sans les confondre avec des fonds IGN ni avec le COG du 1er janvier.

Priorités proposées :

1. Stabiliser le socle 2015–2026. Vérifier le site effectivement déployé. Aucun défaut topologique nouveau identifié.
2. Examiner un petit inventaire d'archives GEOFLA pré-2015 (1997, 2002 et éditions 2010–2014 effectivement disponibles) : dates, hash, couverture, rattachements COG et topologie. Pas de rétroprojection ni de changement de la politique de repères sans visa.
3. Distinguer les CIRA ultramarines 2008–2013 (quatre DROM) de 2014–2017 et des CTRA 2018–2026 (cinq DROM et trois COM). Les cinq DROM présents dans les fonds 2017–2026 ne suffisent pas à constituer ces derniers ressorts complets. Vérifier les sources historiques des COM et les dates ; ne pas combiner des millésimes sous une étiquette unique.
4. Maintenir les réserves documentaires, en particulier la transition réglementaire de 2017 et les dates d'installation/mandats effectifs. Les codes COG ne sont pas de nouvelles autorités ; les géométries restent des contours de référence, non des limites homologuées.

Aucune modification de docs/, aucun changement de registre ni de composition réglementaire. Les priorités sont proposées à l'éditeur et ne constituent pas une autorisation de reconstruction.
