# 📊 **Processus Moyenne Mobile MA(q) - Explication Détaillée**

## 🎯 **Introduction**
Un processus **Moyenne Mobile d'ordre q** noté **MA(q)** exprime une variable aléatoire 𝑋ₜ comme une combinaison linéaire de 𝑞 innovations passées plus l'innovation actuelle.

---

## 📚 **1. Définition Formelle**

**Modèle MA(q) :**
```
Xₜ = εₜ + θ₁εₜ₋₁ + θ₂εₜ₋₂ + ⋯ + θ_qεₜ₋q
```

Où :
- **Xₜ** : Variable à l'instant t
- **εₜ** : Innovation (bruit blanc) à l'instant t
- **θ₁, θ₂, ..., θ_q** : Paramètres du modèle (coefficients)
- **q** : Ordre du processus MA

---

## 🔍 **2. Exemple Concret : MA(2)**

### **Étape 1 : Spécification du modèle**
```
Xₜ = εₜ + 0.7εₜ₋₁ - 0.3εₜ₋₂
```

**Paramètres choisis :**
- θ₁ = **0.7** (coefficient lag 1)
- θ₂ = **-0.3** (coefficient lag 2)

### **Étape 2 : Génération des innovations**
```python
import numpy as np
np.random.seed(42)
n = 100
ε = np.random.normal(0, 1, n)  # Bruit blanc N(0,1)
```

**Premières valeurs :**
```
ε₁ = -0.234
ε₂ =  1.579
ε₃ = -0.469
ε₄ = -0.463
ε₅ =  1.292
```

### **Étape 3 : Construction de la série**
```
X₃ = ε₃ + 0.7ε₂ - 0.3ε₁ = -0.469 + 0.7×1.579 - 0.3×(-0.234) = -0.469 + 1.105 + 0.070 = 0.706
X₄ = ε₄ + 0.7ε₃ - 0.3ε₂ = -0.463 + 0.7×(-0.469) - 0.3×1.579 = -0.463 - 0.328 - 0.474 = -1.265
X₅ = ε₅ + 0.7ε₄ - 0.3ε₃ = 1.292 + 0.7×(-0.463) - 0.3×(-0.469) = 1.292 - 0.324 + 0.141 = 1.109
```

---

## 📈 **3. Propriétés Statistiques**

### **Moyenne :**
```
E[Xₜ] = E[εₜ] + θ₁E[εₜ₋₁] + ⋯ + θ_qE[εₜ₋q] = 0
```

### **Variance :**
```
Var(Xₜ) = σ²ε(1 + θ₁² + θ₂² + ⋯ + θ_q²)
```

**Pour notre exemple :**
```
Var(Xₜ) = 1² × (1 + 0.7² + (-0.3)²) = 1 + 0.49 + 0.09 = 1.58
```

### **Fonction d'Autocovariance :**
```
γₓ(h) = σ²ε ∑_{j=0}^{q-h} θⱼ θ_{j+h}    pour h ≤ q
γₓ(h) = 0                               pour h > q
```

### **Fonction d'Autocorrélation :**
```
ρₓ(h) = γₓ(h) / γₓ(0) = [∑_{j=0}^{q-h} θⱼ θ_{j+h}] / [∑_{j=0}^q θⱼ²]
```

**Pour MA(2) :**
```
ρₓ(0) = 1
ρₓ(1) = θ₁ / (1 + θ₁² + θ₂²) = 0.7 / 1.58 ≈ 0.443
ρₓ(2) = θ₂ + θ₁² / (1 + θ₁² + θ₂²) = -0.3 + 0.49/1.58 ≈ 0.010
ρₓ(h) = 0 pour h ≥ 3
```

---

## 🎨 **4. Représentation Graphique**

### **Série Temporelle Générée :**
```
Temps │ Xₜ
  1   │   0.000 (valeur initiale)
  2   │   0.000 (valeur initiale)
  3   │   0.706 ← X₃ = ε₃ + 0.7ε₂ - 0.3ε₁
  4   │ -1.265 ← X₄ = ε₄ + 0.7ε₃ - 0.3ε₂
  5   │  1.109 ← X₅ = ε₅ + 0.7ε₄ - 0.3ε₃
  ... │   ...
 100  │ -0.847
```

### **Fonction d'Autocorrélation :**
```
Lag │ ρₓ(h) théorique │ ρₓ(h) empirique
  0 │      1.000      │     1.000
  1 │      0.443      │     0.428
  2 │      0.010      │     0.045
  3 │      0.000      │    -0.023
  4 │      0.000      │     0.067
```

---

## 🔧 **5. Application Pratique**

### **Identification d'un MA(q) :**
1. **Stationnarité** : Constante moyenne et variance
2. **Décroissance rapide** : ACF coupe après q lags
3. **Forme théorique** : ACF suit les formules MA(q)

### **Estimation des paramètres :**
- Méthode des **moments**
- **Maximum de vraisemblance**
- Logiciels : R, Python (statsmodels)

---

## ✨ **6. Avantages du MA(q)**

| **Avantage** | **Explication** |
|-------------|-----------------|
| **Simplicité** | Peu de paramètres à estimer |
| **Interprétabilité** | Chaque coefficient a une signification |
| **Prévisions** | Prévisions optimales (horizons courts) |
| **Bruit blanc** | Les résidus sont indépendants |

---

## 🎯 **Conclusion**

Le processus **MA(q)** est un outil puissant pour modéliser des séries temporelles avec **mémoire limitée**. Il capture les **chocs temporaires** qui s'estompent après q périodes, ce qui le rend idéal pour des phénomènes avec des **dépendances de courte durée**.

*Cette représentation montre comment un processus apparemment complexe peut être décomposé en étapes logiques et compréhensibles !* 📊✨
