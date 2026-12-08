# Robustness sweep (figure-8, 1x, velocity interface)

L2 position RMSE in mm: median over seeds of the mean over plants; FAIL if any episode failed.

## servo time constant (x nominal)

| Controller | 0.5 | 0.75 | 1 | 1.5 | 2 |
|---|---|---|---|---|---|
| SAC residual | 0.69 | 0.60 | 0.54 | 0.53 | FAIL |

## servo delay (ms)

| Controller | 0 | 4 | 8 | 12 |
|---|---|---|---|---|
| SAC residual | 0.59 | 0.54 | 0.51 | 0.50 |

## link mass and inertia (x nominal)

| Controller | 0.8 | 0.9 | 1 | 1.1 | 1.2 |
|---|---|---|---|---|---|
| SAC residual | 0.56 | 0.54 | 0.54 | 0.53 | 0.53 |

## unmodeled payload (kg)

| Controller | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| SAC residual | 0.59 | 0.53 | 0.52 | 0.56 |

## joint-sensor noise (x measured)

| Controller | 1 | 10 | 30 | 100 |
|---|---|---|---|---|
| SAC residual | 0.54 | 0.54 | 0.57 | 0.75 |

## control rate (x tuned rate)

| Controller | 0.25 | 0.5 | 1 |
|---|---|---|---|
| SAC residual |  |  | 0.54 |
