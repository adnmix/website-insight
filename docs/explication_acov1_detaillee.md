# 🔍 **Explication Détaillée : Calcul de γ_X(1) pour AR(1)**

## 📋 **Contexte**
Nous avons un processus **AR(1)** défini par :
```
Xₜ = φ₁X_{t-1} + εₜ
```
Où εₜ est un bruit blanc avec E[εₜ] = 0 et Var(εₜ) = σ²ε.

## 🎯 **Calcul de γ_X(1) étape par étape**

### **Étape 1 : Définition de l'autocovariance**
La fonction d'autocovariance γ_X(h) est définie comme :
```
γ_X(h) = E[X_t X_{t-h}]
```

Donc **γ_X(1)** = E[X_t X_{t-1}]

### **Étape 2 : Substitution du modèle AR(1)**
Puisque X_t = φ₁X_{t-1} + ε_t, substituons dans γ_X(1) :

```
γ_X(1) = E[(φ₁X_{t-1} + ε_t) X_{t-1}]
```

### **Étape 3 : Développement de l'expression**
Développons l'expression :
```
γ_X(1) = E[φ₁X_{t-1} ⋅ X_{t-1} + ε_t ⋅ X_{t-1}]
       = E[φ₁ X_{t-1}²] + E[ε_t X_{t-1}]
```

### **Étape 4 : Application des propriétés de l'espérance**
- **Premier terme** : E[φ₁ X_{t-1}²] = φ₁ E[X_{t-1}²] = φ₁ γ_X(0)
- **Deuxième terme** : E[ε_t X_{t-1}]

### **Étape 5 : Simplification du deuxième terme**
Le deuxième terme E[ε_t X_{t-1}] mérite une attention particulière.

Puisque ε_t est un bruit blanc, nous avons :
- E[ε_t] = 0 pour tout t
- ε_t est indépendante de X_{t-1} (et de toutes les valeurs passées)

Par conséquent :
```
E[ε_t X_{t-1}] = E[ε_t] ⋅ E[X_{t-1}] = 0 ⋅ E[X_{t-1}] = 0
```

### **Étape 6 : Conclusion**
Finalement :
```
γ_X(1) = φ₁ γ_X(0) + 0 = φ₁ γ_X(0)
```

---

## 📊 **Exemple numérique concret**

Prenons φ₁ = 0.7 et σ²ε = 1.

### **Calcul de γ_X(0) :**
```
γ_X(0) = Var(X_t) = σ²ε / (1 - φ₁²) = 1 / (1 - 0.49) = 1 / 0.51 ≈ 1.961
```

### **Calcul de γ_X(1) :**
```
γ_X(1) = φ₁ γ_X(0) = 0.7 × 1.961 ≈ 1.373
```

### **Vérification avec la formule générale :**
```
γ_X(h) = σ²ε φ₁^h / (1 - φ₁²)
γ_X(1) = 1 × (0.7)^1 / (1 - 0.49) = 0.7 / 0.51 ≈ 1.373 ✓
```

---

## 🔄 **Récurrence pour les lags suivants**

La même logique s'applique pour γ_X(2) :
```
γ_X(2) = E[X_t X_{t-2}] = E[(φ₁X_{t-1} + ε_t) X_{t-2}]
       = φ₁ E[X_{t-1} X_{t-2}] + E[ε_t X_{t-2}]
       = φ₁ γ_X(1) + 0 = φ₁² γ_X(0)
```

Et ainsi de suite :
```
γ_X(h) = φ₁^h γ_X(0) pour h ≥ 1
```

---

## ⚠️ **Point crucial : indépendance**

Le terme E[ε_t X_{t-h}] = 0 **pour tout h ≥ 1** car :
- ε_t est indépendante de toutes les valeurs passées X_{t-1}, X_{t-2}, ...
- Donc ε_t ⊥ X_{t-h} pour h ≥ 1

C'est cette propriété d'indépendance qui simplifie tous les calculs !

---

## 🎯 **Résumé**

**γ_X(1) = φ₁ γ_X(0)**

Cette formule simple découle du fait que :
1. Le modèle AR(1) lie X_t à X_{t-1} par le coefficient φ₁
2. Le terme d'innovation ε_t est orthogonal (indépendant) aux valeurs passées
3. Donc seule la partie déterministe φ₁X_{t-1} contribue à la covariance avec X_{t-1}
