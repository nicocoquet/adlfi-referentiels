# HIST05.2 — Identifiants, témoins et métadonnées des transcriptions TEI

Version 0.1 — principes méthodologiques visés le 14 décembre 2026 ; spécification technique à éprouver dans HIST05.3–5.

Prolonge [METH-001 à METH-010](METHODOLOGIE-CORPUS-HISTORIQUE.md) et [TEI-001 à TEI-011](HIST05-CAHIER-DES-CHARGES-TEI.md).
Synthèse publiable des contrats et recettes HIST05.2a–e. Le visa porte sur la méthode et les orientations de modélisation, non sur l'attribution définitive des identifiants, les textes, les alignements, les droits ou la conformité au futur ODD.

## HIST05.2a — Identité et révisions

| Niveau | Identifiant | Objet |
|---|---|---|
| Document intellectuel | Clé Sources existante | Identité bibliographique |
| Témoin numérique | TEM- + SHA-256 intégral en hexadécimal minuscule | Identité binaire |
| Transcription | TR- suivi d'au moins six chiffres | Identité d'une édition numérique |
| Passage ou occurrence | TR-…#xml:id | Localisateur logique dans l'édition |
| Passage dans une révision citée | Triplet (TR, révision, xml:id) | Localisateur versionné |

Les clés sont indépendantes ; elles ne codent ni les chemins, ni le type, ni la date, ni le statut. Attribuer les TR dans un registre privé versionné avec contrôle d'unicité sous verrou ; si le travail devient distribué, réexaminer l'allocation (plages réservées ou UUID). Ne jamais recycler une clé. Les cinq TR de la recette sont des propositions, non des allocations enregistrées.

La racine TEI/@xml:id porte TR. L'identifiant Sources est indiqué séparément dans l'en-tête. Les anciennes racines restent des clés héritées de transcription, qualifiées par espace. Le registre de transcriptions, son historique de révisions et le registre de clés héritées de transcription/passage sont distincts du registre des identifiants hérités de Sources.

Conserver les xml:id historiques. Préférer pour les nouveaux identifiants locaux psg-000001, men-000001 ou équivalents opaques ; compteurs indépendants par transcription, jamais recalculés d'après l'ordre du texte. @n conserve la numérotation documentaire, y compris les bis/ter, anomalies et doublons imprimés. Une ancre ne présume ni transcription ni exactitude.

Une correction, annotation ou extension de fragment conserve TR par défaut. Une édition distincte fondée sur une autre version textuelle justifie une autre TR. Une correction de l'identification du témoin ne suffit pas en elle-même à créer une nouvelle TR ; documenter les changements de base. Les révisions enregistrées portent un numéro monotone r000001, r000002, etc. ; conserver immuablement les octets et les dépendances des révisions enregistrées, visées ou diffusées. Les projections d'essai ne consomment pas de numéros définitifs. Ne pas inventer de révision rétrospective. Le manifeste externe porte le SHA-256 du XML (jamais une empreinte de soi-même dans le XML).

Pour scission, fusion, retrait ou déplacement de passage, conserver les cibles historiques dans leurs révisions et établir des correspondances qualifiées (remplacement, scission, fusion, retrait, non-équivalence). Une redirection automatique exige une équivalence démontrée. La syntaxe TR#ancre est une clé logique, non une URI publique instituée.

## HIST05.2b — Références aux autorités

Les préfixes du projet distinguent les espaces de clés existants. La casse est significative. Ne pas normaliser les clés par libellé, supprimer les zéros initiaux, ou fusionner les espaces d'identifiants.

