# AdlFI — Méthodologie du corpus historique et des référentiels

Version : 0.2 (HIST04.7, soumise à revue)  
État des travaux documenté : 13 décembre 2026  
Statut : documentation scientifique transversale ; les contrats de données propres aux modules restent normatifs.

## 1. Objet et articulation des chantiers

Le corpus historique constitue un socle documentaire commun pour les référentiels
AdlFI Sources, Personnes, Organismes, Lieux et Territoires. Il vise à documenter
l'histoire institutionnelle et territoriale de l'archéologie en France, à
identifier les acteurs et à relier les assertions historiques aux documents qui
les attestent. Les usages éditoriaux d'AdlFI et les usages de recherche sont
complémentaires, mais leurs périmètres et leurs états de validation ne se
confondent pas.

Le dépôt de référentiels assure la maintenance des contrats de données, des
exports autorisés, des outils, des tests et de la documentation scientifique.
L'Atlas documentaire est un consommateur indépendant d'exports versionnés.
Le fonds de travail et les éléments de preuve non publiables demeurent dans
les espaces de conservation privés. Une présence dans un corpus privé, une
validation scientifique et une autorisation de diffusion sont trois états
indépendants.

### Chaîne de preuve

```text
Document intellectuel (Sources)
    ↕ rattachement qualifié, passage, provenance, état de contrôle
Témoin numérique ↔ exemplaires physiques
    ↕ correspondance des pages, relation de dérivation si attestée
Publication originale / reproduction / extrait
    ↕ collation, transcription, annotation
Document TEI (passages et occurrences identifiés)
    ↕ assertion candidate, validation scientifique
Personnes / Organismes / Lieux / Territoires
    ↕ export versionné et autorisé
Explorateurs / Atlas / analyses et publications scientifiques
```

Cette chaîne n'impose pas qu'une preuve soit transcrite intégralement avant
son exploitation : un passage collationné et localisé peut suffire à étayer
une assertion précise. Une assertion doit néanmoins être distinguée de la
simple occurrence d'une entité dans un texte.

## 2. Registre des décisions

Les identifiants `METH-xxx` ci-dessous permettent de citer les décisions
méthodologiques de manière stable. Leurs états distinguent les pratiques
établies au cours de HIST02–04 des choix TEI encore à formaliser. Une décision
révisée doit conserver son historique et indiquer ce qui la remplace ; elle
ne doit pas être silencieusement effacée. La date de cette synthèse n'est pas
nécessairement la date d'adoption initiale de chaque décision.

### METH-001 — Identité et provenance du document numérique

**État : pratique établie (HIST02–03).**

Conserver le nom d'acquisition des PDF téléchargés de Légifrance, de Persée
ou d'autres portails. Normaliser seulement les produits dérivés créés dans
le cadre du projet, notamment les extraits du Journal officiel :
`JO_AAAA-MM-JJ[_SERIE]_pP[-Q]__SHA12.pdf`. La date est celle de publication,
la pagination celle imprimée dans le JO, et le suffixe correspond aux douze
premiers caractères du SHA-256 du PDF dérivé. Les séquences non continues
doivent être décrites sans faire croire à une plage continue.

Conserver le SHA-256 intégral, le nom reçu et les anciens chemins. L'identité
binaire est distincte de l'identité intellectuelle : deux PDF représentant
les mêmes pages peuvent posséder des couches texte ou métadonnées différentes.
Plusieurs exemplaires physiques d'un même contenu sont documentables sans
créer plusieurs identités de témoin. Une déduplication matérielle exige une
preuve d'identité binaire et la préservation des références et de la provenance.

### METH-002 — Conservation, intégrité et réversibilité

**État : pratique établie (HIST02–04).**

Inventorier avant modification ; séparer audit, candidat, visa, application
et recette de non-régression. Avant retrait, vérifier les supports de
reconstruction et établir une conservation appropriée des fichiers et des
journaux. Vérifier les destinations et l'état hors périmètre après traitement.
Une empreinte cryptographique atteste l'intégrité des octets, pas l'exactitude
scientifique du contenu, ni sa provenance à elle seule. Une copie synchronisée
n'est pas assimilée à une sauvegarde indépendante ; documenter les limites de
rétention et de restauration. Ne pas traiter les worktrees Git comme de
simples répertoires à supprimer.

