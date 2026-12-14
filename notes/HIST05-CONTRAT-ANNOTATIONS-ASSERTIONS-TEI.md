# HIST05.4 — Contrat d’annotation sémantique et d’assertions historiques

Version 0.1, 14 décembre 2026. Consolidation méthodologique des lots HIST05.4a–g, après recette cumulative HIST05.4h. Complète le [contrat des identifiants et métadonnées](HIST05-CONTRAT-IDENTIFIANTS-METADONNEES-TEI.md) et le [contrat des structures documentaires et de transcription](HIST05-CONTRAT-STRUCTURES-TRANSCRIPTION-TEI.md).

Ce contrat est un modèle de travail à éprouver dans le futur ODD et la recette scientifique. Il ne valide ni les transcriptions, ni les identifications, ni les énoncés historiques. Les matrices nominatives, données de preuve, fichiers TEI et scripts spécialisés de recette restent privés ; aucune modification des maîtres et des exports.

## 1. HIST05.4a — Occurrences et identifications

Distinguer cinq objets : mention textuelle, hypothèse d’identification, observation documentaire, assertion et lien assertion–preuve. Une mention porte la leçon et son contexte ; une identification propose ou confirme une autorité externe à cette leçon. Une assertion est un énoncé historique, non un alignement d’identité. Une observation localise une preuve, dont la portée est explicitée par chaque lien.

Les mentions existantes reçoivent un xml:id local men-… indépendant du numéro documentaire, de la graphie, du candidat d’autorité et de l’ordre des lignes. Les anciennes ancres psg- et autres ancres stables sont conservées. Les TR du pilote et leurs nouvelles ancres restent candidats ; ne pas réutiliser les identifiants. Le couple TR/ancre désigne une occurrence ; ajouter révision et empreinte pour une citation reproductible.

persName, orgName, placeName, roleName, rs et ref ne sont pas interchangeables. Un ref est un renvoi, qui peut désigner une source plutôt qu'une autorité de personne. Ne pas remplacer la leçon par la forme préférée. Ne pas attribuer @ref sur la seule foi d’un rapprochement lexical ; maintenir les candidatures en matrice externe jusqu’au visa. Reprendre les préfixes de HIST05.2 et vérifier le type, l’existence et le statut des autorités à l’instantané retenu. Ne pas substituer une clé héritée absente par une autorité de libellé similaire.

Les rapprochements distinguent forme préférée normalisée, variante attestée, hypothèse partielle appuyée par contexte, ambiguïté et absence de candidat. Une unicité lexicale n’exclut pas l’homonymie. La normalisation pour recherche ne modifie pas le texte maître.

Recette : 53 mentions identifiées localement, 14 anciennes URI pilotes préservées, 35 mentions nominatives dont 33 pistes d’identification. Les résultats d’interrogation Git sont figés pour la recette ; celle-ci ne répète pas la recherche complète.

## 2. HIST05.4b — Fonctions, rôles, signatures

Préserver les huit codes CA09 publiés : director_listed, director_explicit, deputy_director, named_contact_unqualified, acting_director, honorary_director, conservator, delegated_powers. Ils mélangent plusieurs dimensions ; ne pas les transformer en une seconde taxonomie concurrente. Le code historique est conservé comme tel lors d’une projection.

Séparer libellé source, fonction conceptuelle, modalité d’exercice (titulaire si attestée, intérim, adjoint, honoraire), rôle dans l’énoncé (personne nommée, signataire, autorité énonciatrice, fonction sans titulaire nommé), mode d’attestation (nomination, liste, désignation explicite, etc.) et responsabilité de l’édition actuelle. Une délégation d’attributions n’est pas nécessairement un titre de fonction. Le signataire ne se confond pas avec l’auteur ni le titulaire d’un poste supposé.

roleName désigne une composante nominale de titre ou de rôle ; éprouver rs type=fonction pour les désignations génériques autonomes. @ana peut qualifier un passage par une catégorie déclarée ; ne pas utiliser @resp pour un rôle historique. signed encode la clôture effectivement présente. Une formule collective gouvernant plusieurs nominations ne doit pas être dupliquée dans chaque item. Un item parent regroupant plusieurs subdivisions ne constitue pas une nomination supplémentaire.

Recette : 39 qualifications candidates, sans nouveau balisage sémantique. Les 473 attestations CA09 validées, 110 autorités, 20 sources, sont conservées ; instantané Git 23dc9e9aa17b8922cadff54bcc64f2044230f138, blob 8ee775f3eea74f6f3b397222670af7584d646344, docs/data/personnes-fonctions.json.

## 3. HIST05.4c — Temporalités historiques

Distinguer date d’acte, signature, publication, entrée en vigueur, effet d’une nomination, durée annoncée, état documentaire, événement de cessation constaté, disposition transitoire et condition juridique. Les dates de recension, transcription, collation, capture, visa et révision relèvent de l’histoire éditoriale.

