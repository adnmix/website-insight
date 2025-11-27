# 🎯 **Explication Détaillée : AR(p) et Fonctions d'Autocovariance**

## 📚 **Processus Autorégressif d'Ordre p - AR(p)**

### **Définition du modèle :**
```
Xₜ = φ₁X_{t-1} + φ₂X_{t-2} + ⋯ + φ_pX_{t-p} + εₜ
```

Où :
- **Xₜ** : Variable à l'instant t
- **φ₁, φ₂, ..., φ_p** : Paramètres du modèle
- **εₜ** : Bruit blanc ∼ N(0, σ²_ε)
- **φ_j = 0** pour j > p

---

## 🔍 **Dérivation des Fonctions d'Autocovariance**

### **Principe général :**
Pour calculer **γ_X(h) = E[X_t X_{t-h}]**, nous substituons le modèle AR(p) dans l'expression.

### **Étape 1 : γ_X(0) - Variance de X_t**
```
γ_X(0) = E[X_t X_t] = E[X_t²]
```

Substituons le modèle :
```
X_t = φ₁X_{t-1} + φ₂X_{t-2} + ⋯ + φ_pX_{t-p} + ε_t
```

Donc :
```
γ_X(0) = E[(φ₁X_{t-1} + φ₂X_{t-2} + ⋯ + φ_pX_{t-p} + ε_t)²]
      = E[φ₁²X_{t-1}² + φ₂²X_{t-2}² + ⋯ + φ_p²X_{t-p}² + ε_t² + termes croisés]
      = ∑_{j=1}^p φ_j² γ_X(0) + σ_ε²
```

Puisque **E[X_{t-j}²] = γ_X(0)** pour tout j.

**Conclusion :**
```
γ_X(0) - ∑_{j=1}^p φ_j² γ_X(0) = σ_ε²
γ_X(0) (1 - ∑_{j=1}^p φ_j²) = σ_ε²
γ_X(0) = σ_ε² / (1 - ∑_{j=1}^p φ_j²)
```

---

### **Étape 2 : γ_X(1) - Covariance lag 1**
```
γ_X(1) = E[X_t X_{t-1}]
```

Substituons X_t :
```
γ_X(1) = E[(φ₁X_{t-1} + φ₂X_{t-2} + ⋯ + φ_pX_{t-p} + ε_t) X_{t-1}]
```

Développons :
```
= φ₁ E[X_{t-1}²] + φ₂ E[X_{t-2} X_{t-1}] + ⋯ + φ_p E[X_{t-p} X_{t-1}] + E[ε_t X_{t-1}]
= φ₁ γ_X(0) + φ₂ γ_X(1) + ⋯ + φ_p γ_X(p-1) + E[ε_t X_{t-1}]
```

Puisque **ε_t ⊥ X_{t-1}**, alors **E[ε_t X_{t-1}] = 0**.

**Conclusion :**
```
γ_X(1) = φ₁ γ_X(0) + φ₂ γ_X(1) + ⋯ + φ_p γ_X(p-1)
```

---

### **Étape 3 : γ_X(h) - Covariance lag h (général)**
```
γ_X(h) = E[X_t X_{t-h}]
```

Substituons X_t :
```
γ_X(h) = E[(φ₁X_{t-1} + φ₂X_{t-2} + ⋯ + φ_pX_{t-p} + ε_t) X_{t-h}]
```

Développons :
```
= φ₁ E[X_{t-1} X_{t-h}] + φ₂ E[X_{t-2} X_{t-h}] + ⋯ + φ_p E[X_{t-p} X_{t-h}] + E[ε_t X_{t-h}]
= φ₁ γ_X(h-1) + φ₂ γ_X(h-2) + ⋯ + φ_p γ_X(h-p) + E[ε_t X_{t-h}]
```

Puisque **ε_t ⊥ X_{t-h}** pour h ≥ 1, alors **E[ε_t X_{t-h}] = 0**.

**Conclusion :**
```
γ_X(h) = φ₁ γ_X(h-1) + φ₂ γ_X(h-2) + ⋯ + φ_p γ_X(h-p)    pour h > p
```

---

## 📊 **Équations des Yule-Walker**