### METH-003 — Séparer document, témoin, exemplaire et passage

**État : établi dans HIST03 ; extension relationnelle installée localement dans HIST04.6b.**

Une notice Sources identifie un document intellectuel ; un témoin désigne
un objet numérique identifié notamment par son empreinte ; un exemplaire
désigne une localisation physique. Un témoin peut attester plusieurs actes,
et un acte peut être attesté par plusieurs témoins. Localiser la preuve par
page, passage ou article, et qualifier la complétude et la nature du lien.
La pagination imprimée n'est pas l'index physique du PDF. Un ancrage ne
certifie pas les limites de l'acte.

La consolidation HIST04.6 installe les neuf registres de travail suivants :

| Registre | Objet |
|---|---|
| `documents.tsv` | Documents intellectuels |
| `temoins.tsv` | Identités de témoins numériques |
| `exemplaires_temoins.tsv` | Localisations physiques des témoins |
| `documents_temoins.tsv` | Rattachements qualifiés et localisés |
| `relations_documents.tsv` | Relations entre documents intellectuels |
| `identifiants_herites.tsv` | Résolution contextualisée des clés historiques |
| `relations_temoins.tsv` | Relations entre objets numériques |
| `pagination_jo.tsv` | Correspondance des paginations |
| `historique_chemins.tsv` | Traçabilité des renommages |

Le registre normalisé des rattachements est la référence pour les statuts
individuels : les listes de témoins projetées dans les autres tables peuvent
inclure des liens candidats. L'installation du 13 décembre 2026 a été vérifiée
localement ; les trois derniers registres sont hérités de HIST03 à l'identique.
Le visa d'installation ne change pas les statuts scientifiques des liens et
ne constitue pas une autorisation de publication.

### METH-004 — Critique des sources et qualification des relations

**État : pratique établie ; vocabulaire à stabiliser dans le contrat Sources.**

Distinguer publication originale, reproduction intégrale ou partielle,
reproduction annotée, citation, commentaire et erratum. Un article citant
un décret ne devient pas automatiquement un témoin de son texte. Les ajouts
éditoriaux d'une reproduction ne sont pas assimilés au texte normatif.
Une concordance de rendu entre des pages ne prouve pas nécessairement leur
filiation technique : qualifier séparément `correspond_a_des_pages_de` et
`extrait_de`. Ne pas déduire une absence d'acte d'un échec de recherche dans
une couche texte. Ne pas assimiler extraction textuelle et collation visuelle.

Les états de repérage, acquisition, identification, complétude, collation,
transcription, validation et diffusion doivent rester indépendants. Les
lacunes documentaires n'interdisent pas de créer une notice bibliographique,
mais interdisent de présenter un contenu non attesté comme établi.

### METH-005 — Identifiants stables et résolution des clés héritées

**État : principe établi ; registre d'identifiants hérités installé dans HIST04.6b, correspondances qualifiées selon leur statut.**

Préserver les identifiants des autorités existantes. Une variante de nom,
une nouvelle dénomination ou un nouveau chemin n'implique pas automatiquement
une nouvelle entité. À l'inverse, une succession institutionnelle ne justifie
pas la fusion d'autorités distinctes. Les liens entre identifiants sont
qualifiés et contextualisés ; un alias local à une matrice n'est pas une clé
globale. Un renvoi vers un passage, une édition consolidée ou une publication
collective n'est pas nécessairement un alias d'identité.

Les identifiants externes (p. ex. IdRef, ORCID, BnF, IdHAL, Wikidata, Pactols,
COG, identifiants DILA ou Persée) sont conservés dans les référentiels
appropriés, avec qualification et preuve de l'alignement. Une égalité de
libellé ne suffit pas à identifier deux entités. Préserver les homonymies et
les variantes lorsque leur résolution n'est pas démontrée.

### METH-006 — Chronologie et histoire institutionnelle

**État : pratique établie dans les chantiers Organismes et Territoires.**

