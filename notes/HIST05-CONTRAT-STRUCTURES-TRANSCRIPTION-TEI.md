# HIST05.3 — Structures documentaires et conventions de transcription

Version 0.1 — synthèse méthodologique visée le 14 décembre 2026 ; règles candidates à éprouver dans le futur ODD.

Complète [le cahier des charges TEI](HIST05-CAHIER-DES-CHARGES-TEI.md) et [le contrat des identifiants et métadonnées](HIST05-CONTRAT-IDENTIFIANTS-METADONNEES-TEI.md). Les règles de ce document résultent des lots HIST05.3a–e. Elles ne constituent pas une validation des textes, des alignements ou des assertions historiques. Les fichiers d'essai, fac-similés, matrices de preuves et rapports exhaustifs restent privés.

## 1. HIST05.3a — Actes réglementaires

La division documentaire décrit l'organisation du texte et non l'organisation administrative représentée. Ne pas inventer d'article, titre, annexe, visa ou signature. Les divisions correspondent au périmètre intellectuel établi par Sources et au témoin effectivement consulté.

| Construction | Usage |
|---|---|
| text/body/div type=acte | Acte normatif |
| head | Titre ou rubrique attestés |
| div type=preambule | Autorité énonciatrice, visas, considérants, proposition et formule dispositive, dans l'ordre de la source |
| div type=article | Article normatif ; @n pour le numéro documentaire |
| div type=titre, chapitre, section | Hiérarchie attestée |
| list/item | Énumération ou subdivision interne |
| closer/dateline/signed | Formule finale, datation et signature effectivement transcrites |
| div type=annexe | Annexe, dans son ordre documentaire |
| div type=signatures | Repère d'une section volontairement non transcrite, sans signature fictive |
| head type=repere_editorial | Titre construit et non attesté comme leçon de source |

L'ancien opener du prototype CNRAS contenait des paragraphes incompatibles avec son modèle natif TEI P5 4.12.0. Employer une division preambule pour les préambules à paragraphes multiples, sans élargir artificiellement opener. Les rôles des paragraphes seront qualifiés par @ana vers une taxonomie plutôt que par une extension locale de p/@type.

Un closer termine la subdivision qu'il clôt. Si les annexes suivent la signature, prévoir l'acte principal et les annexes dans des subdivisions sœurs sous un conteneur pertinent ; ne pas déplacer la signature. Ce cas doit encore être testé sur des actes réels, notamment le décret de 1994.

Les titres logiques ne supposent pas un paragraphe indépendant dans l'imprimé. Distinguer structuration logique et mise en page. Ne pas exiger d'articles numérotés de manière entière et contiguë : numéros bis/ter, articles uniques, discontinuités et anomalies sont possibles. @n n'est jamais un identifiant. Le visa d'un acte n'atteste pas automatiquement une relation de modification ou d'abrogation. Ne pas déduire une prise d'effet d'une formule d'exécution.

Recette : conversion du préambule CNRAS, préservation de ses neuf paragraphes ; regroupement des repères fragmentaires des deux arrêtés de 2004 ; qualification des 17 titres d'article historiquement construits. Les 28 articles et les 58 ancres existantes sont conservés. Les 26 gaps restent des omissions de transcription. Actes complexes, rectificatifs, signatures multiples, annexes postérieures et autres cas limites restent à éprouver.

## 2. HIST05.3b — Articles de revue, nominations et annuaires

| Construction | Usage |
|---|---|
| div type=article_revue | Article ou chronique éditoriale ; distinct de l'article normatif |
| div type=avis_nomination | Avis sans inventer des articles |
| div type=annuaire | Dossier de renseignements à une date donnée |
| head type=rubrique | Rubrique reproduite |
| div type=serie | Série documentaire attestée (codes éditoriaux P/H) |
| list type=nominations | Liste de nominations, éventuellement imbriquée |
| list type=composition_institutionnelle | Énumération de composantes sans assertion hiérarchique automatique |
| div type=rubrique_territoriale | Rubrique géographique d'annuaire |
| div type=notice_service | Notice descriptive institutionnelle |
| byline | Mention de responsabilité imprimée ; pas une attribution bibliographique fabriquée |

list/@type qualifie le contenu ; @rend ou @style qualifie la présentation. Le passage de type=simple à un type sémantique et rend=simple conserve une convention héritée, pas une nouvelle collation de la matérialité. Ne pas ajouter au rendu une numérotation déjà transcrite dans le texte.