Conserver la précision attestée (jour, mois, année), sans jour fictif. L’incertitude d’un événement n’est pas un intervalle d’activité. Une durée calendérique (P4Y, P1Y) n’est pas une quantité fixe de jours. La durée annoncée ne démontre ni la continuité d’un mandat ni sa cessation effective. La date d’état d’un annuaire n’est pas une date de nomination. Une transition indemnitaire ne prolonge pas un mandat par elle-même. La rétroactivité déclarée n’est pas une anomalie de chronologie documentaire.

Pour les projections territoriales, expliciter les intervalles [début inclus, fin exclusive) seulement lorsque les bornes sont établies ou qualifiées comme calculées. Ne pas interpréter automatiquement TEI @to comme fin exclusive. Le 1er janvier d'une projection annuelle n'est pas nécessairement la date effective d'une réforme.

Une observation temporelle TMP contient sujet qualifié, rôle, modalité (point, durée, condition), valeur ou déclencheur, précision et preuve localisée. Les 35 nominations du pilote partagent les mêmes deux observations de date d’effet et durée. Pour TEI, when, notBefore/notAfter, from/to relèvent de att.datable.w3c ; ne pas combiner when et bornes. Une condition reste sans date d’effet tant que sa réalisation n’a pas une preuve distincte. La preuve du déclencheur et celle de sa réalisation doivent rester accessibles.

Recette initiale : 23 observations sur huit documents ; 35 liens temporels de nominations. L’arrivée ultérieure de sources n’autorise pas à réécrire les anciennes observations silencieusement : une résolution versionnée doit les compléter. Le lot complémentaire du 14 décembre 2026 apporte l’arrêté du 16 mars 1995 (JO du 7 avril 1995, p. 5552) et permet d’instruire séparément l’installation du CNRA le 14 mars 1995 (art. 23 du décret 94-423) et la publication de l’arrêté le 7 avril (art. 24). Les dates effectives proposées font l’objet d’un delta documentaire distinct, non intégré à la recette HIST05.4.

## 4. HIST05.4d — Relations documentaires et réglementaires

Distinguer citation, visa, reproduction, reproduction annotée, commentaire, rectification éditoriale, modification, abrogation, application et remplacement de références. Une simple citation ne démontre pas une modification ou une abrogation. Le document qui rapporte une relation n’est pas nécessairement son sujet.

Une relation structurée contient sujet, prédicat, objet, document de preuve, passage, mode (direct, rapporté, conditionnel, hérité), temporalité, réserve et statut. Les références à des documents non encore récolés restent des clés candidates. Conserver la distinction document cité/document d’accueil et témoin effectivement consulté, notamment lorsque la preuve HIST04 est indexée sur le document reproduit mais localisée dans la publication d’accueil. Utiliser ref/@target pour un renvoi, quote/@source pour une citation délimitée ; relation pourra servir à la sérialisation des relations si approprié. Ne pas imposer cette sérialisation avant le choix de l’ODD.

Recette : 16 relations héritées et 19 preuves contrôlées ; 10 citations nouvelles, quatre relations rapportées, trois dispositions conditionnelles. Les trois décrets visés aux articles 23 et 24 de D1994 ont été reçus ensuite : leur rattachement reste dans le delta Sources. La clé D1994B désigne le décret n° 94-422, conformément à son identifiant JORFTEXT000000732073 ; compléter la notice sans réallouer la clé.

## 5. HIST05.4e — Modèle des assertions et observations

Un paquet d’assertions contient deux collections, assertions et observations. L’assertion n-aire porte identifiant, type, prédicat, participants qualifiés (rôle, nature, leçon, état de résolution, candidats), mode d’attestation, références temporelles, liens de preuve, réserve, origine, validation scientifique et diffusion. La fonction, le ressort textuel, la géométrie, le service, la personne et le document sont de natures distinctes. Une personne non résolue peut participer à un énoncé documentaire candidat ; une fonction sans titulaire nommé n’autorise pas à fabriquer une personne.

L’observation XML contient document, chemin du membre, empreinte SHA-256, ancre et leçon. Le manifeste relie une transcription candidate au document et à l’empreinte ; aucune révision officielle n’est simulée. Pour un fragment expérimental hors TR, conserver cette distinction. Une observation issue d’une extraction textuelle conserve le témoin, la page PDF, les lignes si disponibles, la référence et l’empreinte de la matrice. Une extraction brute n’est pas une collation. La résolution locale d’une ancre ne valide pas son contenu.

Les liens ont une portée (mention, item, formule, série, parent, disposition, leçon comparative, contexte, etc.) et une polarité (etaye, contredit, contextualise). Une même observation peut servir à plusieurs assertions. Une preuve partielle ne démontre pas tout l’énoncé. Deux leçons divergentes peuvent étayer ensemble l’assertion comparative, sans constituer deux preuves contradictoires de celle-ci. Un arbitrage normatif doit être un énoncé distinct documenté. Les identifiants AST et OBS du pilote ne sont pas des allocations pérennes ; le registre de révisions et la gestion des désaccords restent à concevoir.

