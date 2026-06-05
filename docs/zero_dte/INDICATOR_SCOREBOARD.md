# OptionsRR — Indicator Scoreboard (descriptive)

> Descriptive rankings on 2024-06->2026-06 data. NOT validated edges -- the #113 OOS trial showed in-window rankings can vanish out-of-sample (61.6%->50.4%). The one validated entry remains KDE-support-touch at the OPEN (#110). The N>=30 paper protocol is the only validator.

Vol-tercile cuts (trailing-5d annualised I:SPX realized vol, as-of 2026-06-03): LOW <= 0.077 < MID <= 0.123 < HIGH. Trend = daily SPX SMA20/50 stack (UP/DOWN/FLAT). Ranked by hit_rate x reach10_pct. Full per-cell x (vol x trend) detail — incl. INSUFFICIENT (n<30) bins — is in `indicator_scoreboard.csv`.

## ALL regimes (unconditioned)

### 3m chart
  - **QuantPivots short** @ MIDDAY (60min hold) — 67 signals, 63% direction-right, **73% reached +10 SPX pts**; MFE med +18.7 / p75 +25.2, MAE med -12.0 / p25 -19.5 pts; delta-1 Sharpe -0.69
  - **KdeSupportResistance long** @ OPEN (60min hold) — 416 signals, 62% direction-right, **61% reached +10 SPX pts**; MFE med +12.7 / p75 +21.6, MAE med -10.5 / p25 -19.5 pts; delta-1 Sharpe +0.56
  - **DailyPivots long** @ OPEN (60min hold) — 149 signals, 58% direction-right, **64% reached +10 SPX pts**; MFE med +15.5 / p75 +24.7, MAE med -12.5 / p25 -25.1 pts; delta-1 Sharpe -0.51
  - **QuantPivots short** @ MIDDAY (30min hold) — 67 signals, 58% direction-right, **60% reached +10 SPX pts**; MFE med +11.7 / p75 +19.2, MAE med -8.8 / p25 -15.4 pts; delta-1 Sharpe +0.48
  - **HarmonicPatterns short** @ MIDDAY (60min hold) — 57 signals, 65% direction-right, **53% reached +10 SPX pts**; MFE med +10.3 / p75 +19.2, MAE med -2.1 / p25 -5.6 pts; delta-1 Sharpe +6.33
  - **TrueMomentumScore short** @ OPEN (60min hold) — 179 signals, 55% direction-right, **61% reached +10 SPX pts**; MFE med +14.2 / p75 +29.3, MAE med -11.0 / p25 -20.1 pts; delta-1 Sharpe +2.55
  - **SamCloud long** @ OPEN (60min hold) — 129 signals, 58% direction-right, **57% reached +10 SPX pts**; MFE med +12.8 / p75 +22.6, MAE med -9.9 / p25 -19.5 pts; delta-1 Sharpe +1.58
  - **SqueezeUltra short** @ OPEN (60min hold) — 122 signals, 57% direction-right, **57% reached +10 SPX pts**; MFE med +14.1 / p75 +29.6, MAE med -10.0 / p25 -19.1 pts; delta-1 Sharpe +3.68
  - **SamCloud short** @ OPEN (60min hold) — 107 signals, 52% direction-right, **61% reached +10 SPX pts**; MFE med +14.2 / p75 +32.1, MAE med -13.2 / p25 -22.3 pts; delta-1 Sharpe +1.06
  - **TrueMomentum long** @ MIDDAY (60min hold) — 76 signals, 61% direction-right, **51% reached +10 SPX pts**; MFE med +10.3 / p75 +16.6, MAE med -9.0 / p25 -17.5 pts; delta-1 Sharpe +0.30
  - **Turtle long** @ OPEN (60min hold) — 222 signals, 56% direction-right, **55% reached +10 SPX pts**; MFE med +11.4 / p75 +18.9, MAE med -10.9 / p25 -23.1 pts; delta-1 Sharpe -1.38
  - **SamCloud short** @ OPEN (30min hold) — 107 signals, 55% direction-right, **56% reached +10 SPX pts**; MFE med +12.1 / p75 +25.1, MAE med -8.6 / p25 -14.9 pts; delta-1 Sharpe +1.50

### 5m chart
  - **KdeSupportResistance long** @ OPEN (60min hold) — 177 signals, 76% direction-right, **75% reached +10 SPX pts**; MFE med +20.4 / p75 +28.0, MAE med -9.1 / p25 -19.6 pts; delta-1 Sharpe +3.52
  - **DailyPivots long** @ OPEN (60min hold) — 133 signals, 63% direction-right, **71% reached +10 SPX pts**; MFE med +16.3 / p75 +29.3, MAE med -10.0 / p25 -26.0 pts; delta-1 Sharpe +0.08
  - **ReadyAimFire long** @ OPEN (60min hold) — 51 signals, 67% direction-right, **67% reached +10 SPX pts**; MFE med +14.4 / p75 +27.2, MAE med -8.8 / p25 -24.1 pts; delta-1 Sharpe +0.95
  - **KdeSupportResistance long** @ OPEN (30min hold) — 177 signals, 67% direction-right, **54% reached +10 SPX pts**; MFE med +10.9 / p75 +23.4, MAE med -7.7 / p25 -17.4 pts; delta-1 Sharpe +3.15
  - **DailyPivots long** @ OPEN (30min hold) — 133 signals, 62% direction-right, **56% reached +10 SPX pts**; MFE med +12.2 / p75 +20.5, MAE med -7.9 / p25 -15.8 pts; delta-1 Sharpe -0.31
  - **ReadyAimFire long** @ OPEN (30min hold) — 51 signals, 67% direction-right, **51% reached +10 SPX pts**; MFE med +10.4 / p75 +20.9, MAE med -7.2 / p25 -13.8 pts; delta-1 Sharpe +1.44
  - **SamCloud long** @ OPEN (60min hold) — 101 signals, 58% direction-right, **57% reached +10 SPX pts**; MFE med +11.9 / p75 +21.1, MAE med -9.8 / p25 -19.6 pts; delta-1 Sharpe +0.03
  - **Maec short** @ OPEN (60min hold) — 143 signals, 52% direction-right, **62% reached +10 SPX pts**; MFE med +13.8 / p75 +29.0, MAE med -9.9 / p25 -20.6 pts; delta-1 Sharpe +2.27
  - **Turtle long** @ OPEN (60min hold) — 187 signals, 56% direction-right, **57% reached +10 SPX pts**; MFE med +11.4 / p75 +20.9, MAE med -10.0 / p25 -20.3 pts; delta-1 Sharpe -1.04
  - **HiLoElite long** @ OPEN (60min hold) — 220 signals, 58% direction-right, **55% reached +10 SPX pts**; MFE med +10.9 / p75 +20.2, MAE med -10.4 / p25 -20.5 pts; delta-1 Sharpe +1.22
  - **MomentumReversal long** @ OPEN (60min hold) — 249 signals, 55% direction-right, **56% reached +10 SPX pts**; MFE med +11.9 / p75 +21.4, MAE med -11.3 / p25 -22.0 pts; delta-1 Sharpe +1.18
  - **TenXBars long** @ OPEN (60min hold) — 209 signals, 55% direction-right, **55% reached +10 SPX pts**; MFE med +11.2 / p75 +21.4, MAE med -10.6 / p25 -22.1 pts; delta-1 Sharpe -0.91

