# Processus MA(1) : Explication Mathématique Détaillée

## Définition du Modèle

Un processus **moyenne mobile d'ordre 1** (MA(1)) est défini par :

$$X_t = \epsilon_t + \theta_1 \epsilon_{t-1}$$

où :
- \(\epsilon_t \sim WN(0, \sigma_\epsilon^2)\) (bruit blanc)
- \(E[\epsilon_t] = 0\)
- \(E[\epsilon_t^2] = \sigma_\epsilon^2\)
- \(E[\epsilon_t \epsilon_{t-j}] = 0\) pour \(j \neq 0\)
- \(\theta_1 \in \mathbb{R}\) est le paramètre du modèle

## Calcul de l'Autocovariance \(\gamma_X(h)\)

### Pour \(h = 0\) (Variance) :
$$\gamma_X(0) = E[X_t X_t] = E[(\epsilon_t + \theta_1 \epsilon_{t-1})^2]$$

Développement :
$$(\epsilon_t + \theta_1 \epsilon_{t-1})^2 = \epsilon_t^2 + 2\theta_1 \epsilon_t \epsilon_{t-1} + \theta_1^2 \epsilon_{t-1}^2$$

Espérance mathématique :
$$E[\epsilon_t^2] + 2\theta_1 E[\epsilon_t \epsilon_{t-1}] + \theta_1^2 E[\epsilon_{t-1}^2] = \sigma_\epsilon^2 + 0 + \theta_1^2 \sigma_\epsilon^2 = (1 + \theta_1^2) \sigma_\epsilon^2$$

Donc :
$$\gamma_X(0) = (1 + \theta_1^2) \sigma_\epsilon^2$$

### Pour \(h = 1\) (Covariance lag 1) :
$$\gamma_X(1) = E[X_t X_{t-1}] = E[(\epsilon_t + \theta_1 \epsilon_{t-1})(\epsilon_{t-1} + \theta_1 \epsilon_{t-2})]$$

Développement :
$$\epsilon_t \epsilon_{t-1} + \theta_1 \epsilon_t \epsilon_{t-2} + \theta_1 \epsilon_{t-1}^2 + \theta_1^2 \epsilon_{t-1} \epsilon_{t-2}$$

Espérance mathématique :
- \(E[\epsilon_t \epsilon_{t-1}] = 0\)
- \(E[\theta_1 \epsilon_t \epsilon_{t-2}] = 0\) (lags différents)
- \(E[\theta_1 \epsilon_{t-1}^2] = \theta_1 \sigma_\epsilon^2\)
- \(E[\theta_1^2 \epsilon_{t-1} \epsilon_{t-2}] = 0\) (lags différents)

Donc :
$$\gamma_X(1) = \theta_1 \sigma_\epsilon^2$$

### Pour \(h > 1\) (Covariances supérieures) :
$$\gamma_X(h) = E[X_t X_{t-h}] = 0 \quad \forall h > 1$$

**Explication** : Les termes impliquent des \(\epsilon\) séparés par plus d'un lag, donc covariance nulle.

## Fonction d'Autocorrélation \(\rho_X(h)\)

### Définition générale :
$$\rho_X(h) = \frac{\gamma_X(h)}{\gamma_X(0)}$$

### Pour \(h = 0\) :
$$\rho_X(0) = 1 \quad (\text{par définition})$$

### Pour \(h = 1\) :
$$\rho_X(1) = \frac{\gamma_X(1)}{\gamma_X(0)} = \frac{\theta_1 \sigma_\epsilon^2}{(1 + \theta_1^2) \sigma_\epsilon^2} = \frac{\theta_1}{1 + \theta_1^2}$$

### Pour \(h > 1\) :
$$\rho_X(h) = 0 \quad \forall h > 1$$

## Propriétés Clés du MA(1)

### 1. Mémoire Temporelle Limitée
- Le processus n'est corrélé qu'avec son passé immédiat (lag 1)
- Corrélations nulles pour tous les lags supérieurs à 1

### 2. Pattern d'ACF Caractéristique
```
ρ(0) = 1
ρ(1) = θ₁/(1 + θ₁²)
ρ(2) = ρ(3) = ... = 0
```
**Interprétation** : Coupe brutale après lag 1 → signature d'un MA(1)

### 3. Condition d'Inversibilité
Pour que le MA(1) soit inversible (représentation AR(∞)) :
$$|\theta_1| < 1$$

### 4. Représentation AR(∞) (si inversible)
$$X_t = \sum_{j=1}^\infty (-\theta_1)^j X_{t-j} + \epsilon_t$$

## Exemple Numérique

Supposons \(\theta_1 = 0.5\) et \(\sigma_\epsilon^2 = 1\) :

- \(\gamma_X(0) = (1 + 0.25) \times 1 = 1.25\)
- \(\gamma_X(1) = 0.5 \times 1 = 0.5\)
- \(\rho_X(1) = 0.5 / 1.25 = 0.4\)
- \(\rho_X(h) = 0\) pour \(h > 1\)

## Connexion avec les Concepts Théoriques

Ce développement montre comment :
1. **Bruit blanc** → propriétés d'indépendance
2. **Stationnarité** → covariances indépendantes du temps
3. **ACF** → outil d'identification des modèles
4. **Inversibilité** → passage MA ↔ AR

Cette structure mathématique rigoureuse permet d'identifier et d'estimer les modèles MA(1) à partir des données observées.