La validation JSON Schema Draft 2020-12 est complétée par des contrôles sémantiques ciblés : unicité, résolution des preuves, empreintes, ancres, participants, dépendances temporelles, non-promotion. Elle ne remplace ni le RNG/Schematron TEI ni le visa humain. Le modèle externe peut être sérialisé ultérieurement en stand-off TEI, sans l’imposer au texte.

## 6. HIST05.4f — Extraction prosopographique

Jointure des matrices mentions, rôles, temporalités et repères par TR et ancres, avec vérification de la parenté effective des passages XML. La nomination exige la mention, l’item terminal, la formule collective et le contexte de série ; les subdivisions ont aussi une preuve contextuelle vers le parent. Les numéros documentaires répétés ne sont pas des identifiants. Les anomalies de leçon restent à collationner.

Le pilote extrait 35 nominations (17 P, 18 H), 74 observations distinctes et 142 liens. Deux assertions du lot 4e sont préservées ; 33 ajoutées. Pas de nouvelle identification ni de cessation déduite. La confrontation à CA09 porte sur les candidats PER : 71 attestations retrouvées, 70 même série, 10 même série et libellé normalisé. Ces concordances ne démontrent ni l’identité diachronique des ressorts ni la continuité d’un mandat. Pas de fusion selon personne, fonction et année seules. La requête Git est figée dans une projection, non réexécutée par le script. Les deux personnes non résolues n’ont pas fait l’objet d’une recherche exhaustive d’homonymes.

## 7. HIST05.4g — Extraction institutionnelle et territoriale

Les relations institutionnelles, compétences territoriales, mentions dans une liste, compositions de tableau, constats graphiques et divergences documentaires sont typés distinctement. Un trait d’organigramme ou la co-présence dans une liste ne suffit pas à inférer la tutelle. La composition textuelle d’un ressort ne constitue pas un alignement de géométrie. Les concordances entre le décret de janvier 1965 et les nominations de février préservent les compositions des subdivisions, sans fusion territoriale automatique.

La migration de HIST01 conserve 19 identifiants d’assertion et 26 liens : 11 fragments rapprochés de cinq assertions candidates, sans équivalence déclarée ; 15 localisateurs (cinq articles partiels et dix repères non transcrits) non promus au statut de preuve textuelle directe. Le registre privé CA09 et les textes intégraux restent nécessaires pour migrer les assertions héritées. Les deux actes de 2004 viennent d’être reçus comme témoins : la collation des transcriptions fragmentaires et leur nouvelle version relèvent d’un lot ultérieur.

Recette : 24 nouvelles assertions, dont 13 relations institutionnelles, deux compétences territoriales, trois mentions de liste, une composition de tableau, quatre divergences et un constat de figure.

## 8. HIST05.4h — Recette cumulative et suite

| Contrôle | Résultat |
|---|---|
| Sept scripts rejoués sur leurs archives d’entrée exactes | 7/7 |
| Membres de chaque livraison reconstruits à l’identique | 69, 75, 82, 87, 93, 101, 108 |
| XML bien formés, copies originales et index compris | 26 |
| Originaux préservés | 5/5 |
| Ancres des corps | 115 initiales + 53 mentions = 168 |
| Assertions / observations / liens | 66 / 113 / 200 |
| Mutations négatives rejetées dans les recettes rejouées | 100 |
| JSON Schema du paquet final | Validé |
| Validation RNG officielle et ODD | Non exécutée |
| Registres maîtres modifiés | 0 |

Les vérifications portent sur les membres des ZIP, non sur les métadonnées du conteneur. De 4b à 4g les membres antérieurs sont tous préservés. En 4a seuls quatre XML et leurs manifestes sont enrichis ; la séquence des nœuds textuels non blancs est conservée. Les 66 assertions restent non visées, de diffusion privée. Les mutations testées sont ciblées, non une démonstration d’exhaustivité. Le rejeu des projections ne reproduit pas les lectures visuelles ou les recherches Git.

Le nouveau lot Sources reste séparé de cette recette : aucune réécriture rétroactive, nouvelle collation ni installation de fichiers n’est revendiquée dans HIST05.4h.

HIST05.5 : verrouiller la version P5, le choix des modules, les vocabulaires, l’ODD, la génération des schémas et les tests. HIST05.6 : comparer aux témoins et aux copies effectivement installés, collationner, réviser et enrichir les XML. HIST05.7 : éprouver les projections et l’intégration scientifique en préservant les états antérieurs. Le visa humain doit être daté, attribué, circonscrit, fondé sur les preuves et distinct de la validation des identifications, du texte, des droits et de la diffusion.

Références techniques : [att.canonical](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-att.canonical.html), [roleName](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-roleName.html), [att.datable.w3c](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-att.datable.w3c.html), [relation](https://tei-c.org/Vault/P5/4.12.0/doc/tei-p5-doc/en/html/ref-relation.html), [JSON Schema 2020-12](https://json-schema.org/draft/2020-12).