### 15m chart
  - **DailyPivots long** @ OPEN (60min hold) — 108 signals, 64% direction-right, **69% reached +10 SPX pts**; MFE med +16.7 / p75 +27.1, MAE med -9.5 / p25 -23.5 pts; delta-1 Sharpe +1.28
  - **TenXBars long** @ OPEN (60min hold) — 113 signals, 65% direction-right, **58% reached +10 SPX pts**; MFE med +12.6 / p75 +21.6, MAE med -8.5 / p25 -20.4 pts; delta-1 Sharpe +2.41
  - **EmaFibStack short** @ OPEN (60min hold) — 54 signals, 56% direction-right, **67% reached +10 SPX pts**; MFE med +18.4 / p75 +31.7, MAE med -14.3 / p25 -29.8 pts; delta-1 Sharpe +1.62
  - **DailyPivots long** @ OPEN (30min hold) — 108 signals, 57% direction-right, **62% reached +10 SPX pts**; MFE med +12.9 / p75 +21.4, MAE med -6.8 / p25 -15.8 pts; delta-1 Sharpe +1.39
  - **HolbLohb long** @ OPEN (60min hold) — 109 signals, 62% direction-right, **56% reached +10 SPX pts**; MFE med +12.3 / p75 +20.0, MAE med -11.4 / p25 -22.6 pts; delta-1 Sharpe +1.55
  - **HiLoElite long** @ OPEN (60min hold) — 105 signals, 60% direction-right, **58% reached +10 SPX pts**; MFE med +12.5 / p75 +20.7, MAE med -9.7 / p25 -24.3 pts; delta-1 Sharpe +0.10
  - **TrueMomentumScore long** @ OPEN (60min hold) — 64 signals, 59% direction-right, **58% reached +10 SPX pts**; MFE med +11.4 / p75 +19.1, MAE med -9.8 / p25 -18.0 pts; delta-1 Sharpe +0.89
  - **MomentumReversal long** @ OPEN (60min hold) — 96 signals, 62% direction-right, **54% reached +10 SPX pts**; MFE med +11.9 / p75 +18.8, MAE med -11.5 / p25 -20.6 pts; delta-1 Sharpe +0.78
  - **Maec long** @ OPEN (60min hold) — 77 signals, 62% direction-right, **53% reached +10 SPX pts**; MFE med +12.1 / p75 +20.2, MAE med -8.6 / p25 -16.8 pts; delta-1 Sharpe +1.60
  - **MomentumContinuation long** @ OPEN (60min hold) — 159 signals, 60% direction-right, **53% reached +10 SPX pts**; MFE med +12.0 / p75 +19.6, MAE med -9.9 / p25 -19.5 pts; delta-1 Sharpe +1.61
  - **TenXBars long** @ OPEN (30min hold) — 113 signals, 63% direction-right, **50% reached +10 SPX pts**; MFE med +9.7 / p75 +17.6, MAE med -5.1 / p25 -15.0 pts; delta-1 Sharpe +2.75
  - **MaLines short** @ OPEN (30min hold) — 99 signals, 56% direction-right, **56% reached +10 SPX pts**; MFE med +11.9 / p75 +20.2, MAE med -9.4 / p25 -17.4 pts; delta-1 Sharpe -0.42

## LOW-vol regime

### 3m chart
  - **KdeSupportResistance long** @ OPEN (60min hold) — 187 signals, 60% direction-right, **62% reached +10 SPX pts**; MFE med +12.3 / p75 +20.2, MAE med -10.0 / p25 -16.9 pts; delta-1 Sharpe -0.16
  - **SqueezeUltra short** @ OPEN (60min hold) — 41 signals, 66% direction-right, **54% reached +10 SPX pts**; MFE med +12.2 / p75 +25.2, MAE med -6.3 / p25 -12.6 pts; delta-1 Sharpe +4.95
  - **KdeSupportResistance long** @ OPEN (30min hold) — 187 signals, 65% direction-right, **50% reached +10 SPX pts**; MFE med +10.0 / p75 +16.4, MAE med -7.0 / p25 -14.6 pts; delta-1 Sharpe +1.69
  - **DailyPivots short** @ CHARM (60min hold) — 30 signals, 60% direction-right, **53% reached +10 SPX pts**; MFE med +10.2 / p75 +14.2, MAE med -5.3 / p25 -9.9 pts; delta-1 Sharpe +0.48
  - **TrueMomentumScore short** @ OPEN (60min hold) — 71 signals, 59% direction-right, **52% reached +10 SPX pts**; MFE med +10.6 / p75 +22.2, MAE med -7.0 / p25 -16.2 pts; delta-1 Sharpe +2.31
  - **TenXBars short** @ OPEN (60min hold) — 84 signals, 55% direction-right, **56% reached +10 SPX pts**; MFE med +11.1 / p75 +21.7, MAE med -7.9 / p25 -16.2 pts; delta-1 Sharpe +3.52
  - **SamCloud short** @ OPEN (60min hold) — 39 signals, 56% direction-right, **54% reached +10 SPX pts**; MFE med +13.3 / p75 +25.3, MAE med -12.1 / p25 -19.3 pts; delta-1 Sharpe +0.66
  - **DailyPivots short** @ CHARM (30min hold) — 30 signals, 70% direction-right, **43% reached +10 SPX pts**; MFE med +7.8 / p75 +14.2, MAE med -4.5 / p25 -9.4 pts; delta-1 Sharpe +2.61
  - **HiLoElite short** @ OPEN (60min hold) — 108 signals, 56% direction-right, **52% reached +10 SPX pts**; MFE med +10.2 / p75 +18.0, MAE med -7.4 / p25 -12.6 pts; delta-1 Sharpe +1.75
  - **ChandeAdaptiveDonchian short** @ OPEN (60min hold) — 344 signals, 53% direction-right, **53% reached +10 SPX pts**; MFE med +10.8 / p75 +24.2, MAE med -9.2 / p25 -18.1 pts; delta-1 Sharpe +2.19
  - **Turtle short** @ OPEN (60min hold) — 324 signals, 52% direction-right, **53% reached +10 SPX pts**; MFE med +10.6 / p75 +24.7, MAE med -9.5 / p25 -18.5 pts; delta-1 Sharpe +2.15
  - **DailyPivots long** @ OPEN (60min hold) — 40 signals, 55% direction-right, **50% reached +10 SPX pts**; MFE med +10.2 / p75 +18.8, MAE med -10.3 / p25 -18.1 pts; delta-1 Sharpe -3.27