Distinguer dates de signature, publication, entrée en vigueur, installation,
prise de fonctions et attestation documentaire. Une date de publication d'un
annuaire n'est pas une borne certaine de mandat. Un acte portant abrogation
sous condition ne fixe pas à lui seul la date de la transition effective.

Distinguer organisme (ORG), service (SER), rattachement hiérarchique,
succession, fusion, scission et filiation partielle. Décrire les évolutions
historiques sans réattribuer rétroactivement les affiliations. Les relations
validées et les relations à instruire doivent être identifiables séparément.

### METH-007 — Histoire territoriale et géométries

**État : pratique établie ; modalités de diffusion à préciser par produit.**

Distinguer ressort réglementaire, état attesté dans une source documentaire,
organisation observée et fond géométrique de référence. Une géométrie moderne
utilisée pour représenter un ressort ancien n'est pas une limite historique
certifiée. Documenter le millésime des données administratives, la date de
référence de l'état représenté et les transformations géométriques effectuées.
Conserver les états candidats et lacunes distincts des produits diffusables.
Les limites administratives et les ressorts scientifiques ont des temporalités
propres. La géométrie ne constitue pas à elle seule une preuve d'attribution
d'une opération archéologique à une institution.

### METH-008 — Prosopographie et attestations

**État : pratique établie dans le référentiel Personnes.**

Distinguer identité, forme du nom, contribution éditoriale, mention dans une
source et attestation de fonction. Préserver les rôles distincts d'auteur,
collaborateur et responsable d'opération selon les corpus. Ne pas publier les
relations confidentielles issues de l'expertise éditoriale. Les alignements
et attestations de fonctions doivent être rattachés à des preuves ; une date
observée ne doit pas être transformée sans justification en durée de mandat.

### METH-009 — TEI : transcription, annotation et assertion

**État : orientation acceptée pour HIST05 ; spécifications techniques à instruire.**

Construire une personnalisation TEI P5 en ODD, accompagnée de schémas générés,
de contraintes Schematron, d'exemples et de tests. Ne pas confondre les
extractions brutes de témoins et les transcriptions maîtresses d'un document
intellectuel. Préserver les graphies, la structure, les pages et les colonnes
pertinentes ; qualifier explicitement les corrections et lacunes.

Annoter les mentions de personnes (y compris les signataires), organismes,
lieux, ressorts et documents cités à l'aide des éléments et attributs TEI
appropriés, notamment `persName/@ref`, `orgName/@ref`, `placeName/@ref`,
`signed`, `ref/@target` et `pb/@facs`, selon leur contexte. Les cas non résolus
peuvent rester annotés sans identifiant d'autorité, sans création d'identité
fictive. Prévoir des identifiants d'occurrence et de passage stables. La
résolution des références courtes, les vocabulaires de rôles, les mécanismes
de stand-off et les formats d'export des assertions seront formalisés en
HIST05, après étude des usages et essais sur un corpus pilote.

Une signature, une nomination et une simple mention ne sont pas la même
attestation. Les assertions structurées issues des passages identifiés
restent candidates jusqu'à leur validation ; leur extraction ne doit pas
modifier automatiquement les référentiels. Les identifiants externes sont
portés par les autorités plutôt que répétés dans chaque occurrence.

### METH-010 — Reproductibilité, versionnement et diffusion

**État : pratique établie pour les recettes ; principe de documentation transversale accepté, modalités à consolider.**

Associer chaque livraison à un périmètre, aux versions des entrées, aux
scripts et schémas utilisés, à des contrôles mesurables, aux décisions et aux
réserves restantes. Conserver les états antérieurs. Utiliser une branche et
une pull request pour les changements du contrat, avec recette et visa
lorsqu'ils sont requis. Une CI réussie ne valide pas à elle seule les
assertions scientifiques. Les publications doivent indiquer la version
utilisée et, lorsque pertinent, les identifiants pérennes du jeu de données
et de sa documentation. Les licences et autorisations de diffusion doivent
être instruites indépendamment de la validation.

## 3. État de référence au 13 décembre 2026

