# FICHE DE COURS : ÉCONOMÉTRIE DES SÉRIES TEMPORELLES - PROCESSUS ARMA

## INTRODUCTION AUX SÉRIES TEMPORELLES

### Définition fondamentale
- **Processus stochastique** : Séquence de variables aléatoires ordonnées dans le temps {X_t | t ∈ ℤ}
- **Série temporelle** : Réalisation d'un processus stochastique sur un intervalle T ⊂ ℤ
- **Temps discret vs continu** : Le cours traite principalement du temps discret

### Caractéristiques distributionnelles
- **Variables continues vs discrètes** : Le temps peut être discret même si les valeurs sont continues
- **Exemples** :
  - Cas de contamination journalière (temps discret, variable discrète)
  - Nombre de neutrinos (temps continu, variable discrète)
  - Cours de bourse haute fréquence (temps continu, variable continue)
  - PIB trimestriel (temps discret, variable continue)

## ANALYSE ET MODÉLISATION

### Démarche générale d'analyse
1. **Examen graphique** : Tendance, saisonnalité, ruptures, points aberrants
2. **Retrait des déterministes** : Éliminer tendance et saisonnalité
3. **Identification du modèle** : Choix du modèle paramétrique
4. **Estimation et validation** : Tests des résidus
5. **Prédiction** : Évaluation de la qualité prédictive

### Approche paramétrique
- **Modèle probabiliste complet** : Spécifier toutes les distributions jointes
- **Pratique courante** : Se limiter aux moments d'ordre 1 et 2 (moyenne, covariance)
- **Justification** : Pertinent pour la prédiction optimale

## STATIONNARITÉ : CONCEPT CLÉ

### Stationnarité stricte
Un processus est **strictement stationnaire** si :
```
(X₁, X₂, ..., Xₙ) ∼ (X_{1+h}, X_{2+h}, ..., X_{n+h}) ∀n ≥ 1, ∀h ∈ ℤ
```

### Stationnarité faible (couramment utilisée)
Un processus est **faiblement stationnaire** si :
- **Moyenne constante** : E(X_t) = μ ∀t
- **Covariance dépendant uniquement du lag** : Cov(X_t, X_{t+h}) = γ(h) ∀t
- **Variance finie** : Var(X_t) = γ(0) < ∞

### Ergodicité
**Concept heuristique** : La corrélation entre observations distantes tend vers 0 en moyenne :
```
lim_{n→∞} (1/n) ∑_{j=1}^n Cov(X_t, X_{t+j}) = 0
```
**Utilité** : Permet d'invoquer la loi des grands nombres pour l'estimation.

### Mélange (mixing)
Mesure la dépendance asymptotique entre événements passés et futurs :
```
α(ℓ) = sup_{A∈ℱ_{-∞}^t, B∈ℱ_{t+ℓ}^∞} |P(A∩B) - P(A)P(B)|
```
- **Forte mélangeant** : α(ℓ) → 0 rapidement → ergodique
- **Faible mélangeant** : α(ℓ) → 0 lentement

## OUTILS D'ANALYSE : ACF ET PACF

### Fonction d'autocovariance
```
γ(h) = Cov(X_t, X_{t+h}) = E[(X_t - μ)(X_{t+h} - μ)]
```

### Fonction d'autocorrélation (ACF)
```
ρ(h) = γ(h) / γ(0) ∈ [-1, 1]
```
- **Interprétation** : Mesure la dépendance linéaire entre X_t et X_{t+h}
- **Stationnarité** : Nécessaire pour que ρ(h) existe et soit indépendante de t

### Autocorrélations partielles (PACF)
- **Problème résolu** : Distinguer corrélation directe vs indirecte
- **Exemple** : Si ρ(1) ≠ 0 et ρ(2) ≠ 0, est-ce une dépendance directe X_t ↔ X_{t-2} ou indirecte via X_{t-1} ?

## PRÉDICTION OPTIMALE

### Critère d'erreur quadratique moyenne (MSE)
```
min_m E[(X_{t+h} - m(X_t))^2]
```

### Prédicteur optimal (cas gaussien)
```
E[X_{t+h} | X_t = x_t] = μ + ρ(h) (x_t - μ)
```
**Erreur de prédiction** : σ²(1 - ρ(h)²)

### Prédicteur linéaire général
```
m(X_t) = μ + ρ(h) (X_t - μ)
```
- **Avantage** : Ne nécessite pas la normalité
- **Limite** : Sous-optimal si non-linéarités importantes

