# Random Forest : modèle de comparaison uniquement

> **Statut : baseline de comparaison. Le Random Forest n'est PAS dans le système final.**

## 1. Objectif

Le Random Forest (RF) répond à deux questions :

1. **Quel est le meilleur score possible quand l'attaque est déjà connue ?**
   Entraîné et testé sur les mêmes familles d'attaques, il représente un *plafond* de performance.
2. **Que se passe-t-il face à une attaque nouvelle ?**
   Testé sur une famille absente de l'entraînement, son score s'effondre.

**Conclusion visée :** un modèle supervisé est excellent sur le connu mais ne généralise pas à l'inconnu. Cela **justifie le choix du modèle M**, retenu dans le système final.

## 2. Pourquoi le RF échoue sur une attaque nouvelle

- Il est **supervisé** : il apprend les *signatures* des attaques vues à l'entraînement.
- Il fonctionne en **monde fermé** : il ne connaît que les classes présentes dans les données.
- Une attaque nouvelle a une distribution de features différente : elle tombe dans des zones que les arbres associent à « normal » ou à une mauvaise classe, d'où un **rappel (recall) très faible**.

## 3. Protocole expérimental

| Scénario | Entraînement | Test | Résultat attendu |
|---|---|---|---|
| **A : attaque connue** | Normal + attaques 1..N | Normal + attaques 1..N (jeu de test séparé) | Score très élevé (plafond) |
| **B : attaque nouvelle** | Normal + attaques 1..N-1 | Normal + attaque N (jamais vue) | Forte chute |

Pour B : **leave-one-attack-out** (on retire tour à tour une famille d'attaque de l'entraînement et on la teste seule).

Règles :
- Mêmes prétraitements et mêmes features pour RF et M.
- Même jeu de test pour une comparaison équitable.
- Pas de fuite de données (split avant normalisation / sélection de features).

## 4. Métriques

- **Recall sur la classe attaque** : métrique clé (part des attaques détectées).
- Precision, F1-score.
- Matrice de confusion.
- Taux de faux négatifs (attaques manquées).
- Accuracy en complément seulement (trompeuse si classes déséquilibrées).

## 5. Présentation des résultats

| Modèle | Attaque connue (recall / F1) | Attaque nouvelle (recall / F1) |
|---|---|---|
| Random Forest | élevé | **faible** |
| Modèle M | bon | **bon (généralise)** |

À retenir : **le RF montre ce qu'un modèle supervisé peut faire de mieux sur le connu ; sa chute sur le nouveau prouve pourquoi M est nécessaire.**

## 6. Phrase de justification (rapport / soutenance)

> « Le Random Forest est utilisé uniquement comme référence de comparaison. Il atteint d'excellents scores lorsque l'attaque figure dans les données d'entraînement, mais ses performances chutent fortement face à une attaque inédite. Ce comportement justifie le choix du modèle M, seul retenu dans le système final. »
