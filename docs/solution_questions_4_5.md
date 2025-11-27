# Solution Questions 4 et 5 - Étape par Étape

## Question 4: Étudier la convergence en distribution de η

Nous avons:
- η = N^α(μ̂₁ - μ) avec α = 0.5
- μ̂₁ = (1/N) Σᵢ₌₁ᴺ Yᵢ
- Yᵢ ~ i.i.d avec E(Yᵢ) = μ et Var(Yᵢ) = σ²

### Étape 1: Calculer E(μ̂₁) et Var(μ̂₁)

**Espérance de μ̂₁:**
E(μ̂₁) = E[(1/N) Σᵢ₌₁ᴺ Yᵢ]
      = (1/N) Σᵢ₌₁ᴺ E(Yᵢ)
      = (1/N) Σᵢ₌₁ᴺ μ
      = (1/N) · N · μ
      = μ

**Variance de μ̂₁:**
Var(μ̂₁) = Var[(1/N) Σᵢ₌₁ᴺ Yᵢ]
         = (1/N²) Var[Σᵢ₌₁ᴺ Yᵢ]
         = (1/N²) Σᵢ₌₁ᴺ Var(Yᵢ)  (car les Yᵢ sont indépendants)
         = (1/N²) · N · σ²
         = σ²/N

### Étape 2: Étudier μ̂₁ - μ

E(μ̂₁ - μ) = E(μ̂₁) - μ = μ - μ = 0

Var(μ̂₁ - μ) = Var(μ̂₁) = σ²/N

### Étape 3: Appliquer le Théorème Central Limite

Par le TCL, quand N → ∞:
√N · (μ̂₁ - μ) →ᵈ N(0, σ²)

Ceci peut s'écrire:
(μ̂₁ - μ)/√(σ²/N) →ᵈ N(0, 1)

### Étape 4: Calculer η avec α = 0.5

η = N^α(μ̂₁ - μ) = N^0.5(μ̂₁ - μ) = √N(μ̂₁ - μ)

### Étape 5: Convergence en distribution de η

D'après l'étape 3:
η = √N(μ̂₁ - μ) →ᵈ N(0, σ²)

**Conclusion pour la question 4:**
Quand N → ∞, η converge en distribution vers une loi normale N(0, σ²).

---

## Question 5: Montrer que si α ≠ 0.5, la variance de η est dégénérée ou infinie

Nous avons η = N^α(μ̂₁ - μ) avec α ≠ 0.5.

### Étape 1: Calculer la variance de η

Var(η) = Var[N^α(μ̂₁ - μ)]
       = N^(2α) · Var(μ̂₁ - μ)
       = N^(2α) · Var(μ̂₁)
       = N^(2α) · σ²/N
       = N^(2α-1) · σ²

### Étape 2: Analyser selon les valeurs de α

**Cas 1: α < 0.5**
- 2α - 1 < 0
- Var(η) = N^(2α-1) · σ² → 0 quand N → ∞
- La variance tend vers 0 (variance dégénérée)
- η converge vers 0 en probabilité

**Cas 2: α > 0.5**
- 2α - 1 > 0
- Var(η) = N^(2α-1) · σ² → ∞ quand N → ∞
- La variance tend vers l'infini (variance infinie)
- η diverge

### Étape 3: Interprétation statistique

**Pour α < 0.5:**
- La normalisation N^α est trop faible
- L'estimateur converge trop rapidement vers 0
- Perte d'information sur la distribution limite

**Pour α > 0.5:**
- La normalisation N^α est trop forte
- L'estimateur diverge
- Pas de distribution limite finie

**Pour α = 0.5:**
- La normalisation √N est optimale
- Elle préserve l'information sur σ²
- Distribution limite non-dégénérée: N(0, σ²)

### Étape 4: Démonstration formelle

Utilisons la standardisation:
η/√Var(η) = N^α(μ̂₁ - μ) / √(N^(2α-1) · σ²)
           = N^α(μ̂₁ - μ) / (N^(α-1/2) · σ)
           = N^(1/2)(μ̂₁ - μ) / σ

Par le TCL: N^(1/2)(μ̂₁ - μ) / σ →ᵈ N(0, 1)

Donc:
- Si α ≠ 0.5, alors Var(η) → 0 ou ∞
- Seul α = 0.5 donne une variance limite finie et non-nulle

**Conclusion pour la question 5:**
- Si α < 0.5: Var(η) → 0 (variance dégénérée)
- Si α > 0.5: Var(η) → ∞ (variance infinie)
- Seul α = 0.5 donne une distribution limite non-dégénérée

Ceci justifie pourquoi √N est la normalisation standard dans le TCL.
