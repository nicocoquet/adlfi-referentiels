# G15 — bilan et arbitrage architectural
Statut : décision éditoriale validée le 30 novembre 2026 ; expérimentation achevée, **aucune diffusion nouvelle**.
Corpus G14 : f5f1ed8be1642e3ccae2cb99a09a681509e2b0a4 ; publication G14 dans main : 62b655dd29538c0a0e8e438aeb194d0f73c1ea57.
PR 243 ; suivi issue 232.

## Décision

Retenir pour G16 une diffusion TopoJSON non quantifiée, par groupe de millésimes géométriquement identiques, avec métadonnées annuelles séparées. Conserver intégralement les GeoJSON scientifiques de référence et leurs empreintes ; ne pas assimiler leur identité géométrique à une identité historique ou institutionnelle. L'encodage TopoJSON ne prétend pas restituer les octets originaux des GeoJSON (ordre et départ des anneaux notamment).

- Topologies : arcs et objets géométriques, adressés par SHA-256 du fichier.
- Métadonnées : propriétés, provenance et ordre original des features, indépendantes de la topologie, adressées par SHA-256.
- Manifeste : association explicite par collection, pas de déduction de millésime à partir d'une empreinte.
- Qualification de la mutualisation : clés d'échelon et WKB normalisés complets, puis vérification GEOS stricte sur toutes les géométries décodées ; aucune tolérance, simplification ou quantification nouvelle.
- Outre-mer : produit séparé, repères et règles réglementaires inchangés.

## Résultats
13 millésimes, 40 collections, 1 607 occurrences. 1 224 géométries JSON canoniques distinctes, 1 217 WKB normalisés distincts. Trois variantes TopoJSON vérifiées à 1 607/1 607 (égalité GEOS et WKB normalisé).
Mutualisation stricte de 2021 et 2022 exclusivement à l'échelle annuelle complète : 13 topologies pour 14 groupes, 14 ensembles de métadonnées.
Les mesures de stockage concernent les ressources géométriques et leurs index/manifeste, hors client et ressources communes.

| Architecture | Octets gzip simulés | Premier affichage complet médian (octets) | Requêtes à froid complet médian |
|---|---:|---:|---:|
| GeoJSON | 15 927 542 | 1 249 213 | 4 |
| Blocs usages communs | 13 011 564 | 1 180 620 | 18 |
| TopoJSON collection | 10 662 796 | 803 232 | 5 |
| TopoJSON millésime | 5 592 094 | 446 018 | 3 |
| TopoJSON global | 4 978 328 | 4 978 328 | 2 |
| TopoJSON mutualisé | 5 181 659 | 446 162 | 5 |

Gains du modèle retenu : 67,5 % par rapport à GeoJSON et 7,3 % par rapport à TopoJSON millésime sur le stockage compressé simulé ; 31,9 % vs TopoJSON millésime sur le parcours complet 2026→2021→2022 (854 896 contre 1 255 889 octets). Ce parcours requiert 8 ressources au lieu de 5. La variante globale est écartée pour son coût à froid ; la variante par collection reste une référence comparative (chargement régional seul plus léger).

## Preuves
Les synthèses JSON archivées dans ce dossier référencent les commits, runs, jobs et empreintes d'artefacts :
- rapport-g15-audit-synthese.json (G15.1)
- rapport-g15-blocs-synthese.json (G15.2)
- rapport-g15-topojson-synthese.json (G15.3)
- rapport-g15-navigateur-synthese.json (G15.4)
- rapport-g15-partage-synthese.json (G15.5)
- rapport-g15-partage-navigateur-synthese.json (G15.6)

Dernière recette : eab65f7f6563bf981c174ca06bf2efc533fd149c, run 46470853767, job 142034571047, 3/3 workflows réussis. 24 sessions Chromium, 104 contrôles annuels, absence de nouveau téléchargement de topologie lors du passage 2021→2022 ; une seule requête de métadonnées. Le lecteur vérifie les SHA-256 via Web Crypto (HTTPS/localhost).

Limites : volumes gzip simulés et cache parfait ; mesures Chromium locales HTTP non compressées, trois répétitions par configuration, tuiles OSM bloquées, viewport mobile simulé. Pas d'inférence de significativité statistique pour les petits écarts. Captures non relues visuellement de façon indépendante. Les gains sont ceux des ressources de diffusion ; si les GeoJSON restent également distribués, l'espace total du dépôt ou du site ne diminue pas automatiquement.

## G16 — conditions de passage en production
1. Stabiliser le format versionné du manifeste, les index de restitution et le générateur reproductible (dépendances verrouillées, empreintes des sources et sorties, génération répétée, aucune modification du corpus).
2. Séparer explicitement corpus scientifique et ressources de diffusion. Conserver les URL GeoJSON existantes tant que leur compatibilité et leur devenir n'ont pas été instruits ; ne pas détruire les sources.
3. Intégrer le lecteur à l'interface, qualifier les chemins GitHub Pages et le cache, les erreurs réseau/intégrité, les transitions rapides, les repères hors millésime et l'outre-mer. Contrôler les non-régressions des autres modules.
4. Recette sur les 13 millésimes, deux viewports, contrôles d'intégrité et de rendu, relecture des captures, mesure réseau compressé et contrôle du déploiement effectif. Pas de bascule sans preuve.
5. Étendre ensuite progressivement la série GEOFLA qualifiée (1999–2000 et 2004–2012). Les réserves de CRS, de concordance COG et de disponibilité des archives ne sont pas levées par cet arbitrage.

Aucune modification de docs ni des autorités et versions réglementaires dans G15. La migration de diffusion relève exclusivement de G16.