### 5m chart
  - **KdeSupportResistance long** @ OPEN (60min hold) — 75 signals, 79% direction-right, **79% reached +10 SPX pts**; MFE med +20.6 / p75 +27.1, MAE med -8.7 / p25 -16.4 pts; delta-1 Sharpe +3.31
  - **KdeSupportResistance long** @ OPEN (30min hold) — 75 signals, 69% direction-right, **59% reached +10 SPX pts**; MFE med +11.3 / p75 +23.5, MAE med -7.6 / p25 -15.4 pts; delta-1 Sharpe +5.16
  - **DailyPivots long** @ OPEN (60min hold) — 33 signals, 58% direction-right, **58% reached +10 SPX pts**; MFE med +12.5 / p75 +18.4, MAE med -9.8 / p25 -26.0 pts; delta-1 Sharpe -1.75
  - **KdeSupportResistance long** @ MIDDAY (60min hold) — 349 signals, 60% direction-right, **52% reached +10 SPX pts**; MFE med +10.2 / p75 +17.6, MAE med -7.5 / p25 -16.3 pts; delta-1 Sharpe +1.51
  - **MaLines short** @ OPEN (60min hold) — 81 signals, 57% direction-right, **54% reached +10 SPX pts**; MFE med +10.9 / p75 +19.5, MAE med -7.2 / p25 -13.3 pts; delta-1 Sharpe +3.33
  - **TenXBars short** @ OPEN (60min hold) — 66 signals, 55% direction-right, **53% reached +10 SPX pts**; MFE med +10.7 / p75 +19.4, MAE med -7.8 / p25 -13.7 pts; delta-1 Sharpe +3.52
  - **SamCloud short** @ CHARM (60min hold) — 31 signals, 58% direction-right, **48% reached +10 SPX pts**; MFE med +9.2 / p75 +18.4, MAE med -5.3 / p25 -7.6 pts; delta-1 Sharpe +3.32
  - **Turtle short** @ OPEN (60min hold) — 231 signals, 52% direction-right, **54% reached +10 SPX pts**; MFE med +11.7 / p75 +22.9, MAE med -9.0 / p25 -17.3 pts; delta-1 Sharpe +2.66
  - **GannSwing short** @ OPEN (60min hold) — 99 signals, 52% direction-right, **54% reached +10 SPX pts**; MFE med +10.7 / p75 +18.9, MAE med -6.5 / p25 -12.3 pts; delta-1 Sharpe +2.57
  - **TenXBars long** @ OPEN (60min hold) — 58 signals, 59% direction-right, **47% reached +10 SPX pts**; MFE med +9.0 / p75 +17.0, MAE med -9.8 / p25 -16.2 pts; delta-1 Sharpe +0.26
  - **DailyPivots short** @ OPEN (60min hold) — 67 signals, 57% direction-right, **48% reached +10 SPX pts**; MFE med +8.8 / p75 +19.0, MAE med -6.5 / p25 -11.5 pts; delta-1 Sharpe +2.84
  - **ChandeAdaptiveDonchian short** @ OPEN (60min hold) — 250 signals, 51% direction-right, **53% reached +10 SPX pts**; MFE med +11.5 / p75 +22.3, MAE med -9.3 / p25 -17.6 pts; delta-1 Sharpe +2.23

### 15m chart
  - **HiLoElite short** @ OPEN (60min hold) — 39 signals, 59% direction-right, **51% reached +10 SPX pts**; MFE med +10.9 / p75 +23.7, MAE med -7.8 / p25 -14.0 pts; delta-1 Sharpe +2.25
  - **DailyPivots short** @ OPEN (60min hold) — 55 signals, 56% direction-right, **53% reached +10 SPX pts**; MFE med +10.7 / p75 +19.7, MAE med -6.1 / p25 -9.2 pts; delta-1 Sharpe +3.29
  - **SamCloud short** @ MIDDAY (60min hold) — 35 signals, 69% direction-right, **40% reached +10 SPX pts**; MFE med +8.9 / p75 +12.4, MAE med -6.4 / p25 -10.1 pts; delta-1 Sharpe +0.70
  - **HiLoElite short** @ OPEN (30min hold) — 39 signals, 54% direction-right, **49% reached +10 SPX pts**; MFE med +9.8 / p75 +20.1, MAE med -6.1 / p25 -12.8 pts; delta-1 Sharpe +2.25
  - **MaLines short** @ OPEN (60min hold) — 43 signals, 49% direction-right, **53% reached +10 SPX pts**; MFE med +12.1 / p75 +22.5, MAE med -7.8 / p25 -17.9 pts; delta-1 Sharpe +1.54
  - **HolbLohb long** @ OPEN (60min hold) — 36 signals, 58% direction-right, **44% reached +10 SPX pts**; MFE med +9.4 / p75 +15.5, MAE med -10.7 / p25 -18.7 pts; delta-1 Sharpe -0.65
  - **TenXBars short** @ MIDDAY (60min hold) — 56 signals, 52% direction-right, **50% reached +10 SPX pts**; MFE med +9.9 / p75 +19.0, MAE med -6.4 / p25 -9.8 pts; delta-1 Sharpe +1.85
  - **TenXBars long** @ OPEN (30min hold) — 38 signals, 68% direction-right, **37% reached +10 SPX pts**; MFE med +7.5 / p75 +12.6, MAE med -4.2 / p25 -12.7 pts; delta-1 Sharpe +2.53
  - **GannSwing short** @ OPEN (60min hold) — 45 signals, 53% direction-right, **47% reached +10 SPX pts**; MFE med +9.5 / p75 +19.6, MAE med -9.4 / p25 -18.5 pts; delta-1 Sharpe +0.93
  - **DailyPivots short** @ OPEN (30min hold) — 55 signals, 62% direction-right, **40% reached +10 SPX pts**; MFE med +6.7 / p75 +13.2, MAE med -5.4 / p25 -7.7 pts; delta-1 Sharpe +1.84
  - **MaLines short** @ OPEN (30min hold) — 43 signals, 56% direction-right, **44% reached +10 SPX pts**; MFE med +6.6 / p75 +16.4, MAE med -6.0 / p25 -13.0 pts; delta-1 Sharpe -1.08
  - **MomentumReversal long** @ OPEN (60min hold) — 35 signals, 57% direction-right, **43% reached +10 SPX pts**; MFE med +8.8 / p75 +14.5, MAE med -11.0 / p25 -19.2 pts; delta-1 Sharpe -1.95

## MID-vol regime