### **Système d'équations :**
```
γ_X(1) = φ₁ γ_X(0) + φ₂ γ_X(1) + ⋯ + φ_p γ_X(p-1)
γ_X(2) = φ₁ γ_X(1) + φ₂ γ_X(0) + ⋯ + φ_p γ_X(p-2)
⋮
γ_X(p) = φ₁ γ_X(p-1) + φ₂ γ_X(p-2) + ⋯ + φ_p γ_X(0)
```

En divisant par γ_X(0), on obtient les équations en termes d'autocorrélations :
```
ρ_X(1) = φ₁ ρ_X(0) + φ₂ ρ_X(1) + ⋯ + φ_p ρ_X(p-1)
ρ_X(2) = φ₁ ρ_X(1) + φ₂ ρ_X(0) + ⋯ + φ_p ρ_X(p-2)
⋮
ρ_X(p) = φ₁ ρ_X(p-1) + φ₂ ρ_X(p-2) + ⋯ + φ_p ρ_X(0)
```

Puisque ρ_X(0) = 1, le système devient :
```
ρ_X(1) = φ₁ + φ₂ ρ_X(1) + ⋯ + φ_p ρ_X(p-1)
ρ_X(2) = φ₁ ρ_X(1) + φ₂ + ⋯ + φ_p ρ_X(p-2)
⋮
ρ_X(p) = φ₁ ρ_X(p-1) + φ₂ ρ_X(p-2) + ⋯ + φ_p
```

---

## 🎨 **Exemple Concret : AR(2)**

### **Modèle AR(2) :**
```
Xₜ = φ₁X_{t-1} + φ₂X_{t-2} + εₜ
```

### **Équations obtenues :**
```
γ_X(0) = φ₁² γ_X(0) + φ₂² γ_X(0) + σ_ε²
γ_X(1) = φ₁ γ_X(0) + φ₂ γ_X(1)
γ_X(2) = φ₁ γ_X(1) + φ₂ γ_X(0)
γ_X(h) = φ₁ γ_X(h-1) + φ₂ γ_X(h-2)    pour h ≥ 3
```

### **Résolution pour φ₁ = 0.7, φ₂ = -0.3 :**
```
γ_X(0) = (0.7)² γ_X(0) + (-0.3)² γ_X(0) + 1
γ_X(0) - 0.49 γ_X(0) - 0.09 γ_X(0) = 1
γ_X(0) (1 - 0.49 - 0.09) = 1
γ_X(0) × 0.42 = 1
γ_X(0) = 1 / 0.42 ≈ 2.381
```

Puis :
```
γ_X(1) = 0.7 × 2.381 - 0.3 × γ_X(1)
γ_X(1) + 0.3 γ_X(1) = 1.667
1.3 γ_X(1) = 1.667
γ_X(1) ≈ 1.282
```

---

## ✨ **Représentation Visuelle**

### **Structure générale :**
```
γ_X(h) = ∑_{j=1}^p φ_j γ_X(h-j)    pour h > p
```

### **Matrice des Yule-Walker :**
```
┌ ρ_X(1) ┐   ┌ 1     ρ_X(1) ρ_X(2) ⋯ ρ_X(p-1) ┐ ┌ φ₁ ┐
│ ρ_X(2) │   │ ρ_X(1) 1      ρ_X(1) ⋯ ρ_X(p-2) │ │ φ₂ │
│  ⋮     │ = │  ⋮     ⋮      ⋮      ⋱   ⋮      │ │ ⋮  │
└ ρ_X(p) ┘   └ ρ_X(p-1) ρ_X(p-2) ⋯ 1         ┘ └ φ_p ┘
```

---

## 🎯 **Conclusion**

Les équations pour les autocovariances d'un processus **AR(p)** forment un système de **p équations** avec **p inconnues** (les φ_j). Ce système peut être résolu séquentiellement ou matriciellement.

**Point clé :** L'indépendance du bruit blanc ε_t avec les valeurs passées simplifie considérablement les calculs en faisant disparaître les termes croisés impliquant ε_t !

*Cette dérivation montre l'élégance mathématique des processus AR(p) et explique pourquoi leurs propriétés sont si bien comprises et utilisées en pratique.* 📊✨
