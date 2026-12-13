# HIST05.1 — Cahier des charges scientifique et éditorial de la TEI historique

Version 0.2 — visa éditorial du 13 décembre 2026 ; rédaction publiable de la version de travail visée.

Périmètre : corpus historique de l'administration et de la recherche archéologiques ; personnalisation TEI P5.

Prérequis : référentiel Sources HIST04.6 installé localement ; décisions METH-001 à METH-010 dans [la méthodologie transversale](METHODOLOGIE-CORPUS-HISTORIQUE.md).

Ce cahier des charges définit des exigences scientifiques et éditoriales. Il ne constitue ni un ODD compilé ni un schéma validé. Les modalités techniques restant à instruire sont distinguées des principes visés. Les transcriptions, matrices de preuves et rapports exhaustifs d'audit restent dans le fonds privé.

## 1. Finalités et périmètre

Le texte encodé doit rester utilisable comme édition documentaire indépendamment de l'exploitation des données extraites. Objectifs :

- Lecture et citation des sources ; accès au passage et au témoin effectivement transcrit.
- Recherche des mentions de personnes, organismes, lieux, territoires, documents cités, dates et fonctions.
- Production contrôlée d'attestations prosopographiques, institutionnelles, territoriales et réglementaires.
- Comparaison des publications originales, versions et reproductions scientifiques.
- Réutilisation des données sans dépendance exclusive à l'interface actuelle d'AdlFI.

Ne sont pas requis pour la première version : restitution typographique au pixel, transcription systématique de toutes les pages du fonds, apparat critique exhaustif, annotation linguistique exhaustive, construction automatique de tous les événements historiques. Le fonds peut comporter des documents non transcrits ou non diffusables.

## 2. Capitalisation sur les prototypes historiques

L'examen de trois copies de transcriptions candidates (avis de nomination de 1965, arrêté constitutif du CNRAS de 1980, article des Nouvelles de l'archéologie de 1981) a établi les besoins suivants : préserver les structures de listes, articles, visas et signatures attestées ; stabiliser les références au fac-similé ; résoudre les anciens identifiants pilotes ; annoter les références réglementaires et les mentions d'autorités ; ne pas créer de signataire pour un avis ne comportant pas de signature. Les fichiers installés seront confrontés aux copies consultées au moment de la migration. Aucun fac-similé n'a été recollationné lors de cet audit.

Le prototype HIST01 contient deux éditions fragmentaires d'arrêtés de 2004. Les validations Relax NG et Schematron locales ont été rejouées avec succès, et dix mutations ciblées ont été rejetées. Il ne s'agit pas d'une validation contre un schéma officiel TEI P5. L'ODD ancien n'a jamais été compilé dans cette recette ; le registre d'entrée historique n'est pas disponible dans la livraison auditée, ce qui empêche le rejeu intégral des onze tests d'origine et la validation indépendante des assertions et alignements.

| Composant | Apport | Limite |
|---|---|---|
| ODD de cadrage | Modules tei, header, core, textstructure, namesdates, linking, transcr | Non compilé, version P5 non figée ; envisager figures pour les tableaux |
| RNG manuscrit | Structure et tests historiques | Front/body/back obligatoires, numérotation numérique, références institutionnelles exigées |
| Schematron local | Omission explicite, cohérence des ancres et URI | Gap obligatoire, articles contigus et URI pilotes : contraintes à généraliser ou écarter |
| Manifeste externe | Index de passages, états de transcription, identifiants et provenance | Ne constitue ni une transcription ni une validation des assertions |
| Scripts | Construction reproductible et tests négatifs | Dépendance au registre d'entrée privé ; absence de génération ODD |

Il faut distinguer repère non transcrit, passage partiellement transcrit et fragment transcrit : une ancre n'est pas une citation. Les signataires indiqués en métadonnées ne sont pas assimilables à des signatures transcrites. Les anciennes références document-passage seront conservées par correspondance, sans modification rétroactive des originaux. Les fragments TEI liés à l'édition courante d'AdlFI et aux notices IdRef ne font pas partie de ce profil par défaut.

## 3. Exigences visées

### TEI-001 — Unités intellectuelles et unités d'encodage

La notice Sources désigne un document intellectuel ; le témoin est l'objet numérique et l'exemplaire son emplacement. Une transcription identifie explicitement le document, le ou les témoins effectivement utilisés, la version de transcription et son périmètre. Ne pas prendre le fichier PDF ni la page du JO comme unité intellectuelle par défaut.