### 3m chart
  - **QuantPivots short** @ MIDDAY (60min hold) — 33 signals, 67% direction-right, **85% reached +10 SPX pts**; MFE med +19.0 / p75 +29.1, MAE med -10.3 / p25 -13.5 pts; delta-1 Sharpe +1.36
  - **DailyPivots long** @ CHARM (60min hold) — 32 signals, 78% direction-right, **72% reached +10 SPX pts**; MFE med +14.7 / p75 +17.6, MAE med -6.5 / p25 -9.4 pts; delta-1 Sharpe +5.14
  - **DailyPivots long** @ OPEN (60min hold) — 54 signals, 70% direction-right, **74% reached +10 SPX pts**; MFE med +16.2 / p75 +26.7, MAE med -9.4 / p25 -15.2 pts; delta-1 Sharpe +2.68
  - **QuantPivots short** @ MIDDAY (30min hold) — 33 signals, 70% direction-right, **73% reached +10 SPX pts**; MFE med +12.0 / p75 +19.5, MAE med -7.2 / p25 -10.7 pts; delta-1 Sharpe +3.83
  - **KdeSupportResistance long** @ OPEN (60min hold) — 87 signals, 74% direction-right, **64% reached +10 SPX pts**; MFE med +15.9 / p75 +21.2, MAE med -6.1 / p25 -15.3 pts; delta-1 Sharpe +3.50
  - **MomentumContinuation long** @ OPEN (60min hold) — 117 signals, 67% direction-right, **56% reached +10 SPX pts**; MFE med +11.5 / p75 +19.4, MAE med -8.4 / p25 -17.0 pts; delta-1 Sharpe +2.24
  - **QuantPivots short** @ MIDDAY (15min hold) — 33 signals, 73% direction-right, **52% reached +10 SPX pts**; MFE med +10.1 / p75 +13.9, MAE med -6.2 / p25 -7.7 pts; delta-1 Sharpe +2.90
  - **Turtle long** @ OPEN (60min hold) — 86 signals, 63% direction-right, **59% reached +10 SPX pts**; MFE med +13.4 / p75 +20.4, MAE med -8.0 / p25 -15.6 pts; delta-1 Sharpe +1.54
  - **SamCloud long** @ OPEN (60min hold) — 50 signals, 66% direction-right, **56% reached +10 SPX pts**; MFE med +14.6 / p75 +22.2, MAE med -9.3 / p25 -14.2 pts; delta-1 Sharpe +0.48
  - **TenXBars long** @ OPEN (60min hold) — 92 signals, 64% direction-right, **58% reached +10 SPX pts**; MFE med +12.0 / p75 +18.4, MAE med -8.6 / p25 -15.6 pts; delta-1 Sharpe +1.41
  - **TrueMomentumScore long** @ OPEN (60min hold) — 71 signals, 63% direction-right, **56% reached +10 SPX pts**; MFE med +12.9 / p75 +22.5, MAE med -9.9 / p25 -18.1 pts; delta-1 Sharpe -0.18
  - **HiLoElite long** @ OPEN (60min hold) — 123 signals, 62% direction-right, **56% reached +10 SPX pts**; MFE med +11.1 / p75 +20.4, MAE med -9.6 / p25 -16.9 pts; delta-1 Sharpe +1.02

### 5m chart
  - **DailyPivots long** @ OPEN (60min hold) — 50 signals, 76% direction-right, **82% reached +10 SPX pts**; MFE med +17.4 / p75 +28.8, MAE med -7.7 / p25 -13.2 pts; delta-1 Sharpe +5.64
  - **KdeSupportResistance long** @ OPEN (60min hold) — 36 signals, 72% direction-right, **69% reached +10 SPX pts**; MFE med +17.7 / p75 +26.6, MAE med -8.8 / p25 -23.6 pts; delta-1 Sharpe +2.96
  - **SamCloud long** @ OPEN (60min hold) — 38 signals, 68% direction-right, **68% reached +10 SPX pts**; MFE med +13.9 / p75 +20.6, MAE med -7.7 / p25 -13.6 pts; delta-1 Sharpe +2.02
  - **TrueMomentumScore long** @ OPEN (60min hold) — 54 signals, 67% direction-right, **67% reached +10 SPX pts**; MFE med +16.1 / p75 +24.3, MAE med -9.3 / p25 -18.2 pts; delta-1 Sharpe +2.45
  - **DailyPivots long** @ OPEN (30min hold) — 50 signals, 70% direction-right, **60% reached +10 SPX pts**; MFE med +11.8 / p75 +21.5, MAE med -7.0 / p25 -11.1 pts; delta-1 Sharpe +4.73
  - **Turtle long** @ OPEN (60min hold) — 74 signals, 66% direction-right, **62% reached +10 SPX pts**; MFE med +12.2 / p75 +22.5, MAE med -8.2 / p25 -14.4 pts; delta-1 Sharpe +2.35
  - **MomentumContinuation long** @ OPEN (60min hold) — 126 signals, 68% direction-right, **55% reached +10 SPX pts**; MFE med +10.8 / p75 +18.6, MAE med -7.9 / p25 -14.3 pts; delta-1 Sharpe +2.13
  - **Maec short** @ OPEN (60min hold) — 53 signals, 55% direction-right, **68% reached +10 SPX pts**; MFE med +14.3 / p75 +31.1, MAE med -9.4 / p25 -15.2 pts; delta-1 Sharpe +2.90
  - **TenXBars long** @ OPEN (60min hold) — 76 signals, 62% direction-right, **58% reached +10 SPX pts**; MFE med +12.3 / p75 +21.8, MAE med -8.4 / p25 -16.9 pts; delta-1 Sharpe +2.32
  - **HiLoElite long** @ OPEN (60min hold) — 77 signals, 64% direction-right, **56% reached +10 SPX pts**; MFE med +12.0 / p75 +21.5, MAE med -9.3 / p25 -18.8 pts; delta-1 Sharpe +0.82
  - **GannSwing long** @ OPEN (60min hold) — 101 signals, 60% direction-right, **58% reached +10 SPX pts**; MFE med +12.4 / p75 +21.0, MAE med -8.9 / p25 -16.5 pts; delta-1 Sharpe +1.08
  - **KdeSupportResistance long** @ MIDDAY (60min hold) — 75 signals, 65% direction-right, **53% reached +10 SPX pts**; MFE med +10.5 / p75 +18.3, MAE med -5.4 / p25 -11.3 pts; delta-1 Sharpe +4.21

### 15m chart
  - **DailyPivots long** @ OPEN (60min hold) — 41 signals, 78% direction-right, **78% reached +10 SPX pts**; MFE med +20.2 / p75 +28.2, MAE med -6.5 / p25 -14.7 pts; delta-1 Sharpe +8.47
  - **HiLoElite long** @ OPEN (60min hold) — 44 signals, 75% direction-right, **70% reached +10 SPX pts**; MFE med +15.6 / p75 +20.5, MAE med -7.6 / p25 -16.1 pts; delta-1 Sharpe +4.29
  - **TenXBars long** @ OPEN (60min hold) — 47 signals, 74% direction-right, **66% reached +10 SPX pts**; MFE med +14.1 / p75 +19.5, MAE med -6.6 / p25 -16.3 pts; delta-1 Sharpe +4.82
  - **KdeSupportResistance long** @ MIDDAY (60min hold) — 44 signals, 64% direction-right, **73% reached +10 SPX pts**; MFE med +13.5 / p75 +28.5, MAE med -10.6 / p25 -17.9 pts; delta-1 Sharpe +0.26
  - **DailyPivots long** @ OPEN (30min hold) — 41 signals, 68% direction-right, **66% reached +10 SPX pts**; MFE med +13.4 / p75 +21.3, MAE med -5.1 / p25 -11.5 pts; delta-1 Sharpe +6.41
  - **HolbLohb long** @ OPEN (60min hold) — 34 signals, 68% direction-right, **62% reached +10 SPX pts**; MFE med +12.8 / p75 +19.1, MAE med -9.8 / p25 -14.8 pts; delta-1 Sharpe -0.18
  - **Turtle long** @ OPEN (60min hold) — 42 signals, 71% direction-right, **57% reached +10 SPX pts**; MFE med +11.2 / p75 +17.4, MAE med -9.1 / p25 -17.7 pts; delta-1 Sharpe +3.01
  - **KdeSupportResistance short** @ MIDDAY (60min hold) — 64 signals, 59% direction-right, **62% reached +10 SPX pts**; MFE med +12.3 / p75 +21.4, MAE med -8.7 / p25 -16.0 pts; delta-1 Sharpe +4.01
  - **MomentumContinuation long** @ OPEN (60min hold) — 59 signals, 68% direction-right, **54% reached +10 SPX pts**; MFE med +12.4 / p75 +20.0, MAE med -7.3 / p25 -14.8 pts; delta-1 Sharpe +3.91
  - **TenXBars long** @ OPEN (30min hold) — 47 signals, 62% direction-right, **53% reached +10 SPX pts**; MFE med +11.1 / p75 +17.1, MAE med -4.6 / p25 -14.8 pts; delta-1 Sharpe +3.61
  - **MaLines long** @ OPEN (60min hold) — 41 signals, 66% direction-right, **49% reached +10 SPX pts**; MFE med +9.5 / p75 +15.6, MAE med -8.7 / p25 -12.6 pts; delta-1 Sharpe +1.69
  - **HiLoElite long** @ OPEN (30min hold) — 44 signals, 64% direction-right, **50% reached +10 SPX pts**; MFE med +10.2 / p75 +15.4, MAE med -3.6 / p25 -13.0 pts; delta-1 Sharpe +4.66