## SÉRIES TEMPORELLES LINÉAIRES

### Définition générale
```
X_t = μ + ∑_{j=-∞}^∞ ψ_j ε_{t-j}
```
où {ε_t} ∼ WN(0, σ²) (bruit blanc)

### Convergence nécessaire
```
∑_{j=-∞}^∞ |ψ_j| < ∞
```

### Représentation causale (future exclue)
```
X_t = μ + ∑_{j=0}^∞ ψ_j ε_{t-j}  (processus causal)
```

## THÉORÈME DE WOLD : DÉCOMPOSITION FONDAMENTALE

### Énoncé
Tout processus stationnaire admet une décomposition unique :
```
X_t = μ + ∑_{j=0}^∞ ψ_j ε_{t-j} + η_t
```
où :
- {ε_t} innovations orthogonales (non corrélées)
- η_t composante déterministe (parfaitement prédictible)
- σ² = Var(X_t) - Var(η_t)

## PROCESSUS MOYENNE MOBILE : MA(q)

### Définition générale
```
X_t = μ + ε_t + θ_1 ε_{t-1} + ... + θ_q ε_{t-q}
```
```
X_t = μ + θ(L) ε_t  où θ(L) = 1 + θ_1 L + ... + θ_q L^q
```

### Propriétés
- **Stationnarité** : Automatique (innovations stationnaires)
- **ACF** : Coupe nette après lag q :
  ```
  ρ(h) ≠ 0 pour h = 1,2,...,q
  ρ(h) = 0 pour h > q
  ```
- **Convention Box-Jenkins** : θ_j = -θ_j (dans les logiciels)

### MA(1) : Cas particulier
```
X_t = μ + ε_t + θ ε_{t-1}
```
**ACF** :
```
ρ(0) = 1
ρ(1) = θ / (1 + θ²)
ρ(h) = 0 pour h ≥ 2
```

### Inversibilité : Condition cruciale
```
|θ| < 1
```
**Représentation AR(∞)** :
```
X_t = μ + ∑_{j=1}^∞ (-θ)^j (X_{t-j} - μ) + ε_t
```

## PROCESSUS AUTO-RÉGRESSIF : AR(p)

### Définition générale
```
X_t = μ + ϕ_1 (X_{t-1} - μ) + ... + ϕ_p (X_{t-p} - μ) + ε_t
```
```
ϕ(L) (X_t - μ) = ε_t  où ϕ(L) = 1 - ϕ_1 L - ... - ϕ_p L^p
```

### Condition de stationnarité
**Racines du polynôme caractéristique en dehors du cercle unité** :
```
|λ| > 1 pour toutes les racines de 1 - ϕ_1 z - ... - ϕ_p z^p = 0
```

### AR(1) : Cas particulier
```
X_t = μ + ϕ (X_{t-1} - μ) + ε_t
```

**Représentation MA(∞)** (si |ϕ| < 1) :
```
X_t - μ = ∑_{j=0}^∞ ϕ^j ε_{t-j}
```

**ACF** :
```
ρ(h) = ϕ^h  pour h ≥ 0
```

**Cas non-stationnaire** :
- |ϕ| > 1 : Solution non-causale (dépend du futur)
- ϕ = 1 : Marche aléatoire (non-stationnaire)

## CONNEXIONS ENTRE LES CONCEPTS

### Hiérarchie des processus
```
Processus général → Processus linéaire → MA(∞) → AR(∞)
     ↑                     ↑              ↑        ↑
     ↓                     ↓              ↓        ↓
Non-linéaire ←——— Spécifique ←—— MA(q) ←—— AR(p)
```

### Prédiction et dépendance
- **ACF** mesure la dépendance linéaire → prédiction optimale
- **PACF** révèle la structure autorégressive directe
- **Inversibilité** = possibilité de représentation alternative

### Stationnarité et ergodicité
```
Stationnarité faible → Moments constants → ACF définie
     ↓
Ergodicité → Moyennes temporelles = moyennes ensemblistes
     ↓
Inférence statistique valide
```

### Identification des modèles
1. **Examiner ACF/PACF** pour choisir entre AR, MA, ARMA
2. **Vérifier stationnarité** avant modélisation
3. **Tester résidus** pour validation
4. **Utiliser critères d'information** (AIC, BIC) pour sélection

