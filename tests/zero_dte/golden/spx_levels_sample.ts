# OptionsRR_SPX_Levels — GENERATED, do not edit by hand.
# Generated for 2026-06-04 | $SPX (I:SPX) ref 7556.82 | GEX snapshot 2026-06-04T21:15:16.833919+00:00.
# KDE S/R computed on I:SPX 5m bars through 2026-06-03 19:55:00+00:00 (the latest session on file).
#
# KDE underlying edge validated (study 2026-06-04); option-structure backtest FAILED net of costs; levels are estimates.
# Paste into thinkorswim once each morning on a $SPX chart:
#   Studies > Edit studies... > Create > paste > OK. Re-paste daily (levels are dated).

declare upper;

def tol = 1.50;   # SPX-point touch tolerance

plot R1 = 7600.00;
R1.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
R1.SetDefaultColor(Color.RED);
R1.SetLineWeight(3);
Alert(high >= R1 - tol and low <= R1 + tol, "R1 KDE resistance @7600.00 (str 0.96) touch", Alert.BAR, Sound.Ring);

plot S1 = 7500.00;
S1.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
S1.SetDefaultColor(Color.GREEN);
S1.SetLineWeight(3);
Alert(high >= S1 - tol and low <= S1 + tol, "S1 KDE support @7500.00 (str 1.00) touch", Alert.BAR, Sound.Ring);

plot GFLIP = 7552.00;
GFLIP.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
GFLIP.SetDefaultColor(Color.YELLOW);
GFLIP.SetLineWeight(2);
Alert(high >= GFLIP - tol and low <= GFLIP + tol, "Gamma flip @7552.00 touch", Alert.BAR, Sound.Chimes);

plot CWALL = 7570.00;
CWALL.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
CWALL.SetDefaultColor(Color.CYAN);
CWALL.SetLineWeight(2);
Alert(high >= CWALL - tol and low <= CWALL + tol, "Call wall @7570.00 touch", Alert.BAR, Sound.Bell);

plot PWALL = 7550.00;
PWALL.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
PWALL.SetDefaultColor(Color.MAGENTA);
PWALL.SetLineWeight(2);
Alert(high >= PWALL - tol and low <= PWALL + tol, "Put wall @7550.00 touch", Alert.BAR, Sound.Bell);

plot MAXPAIN = 7555.00;
MAXPAIN.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
MAXPAIN.SetDefaultColor(Color.GRAY);
MAXPAIN.SetLineWeight(1);
Alert(high >= MAXPAIN - tol and low <= MAXPAIN + tol, "Max pain @7555.00 touch", Alert.BAR, Sound.NoSound);

AddLabel(yes, "SPX KDE/GEX levels 2026-06-04 (estimates — not a signal)", Color.WHITE);