## HIGH-vol regime

### 3m chart
  - **SamCloud short** @ OPEN (60min hold) — 37 signals, 54% direction-right, **76% reached +10 SPX pts**; MFE med +27.4 / p75 +43.4, MAE med -15.1 / p25 -28.9 pts; delta-1 Sharpe +1.63
  - **SamCloud short** @ OPEN (30min hold) — 37 signals, 54% direction-right, **73% reached +10 SPX pts**; MFE med +17.7 / p75 +32.7, MAE med -13.0 / p25 -19.1 pts; delta-1 Sharpe +1.90
  - **ReadyAimFire short** @ OPEN (60min hold) — 55 signals, 56% direction-right, **69% reached +10 SPX pts**; MFE med +19.4 / p75 +26.9, MAE med -11.6 / p25 -21.9 pts; delta-1 Sharpe +0.52
  - **Maec long** @ OPEN (60min hold) — 94 signals, 59% direction-right, **65% reached +10 SPX pts**; MFE med +15.7 / p75 +25.6, MAE med -13.4 / p25 -27.3 pts; delta-1 Sharpe +1.89
  - **TrueMomentumScore short** @ OPEN (60min hold) — 59 signals, 53% direction-right, **71% reached +10 SPX pts**; MFE med +20.7 / p75 +39.9, MAE med -17.9 / p25 -26.7 pts; delta-1 Sharpe +1.53
  - **SamCloud long** @ OPEN (30min hold) — 46 signals, 61% direction-right, **61% reached +10 SPX pts**; MFE med +13.0 / p75 +24.3, MAE med -6.5 / p25 -16.6 pts; delta-1 Sharpe +2.84
  - **TrueMomentumScore long** @ OPEN (30min hold) — 81 signals, 63% direction-right, **58% reached +10 SPX pts**; MFE med +11.6 / p75 +18.7, MAE med -10.7 / p25 -21.4 pts; delta-1 Sharpe +0.87
  - **MaLines short** @ OPEN (60min hold) — 106 signals, 53% direction-right, **68% reached +10 SPX pts**; MFE med +16.8 / p75 +34.0, MAE med -16.1 / p25 -28.7 pts; delta-1 Sharpe -1.43
  - **SamCloud long** @ OPEN (15min hold) — 46 signals, 67% direction-right, **52% reached +10 SPX pts**; MFE med +11.0 / p75 +16.4, MAE med -5.2 / p25 -11.1 pts; delta-1 Sharpe +3.65
  - **SqueezeUltra short** @ OPEN (60min hold) — 43 signals, 58% direction-right, **60% reached +10 SPX pts**; MFE med +16.4 / p75 +35.6, MAE med -14.4 / p25 -25.3 pts; delta-1 Sharpe +2.33
  - **SamCloud short** @ OPEN (15min hold) — 37 signals, 54% direction-right, **65% reached +10 SPX pts**; MFE med +12.8 / p75 +18.6, MAE med -7.9 / p25 -15.9 pts; delta-1 Sharpe +1.55
  - **EmaFibStack long** @ OPEN (60min hold) — 111 signals, 57% direction-right, **59% reached +10 SPX pts**; MFE med +11.2 / p75 +18.6, MAE med -14.5 / p25 -22.8 pts; delta-1 Sharpe -1.95

### 5m chart
  - **KdeSupportResistance long** @ OPEN (60min hold) — 55 signals, 71% direction-right, **80% reached +10 SPX pts**; MFE med +24.3 / p75 +39.1, MAE med -15.6 / p25 -25.3 pts; delta-1 Sharpe +3.22
  - **KdeSupportResistance long** @ OPEN (30min hold) — 55 signals, 67% direction-right, **64% reached +10 SPX pts**; MFE med +15.0 / p75 +26.3, MAE med -12.4 / p25 -19.5 pts; delta-1 Sharpe +1.78
  - **DailyPivots long** @ OPEN (60min hold) — 49 signals, 53% direction-right, **69% reached +10 SPX pts**; MFE med +20.5 / p75 +34.3, MAE med -18.5 / p25 -32.6 pts; delta-1 Sharpe -2.26
  - **DailyPivots short** @ OPEN (30min hold) — 62 signals, 58% direction-right, **63% reached +10 SPX pts**; MFE med +12.8 / p75 +22.2, MAE med -8.8 / p25 -12.1 pts; delta-1 Sharpe +3.23
  - **SamCloud long** @ MIDDAY (60min hold) — 67 signals, 63% direction-right, **57% reached +10 SPX pts**; MFE med +11.2 / p75 +20.4, MAE med -9.1 / p25 -18.2 pts; delta-1 Sharpe +1.69
  - **MomentumReversal short** @ OPEN (60min hold) — 85 signals, 53% direction-right, **67% reached +10 SPX pts**; MFE med +17.8 / p75 +29.5, MAE med -12.1 / p25 -23.6 pts; delta-1 Sharpe -1.31
  - **EmaFibStack long** @ OPEN (60min hold) — 74 signals, 59% direction-right, **59% reached +10 SPX pts**; MFE med +12.2 / p75 +18.8, MAE med -14.1 / p25 -24.0 pts; delta-1 Sharpe -2.04
  - **MaLines long** @ OPEN (60min hold) — 76 signals, 58% direction-right, **61% reached +10 SPX pts**; MFE med +11.3 / p75 +19.5, MAE med -13.2 / p25 -25.7 pts; delta-1 Sharpe -0.55
  - **DailyPivots long** @ OPEN (30min hold) — 49 signals, 59% direction-right, **59% reached +10 SPX pts**; MFE med +12.9 / p75 +25.9, MAE med -13.6 / p25 -24.4 pts; delta-1 Sharpe -2.24
  - **DailyPivots short** @ OPEN (60min hold) — 62 signals, 52% direction-right, **68% reached +10 SPX pts**; MFE med +14.9 / p75 +26.8, MAE med -10.0 / p25 -14.3 pts; delta-1 Sharpe +2.07
  - **Maec long** @ OPEN (60min hold) — 50 signals, 56% direction-right, **62% reached +10 SPX pts**; MFE med +13.5 / p75 +24.6, MAE med -14.4 / p25 -28.6 pts; delta-1 Sharpe +2.47
  - **HolbLohb short** @ OPEN (60min hold) — 86 signals, 52% direction-right, **66% reached +10 SPX pts**; MFE med +17.7 / p75 +29.2, MAE med -12.2 / p25 -23.8 pts; delta-1 Sharpe -1.46