| Préfixe | Référentiel et clé |
|---|---|
| adlfi-per | Personnes : authorities[].id (PER-) |
| adlfi-org | Organismes : authorities[].id (ORG- et SER-) |
| adlfi-src | Sources : documents.tsv, id |
| adlfi-lieu | Lieux : ARK Pactols enregistré dans autorites[].ark_pactols |
| adlfi-ressort | Registre CIRA/CTRA : territories[].key |
| adlfi-ressort-version | Registre CIRA/CTRA : versions[].key |
| adlfi-occ | Registre historique : occurrences[].occurrence_id |
| adlfi-tem | Identité numérique du témoin (TEM-) |
| adlfi-page | Position physique dans un PDF : TEM-…/N |

Un ressort, sa version, son occurrence historique et le service qui l'administre ne sont pas interchangeables. Un code COG isolé n'est pas une identité historique pérenne : préciser au moins le niveau et le millésime. La couverture de Lieux est celle de l'instantané, non un index national exhaustif. Étendre explicitement les espaces de clés au besoin.

Conventions candidates : persName/@ref vers Personnes, orgName/@ref vers Organismes, placeName/@ref vers Lieux ou ressort selon le référent ; rs pour les ressorts, versions et occurrences (typologie à fixer en HIST05.4), ref/@target pour les renvois vers Sources. Une référence d'identification interne désigne une seule autorité. Les alternatives incertaines appartiennent au dossier d'alignement ; une mention non résolue peut être balisée sans @ref. Les identifiants externes restent gérés par les autorités. Les fragments locaux et les URI externes légitimes ont leurs propres contrôles. Le lien vers une notice Sources non acquise ne prouve pas son texte.

### Résolution et héritage

Le contrôle syntaxique ne remplace ni le contrôle d'existence dans un instantané ni la validation de l'alignement. Distinguer PRESENT, ABSENT_SNAPSHOT, SYNTAXE, PREFIXE_INCONNU, TYPE_INCOMPATIBLE, CONTEXTE_REQUIS, HERITE_A_INSTRUIRE et HERITE_AMBIGU. Une absence dans un index partiel n'est pas une absence dans le référentiel maître. Une autorité présente peut rester candidate, inactive ou non diffusable.

Seules les correspondances d'identité explicitement autorisées après visa pourront conduire à une substitution. HERITE_PRESERVE est un statut hérité et non une preuve nouvelle. Les renvois vers une version, un passage ou une publication collective ne sont pas des alias d'identité. Même les alias d'Organismes doivent être revus lors de la migration, notamment s'ils changent de catégorie. Conserver l'espace d'origine et le statut de la clé. L'ancien format urn:adlfi:pilot: relève de la migration et non du format d'émission.

### Profil portable de distribution

Le prototype définit neuf prefixDef dans encodingDesc/listPrefixDef, avec des expansions relatives à une distribution comprenant tei/, index/ et manifestes/. Les index comportent un xml:id résoluble et la clé originale distincte ; les clés complexes de Lieux, pages et occurrences exigent une transformation déterministe et sans collision. À titre de convention expérimentale :

```xml
<prefixDef ident="adlfi-per"
           matchPattern="^(PER-[0-9]{6,})$"
           replacementPattern="../index/personnes.xml#$1"/>
```

Le chemin développé est un chemin de distribution, non le chemin du maître. Une URI institutionnelle pourrait le remplacer ultérieurement sans changer les identifiants de référence. Les préfixes ne sont pas supposés résolus nativement par un navigateur. La recette Python a éprouvé les motifs sur les index livrés ; contrôler également leur sémantique XPath/XSLT, les collisions sur les jeux complets (notamment le séparateur -- pour les occurrences), la portabilité des URI et la résolution de tous les fragments avant mise en production.

## HIST05.2c — Témoins et localisateurs

TEM- identifie les octets, non le document intellectuel ni le rendu. Plusieurs exemplaires identiques peuvent correspondre à un seul témoin ; leurs chemins sont résolus dans exemplaires_temoins.tsv. Un changement binaire crée un nouveau témoin ; un déplacement sans changement d'octets n'en crée pas.

