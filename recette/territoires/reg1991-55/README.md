# REG1991.55 v0.1 — Première diffusion bêta de Territoires

**Préparation, non déployée.** Branche distante dédiée créée à partir de `main` : `feat/territoires-reg1991-55-beta`. Aucun commit ni déploiement n'a été effectué sur cette branche dans cette livraison. Lieux conserve sa surcouche CIRA/CTRA. Les données scientifiques ne sont pas requalifiées : `publication_autorisee: false` reste le témoin de provenance des produits candidats, dont la consultation bêta a été acceptée, et non un visa scientifique.

## Préparation sur le Mac

Prérequis : archive REG1991.54 v0.1 déjà décompressée dans `~/Downloads/REG1991-54`, dépôt local, Python 3.10+ et Node.js 22+. Décompresser ce dossier dans Téléchargements.

```sh
cd ~/Projets/pro/adlfi-referentiels
git fetch origin
git worktree add --track -b feat/territoires-reg1991-55-beta \
  "$HOME/Projets/pro/adlfi-territoires-beta" \
  origin/feat/territoires-reg1991-55-beta
python3 ~/Downloads/REG1991-55/preparer_publication.py \
  --repo "$HOME/Projets/pro/adlfi-territoires-beta" \
  --parent "$HOME/Downloads/REG1991-54"
```

Si la branche locale ou le worktree existe déjà, ne pas recréer ni écraser : utiliser le worktree existant propre de cette branche. Le script refuse tout autre branche, toute modification non committée et toute divergence des blobs de l'accueil, du registre CIRA/CTRA et des témoins Personnes (contrôles parents). Il reconstitue une instance neuve dans un dossier temporaire, exécute les correctifs 52 et 52B, vérifie les ressources et la parité CIRA/CTRA avant écriture. Si un test échoue, l'installation s'arrête. Les fichiers de recette et deux tests Python sont également déposés. Aucune commande Git de commit/push automatique.

## Contrôle local

```sh
cd ~/Projets/pro/adlfi-territoires-beta
git status --short
python3 -m http.server 8767 --bind 127.0.0.1 --directory docs
```

Ouvrir http://127.0.0.1:8767/ et cliquer Territoires. Vérifier la lisibilité à l'accueil, les cartes, les fiches documentaires, les deux comparateurs, et en particulier les CIRA/CTRA (2017, 2026, hors métropole). Comparer à Lieux et vérifier le comportement mobile. Après arrêt du serveur, contrôler `git diff -- docs/index.html`, puis si la recette éditoriale est satisfaisante :

```sh
git add docs/index.html docs/territoires recette/territoires/reg1991-55 tests/test_territoires_beta_55.py
git diff --cached --stat
git commit -m "Territoires : préparer la première bêta scientifique REG1991.55"
git push -u origin feat/territoires-reg1991-55-beta
```

Attendre les CI dans la PR avant fusion ; aucun retrait de Lieux à ce stade. Les tests de non-régression existants doivent rester verts. La recette indépendante peut être rejouée avec `python3 recette/territoires/reg1991-55/recette.py --site docs/territoires --repo .` depuis le worktree.

## Choix techniques et limites

- Les onze `.geojson.gz` sont copiés à l'identique ; `selection.js` vérifie les empreintes des octets compressés puis décompressés, sans serveur applicatif. Le registre historique reste inchangé à l'octet près. `DecompressionStream` est requis. Les comparateurs HTML autonomes sont décompressés lors de la construction, et chargés uniquement à la demande : environ 29,3 Mo et 7,9 Mo non compressés ; optimisation ultérieure. Le site estimé est limité à 900 Mo par prudence. Le comportement sur le véritable hébergement GitHub Pages, ses en-têtes HTTP et ses temps de chargement reste à tester.
- L'accueil comporte six entrées (Atlas inclus), en grille trois colonnes sur grand écran ; cartouche SVG décoratif dérivé des géométries réelles 1981-H-100, sans prétention scientifique et sans altération des géométries source. La feuille de style générale est inchangée. Les pages bêta restent non indexables (`noindex,follow`).
- L'appareil documentaire distingue observations, scénarios, compositions attestées et rapprochements candidats. Le fond 2026 est attribué à Etalab/IGN et la licence ODbL est indiquée. Les rapprochements proposés ne sont pas des validations institutionnelles ni des bornes de mandats. Les réserves 1942, 1946, 1984, SRA et Dommerville restent ouvertes. Le niveau détaillé au-delà du zoom 8 reste indisponible pour les circonscriptions historiques.
- Aucune migration des liens anciens ni suppression de la surcouche de Lieux. Aucun changement dans le manifeste global des quatre autres référentiels, dont les tests antérieurs doivent être conservés. Le manifeste bêta est autonome.
- Dans l'environnement de travail de cette livraison : construction sur la base réelle de REG1991.54 (sans enrichissements, les blobs du dépôt ne sont pas montés), 89 assertions HTTP/Node sur les onze produits réels, 22 empreintes de ressources vérifiées, conservation des fichiers sources, test synthétique de l'ancre de l'accueil. Les enrichissements réels, les 168 sélections CIRA/CTRA, les 14 produits, les 72 associations et le fond départemental réel doivent passer les contrôles lors de l'installation sur le Mac. La recette visuelle et les CI complètes ne sont pas encore exécutées. Le résultat en local sur le Mac est donc un prérequis à la PR.