### 15m chart
  - **EmaFibStack short** @ MIDDAY (60min hold) — 71 signals, 59% direction-right, **70% reached +10 SPX pts**; MFE med +18.8 / p75 +27.1, MAE med -11.6 / p25 -24.8 pts; delta-1 Sharpe +2.24
  - **DailyPivots long** @ OPEN (60min hold) — 40 signals, 55% direction-right, **75% reached +10 SPX pts**; MFE med +18.8 / p75 +34.8, MAE med -13.4 / p25 -29.1 pts; delta-1 Sharpe -1.04
  - **MaLines short** @ MIDDAY (60min hold) — 66 signals, 59% direction-right, **68% reached +10 SPX pts**; MFE med +13.2 / p75 +26.1, MAE med -9.2 / p25 -16.0 pts; delta-1 Sharpe +0.06
  - **MomentumReversal long** @ OPEN (60min hold) — 30 signals, 60% direction-right, **63% reached +10 SPX pts**; MFE med +15.9 / p75 +26.6, MAE med -16.1 / p25 -24.6 pts; delta-1 Sharpe +2.51
  - **MomentumReversal short** @ OPEN (60min hold) — 34 signals, 56% direction-right, **68% reached +10 SPX pts**; MFE med +16.9 / p75 +33.0, MAE med -11.3 / p25 -25.2 pts; delta-1 Sharpe +3.20
  - **TrueMomentumScore short** @ MIDDAY (60min hold) — 35 signals, 60% direction-right, **63% reached +10 SPX pts**; MFE med +14.3 / p75 +22.3, MAE med -11.5 / p25 -18.2 pts; delta-1 Sharpe -0.93
  - **MomentumReversal long** @ MIDDAY (60min hold) — 53 signals, 64% direction-right, **58% reached +10 SPX pts**; MFE med +12.8 / p75 +24.5, MAE med -9.8 / p25 -21.3 pts; delta-1 Sharpe +2.70
  - **HolbLohb long** @ OPEN (60min hold) — 37 signals, 59% direction-right, **62% reached +10 SPX pts**; MFE med +16.2 / p75 +30.7, MAE med -15.4 / p25 -25.4 pts; delta-1 Sharpe +3.06
  - **DailyPivots long** @ OPEN (30min hold) — 40 signals, 52% direction-right, **70% reached +10 SPX pts**; MFE med +14.5 / p75 +24.8, MAE med -9.3 / p25 -24.1 pts; delta-1 Sharpe -0.41
  - **EmaFibStack short** @ MIDDAY (30min hold) — 71 signals, 63% direction-right, **56% reached +10 SPX pts**; MFE med +11.0 / p75 +21.6, MAE med -6.6 / p25 -16.5 pts; delta-1 Sharpe -0.79
  - **HolbLohb short** @ OPEN (60min hold) — 43 signals, 53% direction-right, **65% reached +10 SPX pts**; MFE med +15.9 / p75 +33.1, MAE med -11.6 / p25 -26.2 pts; delta-1 Sharpe +3.72
  - **GannSwing long** @ OPEN (60min hold) — 52 signals, 54% direction-right, **63% reached +10 SPX pts**; MFE med +14.8 / p75 +22.9, MAE med -12.8 / p25 -25.0 pts; delta-1 Sharpe -2.77

## Settings probe — SqueezeUltra intraday(13) vs daily(21)