adlfi-tem:TEM-… désigne le témoin entier. adlfi-page:TEM-…/N désigne une position physique dans un PDF, N entier positif sans zéro initial, en base 1. Séparer cette position du libellé imprimé et des étiquettes du lecteur PDF. Une résolution de page ne certifie pas son libellé ; un décompte hérité déclaré n'est pas un décompte vérifié.

Pour accéder au témoin, sélectionner un exemplaire disponible sous la racine autorisée, vérifier ses octets et ses bornes de page, puis convertir l'index pour l'API du lecteur seulement si nécessaire. Distinguer absence de l'instantané, indisponibilité physique et empreinte divergente. Ne pas publier des chemins locaux. Ces vérifications doivent être éprouvées sur le fonds installé.

Le modèle de référence pour une page utilisée est facsimile/surface avec xml:id local, @corresp vers la position du témoin, @source vers la description bibliographique du témoin et @n pour le libellé imprimé documenté. pb/@facs pointe vers la surface ; cb signale les colonnes. Une surface peut ne pas avoir de graphic si aucune image n'est distribuée. Ne pas inventer d'URL graphique.

Les zones sont facultatives et réservées aux besoins scientifiques de précision. Décrire le repère, l'unité, la rotation et les limites ; aucune coordonnée sans inspection. Une représentation graphique produite doit conserver sa provenance, son empreinte et la transformation de coordonnées. Pour une source électronique structurée, employer son identité binaire après acquisition, sa version et ses localisateurs natifs (p. ex. identifiants d'articles DILA) ; pas de pagination PDF fictive. Pour les images, définir les surfaces et zones après examen.

### Concordances documentaires

Les 72 relations HIST03, 119 couples de positions et 94 preuves de pagination donnent 213 positions distinctes. Conserver correspond_a_des_pages_de sans en déduire une filiation technique. Les concordances n'autorisent ni le remplacement silencieux d'un témoin de base ni l'affirmation que le texte ou les limites de l'acte sont collationnés. Les rattachements intellectuels conservent leurs statuts HIST04. Les localisateurs issus d'une couche texte ou hérités d'une édition restent distincts des preuves visuelles HIST03.

## HIST05.2d — Métadonnées, responsabilités et états

Sources porte la description canonique du document ; les registres de témoins et de rattachements portent la provenance matérielle. Le registre TR porte les révisions, périmètres et dépendances. La TEI décrit l'édition et les sources réellement utilisées ; elle peut projeter des données bibliographiques datées. Une divergence entraîne un signalement, pas une mise à jour silencieuse. L'état de transcription affiché dans Sources devra être une projection documentée des éditions, pas une saisie concurrente. La découverte d'un fragment ne change pas automatiquement le statut a_transcrire.

Le registre éditorial par révision gère les états et les événements de validation ; le teiHeader projette les états de la révision. Les autorisations de diffusion effectives, éventuellement révocables, restent également gérées à l'extérieur. Les assertions portent leurs propres états.

### Vocabulaire des états (v0.1-candidat)

Un état par axe et par révision, avec taxonomies versionnées. Les valeurs techniques suivantes sont celles du prototype et restent à éprouver dans la recette ODD.

| Axe | Valeurs |
|---|---|
| provenance | inconnue, temoin_declare, temoin_candidat, source_electronique_non_conservee, temoin_confirme |
| couverture | inconnue, repere_seul, fragmentaire_declaree, integrale_declaree, fragmentaire_verifiee, integrale_verifiee |
| collation | inconnue, non_effectuee, partielle, collationnee |
| annotation | inconnue, sans_annotation, en_cours, recette_sur_perimetre |
| validation_texte | non_visee, validee_sur_perimetre, a_reexaminer |
| validation_annotations | non_visees, validees_sur_perimetre, a_reexaminer |
| droits | a_qualifier, restrictions_identifiees, autorises_sur_perimetre |
| diffusion | privee, autorisee, publiee, retiree |

