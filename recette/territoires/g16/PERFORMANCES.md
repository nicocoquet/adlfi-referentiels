# G16.4 — protocole de performances (non publié)

Base fonctionnelle G16.3 : c5a338a1cd90e16e9dc1f484652f7e849ff22a98.
Aucun changement des données et du lecteur public. Le workflow autonome utilise les mêmes fichiers docs et Chromium que la recette G16.3.

- Volumes des 40 GeoJSON et des ressources dédupliquées (manifeste compris), coûts additionnels du client ; gzip9 déterministe fichier par fichier.
- Page isolée : chargement réel 2021 → 2022 → 2021 ; balayage des 40 collections ; égalité stricte des requêtes aux ressources attendues, aucune source GeoJSON sollicitée ; mesure du tas JS après GC.
- Rechargement de page, même contexte : vérifier les hits HTTP des ressources adressées par empreinte. Les en-têtes sont simulés explicitement, pas mesurés sur GitHub Pages.
- Référence GeoJSON isolée (fetch et parsing uniquement) : 2013, 2021, 2022, 2026. Ne pas comparer ces temps à un rendu complet.
- Navigation réelle, 1400×900 et 390×844, tuiles OSM bloquées via CDP (pas de routing Playwright qui désactive le cache HTTP). Rendu approché par le statut administratif, le panneau des ressorts et deux frames ; timings locaux indicatifs. Contrôles de navigation, de mutualisation 2021–2022, de retour à 2026 et de rafale.
- Inversion forcée en contexte indépendant : retenir la réponse des métadonnées 2013, afficher 2026 avant sa libération, attendre les reconstructions 2013 puis contrôler l'état 2026. Ce scénario ne constitue pas une preuve exhaustive de tous les ordonnancements possibles.

Les invariants sont bloquants ; aucun seuil temporel arbitraire. Les limites de la mesure (CPU CI, simulation locale du cache, CDN Leaflet, aucune compression HTTP, pas de mesure sur appareil mobile réel) sont à rappeler au visa. Les GeoJSON de référence demeurent inchangés. Publication suspendue jusqu'à examen du rapport.