| indicator | frame | dir | window | hold | n | hit | reach10 |
|---|---|---|---|---:|---:|---:|---:|
| SqueezeUltra | 15m | long | MIDDAY | 5 | 85 | 59% | 12% |
| SqueezeUltra | 15m | long | MIDDAY | 10 | 85 | 59% | 12% |
| SqueezeUltra | 15m | long | MIDDAY | 15 | 85 | 59% | 12% |
| SqueezeUltra | 15m | long | MIDDAY | 30 | 85 | 56% | 20% |
| SqueezeUltra | 15m | long | MIDDAY | 60 | 85 | 60% | 34% |
| SqueezeUltra | 15m | short | MIDDAY | 5 | 93 | 45% | 22% |
| SqueezeUltra | 15m | short | MIDDAY | 10 | 93 | 45% | 22% |
| SqueezeUltra | 15m | short | MIDDAY | 15 | 93 | 45% | 22% |
| SqueezeUltra | 15m | short | MIDDAY | 30 | 93 | 48% | 30% |
| SqueezeUltra | 15m | short | MIDDAY | 60 | 93 | 48% | 43% |
| SqueezeUltra | 15m | short | OPEN | 5 | 63 | 49% | 33% |
| SqueezeUltra | 15m | short | OPEN | 10 | 63 | 49% | 33% |
| SqueezeUltra | 15m | short | OPEN | 15 | 63 | 49% | 33% |
| SqueezeUltra | 15m | short | OPEN | 30 | 63 | 43% | 44% |
| SqueezeUltra | 15m | short | OPEN | 60 | 63 | 46% | 52% |
| SqueezeUltra_daily | 15m | short | MIDDAY | 5 | 88 | 47% | 24% |
| SqueezeUltra_daily | 15m | short | MIDDAY | 10 | 88 | 47% | 24% |
| SqueezeUltra_daily | 15m | short | MIDDAY | 15 | 88 | 47% | 24% |
| SqueezeUltra_daily | 15m | short | MIDDAY | 30 | 88 | 51% | 41% |
| SqueezeUltra_daily | 15m | short | MIDDAY | 60 | 88 | 44% | 45% |
| SqueezeUltra | 3m | long | CHARM | 5 | 209 | 48% | 1% |
| SqueezeUltra | 3m | long | CHARM | 10 | 209 | 47% | 2% |
| SqueezeUltra | 3m | long | CHARM | 15 | 209 | 48% | 4% |
| SqueezeUltra | 3m | long | CHARM | 30 | 209 | 50% | 13% |
| SqueezeUltra | 3m | long | CHARM | 60 | 209 | 52% | 22% |
| SqueezeUltra | 3m | short | CHARM | 5 | 279 | 52% | 5% |
| SqueezeUltra | 3m | short | CHARM | 10 | 279 | 52% | 7% |
| SqueezeUltra | 3m | short | CHARM | 15 | 279 | 53% | 15% |
| SqueezeUltra | 3m | short | CHARM | 30 | 279 | 48% | 25% |
| SqueezeUltra | 3m | short | CHARM | 60 | 279 | 48% | 34% |
| SqueezeUltra | 3m | long | MIDDAY | 5 | 526 | 50% | 2% |
| SqueezeUltra | 3m | long | MIDDAY | 10 | 526 | 52% | 4% |
| SqueezeUltra | 3m | long | MIDDAY | 15 | 526 | 52% | 8% |
| SqueezeUltra | 3m | long | MIDDAY | 30 | 526 | 55% | 16% |
| SqueezeUltra | 3m | long | MIDDAY | 60 | 526 | 57% | 30% |
| SqueezeUltra | 3m | short | MIDDAY | 5 | 650 | 51% | 8% |
| SqueezeUltra | 3m | short | MIDDAY | 10 | 650 | 50% | 12% |
| SqueezeUltra | 3m | short | MIDDAY | 15 | 650 | 49% | 18% |
| SqueezeUltra | 3m | short | MIDDAY | 30 | 650 | 46% | 30% |
| SqueezeUltra | 3m | short | MIDDAY | 60 | 650 | 46% | 41% |
| SqueezeUltra | 3m | long | OPEN | 5 | 81 | 47% | 9% |
| SqueezeUltra | 3m | long | OPEN | 10 | 81 | 52% | 12% |
| SqueezeUltra | 3m | long | OPEN | 15 | 81 | 43% | 21% |
| SqueezeUltra | 3m | long | OPEN | 30 | 81 | 57% | 36% |
| SqueezeUltra | 3m | long | OPEN | 60 | 81 | 52% | 52% |
| SqueezeUltra | 3m | short | OPEN | 5 | 122 | 53% | 19% |
| SqueezeUltra | 3m | short | OPEN | 10 | 122 | 53% | 26% |
| SqueezeUltra | 3m | short | OPEN | 15 | 122 | 56% | 43% |
| SqueezeUltra | 3m | short | OPEN | 30 | 122 | 52% | 52% |
| SqueezeUltra | 3m | short | OPEN | 60 | 122 | 57% | 57% |
| SqueezeUltra | 3m | long | POWER | 5 | 87 | 47% | 3% |
| SqueezeUltra | 3m | long | POWER | 10 | 87 | 55% | 6% |
| SqueezeUltra | 3m | long | POWER | 15 | 87 | 52% | 10% |
| SqueezeUltra | 3m | long | POWER | 30 | 87 | 49% | 17% |
| SqueezeUltra | 3m | long | POWER | 60 | 87 | 49% | 17% |
| SqueezeUltra | 3m | short | POWER | 5 | 128 | 46% | 8% |
| SqueezeUltra | 3m | short | POWER | 10 | 128 | 46% | 9% |
| SqueezeUltra | 3m | short | POWER | 15 | 128 | 48% | 11% |
| SqueezeUltra | 3m | short | POWER | 30 | 128 | 47% | 16% |
| SqueezeUltra | 3m | short | POWER | 60 | 128 | 47% | 16% |
| SqueezeUltra_daily | 3m | long | CHARM | 5 | 109 | 56% | 4% |
| SqueezeUltra_daily | 3m | long | CHARM | 10 | 109 | 56% | 4% |
| SqueezeUltra_daily | 3m | long | CHARM | 15 | 109 | 53% | 4% |
| SqueezeUltra_daily | 3m | long | CHARM | 30 | 109 | 52% | 8% |
| SqueezeUltra_daily | 3m | long | CHARM | 60 | 109 | 44% | 17% |
| SqueezeUltra_daily | 3m | short | CHARM | 5 | 267 | 48% | 4% |
| SqueezeUltra_daily | 3m | short | CHARM | 10 | 267 | 49% | 7% |
| SqueezeUltra_daily | 3m | short | CHARM | 15 | 267 | 51% | 12% |
| SqueezeUltra_daily | 3m | short | CHARM | 30 | 267 | 46% | 21% |
| SqueezeUltra_daily | 3m | short | CHARM | 60 | 267 | 48% | 34% |
| SqueezeUltra_daily | 3m | long | MIDDAY | 5 | 291 | 51% | 3% |
| SqueezeUltra_daily | 3m | long | MIDDAY | 10 | 291 | 56% | 4% |
| SqueezeUltra_daily | 3m | long | MIDDAY | 15 | 291 | 54% | 8% |
| SqueezeUltra_daily | 3m | long | MIDDAY | 30 | 291 | 52% | 16% |
| SqueezeUltra_daily | 3m | long | MIDDAY | 60 | 291 | 54% | 29% |
| SqueezeUltra_daily | 3m | short | MIDDAY | 5 | 594 | 49% | 7% |
| SqueezeUltra_daily | 3m | short | MIDDAY | 10 | 594 | 48% | 11% |
| SqueezeUltra_daily | 3m | short | MIDDAY | 15 | 594 | 49% | 16% |
| SqueezeUltra_daily | 3m | short | MIDDAY | 30 | 594 | 52% | 27% |
| SqueezeUltra_daily | 3m | short | MIDDAY | 60 | 594 | 47% | 41% |
| SqueezeUltra_daily | 3m | long | OPEN | 5 | 56 | 57% | 7% |
| SqueezeUltra_daily | 3m | long | OPEN | 10 | 56 | 50% | 12% |
| SqueezeUltra_daily | 3m | long | OPEN | 15 | 56 | 50% | 18% |
| SqueezeUltra_daily | 3m | long | OPEN | 30 | 56 | 50% | 38% |
| SqueezeUltra_daily | 3m | long | OPEN | 60 | 56 | 50% | 54% |
| SqueezeUltra_daily | 3m | short | OPEN | 5 | 93 | 53% | 13% |
| SqueezeUltra_daily | 3m | short | OPEN | 10 | 93 | 51% | 22% |
| SqueezeUltra_daily | 3m | short | OPEN | 15 | 93 | 47% | 28% |
| SqueezeUltra_daily | 3m | short | OPEN | 30 | 93 | 52% | 39% |
| SqueezeUltra_daily | 3m | short | OPEN | 60 | 93 | 44% | 52% |
| SqueezeUltra_daily | 3m | long | POWER | 5 | 53 | 45% | 4% |
| SqueezeUltra_daily | 3m | long | POWER | 10 | 53 | 40% | 4% |
| SqueezeUltra_daily | 3m | long | POWER | 15 | 53 | 45% | 9% |
| SqueezeUltra_daily | 3m | long | POWER | 30 | 53 | 45% | 11% |
| SqueezeUltra_daily | 3m | long | POWER | 60 | 53 | 45% | 11% |
| SqueezeUltra_daily | 3m | short | POWER | 5 | 106 | 54% | 5% |
| SqueezeUltra_daily | 3m | short | POWER | 10 | 106 | 50% | 7% |
| SqueezeUltra_daily | 3m | short | POWER | 15 | 106 | 53% | 12% |
| SqueezeUltra_daily | 3m | short | POWER | 30 | 106 | 53% | 18% |
| SqueezeUltra_daily | 3m | short | POWER | 60 | 106 | 53% | 18% |
| SqueezeUltra | 5m | long | CHARM | 5 | 116 | 59% | 2% |
| SqueezeUltra | 5m | long | CHARM | 10 | 116 | 49% | 2% |
| SqueezeUltra | 5m | long | CHARM | 15 | 116 | 56% | 2% |
| SqueezeUltra | 5m | long | CHARM | 30 | 116 | 49% | 11% |
| SqueezeUltra | 5m | long | CHARM | 60 | 116 | 44% | 21% |
| SqueezeUltra | 5m | short | CHARM | 5 | 158 | 51% | 4% |
| SqueezeUltra | 5m | short | CHARM | 10 | 158 | 47% | 10% |
| SqueezeUltra | 5m | short | CHARM | 15 | 158 | 43% | 14% |
| SqueezeUltra | 5m | short | CHARM | 30 | 158 | 41% | 20% |
| SqueezeUltra | 5m | short | CHARM | 60 | 158 | 42% | 32% |
| SqueezeUltra | 5m | long | MIDDAY | 5 | 305 | 53% | 1% |
| SqueezeUltra | 5m | long | MIDDAY | 10 | 305 | 56% | 4% |
| SqueezeUltra | 5m | long | MIDDAY | 15 | 305 | 54% | 8% |
| SqueezeUltra | 5m | long | MIDDAY | 30 | 305 | 59% | 16% |
| SqueezeUltra | 5m | long | MIDDAY | 60 | 305 | 58% | 31% |
| SqueezeUltra | 5m | short | MIDDAY | 5 | 391 | 48% | 6% |
| SqueezeUltra | 5m | short | MIDDAY | 10 | 391 | 49% | 13% |
| SqueezeUltra | 5m | short | MIDDAY | 15 | 391 | 51% | 17% |
| SqueezeUltra | 5m | short | MIDDAY | 30 | 391 | 55% | 29% |
| SqueezeUltra | 5m | short | MIDDAY | 60 | 391 | 50% | 43% |
| SqueezeUltra | 5m | long | OPEN | 5 | 71 | 51% | 7% |
| SqueezeUltra | 5m | long | OPEN | 10 | 71 | 44% | 17% |
| SqueezeUltra | 5m | long | OPEN | 15 | 71 | 49% | 20% |
| SqueezeUltra | 5m | long | OPEN | 30 | 71 | 49% | 34% |
| SqueezeUltra | 5m | long | OPEN | 60 | 71 | 54% | 51% |
| SqueezeUltra | 5m | short | OPEN | 5 | 88 | 40% | 11% |
| SqueezeUltra | 5m | short | OPEN | 10 | 88 | 49% | 23% |
| SqueezeUltra | 5m | short | OPEN | 15 | 88 | 44% | 28% |
| SqueezeUltra | 5m | short | OPEN | 30 | 88 | 47% | 41% |
| SqueezeUltra | 5m | short | OPEN | 60 | 88 | 50% | 55% |
| SqueezeUltra | 5m | long | POWER | 5 | 53 | 38% | 6% |
| SqueezeUltra | 5m | long | POWER | 10 | 53 | 30% | 6% |
| SqueezeUltra | 5m | long | POWER | 15 | 53 | 32% | 11% |
| SqueezeUltra | 5m | long | POWER | 30 | 53 | 32% | 13% |
| SqueezeUltra | 5m | long | POWER | 60 | 53 | 32% | 13% |
| SqueezeUltra | 5m | short | POWER | 5 | 78 | 40% | 4% |
| SqueezeUltra | 5m | short | POWER | 10 | 78 | 40% | 8% |
| SqueezeUltra | 5m | short | POWER | 15 | 78 | 40% | 15% |
| SqueezeUltra | 5m | short | POWER | 30 | 78 | 44% | 18% |
| SqueezeUltra | 5m | short | POWER | 60 | 78 | 44% | 18% |
| SqueezeUltra_daily | 5m | long | CHARM | 5 | 67 | 57% | 1% |
| SqueezeUltra_daily | 5m | long | CHARM | 10 | 67 | 43% | 6% |
| SqueezeUltra_daily | 5m | long | CHARM | 15 | 67 | 46% | 7% |
| SqueezeUltra_daily | 5m | long | CHARM | 30 | 67 | 48% | 18% |
| SqueezeUltra_daily | 5m | long | CHARM | 60 | 67 | 54% | 34% |
| SqueezeUltra_daily | 5m | short | CHARM | 5 | 158 | 51% | 3% |
| SqueezeUltra_daily | 5m | short | CHARM | 10 | 158 | 54% | 8% |
| SqueezeUltra_daily | 5m | short | CHARM | 15 | 158 | 45% | 12% |
| SqueezeUltra_daily | 5m | short | CHARM | 30 | 158 | 39% | 20% |
| SqueezeUltra_daily | 5m | short | CHARM | 60 | 158 | 41% | 30% |
| SqueezeUltra_daily | 5m | long | MIDDAY | 5 | 130 | 53% | 5% |
| SqueezeUltra_daily | 5m | long | MIDDAY | 10 | 130 | 55% | 6% |
| SqueezeUltra_daily | 5m | long | MIDDAY | 15 | 130 | 52% | 11% |
| SqueezeUltra_daily | 5m | long | MIDDAY | 30 | 130 | 57% | 20% |
| SqueezeUltra_daily | 5m | long | MIDDAY | 60 | 130 | 59% | 37% |
| SqueezeUltra_daily | 5m | short | MIDDAY | 5 | 313 | 46% | 6% |
| SqueezeUltra_daily | 5m | short | MIDDAY | 10 | 313 | 53% | 12% |
| SqueezeUltra_daily | 5m | short | MIDDAY | 15 | 313 | 56% | 18% |
| SqueezeUltra_daily | 5m | short | MIDDAY | 30 | 313 | 52% | 28% |
| SqueezeUltra_daily | 5m | short | MIDDAY | 60 | 313 | 50% | 43% |
| SqueezeUltra_daily | 5m | long | OPEN | 5 | 53 | 55% | 4% |
| SqueezeUltra_daily | 5m | long | OPEN | 10 | 53 | 53% | 23% |
| SqueezeUltra_daily | 5m | long | OPEN | 15 | 53 | 55% | 26% |
| SqueezeUltra_daily | 5m | long | OPEN | 30 | 53 | 49% | 40% |
| SqueezeUltra_daily | 5m | long | OPEN | 60 | 53 | 47% | 51% |
| SqueezeUltra_daily | 5m | short | OPEN | 5 | 84 | 43% | 11% |
| SqueezeUltra_daily | 5m | short | OPEN | 10 | 84 | 50% | 25% |
| SqueezeUltra_daily | 5m | short | OPEN | 15 | 84 | 39% | 32% |
| SqueezeUltra_daily | 5m | short | OPEN | 30 | 84 | 45% | 45% |
| SqueezeUltra_daily | 5m | short | OPEN | 60 | 84 | 43% | 52% |
| SqueezeUltra_daily | 5m | short | POWER | 5 | 85 | 42% | 6% |
| SqueezeUltra_daily | 5m | short | POWER | 10 | 85 | 38% | 9% |
| SqueezeUltra_daily | 5m | short | POWER | 15 | 85 | 39% | 14% |
| SqueezeUltra_daily | 5m | short | POWER | 30 | 85 | 42% | 18% |
| SqueezeUltra_daily | 5m | short | POWER | 60 | 85 | 42% | 18% |

_Settings note: this is the ONLY parameter probe (the #113 graveyard warns against threshold sweeps). If a setting looks better here, it is a hypothesis for a future pre-registered study — not a validated change._