| Chantier | État |
|---|---|
| HIST02 — Conservation et classement | Clôture opérationnelle ; réserves de sauvegarde et de conservation à suivre |
| HIST03 — Nommage et concordance documentaire | Application vérifiée ; 72 extraits normalisés, 72 relations entre témoins, 94 pages collationnées |
| HIST04 — Récolement scientifique | Installation locale vérifiée : 181 documents, 186 témoins, 195 exemplaires, 225 rattachements dont 154 candidats, 310 preuves, 16 relations documentaires, 32 identifiants hérités |
| HIST04.7 — Documentation méthodologique | Présente synthèse soumise à revue |
| HIST05 — TEI historique | Cahier des charges, modèle, ODD et pilote à construire |
| HIST06 — Transcriptions et annotations | Chantier ultérieur, fondé sur HIST05 |

Les chiffres de HIST04 décrivent un état de travail installé et non un état
public validé. Le rapport d'application du 13 décembre 2026 confirme
`HIST04_APPLICATION_VERIFIEE`, zéro erreur, 1 341 fichiers finaux, aucun PDF
modifié, conservation des fichiers hors plan et des statuts candidats,
sauvegarde des trois archives d'audit brut. Il ne vérifie ni la
synchronisation distante, ni les ACL et attributs étendus ; l'opération
ne dispose pas d'un verrou global.

Les preuves textuelles héritées ne constituent pas une collation intégrale.
Les documents introuvables ou incomplets, les rattachements candidats et les
identités non résolues doivent demeurer visibles dans les états de travail.

## 4. Gouvernance de la documentation

- Cette note constitue le socle transversal, non un remplacement des
  contrats et recettes propres à chaque module. Les spécifications
  normatives restent dans les schémas et contrats dédiés ; les choix
  méthodologiques importants sont consignés ici ou dans une décision
  complémentaire identifiée.
- Pour chaque décision nouvelle : indiquer identifiant, date, statut,
  contexte, choix, alternatives écartées, conséquences scientifiques et
  techniques, référence de la recette et de la PR, et éventuelle décision
  remplacée. Ne pas inventer rétroactivement de dates ni de références.
- Maintenir une distinction entre historique de développement (commits,
  issues, PR), règles de données (contrats/schémas) et justification
  scientifique (notes). Un journal Git seul ne suffit pas à expliquer les
  arbitrages scientifiques.
- Conserver les rapports exhaustifs, matrices de preuves, inventaires
  physiques, fac-similés non autorisés, exports privés, transcriptions non
  diffusables et classeurs maîtres dans les espaces privés. Ne publier que
  des éléments explicitement qualifiés pour la diffusion, y compris dans
  une branche ou une PR. Le dépôt GitHub est public indépendamment de
  l'arborescence GitHub Pages.
- À terme, dériver de ces notes la documentation de réutilisation et les
  sections méthodologiques des futures publications scientifiques, en
  citant une version stable plutôt que l'état courant de la branche.

## 5. Points d'ancrage et limites

Documentation existante du dépôt : [README](../README.md), [notes](./),
[schema](../schema/), [recette](../recette/), [tests](../tests/).
Registres historiques consultables dans le dépôt :
[registre historique de Territoires](../docs/territoires/registre_historique.json),
[registre des ressorts](../docs/data/territoires/registre.json),
[Personnes–Fonctions](../docs/data/personnes-fonctions.json).
La présente note ne modifie aucun de ces contrats.

Pièces justificatives privées : procès-verbal de clôture HIST02 du
13 décembre 2026, rapport d'application HIST03.6b, rapport et README de la
livraison consolidée HIST04.6, rapport d'application HIST04.6b du
13 décembre 2026. Elles ne sont pas annexées à cette note publiable.
Les choix relatifs à HIST05–06 sont des orientations de travail acceptées,
pas des spécifications implémentées ni des résultats validés.

Cette première synthèse est centrée sur la chaîne documentaire historique.
Elle n'est pas un inventaire exhaustif de toutes les décisions antérieures
relatives à Lieux, Personnes, Organismes, Natures d'opération ou à l'Atlas.
Une reprise ciblée des contrats et recettes de chaque module permettra de
les relier progressivement à ce socle, sans réécrire leur histoire.