### Avis de nomination

La formule collective peut gouverner plusieurs séries et items. Les assertions futures doivent référencer l'item terminal, la formule commune et son contexte de série/subdivision. Un item parent regroupant plusieurs subdivisions n'est pas une nomination supplémentaire. La date de signature, la publication, la date d'effet, la durée annoncée et la cessation effective sont distinctes.

L'avis pilote de 1965 contient 17 items de premier niveau dans chaque série, deux sous-items dans la dernière circonscription historique, soit 36 items et 35 occurrences nominatives. Les deux valeurs 14 dans la série H restent telles qu'elles sont transcrites ; l'anomalie de Bourgogne doit être collationnée. Les ancres psg- sont indépendantes de @n et ne seront pas réallouées. Aucun signataire n'est fabriqué pour cet avis.

### Annuaire et article

Préserver rubriques, notices, paragraphes, listes, coordonnées professionnelles et notes lorsque documentaires ; ne pas réduire un annuaire à listPerson. Une date d'état documentaire n'est pas une date de nomination. Les données de contact doivent faire l'objet d'une décision de diffusion distincte. Ne pas associer les blocs à un service d'après une extraction OCR intercalant les colonnes.

L'annuaire des Nouvelles de l'archéologie de 1981 reste à transcrire après collation ; un exemple synthétique éprouve les subdivisions. L'article NDA n°5 conserve ses citations et sa ponctuation en l'état ; la délimitation des citations attend le contrôle de la source. Il n'est pas assimilé à l'arrêté qu'il cite.

Recette : 57 ancres candidates ajoutées (46 pour l'avis et 11 pour l'article), 115 ancres au total. Aucun alignement de personne ou assertion de nomination n'a été validé.

## 3. HIST05.3c — Transcription documentaire à fidélité lexicale

Conserver graphies, noms, chiffres, accents, ponctuation, capitales pertinentes, distinctions significatives et ordre de lecture. UTF-8 et NFC pour les nouveaux textes après contrôle ; éviter toute normalisation globale NFKC, substitution mécanique de caractères ou modernisation des graphies. Ne pas substituer les formes d'autorité aux leçons sources.

Corriger l'OCR à partir du témoin ; une erreur de reconnaissance n'est pas une erreur de l'imprimé et ne reçoit pas sic. Conserver extraction initiale, localisation, avant/après, responsabilité et trace de collation. Ressouder les césures purement typographiques après contrôle, préserver les traits d'union lexicaux, limiter la normalisation des espaces. pb/cb pour les pages et colonnes transcrites, lb lorsque pertinent ; @break=no signifie absence de frontière de mot, pas suppression automatique du caractère précédent. Ne pas réordonner les colonnes sur la seule foi de l'OCR.

| Situation | Construction et politique |
|---|---|
| Leçon imprimée problématique établie | sic ; aucune correction imposée |
| Correction éditoriale | choice avec sic/corr ; corr/@resp et justification ; cert si pertinent |
| Lecture incertaine proposée | unclear, motif et responsabilité documentés |
| Passage non transcrit | gap avec reason contrôlé ; étendue uniquement si connue ou qualifiée |
| Restitution | supplied, raison, responsabilité, justification, source si disponible |
| Développement d'abréviation | choice/abbr/expan |
| Régularisation facultative | choice/orig/reg |

Motifs locaux candidats de gap : notTranscribed (omission volontaire), illegible (illisible), lost (perte matérielle), unavailable (portion inaccessible). Le motif n'est pas un état global de complétude. Ne pas inventer une quantité ou une ancre de passage non attesté. Ne pas compter deux fois une lacune par gap et supplied. L'ancienne combinaison extent=unknown unit=text demeure dans le prototype ; éviter unit sans mesure dans les nouvelles instances. Les 26 gaps hérités ne sont pas migrés dans ce lot.

Ne pas inscrire une conjecture dans sic/corr comme fait avant contrôle du témoin. Une correction ou restitution nouvelle requiert justification et contrôle humain avant visa. @resp pointe vers un responsable déclaré ; @source précise la source de l'intervention, non l'autorité nommée. @cert ne remplace pas l'état de collation. Distinguer head type=repere_editorial, note type=editorial et texte effectivement imprimé.

### Deux projections de lecture, un maître