L'identifiant de transcription est distinct de l'identifiant Sources, même si des instances historiques emploient la même chaîne. Les identifiants historiques de passage de la forme clé-document#xml:id restent résolubles par une table de correspondance.

Cas ordinaire : une unité TEI pour une transcription d'un document à partir d'un témoin de base. Une version textuelle substantiellement distincte, par exemple une reproduction annotée, peut avoir sa propre unité TEI, reliée à la notice et au témoin correspondants. Deux PDF distincts binaires ne justifient pas nécessairement deux transcriptions. Plusieurs actes sur une page peuvent avoir des unités TEI distinctes. Les publications collectives et les avis sont conservés comme tels tant que les limites ou actes individuels ne sont pas établis. Un article reproduisant un acte est encodé dans son contexte ; le passage peut être relié au document cité sans fabriquer une édition de l'original.

Ne pas réutiliser un identifiant supprimé ni modifier un ancrage cité sans table de migration. La forme exacte des identifiants de transcription sera fixée dans HIST05.2.

### TEI-002 — Métadonnées et responsabilité

Le teiHeader documente le titre, le type documentaire, la référence bibliographique, l'identifiant Sources, le témoin de base, les localisateurs, les éventuels témoins de comparaison, les dates qualifiées, les responsabilités (transcription, collation, annotation, validation), l'état de travail et les conditions de diffusion. sourceDesc décrit les sources effectivement utilisées ; encodingDesc documente les conventions ; revisionDesc conserve l'historique des opérations.

Le titre bibliographique normalisé ne remplace pas le titre transcrit dans le corps. Ne pas confondre auteur, signataire, transcripteur et validateur. La référence aux versions des autorités et du schéma permet de reproduire la validation sans copier intégralement les référentiels dans chaque en-tête.

### TEI-003 — Fidélité et lisibilité

Transcription documentaire structurée à fidélité lexicale : conservation des graphies, noms, chiffres, ponctuation, capitales pertinentes, distinctions significatives et ordre de lecture ; normalisation limitée des espaces de composition et des césures purement typographiques après contrôle. Ne pas remplacer le texte imprimé par les formes d'autorité. Corriger l'OCR après examen du fac-similé, sans faire passer cette opération pour une correction éditoriale de l'imprimé.

Coder les leçons imprimées problématiques (sic ou choice/sic/corr si correction établie), les abréviations développées (abbr/expan), les lectures incertaines (unclear), les lacunes (gap) et les restitutions (supplied) selon leur statut. Ne pas inventer le contenu manquant. Identifier les corrections conjecturales et leur responsabilité. Les ajouts entre crochets d'une édition scientifique font partie de cette édition et sont distingués des ajouts de notre propre éditeur. Les conventions détaillées seront arrêtées dans HIST05.3.

### TEI-004 — Ancrage au fac-similé

Préférer une structure logique text/body/div reliée à la matérialité par pb, cb et, si nécessaire, lb ou facsimile/surface/zone. La mise en page prime localement lorsqu'elle conditionne le sens (tableaux, organigrammes, colonnes).

Distinguer pagination imprimée, numéro physique du PDF (base 1) et témoin. Une page partagée ou une zone partielle ne vaut pas transcription intégrale ; expliciter les limites. Référencer le témoin indépendamment du chemin physique (identité TEM- et SHA-256 complet, résolution par registres). Les @facs peuvent pointer vers des surfaces identifiées ou vers un localisateur résolu par le projet. Ne pas inventer d'URL publique de témoin privé. Éprouver la syntaxe et le résolveur sur les fichiers réels.

### TEI-005 — Structures documentaires