Une couverture déclarée n'est pas une couverture vérifiée. Une édition fragmentaire peut être validée sur son périmètre si les limites sont vérifiées et le texte effectivement transcrit collationné. Un repère seul n'est pas un texte transcrit. Sans_annotation ne signifie pas absence de structure ni de mentions non résolues. Un état inconnu n'est pas un échec.

### Préconditions de visa et diffusion

Le visa du texte exige le témoin confirmé, la couverture vérifiée et la collation complète du périmètre, ainsi qu'un événement de visa daté et responsable. Le visa d'annotation exige une recette d'identifiants, le signalement des non-résolus et un événement de visa sur le périmètre. Il n'exige pas de résoudre toutes les mentions.

Une édition scientifique publique exige au minimum le visa du texte, les droits documentés pour les composants diffusés et une décision explicite de diffusion ; les annotations publiées doivent être visées sur leur périmètre. Les assertions sont filtrées séparément. La publication éventuelle d'un prototype expérimental sous un autre régime est une décision distincte. Un visa ne se transmet pas automatiquement à une nouvelle révision : réexaminer les modifications et leur impact.

Une preuve de validation comporte révision ciblée, date, responsable, périmètre et localisateur de rapport. La recette automatique vérifie les préconditions de métadonnées, non l'authenticité du rapport, la compétence du validateur ni la réalité juridique des droits. Les droits du texte, du fac-similé et de l'édition sont instruits indépendamment.

### Responsabilités

Rôles proposés : transcription, préparation OCR, collation, encodage, annotation, description bibliographique, migration, validation du texte, des annotations ou des assertions, autorisation de diffusion. Un rôle déclaré atteste une contribution réalisée, pas une tâche assignée. Le validateur est un humain identifié ou une responsabilité institutionnelle explicitement mandatée et documentée. Documenter les outils, logiciels et IA d'assistance (versions si connues) sans leur attribuer de responsabilité de validation ; conserver les crédits hérités en les qualifiant. Ne pas créer de personne fictive dans le référentiel pour un agent éditorial ; un identifiant local suffit.

Auteur et signataire historiques ne sont pas des contributeurs de l'édition numérique. Une signature non reproduite ne devient pas signed. Distinguer dates historiques de signature, publication, effet et état d'annuaire, dates d'accès et événements éditoriaux ; ne pas augmenter artificiellement leur précision.

## HIST05.2e — Modèle d'en-tête et manifeste

| Emplacement TEI | Convention |
|---|---|
| TEI/@xml:id, @xml:lang | TR et langue documentée |
| fileDesc/titleStmt | Titre de l'édition, respStmt des contributions attestées |
| editionStmt/edition/@n | Révision enregistrée ou candidat-0.1 pour la projection |
| publicationStmt | authority, idno type=ADLFI-TR, availability |
| sourceDesc/bibl type=document_intellectuel | Notice, idno type=ADLFI-SOURCES, @ref canonique, dates qualifiées |
| sourceDesc/bibl de témoin | Rôle, lien @corresp vers le document, idno type=ADLFI-TEMOIN si connu, réserve de provenance |
| encodingDesc/projectDesc/p/ref | Lien vers le manifeste externe |
| encodingDesc/editorialDecl | Politique de transcription et conventions |
| encodingDesc/listPrefixDef | Résolution des préfixes du projet |
| encodingDesc/classDecl | Taxonomies d'état et de typologie |
| profileDesc/langUsage, textClass/catRef | Langues, typologie, un état par axe avec @scheme et @target locaux |
| revisionDesc/change | Date, responsabilité et intervention attestée |
| facsimile/surface (hors en-tête) | Surfaces consultées et liens matériels |

Contrôler l'égalité des deux occurrences de l'identifiant TR et la concordance avec les registres. Les titres normalisés ne remplacent pas les titres transcrits. Préserver les événements attestés, distinguer projection et visa. Ne pas inventer d'auteur, signataire, date de consultation, licence ni témoin. Une source électronique déclarée mais non conservée peut figurer dans sourceDesc avec cette réserve ; un candidat de rapprochement non consulté reste dans le manifeste, pas comme témoin employé. Une source web connue n'est pas une capture acquise.