Projection source : choisir sic, abbr, orig ; restitution signalée comme lacune, notes actuelles et titres construits exclus du texte source, incertitudes et lacunes visibles. Projection de lecture : choisir corr, expan, reg quand explicitement encodés ; corrections et restitutions signalées. Aucun choix automatique d'une correction absente. Ne pas utiliser itertext() sans traitement : les branches d'un choice sont alternatives et non contiguës.

La recette de projection est un prototype sur fragments synthétiques ; elle ne traite pas toutes les constructions TEI, espaces, tableaux, citations enchâssées ou coupures de page. Les marqueurs de présentation ne sont pas un format d'export pérenne. Les cinq XML et manifestes demeurent inchangés durant ce lot. Le sic du CNRAS reste à vérifier visuellement.

## 4. HIST05.3d — Tableaux, figures, cartes et organigrammes

Inclure le module figures dans le futur ODD. Encoder les tableaux natifs avec table/row/cell, head si attesté, role pour qualifier en-têtes et données selon le modèle retenu, rows et cols pour dimensions et fusions. Les dimensions logiques et les fusions doivent être cohérentes et ne pas se chevaucher ; tenir compte des cellules fusionnées dans la grille, sans compléter les cellules avec des données supposées. Préserver les absences, répétitions, en-têtes et notes ; ne pas confondre cellule vide et donnée inconnue. Les ancres de ligne ou cellule sont des preuves adressables, non des assertions validées. Les relations résultantes sont construites séparément.

figure, head et figDesc décrivent l'objet graphique ; figDesc est une description actuelle, pas une citation imprimée. graphic désigne une ressource réellement disponible. Ne pas fabriquer d'URL. Une position PDF peut contenir deux pages imprimées : une surface pour la position physique et des zones pour les pages et contenus. pb/@facs peut viser une zone. Documenter le repère (origine, axes, unité, dimensions, échelle, rotation), la méthode et la provenance du rendu ; vérifier les limites et la qualité des zones. Des rectangles approximatifs ne sont pas des coordonnées certifiées. Ne pas exiger une zone pour chaque mot.

Pour un organigramme, séparer trois niveaux : représentation documentaire, libellés transcrits et ancrés aux zones, interprétation des liens. Conserver l'ordre ou la disposition attestés ; si une liste de libellés sélectionnés est construite, le signaler. Ne pas inventer de relation de tutelle d'après une ligne non orientée, un regroupement graphique ou un tronc commun. Le graphe documentaire futur distinguera boîtes, cadres, traits, jonctions, flèches et ambiguïtés ; le module nets reste optionnel à instruire. Les fonctions, organismes et personnes ne sont pas interchangeables.

Deux fragments expérimentaux : tableau du décret du 11 janvier 1965 (deux lignes terminales des Antiquités historiques et en-têtes) et organigramme de la page 76 du BSR Haute-Normandie 1991 (quatre libellés, six zones dans la double page numérique). Le rattachement de l'organigramme à la circulaire de 1991 reste candidat. Un exemple synthétique éprouve les fusions de cellules. L'annexe du décret n° 94-423 de 1994 n'a pas été recollationnée visuellement dans ce lot ; aucun encodage intégral n'est revendiqué. Aucun lien institutionnel ou territorial n'a été créé.

## 5. HIST05.3e — Reproductions annotées, citations et variantes

La publication d'accueil, l'acte reproduit et leurs témoins gardent des identités propres. Une reproduction annotée n'est pas une seconde copie binaire ni une version normative par défaut. Transcrire ses propres leçons, omissions et ajouts ; ne pas reconstituer silencieusement le texte de l'original.

| Construction | Usage |
|---|---|
| seg type=ajout_edition_historique | Ajout constaté ou déclaré de l'édition historique, avec subtype et corresp vers une note imprimée si pertinente |
| seg type=texte_mis_entre_crochets | Passage crocheté déjà présent dans l'original ; distinction entre présentation et ajout de fond |
| note type=note_edition_historique | Note imprimée, numéro, place et ancre locale ; conserver l'appel si transcrit |
| div type=reproduction (ou fragment_reproduction dans les essais) | Reproduction structurée, corresp vers l'acte et sourceDesc vers la publication effectivement consultée |
| quote | Citation délimitée ; source vers la référence pertinente si identifiée |
| ref/@target | Simple renvoi à un document, non nécessairement citation de son texte |