Profil commun, avec conventions typologiques pour acte normatif (titre, visas, formule dispositive, articles, annexes, datation, signatures), avis de nomination (texte, séries, listes), article ou chronique (titres, paragraphes, citations, notes, figures), annuaire (listes, tableaux, rubriques, date d'état), correspondance/circulaire et organigramme.

Tester les variantes avant de fermer les modèles de contenu. @n conserve notamment les numéros bis/ter, les doublons imprimés et les lacunes. xml:id reste indépendant de @n. Front, back, visas et signatures ne sont pas obligatoires pour tout document. Distinguer les titres et repères fournis des leçons transcrites. Préserver la structure des tableaux ; distinguer transcription et interprétation de l'organigramme.

### TEI-006 — Mentions d'autorités

Conserver la forme textuelle. Employer persName pour personnes citées ou signataires, orgName pour organismes, placeName pour lieux, roleName pour fonctions lorsque pertinent. Distinguer les ressorts des services qui les administrent et des lieux qui les composent. Prévoir des xml:id stables pour occurrences et passages exploités comme preuves.

Utiliser @ref pour les autorités identifiées, ref/@target ou un mécanisme bibliographique approprié pour les documents cités. Examiner les URI complètes et les pointeurs abrégés listPrefixDef/prefixDef ; aucune base URI publique n'est présupposée. Résoudre les identifiants hérités dans leur espace d'origine ; seuls les alias d'identité justifient une substitution de clé. Les identifiants externes d'autorités restent dans les référentiels. Les identifiants DILA du document et de ses articles peuvent être conservés comme identifiants de la manifestation ou localisateurs.

Une résolution technique ne vaut pas validation scientifique de l'alignement. Le statut et la responsabilité de l'annotation doivent être exploitables. Un nom ambigu peut être balisé sans @ref, avec état de résolution explicite à définir. Aucun identifiant fictif en production.

### TEI-007 — Fonctions, signatures et mentions indirectes

Distinguer signataire attesté, contresignataire, signataire par délégation, personne nommée, sortante, citée et auteur d'un article. signed transcrit une signature présente dans la source ; une attribution bibliographique ou une formule « par arrêté du ministre » ne justifie pas la fabrication d'un signataire. Une personne désignée seulement par son rôle n'est pas automatiquement identifiée. Les rôles sont contextuels, non invariants de l'autorité.

### TEI-008 — Citations et relations réglementaires

Les éditions fragmentaires peuvent conserver des ancres de repérage sans texte, sans les présenter comme citations. gap distingue les omissions volontaires (ancien motif local notTranscribed, à harmoniser), les passages illisibles et les lacunes matérielles. Ne pas imposer de gap aux transcriptions intégrales ; une signature absente du témoin n'est pas un passage volontairement omis. Signaler les en-têtes ou numéros fournis par l'éditeur.

Lier visas, renvois et références aux notices Sources après contrôle, y compris les actes connus mais non acquis. Lier séparément les citations textuelles et les actes reproduits. Modification et abrogation nécessitent preuve explicite et qualification temporelle ; une simple citation ne les démontre pas. Distinguer dates d'effet, publication et signature.

### TEI-009 — Assertions historiques

Séparer transcription (forme source), annotation (identification) et assertion (interprétation relationnelle). Prévoir des assertions candidates structurées avec type, participants qualifiés, source, ancrage, date ou intervalle, modalité temporelle, statut et responsabilité. Les relations à plusieurs participants (nomination : personne, fonction, institution, ressort, date d'effet) ne doivent pas être réduites artificiellement à une relation binaire dépourvue de contexte.

Évaluer standOff et les tables externes en HIST05.4. Les assertions restent ancrées dans la TEI et leur validation est indépendante. L'export n'écrit jamais directement dans les référentiels maîtres.

### TEI-010 — Validation et reproductibilité

ODD maître versionné ; génération du Relax NG et des contraintes Schematron à partir d'une version précise de TEI P5 et d'une chaîne d'outils identifiée. TEI P5 4.12.0 (28 juillet 2026, révision 113e933e2) est la référence candidate de l'audit ; la version réellement utilisée et les outils seront verrouillés lors de la recette de génération. Le prototype historique ne fixe aucune version.

Trois étages indépendants : XML bien formé et validation RNG ; contraintes Schematron de structure et de cohérence ; recette externe résolvant identifiants, passages, empreintes, localisateurs et versions de référentiels. La validation RNG ne contrôle ni l'exactitude historique ni l'identité d'une personne. Prévoir cas négatifs et tests de non-régression de la transcription de base.

### TEI-011 — Statuts, droits et diffusion

Conserver indépendamment acquisition, complétude, collation, transcription, annotation, validation scientifique et diffusion. La validation structurelle n'autorise pas la publication du texte. Les schémas, exemples synthétiques, méthodes et tests non confidentiels peuvent être versionnés dans Git ; les transcriptions de travail, preuves privées et données à droits non établis restent dans le fonds privé. Une diffusion partielle doit préserver les preuves nécessaires sans exposer de chemins locaux. Ne pas annexer les fichiers privés à une PR publique.

## 4. Corpus pilote

| Document | Fonction | Contrôle spécifique |
|---|---|---|
| Arrêté du 11 février 1965 | Avis de nomination et listes P/H | Mentions, numérotation problématique, dates d'effet, aucune signature inventée |
| Arrêté du 23 janvier 1980 (CNRAS) | Acte constitutif | Visas, articles, signature et rôles, résolution des URI historiques |
| Nouvelles de l'archéologie, 1981, n° 5 | Article avec citation normative | Citation, bureaux, ordre de lecture des colonnes |
| Arrêté du 19 novembre 1946 | Délimitation réglementaire | Ressort/service, articulation territoire/date, collation des limites |
| Gallia, 1947, législation archéologique | Édition annotée de 1946 | Ajouts de l'édition distincts de l'original |
| Décret n° 94-423 du 27 mai 1994 | Décret avec annexe | Tableau des CIRA, siège/ressort, abrogation conditionnelle et modification |
| Nouvelles de l'archéologie, 1981, n° 6 | Annuaire | Date de l'état, rôles, structures et personnes |
| Circulaire du 7 octobre 1991 | Circulaire et organigramme reproduit | Statut de reproduction, structure visuelle, relations hiérarchiques sans extrapolation |

Deux cas supplémentaires de non-régression HIST01 : arrêtés du 14 octobre 2004 sur l'organisation et les missions, pour éprouver omissions volontaires, repères non transcrits, sources électroniques, alignements candidats, identifiants DILA et liens de preuve hérités. La migration attend la qualification des témoins. Certains rattachements restent candidats ; la collation préalable à l'encodage pilote fait partie de la recette. Une sélection documentée de passages suffit à éprouver une construction sans qualifier abusivement le résultat d'intégral. Prévoir ensuite un échantillon de documents intégraux.

## 5. Critères d'acceptation

| Contrôle | Critère |
|---|---|
| Identité | Pas de doublon de transcription ; notice Sources et témoin de base résolus, ou lacune déclarée pour un document non transcrit |
| Ancrage | Passage exploité localisable indépendamment d'un chemin local ; pagination et limites vérifiées visuellement |
| Fidélité | Aucun remplacement silencieux d'une leçon ; normalisations tracées ; état de collation exact |
| Structure | Les huit cas structurants éprouvent les constructions du profil ; XML bien formés, RNG et Schematron satisfaits |
| Mentions | Toute référence déclarée résout une autorité du bon type à la version indiquée ; ambiguïtés identifiables, non forcées |
| Assertions | Participants, relation, date et preuve contrôlables ; export candidat sans écriture sur les maîtres |
| Régression | Conservation des textes et identifiants hors corrections explicitement validées ; comparaison avant/après documentée |
| Diffusion | Aucune source privée, chemin personnel, assertion non visée ni texte à droits non qualifiés publié par défaut |
| Reproductibilité | Versions du schéma, générateur et référentiels fixées ; tests positifs et négatifs rejouables |

## 6. Feuille de route

- HIST05.1 : cadrage et audit HIST01 réalisés ; exigences v0.2 visées. Comparaison des fichiers effectivement installés à effectuer lors de la migration.
- HIST05.2 : contrat d'identité des transcriptions, modèle teiHeader, versionnement, statuts et résolution des témoins.
- HIST05.3 : structures typologiques et conventions de transcription.
- HIST05.4 : vocabulaires de rôles, références, identifiants d'occurrence, assertions et export.
- HIST05.5 : ODD, génération de schémas, validation et tests.
- HIST05.6 : migration et collation du corpus pilote, sans écrasement des originaux.
- HIST05.7 : extraction, contrôles référentiels et recette scientifique.
- HIST05.8 : documentation et publication des spécifications autorisées.
- HIST06 : transcription et annotation du corpus.

## 7. Références techniques

Guidelines TEI P5 : [représentation des sources primaires](https://tei-c.org/release/doc/tei-p5-doc/en/html/PH.html), [sourceDesc](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-sourceDesc.html), [prefixDef](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-prefixDef.html), [standOff](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-standOff.html), [gap](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-gap.html), [schemaSpec](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-schemaSpec.html), [ODD et documentation](https://tei-c.org/release/doc/tei-p5-doc/en/html/TD.html).

Ces liens désignent la documentation courante ; la version normative effectivement utilisée sera fixée et conservée avec la chaîne de génération en HIST05.5. La version publique de cette note omet volontairement les noms d'archives privées, empreintes des fichiers privés, clés de preuve et détails nominatifs d'audit. Elle conserve les exigences et critères du cahier des charges visé.