Le manifeste externe identifie XML d'entrée et de sortie, instantanés Sources et référentiels, empreintes des index, états et transformations. Conserver les dépendances effectivement utilisées et leurs versions, le schéma et sa chaîne de génération lors de HIST05.5. Le hash de la livraison HIST04.6 identifie cet instantané, pas l'état local actuel. Pour toute révision enregistrée, rapprocher le manifeste du registre TR et des preuves de visa ; éviter une dépendance circulaire d'empreintes.

## Recette de préparation et réserves au 14 décembre 2026

| Contrôle | Résultat observé |
|---|---|
| HIST05.2a — anciens passages et liens | 31 ancres HIST01 et 26 liens projetés (19 assertions concernées) |
| HIST05.2b — résolution d'autorités | 23 tests ciblés sur instantané Sources et échantillons Git ; références historiques absentes ou candidates signalées |
| HIST05.2c — témoins | 186 témoins, 195 exemplaires, 180 PDF dont 171 décomptes vérifiés ; 16 tests ciblés |
| HIST05.2d — métadonnées | 8 axes ; 16 tests de cohérence |
| HIST05.2e — en-têtes | 5 XML bien formés, 58 ancres textuelles conservées, 2 facs modifiés, 14 valeurs à URI pilotes conservées |
| Distribution expérimentale | 9 index, 597 entrées, 2 985 expansions testées, 10 mutations négatives rejetées |
| Validation RNG officielle et ODD du projet | Non exécutée |

Les 31 repères HIST01 comprennent 22 repères non transcrits, 3 partiels et 6 fragments transcrits. La conservation des 26 liens ne constitue pas un visa de leurs assertions. Les deux facs modifiés pointent vers des surfaces locales ; le corps textuel est conservé selon la comparaison canonique de la recette. Les 214 positions de page de la distribution comprennent les 213 positions HIST03 et une position héritée supplémentaire, non une nouvelle collation. Les index Sources et témoins sont complets pour l'instantané utilisé, les autres index sont des échantillons.

Les trois copies XML de bibliothèque n'ont pas encore été comparées aux octets installés sur le Mac. Aucun fac-similé n'a été recollationné, aucune source nouvellement acquise, aucun alignement nouvellement validé. Le témoin de base du CNRAS reste à confirmer ; les sources électroniques des deux arrêtés de 2004 restent à acquérir. Les URI pilotes sont conservées et signalées ; migration en HIST05.4. Les registres maîtres et fichiers originaux ne sont pas modifiés. Les prototypes, index privés et preuves restent dans le fonds privé.

## Suite

HIST05.3 fixera les structures et conventions de transcription ; HIST05.4 les vocabulaires d'annotation, alignements, identifiants d'occurrence et assertions ; HIST05.5 compilera l'ODD, verrouillera TEI P5 et la chaîne de génération, et éprouvera RNG/Schematron et les résolutions externes. La recette de migration et le corpus pilote en HIST05.6 devront comparer les fichiers réellement installés, vérifier les témoins, conserver les ancres et attribuer les TR après contrôle. Le visa scientifique des textes et annotations n'est pas anticipé par la présente note.

## Références techniques

Référence candidate : TEI P5 4.12.0, révision 113e933e2. À confirmer et conserver avec la chaîne de génération.

- [W3C xml:id](https://www.w3.org/TR/xml-id/)
- [TEI prefixDef](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-prefixDef.html)
- [TEI surface](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-surface.html)
- [TEI att.global.facs](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-att.global.facs.html)
- [TEI teiHeader](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-teiHeader.html)
- [TEI catRef](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-catRef.html)
- [TEI respStmt](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-respStmt.html)
- [TEI revisionDesc](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-revisionDesc.html)
- [TEI availability](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-availability.html)
