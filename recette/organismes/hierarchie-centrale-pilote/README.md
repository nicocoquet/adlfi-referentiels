# Pilote de hiérarchie centrale — recette 1.66

Base publique a3d732cb5605555e94ac95b7cd682623b0e0d041. Chantier #246 / PR historique #247.

Visa éditorial du 2 décembre 2026 : SER-0203 (DGPA), SER-0204 (Service du patrimoine), RSE-0261–0263, HIS-SER-0097/0098. RSE-0053 conservée avec même clé, source et dates, requalifiée en appartenance_ministerielle : pas de parent organique immédiat, pas de date de fin inventée. Le type est distinct de rattachement_service ; il est hors héritage et hors index des enfants de service.

Les tests en mémoire simulent cette requalification avec deux identifiants TMP et trois liens datés du 13 janvier 2010. Aucun changement de docs/data. La projection locale du maître privé reste à exécuter :

```bash
python3 scripts/recette_hierarchie_centrale_166.py MAITRE_165.xlsx MAITRE_166.xlsx --output-dir ~/Downloads/AdlFI_166_recette
```

Le script compare les deux exports issus du même code et des mêmes assets, vérifie les empreintes des maîtres, les changements attendus, la parité des classifications et les tables d'affiliations. Le JSON et le rapport restent dans le dossier de recette privé, pas dans docs/data. Ce script n'a pas encore été exécuté sur les deux maîtres dans le dépôt local de l'éditeur. Ne pas publier avant recette et contrôle visuel.

## Retour de recette locale du 2 décembre 2026

Parité réussie, rapport `rapport_parite_166.json` (reproduit à partir du rapport remis). Les trois SHA-256 ont été recalculées sur les fichiers physiques. Le blob Git `edd000ff73b5c28c71dcba8043b2445283e7b0c9` correspond exactement au JSON reçu (1 883 668 octets). Ce commit prépare la publication ; les maîtres privés restent hors du dépôt. Le test pilote est figé sur le commit 1.65. Le contrôle 1.66 est figé sur le blob de l'export, accessible dans l'historique Git. CI et recette visuelle à réaliser avant fusion.