## RÈGLES PRATIQUES POUR L'IDENTIFICATION

### Patterns typiques de l'ACF
- **AR(p)** : Décroissance exponentielle ou sinusoïdale amortie
- **MA(q)** : Coupe brutale après lag q
- **ARMA(p,q)** : Mélange des deux patterns

### Patterns typiques de la PACF
- **AR(p)** : Coupe brutale après lag p
- **MA(q)** : Décroissance exponentielle
- **ARMA(p,q)** : Mélange des deux patterns

## POINTS DE VIGILANCE

1. **Stationnarité d'abord** : Transformer si nécessaire (différences, logs)
2. **Inversibilité** : Nécessaire pour l'identification unique
3. **Causalité** : Représentation naturelle (pas de futur)
4. **Résidus blancs** : Condition de validité du modèle
5. **Prévision** : Utiliser la forme la plus appropriée selon l'horizon

---

## EXPLICATION INTÉGRÉE : COMMENT TOUT SE CONNECTE

Pour bien comprendre l'économétrie des séries temporelles, imaginez un **système de pensée pyramidal** :

### NIVEAU 1 : FONDAMENTAUX (Base solide)
```
Données → Observation → Stationnarité → Outils ACF/PACF
```
- **Point de départ** : Vous avez une série temporelle (ex: PIB trimestriel, cours de bourse)
- **Première étape** : Vérifier la stationnarité (graphiques, tests)
- **Outils essentiels** : ACF et PACF pour identifier la structure de dépendance

### NIVEAU 2 : MODÉLISATION (Choix du modèle)
```
AR(p) ←─── ACF/PACF ───→ MA(q) ←─── Théorème de Wold ───→ ARMA(p,q)
```
- **AR(p)** : Processus où la valeur présente dépend des valeurs passées (auto-régression)
- **MA(q)** : Processus où la valeur présente dépend des chocs passés (moyenne mobile)
- **Connexion clé** : Tout processus stationnaire = AR(∞) ou MA(∞) selon le théorème de Wold
- **Inversibilité** : Un MA peut s'écrire comme un AR(∞) et vice versa (sous conditions)

### NIVEAU 3 : ESTIMATION ET VALIDATION (Méthodes statistiques)
```
Modèle choisi → Maximum de Vraisemblance → Tests de résidus → Prédiction
```
- **Méthode principale** : Maximum de vraisemblance (MLE)
- **Validation** : Les résidus doivent être un bruit blanc (pas de structure restante)
- **Sélection** : Critères AIC/BIC pour choisir entre modèles concurrents

### NIVEAU 4 : APPLICATION (Pratique économétrique)
```
Données économiques → Transformation → Modélisation ARMA → Prédiction/Tests
```
- **Exemple concret** : Analyser le PIB → Différences si non-stationnaire → Modèle ARIMA → Prévisions

## ANALOGIE POUR MIEUX COMPRENDRE

### Le processus comme une **conversation avec le passé** :
- **AR(p)** : "Ma valeur dépend de mes p dernières valeurs" (comme une personne qui se souvient de ses expériences récentes)
- **MA(q)** : "Ma valeur dépend des q derniers chocs/imprévus" (comme quelqu'un qui réagit aux événements récents)
- **Bruit blanc** : Les imprévus totalement aléatoires (pas de mémoire, pas de pattern)

### La stationnarité comme **stabilité du comportement** :
- **Stationnaire** : Le comportement moyen ne change pas dans le temps (comme une personne stable émotionnellement)
- **Non-stationnaire** : Le comportement évolue (comme quelqu'un en pleine crise existentielle)

## CONNEXION AVEC L'ÉCONOMIE

### Pourquoi ces concepts sont cruciaux :
1. **Prédiction économique** : Prévoir l'inflation, le PIB, les taux d'intérêt
2. **Tests de causalité** : Déterminer si A cause B (ex: politique monétaire → inflation)
3. **Analyse des chocs** : Mesurer l'impact de crises économiques
4. **Gestion des risques** : Modéliser la volatilité des marchés financiers

### Séquence logique complète d'analyse :
```
Données brutes → Graphiques → Tests de stationnarité → ACF/PACF → Choix du modèle →
Estimation MLE → Tests de résidus → Prévisions → Évaluation → Interprétation économique
```

Cette approche intégrée montre comment chaque concept s'appuie sur les précédents et contribue à l'objectif final : comprendre et prédire le comportement économique à travers le temps.