Les crochets imprimés restent des caractères de la leçon. Un ajout historique peut être non crocheté ; un crochet n'atteste pas une addition de contenu. Les interventions actuelles (choice, corr, supplied, etc.) suivent HIST05.3c ; add peut convenir pour une addition matérialisée dans un témoin, mais n'est pas imposé aux différences entre publications. La typologie est une annotation actuelle, non une intervention sur la leçon.

La matrice de concordance externe conserve les deux ancres, la nature, les limites et le statut de la comparaison. Ne pas employer sameAs pour des passages aux leçons divergentes. Évaluer textcrit si le projet requiert ultérieurement un apparat critique ; ne pas imposer cet apparat à toutes les transcriptions. Les deux modes de lecture ne reconstituent pas automatiquement le JO à partir d'une reproduction.

Le cas JO du 7 décembre 1946 et Gallia 1947 a permis d'éprouver les divergences de présentation et de fond (précisions territoriales déjà présentes mais mises entre crochets, ajout territorial déclaré en note, omissions). La lecture est ciblée sur quatre circonscriptions, cinq constats ; elle n'établit ni collation exhaustive ni intention corrective ni modification normative. Les noms et fonctions ajoutés par la publication scientifique sont des attestations distinctes des actes de nomination. La date de l'arrêté ne leur fournit pas une date de prise de fonctions. Les cartes de la revue sont des objets documentaires distincts, à exploiter après critique cartographique. Les constats seront confrontés aux données de Territoires et Personnes lors des recettes scientifiques ; aucun changement de maître dans HIST05.3.

## 6. Recette cumulative au 14 décembre 2026

| Contrôle | Résultat |
|---|---|
| Livraison privée finale | 63 membres ; 26 XML bien formés, copies originales et index compris |
| HIST05.3a | Rejeu : 36 membres identiques ; 4 mutations rejetées |
| HIST05.3b | Rejeu : 43 membres identiques ; 6 mutations rejetées |
| HIST05.3c | 11 tests unitaires dont 9 cas négatifs ; audit de la livraison finale |
| HIST05.3d | Trois exemples et rapport reconstruits à l'identique ; 6 mutations rejetées |
| HIST05.3e | Rejeu : 63 membres identiques ; 6 mutations rejetées |
| Conservation | 5 originaux, 115 ancres textuelles, 26 liens de preuve préservés et cibles localement résolues |
| Comparaison de texte | Séquences de nœuds textuels non blancs des cinq corps préservées depuis HIST05.2e |
| Validation RNG officielle et ODD | Non exécutée |

Les comparaisons portent sur les octets des membres, non les métadonnées du conteneur ZIP. Le rejeu du lot 3a utilise son propre README ; le lot 3b remplace ce README. Les anciens scripts et rapport HIST05.2e ne sont pas recopiés dans la livraison 3a ; ils demeurent dans l'archive antérieure. De 3b à 3e les membres antérieurs sont tous conservés à l'identique. Les contrôles sont spécialisés, non un schéma générique. Les scripts reconstruisent des encodages issus de lectures manuelles, pas les lectures visuelles elles-mêmes.

Les quatre fragments historiques expérimentaux supplémentaires restent hors registre TR. Leurs témoins et localisateurs sont décrits dans des manifestes de recette ; la couverture des index de distribution hérités n'est pas augmentée implicitement. Aucun visa de texte ou d'annotation, aucune attribution définitive de TR, aucune nouvelle assertion, aucun registre maître modifié. Les fragments restent privés.

## 7. Suite et critères de migration

HIST05.4 définira mentions, références, rôles, temporalités et assertions ancrées ; distinguer la portée de l'énoncé et de son contexte, la leçon normative et l'attestation éditoriale. HIST05.5 fixera les modules (dont figures), vocabulaires, ODD et génération des schémas, puis contrôlera les cas positifs/négatifs sur une version P5 déterminée. HIST05.6 comparera les copies aux fichiers effectivement installés et procédera à la collation des témoins, notamment les sources électroniques encore à acquérir, les annexes et les reproductions. La publication éventuelle sera filtrée selon droits, périmètres et visas.

## Références techniques

Référence candidate P5 4.12.0 ; version normative à verrouiller en HIST05.5. Voir les fiches TEI [opener](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-opener.html), [div](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-div.html), [list](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-list.html), [choice](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-choice.html), [gap](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-gap.html), [supplied](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-supplied.html), [table](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-table.html), [cell](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-cell.html), [figure](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-figure.html), [zone](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-zone.html), [seg](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-seg.html) et [quote](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-quote.html).
