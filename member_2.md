# Random Forest : modèle de comparaison uniquement

> **Statut : référence de comparaison. Le Random Forest (RF) n'est PAS dans le système final.**
> Le détecteur final est **M** (`detect/learned.py`, modèle retenu : LOF).

## 1. Objectif

Le RF répond à deux questions :

1. **Que donne un modèle supervisé quand l'attaque est connue ?** Le RF est entraîné avec des attaques étiquetées (step, drift, replay).
2. **Que se passe-t-il face à une famille d'attaque jamais vue ?** On retire une famille de l'entraînement et on la teste seule.

## 2. Deux modèles, deux façons d'apprendre

| | RF (référence) | M (système final) |
|---|---|---|
| Type | Supervisé | Une classe (PyOD ; LOF retenu) |
| Entraînement | Fenêtres propres **et** attaquées | Fenêtres propres **seulement** (2021-2023) |
| Attaques vues à l'entraînement | Oui | Jamais (évaluation seulement) |

## 3. Protocole (identique pour RF et M)

Mêmes données, mêmes features (fenêtres de résidus station vs NASA POWER), même découpe, mêmes attaques de validation 2024 (129 scénarios : 60 step, 60 drift, 9 replay), mêmes métriques, seuil au quantile 99 % des scores propres.

| Scénario | Entraînement RF | Test |
|---|---|---|
| **A : attaque connue** | Propre 2021-2023 + step, drift, replay injectés en 2022-2023 | Step, drift, replay de 2024 |
| **B : attaque nouvelle** | Idem, **sans une famille** | Seulement la famille retirée |

M n'apprend jamais d'attaque : ses scores par famille sont déjà des scores « attaque nouvelle ».

## 4. Résultats (recall / F1)

| Modèle | A : connue | B : step nouveau | B : drift nouveau | B : replay nouveau |
|---|---|---|---|---|
| RF | 0,210 / 0,253 | 0,256 / 0,300 | 0,202 / 0,251 | **0,016 / 0,012** |
| M (LOF) | 0,190 / 0,185 | 0,174 / 0,180 | 0,117 / 0,130 | **0,778 / 0,585** |

Taux de faux positifs sur le propre : RF environ 1,3 %, M environ 2 %.
AUC : RF 0,785 (A) ; M 0,729 (A). Sur replay : RF 0,570 contre M 0,979.

## 5. Lecture honnête des résultats

- **Replay :** le RF s'effondre quand il n'a jamais vu cette famille (recall 0,02 contre 0,78 pour M). C'est le résultat qui justifie M.
- **Step et drift :** le RF avec étiquettes reste au niveau de M, voire un peu au-dessus. Le RF ne s'effondre donc **pas** sur toutes les familles nouvelles.
- **Le « plafond » du RF est bas** (recall 0,21 avec attaque connue) : un step de 12 % ou un drift jusqu'à 15 % sont difficiles à séparer de la variabilité naturelle, pour les deux modèles.
- **Limites :** seulement 9 scénarios replay ; M a un taux de faux positifs plus élevé (2 % contre 1,3 %), donc le point de fonctionnement n'est pas exactement le même.

## 6. Justification pour le rapport

> « Le Random Forest est utilisé uniquement comme référence supérieure. Avec des attaques étiquetées, il atteint des performances comparables à M sur les attaques step et drift, mais il s'effondre face à une famille jamais vue : sur le replay, son recall tombe à 0,02 contre 0,78 pour M. M, entraîné uniquement sur des données propres, ne dépend d'aucune signature d'attaque et détecte le replay. Ce comportement justifie le choix de M, seul retenu dans le système final. »

## 7. Comment relancer

1. `python scripts/train_detector_m.py`
2. `python scripts/run_rf_reference.py`
3. Résultat : `results/models_detector_m/rf_vs_m.csv`