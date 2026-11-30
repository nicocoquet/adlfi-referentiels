# G16.1 — contrat de diffusion v1

Le dossier généré est un candidat de recette, distinct du corpus scientifique et de la publication.
Les GeoJSON de référence restent inchangés. Le fichier corpus.json sélectionne un commit Git qualifié,
le registre (empreinte Git), les millésimes, les produits séparés et les effectifs attendus.
L'ajout d'une édition doit être précédé d'une qualification scientifique et d'une mise à jour explicite de ce fichier.
Le générateur refuse une source non propre ou un autre commit.

## Format

- manifest.json : schema adlfi.territoires.diffusion.v1 ; source_commit, registry (path, git_blob, sha256),
  years, counts, quantization=false, sources (chemin GeoJSON relatif à docs/data, bytes, sha256, features),
  mapping (même chemin → topology, metadata, object, features), resources (chemin → sha256, bytes, kind),
  groups (topologie → groupes annuels ou séparés).
- topologies/<SHA256>.json : TopoJSON non quantifié, uniquement objets géométriques, arcs et bbox éventuelle.
  Objets regions, departements, commissions ; les positions sont triées par clé COG/version.
- metadata/<SHA256>.json : schema adlfi.territoires.diffusion.metadata.v1, collections indexées par chemin source,
  chaque entrée contient collection (toutes propriétés de collection sauf features) et features dans l'ordre
  d'origine (index de la géométrie triée et metadata de feature sans geometry).
- Toutes les ressources référencées sont présentes et aucune ressource orpheline n'est admise.
  Les noms sont des SHA-256 du contenu brut ; le manifeste est sérialisé canoniquement et sa propre empreinte
  est reportée hors distribution. L'interface de production devra épingler cette empreinte.
  Le format ne porte aucune date de génération volatile.

Les géométries d'un groupe ne sont mutualisées qu'après identité des clés par échelon et des WKB
normalisés complets, puis validation GEOS sur la restitution. Les produits séparés ne sont pas
assimilés aux groupes annuels. La parité des propriétés et métadonnées est intégrale ; l'ordre de
sérialisation des coordonnées/anneaux peut changer. Aucun changement de précision.
La qualification ne signifie pas identité juridique des territoires.

## Génération et contrôle

Installer les dépendances dans un venv et utiliser npm ci --ignore-scripts à partir de package-lock.json.
Le workflow épingle les versions Python et Node du banc G15 ainsi que NumPy et Shapely.
Exécuter generer.py --source <checkout-qualifié> --output <répertoire-nouveau-hors-corpus>.
Le générateur construit dans un répertoire temporaire, exécute verifier.py et ne rend disponible
la distribution qu'après réussite. Les rapports et les restitutions intermédiaires ne sont pas
distribués. verifier.py peut être invoqué seul avec --source, --distribution et --report.
Les scripts utilisent le même inventaire du corpus mais une restitution JS et un contrôle GEOS
indépendants de la construction. Le workflow vérifie deux générations et rejette une ressource
altérée, une ressource orpheline et une provenance de manifeste modifiée.
