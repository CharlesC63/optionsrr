# Original ThinkScript sources (GROUND TRUTH — verbatim operator upload, 2026-06-03)

These are the ORIGINAL thinkorswim scripts the OptionsR→OptionsRR Python indicator
ports were derived from. **Read-only ground truth: never edit the script blocks.**
Uploaded by the operator via Cowork on 2026-06-03 for the indicator-verification
campaign (see `optionsr_logs/handoffs/PR-Indicator-Verification_Lead_prompt.md`).

12 scripts received. Mapping to the repo's 9 indicators / 73 sub-parts is Task 0
of the verification handoff (some originals were likely merged into single repo
modules; DISP is ORATS-based with no TOS original; `ema_fib_stack`'s original is
NOT obviously among these — flagged to the operator).

Known pre-flagged hazards for any faithful port (see handoff):
- **Swing Levels uses FORWARD references** (`[-lookForward]` = future bars) by
  design — a faithful port is a 100-bar look-ahead feature.
- **True Momentum / True Momentum Score / HiLo Elite use higher-timeframe closes**
  (`close(period = WEEK/MONTH/...)`) — in backtests, using a completed HTF bar's
  close on days inside that period is look-ahead.
- Several scripts are recursive state machines (`rec`, `CompoundValue`) and
  aggregation-dependent (the DAILY parameter branches are canonical for this repo).
- TOS built-ins requiring faithful semantics: `TTM_Squeeze().Histogram`,
  `StochasticFull` (EXPONENTIAL averaging + slowing), `TEMA`, `ATR`, `ADX`/`DMI`
  (Wilder), `ATRTrailingStop` (modified trail), Fisher-transform recursion.

---

## 1. Squeeze Ultra

```thinkscript
input enableAllAlerts = NO;
input ShowLabel = YES;
declare lower;
def currentPeriod = GetAggregationPeriod();
def nBB = 2.0;
def Length =  if currentPeriod < AggregationPeriod.DAY then 13 else 21;
def nK_High = 1.0;
def nK_Mid = 1.5;
def nK_Low = 2.0;
def price = close;
DefineGlobalColor ("Ideal Squeeze Arrow", Color.WHITE);
DefineGlobalColor("Squeeze Over Label",Color.CYAN);
DefineGlobalColor("No Squeeze Label", color.GRAY);
DefineGlobalColor("Ideal Squeeze Label", color.GREEN);
script Squeeze {
def aP = GetAggregationPeriod();
def nBB = 2.0;
def Length =  if aP < AggregationPeriod.DAY then 13 else 21;
def price1 = close;
def UpperBand = MovingAverage(AverageType.EXPONENTIAL, data = price1, length = length) + nBB * stdev(data = price1, length = length);
def shift = MovingAverage(AverageType.EXPONENTIAL, TrueRange(high, close, low), length);
def Upper_BandL = MovingAverage(AverageType.Simple, price1, length)+ shift*2.0;
def Upper_BandM = MovingAverage(AverageType.Simple, price1, length)+ shift*1.5;
def Upper_BandH = MovingAverage(AverageType.Simple, price1, length)+ shift*1.0;
def BolKelDeltaL = UpperBand-Upper_BandL;
def BolKelDeltaM = UpperBand-Upper_BandM;
def BolKelDeltaH = UpperBand-Upper_BandH;
plot result = if BolKelDeltaH <= 0 then 3 else if BolKelDeltaM <= 0 then 2 else if BolKelDeltaL <= 0 then 1 else 0;
}
def momentum = TTM_Squeeze(price = price, length = Length, nk = nK_Mid, nbb = nBB)."Histogram";
plot oscillator = momentum;
oscillator.DefineColor("Up", CreateColor(0, 255, 255));
oscillator.DefineColor("UpDecreasing", CreateColor(0, 0, 255));
oscillator.DefineColor("Down", CreateColor(255, 0, 0));
oscillator.DefineColor("DownDecreasing",  CreateColor(255, 255, 0));
oscillator.AssignValueColor(
if oscillator[1] < oscillator then if oscillator[0] >= 0 
then oscillator.Color("Up") 
else oscillator.Color("DownDecreasing")  
else if oscillator >= 0 
then oscillator.Color("UpDecreasing")  
else oscillator.Color("Down") );
oscillator.SetPaintingStrategy(PaintingStrategy.HISTOGRAM);
oscillator.SetLineWeight(5);
def squeezeType =  Squeeze();
plot squeeze = If(IsNaN(close), Double.NaN, 0);
squeeze.DefineColor("NoSqueeze", Color.GREEN);
squeeze.DefineColor("SqueezeLow", Color.BLACK);
squeeze.DefineColor("SqueezeMid", Color.RED);
squeeze.DefineColor("SqueezeHigh", Color.ORANGE);
squeeze.AssignValueColor(if squeezeType == 3 then squeeze.Color("SqueezeHigh") else if  squeezeType ==2 then squeeze.Color("SqueezeMid") else if  squeezeType ==1 then squeeze.Color("SqueezeLow") else squeeze.Color("noSqueeze"));
squeeze.SetPaintingStrategy(PaintingStrategy.POINTS);
squeeze.SetLineWeight(3);
def enteredHighSqueeze = squeezeType==3 and squeezeType[1] <>3; ;
def enteredMidSqueeze =  squeezeType==2 and squeezeType[1] <>2;
def enteredLowSqueeze =  squeezeType==1 and squeezeType[1] <>1;
def exitedHighSqueeze =  squeezeType<>3 and squeezeType[1] ==3;
def exitedMidSqueeze =  squeezeType<>2 and squeezeType[1] ==2;
def exitedLowSqueeze =  squeezeType==0 and squeezeType[1] ==1;
Alert(enteredHighSqueeze and enableAllAlerts, "Entered High Squeeze", Alert.BAR, Sound.NoSound);
Alert(enteredMidSqueeze and enableAllAlerts, "Entered Mid Squeeze", Alert.BAR, Sound.NoSound);
Alert(enteredLowSqueeze and enableAllAlerts, "Entered Low Squeeze", Alert.BAR, Sound.NoSound);
Alert(exitedHighSqueeze and enableAllAlerts, "High Squeeze Fired", Alert.BAR, Sound.NoSound);
Alert(exitedMidSqueeze and enableAllAlerts, "Mid Squeeze Fired", Alert.BAR, Sound.NoSound);
Alert(exitedLowSqueeze and enableAllAlerts, "Low Squeeze Fired", Alert.BAR, Sound.NoSound);
def EMA8 = ExpAverage(close, 8);
def EMA13 = ExpAverage(close, 13);
def EMA21 = ExpAverage(close, 21);
def isBullish = EMA8 > EMA13 and EMA13 > EMA21;
def isslopingUp = EMA13 > EMA13[1] and EMA21 > EMA21[1] ;
plot idealSqueeze = if isBullish and isslopingUp and squeezeType == 2 then 0 else Double.NaN;
idealSqueeze.SetDefaultColor(GlobalColor("Ideal Squeeze Arrow"));
idealSqueeze.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
idealSqueeze.HideBubble();
def isIdeal =  isBullish and isslopingUp and squeezeType == 2;
def isSqueezing = !isIdeal and squeezeType <> 0;
def isSqueezeOver =  squeezeType==0;
addLabel(ShowLabel, if isIdeal then "Ideal squeeze" else if isSqueezing then "No Ideal Squeeze" else if isSqueezeOver then "Squeeze over" else "No Squeeze",if isIdeal then GlobalColor("Ideal Squeeze Label") else if isSqueezeOver then GlobalColor("Squeeze Over Label") else GlobalColor("No Squeeze Label")  );
plot IdealSqueezeScan = isIdeal == 1;
IdealSqueezeScan.Hide();
```

## 2. Ready Aim Fire

```thinkscript
declare lower;
input ProLength =28;
input OverboughtOversold = 1.2;
input GenerateAlerts=No;
input AlertRequiresAim=Yes;
def CountChg;
rec SC;
def k1v = Max(-100, Min(100, (StochasticFull(KPeriod = 5, slowing_period = 3, averageType=averageType.EXPONENTIAL))) - 50) / 50.01;
def k2v = Max(-100, Min(100, (StochasticFull(KPeriod = 8, slowing_period = 5, averageType=averageType.EXPONENTIAL))) - 50) / 50.01;
def k3v = Max(-100, Min(100, (StochasticFull(KPeriod = 17, slowing_period = 5, averageType=averageType.EXPONENTIAL))) - 50) / 50.01;
def tavg =TEMA(close, ProLength);
def savg = GetValue(tavg, Floor(ProLength/2));
def matr = 0.5*ATR(10);
def savgstate = if low > savg + matr then 1 else if high < savg - matr then -1 else 0;
def hh=ADX(Floor(ProLength/2));
plot hhsig = if hh <= hh[1] or hh[1] > hh[2] then double.NaN else 0;
hhsig.AssignValueColor(if savgstate == 1 then Color.GREEN else if savgstate == -1 then Color.RED else Color.YELLOW);
hhsig.setpaintingstrategy(PaintingStrategy.SQUARES);
hhsig.setlineweight(5);
plot hhDown = if savgstate*hhsig == -1 then 0 else double.NaN;
plot zeroline = if isNaN(hhsig) then 0 else double.NaN;
zeroline.SetPaintingStrategy (PaintingStrategy.HORIZONTAL);
zeroline.SetLineWeight(2);
zeroLine.AssignValueColor (if savgstate ==1 then Color.GREEN else if savgstate == -1 then Color.RED else Color.YELLOW);
plot Overbought = OverboughtOversold ;
plot Oversold = -OverboughtOversold ;
if k2v > 0
Then {
    CountChg = if k1v <= k2v and k1v[1] > k2v[1] and k2v[1] > 0 then -1 else 0;
    SC = CompoundValue(1,  Min (0, SC[1]) + CountChg, 0);
}
else {
    CountChg = if k1v >= k2v and k1v[1] < k2v[1] and k2v[1] <= 0 then 1 else 0;
    SC = CompoundValue (1,  Max (0, SC[1]) + CountChg, 0);
}
DefineGlobalColor ("Ready Buy", CreateColor(0,120,0));
DefineGlobalColor ("Aim Buy", Color.GREEN);
DefineGlobalColor ("Ready Sell", CreateColor(120,0,0));
DefineGlobalColor ("Aim Sell", Color.RED);
AddVerticalLine (((k2v > 0 and k1v <= k2v and k1v[1] > k2v[1]) or (k2v < 0 and k1v >= k2v and k1v[1] < k2v[1])), 
if AbsValue(SC) > 1 then "AIM" else "READY",
if SC > 1 then 
    GlobalColor ("Aim Buy")
else if SC == 1 then
    GlobalColor ("Ready Buy")
else if SC < -1 then
    GlobalColor ("Aim Sell")
else GlobalColor ("Ready Sell"));
rec f3 = CompoundValue(1, if IsNaN(0.5 * (Log((1 + k3v) / (1 - k3v)) + f3[1])) then f3[1]
                             else 0.5 * (Log((1 + k3v) / (1 - k3v)) + f3[1]), 0);
plot Major = if IsNaN(close) then Double.NaN else f3;
plot MajorBuy = if (Sign (f3 - f3[1]) > Sign (f3[1] - f3[2])) and !IsNaN(close) then f3[1] else Double.NaN;
plot MajorSell = if (Sign (f3 - f3[1]) < Sign (f3[1] - f3[2]))  and !IsNaN(close) then f3[1] else Double.NaN;
def BuyCloudL = if sc>1 then OverboughtOversold else if sc == 1 then -OverboughtOversold else double.NaN;
def BuyCloudH = if sc>1 then -OverboughtOversold else if sc == 1 then OverboughtOversold else double.NaN;
AddCloud (BuyCloudL, BuyCloudH, GlobalColor ("Aim Buy"), GlobalColor ("Ready Buy"));
def SellCloudL = if sc<-1 then OverboughtOversold else if sc == -1 then -OverboughtOversold else double.NaN;
def SellCloudH = if sc<-1 then -OverboughtOversold else if sc == -1 then OverboughtOversold else double.NaN;
AddCloud (SellCloudL, SellCloudH, GlobalColor ("Aim Sell"), GlobalColor ("Ready Sell"));
Major.SetDefaultColor(Color.MAGENTA);
MajorBuy.SetDefaultColor(Color.MAGENTA);
MajorSell.SetDefaultColor(Color.MAGENTA);
MajorBuy.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
MajorSell.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
Major.SetLineWeight(2);
MajorBuy.SetLineWeight(5);
MajorSell.SetLineWeight(5);
Overbought.SetDefaultColor (Color.BLUE);
Oversold.SetDefaultColor (Color.BLUE);
Alert(GenerateAlerts and (AlertRequiresAim == No or sc>1) and MajorBuy<=0-OverboughtOversold, "Ready, Aim, Fire! Buy", Alert.BAR, Sound.RING);
Alert(GenerateAlerts and (AlertRequiresAim == No or sc<-1) and MajorSell>=OverboughtOversold, "Ready, Aim, Fire! Sell", Alert.BAR, Sound.RING);
```

## 3. Quant Pivots

```thinkscript
declare once_per_bar;
input analysisPeriod = AggregationPeriod.WEEK;
input averagingPeriod = 30;
input year_quarter_averagingPeriod = 10;
input H2L2_StandardDeviations = 1.0;
input showNextPeriodProjections = no;
input showStatistics = yes;
input showAllPeriods = yes;
input showErrors = yes;
def calculationPeriod = if analysisPeriod >= AggregationPeriod.QUARTER then year_quarter_averagingPeriod else averagingPeriod;
DefineGlobalColor("L1/L2 Support Levels", Color.GREEN);
DefineGlobalColor("H1/H2 Resistance Levels", Color.RED);
DefineGlobalColor("Period Open", Color.WHITE);
DefineGlobalColor("L1/L2 Statistics", Color.PINK);
DefineGlobalColor("H1/H2 Statistics", Color.GREEN);
DefineGlobalColor("Total Statistics", Color.CYAN);
def periodClose = close(period = analysisPeriod);
def periodCount = if periodClose != periodClose[1] then periodCount[1] + 1 else periodCount[1];
def currentPeriod = periodCount == highestAll(periodCount);
def up = 100 * (high(period = analysisPeriod)[1] - open(period = analysisPeriod)[1]) / close(period = analysisPeriod)[1];
def upSD = StDev(up, calculationPeriod) * H2L2_StandardDeviations;
def aveUp = Average(up, calculationPeriod);
def pO = open(period = analysisPeriod);
plot periodOpen =  if (!showAllPeriods and currentPeriod) or showAllPeriods then pO else Double.NaN;
periodOpen.AssignValueColor(GlobalColor("Period Open"));
periodOpen.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
periodOpen.HideBubble();
def uA = open(period = analysisPeriod) + (aveUp / 100) * open(period = analysisPeriod);
plot H1 =  if (!showAllPeriods and currentPeriod) or showAllPeriods then uA else Double.NaN;
H1.AssignValueColor(GlobalColor("H1/H2 Resistance Levels"));
H1.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
def uAP =  open(period = analysisPeriod) + ((aveUp + upSD) / 100) * open(period = analysisPeriod);
plot H2 =   if (!showAllPeriods and  currentPeriod) or showAllPeriods then uAP else Double.NaN;
H2.AssignValueColor(GlobalColor("H1/H2 Resistance Levels"));
H2.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
H2.SetLineWeight(2);
def down = 100 * AbsValue(open(period = analysisPeriod)[1] - low(period = analysisPeriod)[1]) / close(period = analysisPeriod)[1];
def downSD = StDev(down, calculationPeriod) * H2L2_StandardDeviations;
def aveDown = Average(down, calculationPeriod);
def DA = open(period = analysisPeriod) - (aveDown / 100) * open(period = analysisPeriod);
plot L1 =  if (!showAllPeriods and  currentPeriod) or showAllPeriods then DA else Double.NaN;
L1.AssignValueColor(GlobalColor("L1/L2 Support Levels"));
L1.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
def DAP = open(period = analysisPeriod) - ((aveDown + downSD) / 100) * open(period = analysisPeriod);
plot L2 =  if (!showAllPeriods and  currentPeriod) or showAllPeriods then DAP else Double.NaN;
L2.AssignValueColor(GlobalColor("L1/L2 Support Levels"));
L2.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
L2.SetLineWeight(2);
def closeOusideUpAvg = if periodClose > uA then 1 else 0;
def closeOutsideUpAvgPlus = if periodClose > uAP then 1 else 0;
def closeOusideDownAvg = if  periodClose < DA then 1 else 0;
def closeOutsideDownAvgPlus = if periodClose < DAP then 1 else 0;
def periodsOutsideUpAvg = if periodCount != periodCount[1] then periodsOutsideUpAvg[1] + closeOusideUpAvg[1] else periodsOutsideUpAvg[1];
def periodsOutsideUpAvgPlus = if periodCount != periodCount[1] then periodsOutsideUpAvgPlus[1] + closeOutsideUpAvgPlus[1] else periodsOutsideUpAvgPlus[1];
def periodsOutsideDownAvg = if periodCount != periodCount[1] then periodsOutsideDownAvg[1] + closeOusideDownAvg[1] else periodsOutsideDownAvg[1];
def periodsOutsideDownAvgPlus = if periodCount != periodCount[1] then periodsOutsideDownAvgPlus[1] + closeOutsideDownAvgPlus[1] else periodsOutsideDownAvgPlus[1];
def periodHigh = high(period = analysisPeriod);
def periodLow = low(period = analysisPeriod);
def touchOusideUpAvg = if periodHigh > uA then 1 else 0;
def touchOutsideUpAvgPlus = if periodHigh > uAP then 1 else 0;
def touchOusideDownAvg = if periodLow < DA then 1 else 0;
def touchOutsideDownAvgPlus = if periodLow < DAP then 1 else 0;
def periodsTouchOutsideUpAvg = if periodCount != periodCount[1] then periodsTouchOutsideUpAvg[1] + touchOusideUpAvg[1] else periodsTouchOutsideUpAvg[1];
def periodsTouchOutsideUpAvgPlus = if periodCount != periodCount[1] then periodsTouchOutsideUpAvgPlus[1] + touchOutsideUpAvgPlus[1] else periodsTouchOutsideUpAvgPlus[1];
def periodsTouchOutsideDownAvg = if periodCount != periodCount[1] then periodsTouchOutsideDownAvg[1] + touchOusideDownAvg[1] else periodsTouchOutsideDownAvg[1];
def periodsTouchOutsideDownAvgPlus = if periodCount != periodCount[1] then periodsTouchOutsideDownAvgPlus[1] + touchOutsideDownAvgPlus[1] else periodsTouchOutsideDownAvgPlus[1];
def chartError =  IsNaN(periodCount) or IsNaN(periodsTouchOutsideUpAvg);
def insufficientData = !chartError and periodCount < calculationPeriod;
AddLabel(showStatistics and !chartError,
 (if analysisPeriod == AggregationPeriod.YEAR then "Yearly" 
else 
if analysisPeriod == AggregationPeriod.QUARTER then "Quarterly" 
else
if analysisPeriod == AggregationPeriod.OPT_EXP then "OpExp" 
else
if analysisPeriod == AggregationPeriod.MONTH then "Monthly" 
else
if analysisPeriod == AggregationPeriod.WEEK then "Weekly" 
else
if analysisPeriod == AggregationPeriod.FOUR_DAYS then "4 Day" 
else
if analysisPeriod == AggregationPeriod.THREE_DAYS then "3 Day" 
else
if analysisPeriod == AggregationPeriod.TWO_DAYS then "2 Day" 
else
if analysisPeriod  == AggregationPeriod.DAY then "Daily" else "***Intraday***") +
 " Periods Analyzed: " + (periodCount), Color.GRAY);
AddLabel(showStatistics and !chartError, "Touch > H1: " + periodsTouchOutsideUpAvg + " : " + (Round(periodsTouchOutsideUpAvg * 100 / periodCount, 1) +  "%"), GlobalColor("H1/H2 Statistics"));
AddLabel(showStatistics and !chartError, "Close > H1: " + periodsOutsideUpAvg + " : " + Round(periodsOutsideUpAvg * 100 / periodCount, 1) + "%", GlobalColor("H1/H2 Statistics"));
AddLabel(showStatistics and !chartError, "Touch > H2: " + periodsTouchOutsideUpAvgPlus + " : "  + Round(periodsTouchOutsideUpAvgPlus * 100 / periodCount, 1) +  "%", GlobalColor("H1/H2 Statistics"));
AddLabel(showStatistics and !chartError, "Close > H2: " + periodsOutsideUpAvgPlus + " : " + Round(periodsOutsideUpAvgPlus * 100 / periodCount, 1) +  "%", GlobalColor("H1/H2 Statistics"));
AddLabel(showStatistics and !chartError, "Touch < L1: " + periodsTouchOutsideDownAvg + " : " + (Round(periodsTouchOutsideDownAvg * 100 / periodCount, 1) +  "%"), GlobalColor("L1/L2 Statistics"));
AddLabel(showStatistics and !chartError, "Close < L1: " + periodsOutsideDownAvg + " : " + Round(periodsOutsideDownAvg * 100 / periodCount, 1) + "%", GlobalColor("L1/L2 Statistics"));
AddLabel(showStatistics and !chartError, "Touch < L2: " + periodsTouchOutsideDownAvgPlus + " : "  + Round(periodsTouchOutsideDownAvgPlus * 100 / periodCount, 1) +  "%", GlobalColor("L1/L2 Statistics"));
AddLabel(showStatistics and !chartError, "Close < L2: " + periodsOutsideDownAvgPlus + " : " + Round(periodsOutsideDownAvgPlus * 100 / periodCount, 1) +  "%", GlobalColor("L1/L2 Statistics"));
def closeInsideAvg = periodCount - periodsOutsideUpAvg - periodsOutsideDownAvg;
def closeInsideAvgPlus = periodCount - periodsOutsideUpAvgPlus - periodsOutsideDownAvgPlus;
AddLabel(showStatistics and !chartError, "Total Closes Inside H1/L1: " + closeInsideAvg + " : " + Round(closeInsideAvg * 100 / periodCount, 1) +  "%", GlobalColor("Total Statistics"));
AddLabel(showStatistics and !chartError, "Total Closes Inside H2/L2: " + closeInsideAvgPlus + " : " + Round(closeInsideAvgPlus * 100 / periodCount, 1) +  "%", GlobalColor("Total Statistics"));
AddLabel(insufficientData and showErrors, "Only " + periodCount + " of " + calculationPeriod + " periods available.", Color.WHITE);
AddLabel(chartError and showErrors, "*** Calculation Error - Levels Based on Information Available. ***", Color.RED);
AddLabel(chartError and showErrors, "Reducing averaging period may help. Avoid Max Available time frames", Color.YELLOW);
Alert(close > H1, "H1 Alert", Alert.BAR, Sound.NoSound);
Alert(close > H2, "H2 Alert", Alert.BAR, Sound.NoSound);
Alert(close < L1, "L1 Alert", Alert.BAR, Sound.NoSound);
Alert(close < L2, "L2 Alert", Alert.BAR, Sound.NoSound);
plot ScanH2 = if close > H2 then 1 else 0;
ScanH2.Hide();
plot ScanH1 = if close > H1 then 1 else 0;
ScanH1.Hide();
plot ScanL2 = if close < L2 then 1 else 0;
ScanL2.Hide();
plot ScanL1 = if close < L1 then 1 else 0;
ScanL1.Hide();
plot closeOutsideH2L2Marker = if close > H2 then high else if close < L2 then low else Double.NaN;
closeOutsideH2L2Marker.SetStyle(Curve.POINTS);
closeOutsideH2L2Marker.SetLineWeight(5);
closeOutsideH2L2Marker.SetDefaultColor(Color.ORANGE);
closeOutsideH2L2Marker.Hide();
def upProjection = 100 * (high(period = analysisPeriod) - open(period = analysisPeriod)) / close(period = analysisPeriod);
def upSDProjection = StDev(upProjection, calculationPeriod) * H2L2_StandardDeviations;
def upSDProjectionExt =  if isNan(close) then upSDProjectionExt[1] else upSDProjection;
def aveUpProjection = Average(upProjection, calculationPeriod);
def aveUpProjectionExt = if isNan(close) then aveUpProjectionExt[1] else aveUpProjection;
def downProjection = 100 * AbsValue(open(period = analysisPeriod) - low(period = analysisPeriod)) / close(period = analysisPeriod);
def downSDProjection = StDev(downProjection, calculationPeriod) * H2L2_StandardDeviations;
def downSDProjectionExt =  if isNan(close) then downSDProjectionExt[1] else downSDProjection;
def aveDownProjection = Average(downProjection, calculationPeriod);
def aveDownProjectionExt = if isNan(close) then aveDownProjectionExt[1] else aveDownProjection;
plot projectionOpen = if isNan(close[-1])  and isNan(currentPeriod) and showNextPeriodProjections then close(period = analysisPeriod)[1] else double.nan;
projectionOpen.AssignValueColor(GlobalColor("Period Open"));
projectionOpen.SetPaintingStrategy(PaintingStrategy.DASHES);
projectionOpen.HideBubble();
plot H1Projection =  if isNan(close[-1])  and isNan(currentPeriod)  and showNextPeriodProjections then projectionOpen+(aveUpProjectionExt / 100) *projectionOpen else Double.NaN;
H1Projection.AssignValueColor(GlobalColor("H1/H2 Resistance Levels"));
H1Projection.SetPaintingStrategy(PaintingStrategy.DASHES);
plot H2Projection =   if isNan(close[-1])  and isNan(currentPeriod)  and showNextPeriodProjections then projectionOpen + ((aveUpProjectionExt + upSDProjectionExt) / 100) *projectionOpen  else Double.NaN;
H2Projection.AssignValueColor(GlobalColor("H1/H2 Resistance Levels"));
H2Projection.SetPaintingStrategy(PaintingStrategy.DASHES);
H2Projection.SetLineWeight(2);
plot L1Projection =  if isNan(close[-1])  and isNan(currentPeriod)  and showNextPeriodProjections then projectionOpen-(aveDownProjectionExt / 100) *projectionOpen else Double.NaN;
L1Projection.AssignValueColor(GlobalColor("L1/L2 Support Levels"));
L1Projection.SetPaintingStrategy(PaintingStrategy.DASHES);
plot L2Projection =   if isNan(close[-1])  and isNan(currentPeriod)  and showNextPeriodProjections then projectionOpen - ((aveDownProjectionExt + downSDProjectionExt) / 100) *projectionOpen  else Double.NaN;
L2Projection.AssignValueColor(GlobalColor("L1/L2 Support Levels"));
L2Projection.SetPaintingStrategy(PaintingStrategy.DASHES);
L2Projection.SetLineWeight(2);
```

## 4. Momentum Continuation

```thinkscript
declare upper;
DefineGlobalColor("Momentum Continuation Up", Color.CYAN);
DefineGlobalColor("No Signal", Color.GRAY);
DefineGlobalColor("Momentum Continuation Down", Color.ORANGE);
input displayMode = {candles, arrows, default both};
input colorNoSignalCandles = yes;
input useVolume = yes;
input signalWindow = 5;
def sDev = StDev(data = close, length = 20);
def ML = MovingAverage(AverageType.SIMPLE,close, 20);
def LowerBand = ML + -2.0 * sDev;
def UpperBand = ML + 2.0 * sDev;
def PH = if high >= UpperBand then 1 else PH[1] + 1;
def PL = if low <= LowerBand then 1 else PL[1] + 1;
def VA = Average(volume, 50);
def Value = MovingAverage(AverageType.EXPONENTIAL, close, 12) - MovingAverage(AverageType.EXPONENTIAL, close, 26);
def Avg = MovingAverage(AverageType.EXPONENTIAL, Value, 9);
def Diff = Value - Avg;
def buy = PH <= signalWindow and (if useVolume then volume > VA else yes) and Diff >= 0;
def sell = PL <= signalWindow and (if useVolume then volume > VA else yes) and Diff <= 0;
plot buySignal = if displayMode != displayMode.candles then buy else Double.NaN;
buySignal.SetPaintingStrategy(PaintingStrategy.BOOLEAN_ARROW_UP);
buySignal.SetDefaultColor(GlobalColor("Momentum Continuation Up"));
buySignal.SetLineWeight(3);
plot sellSignal = if displayMode != displayMode.candles then sell else Double.NaN;
sellSignal.SetPaintingStrategy(PaintingStrategy.BOOLEAN_ARROW_DOWN);
sellSignal.SetDefaultColor(GlobalColor("Momentum Continuation Down"));
sellSignal.SetLineWeight(3);
assignPriceColor(if displayMode != displayMode.arrows then if buy then GlobalColor("Momentum Continuation Up") else if sell then GlobalColor("Momentum Continuation Down") else if colorNoSignalCandles then GlobalColor("No Signal") else color.current else color.current);
plot SellScan = sell;
SellScan.hide();
plot BuyScan = buy;
BuyScan.hide();
```

## 5. Momentum Reversal

```thinkscript
input signalWindow = 5;
def sDev = stdev(close, 20);
def MidLine = MovingAverage(AverageType.Simple, close, 20);
def LowerBand = MidLine + -2.0 * sDev;
def UpperBand = MidLine + 2.0 * sDev;
def PH = if high >= UpperBand then 1 else PH[1] + 1;
def PL= if low <= LowerBand then 1 else PL[1] + 1;
def lowBar = low == Lowest(low, 21);
def HOLB = if lowBar then high else HOLB[1];
def closedAboveHOLB = if lowBar then 0 else if close > HOLB then closedAboveHOLB[1]+1 else closedAboveHOLB[1];
def buy = closedAboveHOLB == 1 and closedAboveHOLB[1] == 0;
def highBar = high == Highest(high, 21);
def LOHB = if highBar then low else LOHB[1];
def closedBelowLOHB = if highBar then 0 else if close < LOHB then closedBelowLOHB[1]+1 else closedBelowLOHB[1];
def sell = closedBelowLOHB == 1 and closedBelowLOHB[1] == 0;
plot ReversalBuySignal = buy and PL <= signalWindow;
ReversalBuySignal.SetPaintingStrategy(PaintingStrategy.BOOLEAN_ARROW_UP);
ReversalBuySignal.setDefaultColor(color.green);
ReversalBuySignal.setLineWeight(5);
plot ReversalSellSignal = sell and PH <= signalWindow;
ReversalSellSignal.SetPaintingStrategy(PaintingStrategy.BOOLEAN_ARROW_DOWN);
ReversalSellSignal.setDefaultColor(color.red);
ReversalSellSignal.setLineWeight(5);
plot SellScan = sell and PH <= signalWindow;
sellScan.hide();
plot BuyScan = buy and PL <= signalWindow;
buyScan.hide();
```

## 6. 10x Bar

```thinkscript
DefineGlobalColor("Long", Color.GREEN);
DefineGlobalColor("Short", Color.RED);
DefineGlobalColor("Neutral", Color.YELLOW);
input DMIlength = 14;
input ADXThreshold = 20;
def ADX = DMI(length = DMIlength)."ADX";
def DIm = DMI(length = DMIlength)."DI-";
def DIp = DMI(length = DMIlength)."DI+";
def long = DIp > DIm and ADX > ADXThreshold;
def short = DIm > DIp and ADX > ADXThreshold;
AssignPriceColor(if long then GlobalColor("Long") else if short then GlobalColor("Short") else GlobalColor("Neutral"));
input volumeAveragingLength = 20;
input volumePercentThreshold = 50;
input showVolumeStrengthOnYellow = No;
def aVol = Average(volume, volumeAveragingLength);
def pVol = 100 * ((volume - aVol[1]) /aVol[1]);
def pDot = pVol >= volumePercentThreshold;
plot volumeStrength = if pDot and (long or short or showVolumeStrengthOnYellow) then hl2 else Double.NaN;
volumeStrength.SetPaintingStrategy(PaintingStrategy.POINTS);
volumeStrength.SetLineWeight(5);
volumeStrength.SetDefaultColor(color.cyan);
volumeStrength.hideBubble();
input enableAlerts = NO;
alert(enableAlerts and long and !long[1], "10x Green Alert", alert.bar, sound.ring);
alert(enableAlerts and short and !short[1], "10x Red Alert", alert.bar, sound.ring);
alert(enableAlerts and pDot and (long or short or showVolumeStrengthOnYellow), "10x Volume Strength Alert", alert.bar, sound.ring);
plot scan = if long then 1 else if short then -1 else 0;
scan.hide();
#hint: <b>Simpler Trading 10x</b>\n\n Revision 09/11/17: \n1) Volume Strength calculation refined.
```

## 7. HOLB LOHB V2

```thinkscript
input lookback = 21;
input showPriceChannel = YES;
def lowBar = low == Lowest(low, lookback);
def HOLB = if lowBar then high else HOLB[1];
def closedAboveHOLB = if lowBar then 0 else if close > HOLB then closedAboveHOLB[1]+1 else closedAboveHOLB[1];
plot buy = closedAboveHOLB == 1 and closedAboveHOLB[1] == 0;
buy.SetPaintingStrategy(PaintingStrategy.BOOLEAN_ARROW_UP);
buy.setDefaultColor(color.green);
buy.setLineWeight(5);
def highBar = high == Highest(high, lookback);
def LOHB = if highBar then low else LOHB[1];
def closedBelowLOHB = if highBar then 0 else if close < LOHB then closedBelowLOHB[1]+1 else closedBelowLOHB[1];
plot sell = closedBelowLOHB == 1 and closedBelowLOHB[1] == 0;
sell.SetPaintingStrategy(PaintingStrategy.BOOLEAN_ARROW_DOWN);
sell.setDefaultColor(color.RED);
sell.setLineWeight(5);
plot channelHigh = if showPriceChannel then highest(high, lookback) else double.nan;
plot channelLow = if showPriceChannel then lowest(low, lookback) else double.nan;
plot channelMid = if showPriceChannel then expAverage(close, lookback) else double.nan;
channelHigh.setDefaultColor(color.dark_green);
channelLow.setDefaultColor(color.violet);
channelMid.setDefaultColor(color.white);
alert(sell, "Close below low of high bar", alert.bar, sound.bell);
alert(buy, "Close above high of low bar", alert.bar, sound.bell);
```

## 8. Sam Cloud

```thinkscript
input FastType = AverageType.EXPONENTIAL;
input FastLength = 20;
input SlowType = AverageType.SIMPLE;
input SlowLength = 50;
def FastMA = MovingAverage(FastType, close, FastLength);
def SlowMA = MovingAverage(SlowType, close, SlowLength);
AddCloud(FastMA, SlowMA, CreateColor(0,191,0), Color.RED);
```

## 9. True Momentum

```thinkscript
declare lower;
plot _name = Double.NaN;
_name.SetDefaultColor(Color.WHITE);
_name.HideTitle();
_name.HideBubble();
# ─── Data Inputs ────────────────────────────────
def bn = BarNumber();
def preset = GetAggregationPeriod();
def higherTimeFrame;
def L1;
def L2;
if preset >= AggregationPeriod.QUARTER {
    higherTimeFrame = AggregationPeriod.QUARTER;
    L1 = 20;
    L2 = 30;
} else if preset >= AggregationPeriod.MONTH {
    higherTimeFrame = AggregationPeriod.QUARTER;
    L1 = 20;
    L2 = 23;
} else if preset >= AggregationPeriod.WEEK {
    higherTimeFrame = AggregationPeriod.MONTH;
    L1 = 15;
    L2 = 18;
} else if preset >= AggregationPeriod.THREE_DAYS {
    higherTimeFrame = AggregationPeriod.WEEK;
    L1 = 30;
    L2 = 100;
} else if preset >= AggregationPeriod.TWO_DAYS {
    higherTimeFrame = AggregationPeriod.WEEK;
    L1 = 30;
    L2 = 80;
} else if preset >= AggregationPeriod.DAY {
    higherTimeFrame = AggregationPeriod.WEEK;
    L1 = 21;
    L2 = 21;
} else if preset >= AggregationPeriod.FOUR_HOURS {
    higherTimeFrame = AggregationPeriod.THREE_DAYS;  
    L1 = 30;
    L2 = 35;
} else if preset >= AggregationPeriod.TWO_HOURS {
    higherTimeFrame = AggregationPeriod.THREE_DAYS;
    L1 = 30;
    L2 = 30;
} else if preset >= AggregationPeriod.HOUR {
    higherTimeFrame = AggregationPeriod.DAY;
    L1 = 30;
    L2 = 21;
} else if preset >= AggregationPeriod.THIRTY_MIN {
    higherTimeFrame = AggregationPeriod.FOUR_HOURS;
    L1 = 33;
    L2 = 40;
} else if preset >= AggregationPeriod.FIFTEEN_MIN {
    higherTimeFrame = AggregationPeriod.HOUR;
    L1 = 30;
    L2 = 30;
} else if preset >= AggregationPeriod.TEN_MIN {
    higherTimeFrame = AggregationPeriod.HOUR;
    L1 = 30;
    L2 = 30;
} else if preset >= AggregationPeriod.FIVE_MIN {
    higherTimeFrame = AggregationPeriod.THIRTY_MIN;
    L1 = 50;
    L2 = 50;
} else if preset >= AggregationPeriod.THREE_MIN {
    higherTimeFrame = AggregationPeriod.FIFTEEN_MIN;
    L1 = 50;
    L2 = 25;
} else if preset >= AggregationPeriod.TWO_MIN {
    higherTimeFrame = AggregationPeriod.TEN_MIN;
    L1 = 50;
    L2 = 30;
} else if preset >= AggregationPeriod.MIN {
    higherTimeFrame = AggregationPeriod.TEN_MIN;
    L1 = 50;
    L2 = 30;
} else {
    higherTimeFrame = AggregationPeriod.DAY;
    L1 = 50;
    L2 = 30;
}
def higherClose = close(period = higherTimeFrame);
def A1 = ExpAverage(higherClose - higherClose[1], L1);
def A2 = ExpAverage(AbsValue(higherClose - higherClose[1]), L1);
def A3 = if A2 > 0 then A1 / A2 else 0;
plot TrueMomentum = 50 * (A3 + 1);
TrueMomentum.SetLineWeight(5);
TrueMomentum.SetDefaultColor(CreateColor(0, 191, 0));
plot EMA = ExpAverage(TrueMomentum, L2);
EMA.SetLineWeight(5);
EMA.SetDefaultColor(Color.RED);
def crossUp = TrueMomentum crosses above EMA;
def crossDown = TrueMomentum crosses below EMA;
def strongBull = crossUp and (TrueMomentum - EMA) >= 9;
def strongBear = crossDown and (EMA - TrueMomentum) >= 9;
def confirmedBull = crossUp[1] and TrueMomentum > EMA;
def confirmedBear = crossDown[1] and TrueMomentum < EMA;
def finalBullSignal = strongBull or confirmedBull;
def finalBearSignal = strongBear or confirmedBear;
def startBar = Max(L1, L2) + 25;
def trendDirection = CompoundValue(1,
    if bn < startBar then 0
    else if finalBullSignal then 1
    else if finalBearSignal then -1
    else if trendDirection[1] != 0 then trendDirection[1]
    else if TrueMomentum > EMA then 1 else -1,
    0);
def newBullSignal = finalBullSignal and trendDirection[1] != 1 and bn >= startBar;
def newBearSignal = finalBearSignal and trendDirection[1] != -1 and bn >= startBar;
plot UpArrow = if newBullSignal then EMA else Double.NaN;
plot DownArrow = if newBearSignal then EMA else Double.NaN;
UpArrow.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
UpArrow.SetDefaultColor(Color.WHITE);
UpArrow.SetLineWeight(5);
UpArrow.HideBubble();
UpArrow.HideTitle();
DownArrow.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
DownArrow.SetDefaultColor(Color.WHITE);
DownArrow.SetLineWeight(5);
DownArrow.HideBubble();
DownArrow.HideTitle();
# ─── TrueMomentum + EMA Lines & Colors ──────────────────────────────────────────────────────────
TrueMomentum.AssignValueColor(if trendDirection == 1 or (trendDirection == 0 and TrueMomentum > EMA) then CreateColor(0, 191, 0) else Color.RED);
EMA.AssignValueColor(if trendDirection == 1 or (trendDirection == 0 and TrueMomentum > EMA) then CreateColor(0, 191, 0) else Color.RED);
# ─── Reference Lines ──────────────────────────────────────────────────────────
plot OverSold = 30;
plot OverBought = 70;
plot MidLine = 50;
OverSold.SetDefaultColor(Color.WHITE);
OverBought.SetDefaultColor(Color.WHITE);
MidLine.SetDefaultColor(Color.WHITE);
OverSold.SetLineWeight(5);
OverBought.SetLineWeight(5);
MidLine.SetLineWeight(5);
OverBought.HideBubble();
OverSold.HideBubble();
MidLine.HideBubble();
OverBought.HideTitle();
OverSold.HideTitle();
MidLine.HideTitle();
# ─── Momo Spreads ───────────────────────────────────────────────────────────
def OscHigh = TrueMomentum >= 69;
def EmaHigh = EMA >= 69;
def OscLow = TrueMomentum <= 31;
def EmaLow = EMA <= 31;
def BullDouble = OscHigh and EmaHigh and (TrueMomentum > EMA);
def BullEmaOnly = !OscHigh and EmaHigh;
def BullOscOnly = OscHigh and !EmaHigh;
def BearDouble = OscLow and EmaLow and (TrueMomentum < EMA);
def BearEmaOnly = !OscLow and EmaLow;
def BearOscOnly = OscLow and !EmaLow;
def PositiveSpreadOverride1 = TrueMomentum >= 65 and EMA >= 65 and (TrueMomentum - EMA) >= 0.1;
def NegativeSpreadOverride1 = TrueMomentum <= 35 and EMA <= 35 and (TrueMomentum - EMA) <= -0.1;
def PositiveSpreadOverride2 = TrueMomentum >= 60 and EMA >= 60 and (TrueMomentum - EMA) >= 0.8;
def NegativeSpreadOverride2 = TrueMomentum <= 40 and EMA <= 40 and (TrueMomentum - EMA) <= -0.8;
def BullTrend = TrueMomentum >= 55 and EMA >= 55 and (TrueMomentum - EMA) >= 3;
def BullTrend2 = TrueMomentum >= 51 and EMA >= 51 and (TrueMomentum - EMA) >= 3.5;
def BearTrend = TrueMomentum <= 50 and EMA <= 49.9 and (TrueMomentum - EMA) <= -1.5;
def BearTrend2 = TrueMomentum <= 45 and EMA <= 45 and (TrueMomentum - EMA) <= -1;
def BullishOverride = (TrueMomentum - EMA) >= 10;
def BearishOverride = (TrueMomentum - EMA) <= -10;
def TrendActive = PositiveSpreadOverride1 or PositiveSpreadOverride2 or NegativeSpreadOverride1 or NegativeSpreadOverride2 or BullishOverride or BearishOverride or BullTrend or BullTrend2 or BearTrend or BearTrend2 or BullDouble or BearDouble;
# ─── Caution Label ───────────────────────────────────────────────
AddLabel(BullEmaOnly or BearEmaOnly, "Caution", if BullEmaOnly then Color.RED else if BearEmaOnly then CreateColor(0, 191, 0) else Color.GRAY);
# ─── Momo Label ────────────────────────────────
AddLabel(yes, if TrendActive then
            if BullDouble or BearDouble then "Momo **"
            else if (BullOscOnly or BearOscOnly) or
                (BullishOverride and TrueMomentum >= 69) or
                (BearishOverride and TrueMomentum <= 31) then "Momo *"
            else if BullishOverride or BearishOverride then "Momo"
            else "Momo"
            else "Neutral",
            if PositiveSpreadOverride1 or PositiveSpreadOverride2 or BullishOverride or BullTrend or BullTrend2 or BullDouble
                 then CreateColor(0, 191, 0)
                else if NegativeSpreadOverride1 or NegativeSpreadOverride2 or BearishOverride or BearTrend or  
                 BearTrend2 or BearDouble then Color.RED                        
                    else Color.GRAY);
# ─── ATR Label ────────────────────────────────
def atrTrail = ATRTrailingStop("atr period" = 10, "atr factor" = 3.1, "average type" = "EXPONENTIAL", "trail type" = "modified");
def atrUp = close > atrTrail;
def atrDown = close < atrTrail;
AddLabel(yes, "ATR", if atrUp then CreateColor(0, 191, 0) else if atrDown then Color.RED else Color.GRAY);
# ─── Momentum Divergence ──────────────────────────────────────────────────────
def pivotStrength = 5;
def minBarsBetween = 10;
def maxBarsBetween = 100;
def oscDiffThreshold = 0.5;
def labelVisibleBars = 20;
def pivotLow  = Lowest(low[pivotStrength],  2 * pivotStrength + 1);
def pivotHigh = Highest(high[pivotStrength], 2 * pivotStrength + 1);
def isLow  = low[pivotStrength]  == pivotLow;
def isHigh = high[pivotStrength] == pivotHigh;
def lastLowBN = CompoundValue(1, if isLow then bn - pivotStrength else lastLowBN[1], 0);
def prevLowBN = CompoundValue(1, if isLow then lastLowBN[1] else prevLowBN[1], 0);
def lastLowPrice = CompoundValue(1, if isLow then low[pivotStrength] else lastLowPrice[1], low);
def prevLowPrice = CompoundValue(1, if isLow then lastLowPrice[1] else prevLowPrice[1], low);
def lastLowOsc = CompoundValue(1, if isLow then TrueMomentum[pivotStrength] else lastLowOsc[1], TrueMomentum);
def prevLowOsc = CompoundValue(1, if isLow then lastLowOsc[1] else prevLowOsc[1], TrueMomentum);
def lastHighBN = CompoundValue(1, if isHigh then bn - pivotStrength else lastHighBN[1], 0);
def prevHighBN = CompoundValue(1, if isHigh then lastHighBN[1] else prevHighBN[1], 0);
def lastHighPrice = CompoundValue(1, if isHigh then high[pivotStrength] else lastHighPrice[1], high);
def prevHighPrice = CompoundValue(1, if isHigh then lastHighPrice[1] else prevHighPrice[1], high);
def lastHighOsc = CompoundValue(1, if isHigh then TrueMomentum[pivotStrength] else lastHighOsc[1], TrueMomentum);
def prevHighOsc = CompoundValue(1, if isHigh then lastHighOsc[1] else prevHighOsc[1], TrueMomentum);
def barsBetweenLows  = if prevLowBN  > 0 and lastLowBN  > 0 then lastLowBN  - prevLowBN  else Double.NaN;
def barsBetweenHighs = if prevHighBN > 0 and lastHighBN > 0 then lastHighBN - prevHighBN else Double.NaN;
def bullDiv =
    prevLowBN > 0 and lastLowBN > 0 and
    barsBetweenLows >= minBarsBetween and barsBetweenLows <= maxBarsBetween and
    lastLowPrice < prevLowPrice and
    lastLowOsc > prevLowOsc and
    (lastLowOsc - prevLowOsc) >= oscDiffThreshold and
    bn == lastLowBN + pivotStrength;
def bearDiv =
    prevHighBN > 0 and lastHighBN > 0 and
    barsBetweenHighs >= minBarsBetween and barsBetweenHighs <= maxBarsBetween and
    lastHighPrice > prevHighPrice and
    lastHighOsc < prevHighOsc and
    (lastHighOsc - prevHighOsc) <= -oscDiffThreshold and
    bn == lastHighBN + pivotStrength;
def divRefLowPrice  = CompoundValue(1, if bullDiv then lastLowPrice  else divRefLowPrice[1],  Double.NaN);
def divRefLowOsc    = CompoundValue(1, if bullDiv then prevLowOsc    else divRefLowOsc[1],    Double.NaN);
def divRefHighPrice = CompoundValue(1, if bearDiv then lastHighPrice else divRefHighPrice[1], Double.NaN);
def divRefHighOsc   = CompoundValue(1, if bearDiv then prevHighOsc   else divRefHighOsc[1],   Double.NaN);
def divMachine = CompoundValue(1,
    if bullDiv then 100
    else if bearDiv then -100
    else if divMachine[1] > 0 then (
        if low < divRefLowPrice or TrueMomentum < divRefLowOsc then 0
        else if divMachine[1] - 100 + 1 >= labelVisibleBars then 0
        else divMachine[1] + 1)
    else if divMachine[1] < 0 then (
        if high > divRefHighPrice or TrueMomentum > divRefHighOsc then 0
        else if (-divMachine[1]) - 100 + 1 >= labelVisibleBars then 0
        else divMachine[1] - 1)
    else 0,
    0);
AddLabel(divMachine > 0, "Pos Div", Color.GRAY);
AddLabel(divMachine < 0, "Neg Div", Color.GRAY);
# ─── Trap Inputs ─────────────────────────────────────────────────────
def isDailyOrHigher = GetAggregationPeriod() >= AggregationPeriod.DAY;
def lookback = if isDailyOrHigher then 21 else 34;
def maxTrapAge = if isDailyOrHigher then 8 else 10;
def minConfirm = if isDailyOrHigher then 3 else 5;
def labelBars = if isDailyOrHigher then 5 else 8;
def bufferTicks = if isDailyOrHigher then 1 else 3;
def tickBuf = TickSize() * bufferTicks;
def swingHigh = Highest(high[1], lookback);
def swingLow = Lowest(low[1], lookback);
def newHigh = high > swingHigh[1] and high[1] <= swingHigh[1];
def newLow = low < swingLow[1] and low[1] >= swingLow[1];
# ─── Bull Trap ──────────────────────────────────────────────────────
def bullLevel = CompoundValue(1, if newHigh then high else bullLevel[1], Double.NaN);
def bullBN = CompoundValue(1, if newHigh then bn else bullBN[1], 0);
def bullAge = if newHigh then 0 else if bullBN > 0 then bn - bullBN else Double.NaN;
def bullInvalid = CompoundValue(1, if newHigh then 0 else if !IsNaN(bullLevel) and close > bullLevel + tickBuf then 1 else bullInvalid[1], 0);
def bullTrapTrigger = !IsNaN(bullLevel) and bullAge >= minConfirm and bullAge <= maxTrapAge and close < bullLevel and bullInvalid[1] == 0;
# ─── Bear Trap ──────────────────────────────────────────────────────
def bearLevel = CompoundValue(1, if newLow then low else bearLevel[1], Double.NaN);
def bearBN = CompoundValue(1, if newLow then bn else bearBN[1], 0);
def bearAge = if newLow then 0 else if bearBN > 0 then bn - bearBN else Double.NaN;
def bearInvalid = CompoundValue(1, if newLow then 0 else if !IsNaN(bearLevel) and close < bearLevel - tickBuf then 1 else bearInvalid[1], 0);
def bearTrapTrigger = !IsNaN(bearLevel) and bearAge >= minConfirm and bearAge <= maxTrapAge and close > bearLevel and bearInvalid[1] == 0;
def activeDir = CompoundValue(1,
    if bn == 1 then 0
    else if bullTrapTrigger then 1
    else if bearTrapTrigger then -1
    else activeDir[1],
    0);
def clearanceLevel = CompoundValue(1,
    if bullTrapTrigger then bullLevel
    else if bearTrapTrigger then bearLevel
    else if activeDir != activeDir[1] then Double.NaN
    else clearanceLevel[1],
    Double.NaN);
def trapStartBN = CompoundValue(1,
    if bullTrapTrigger or bearTrapTrigger then bn
    else if activeDir != activeDir[1] then Double.NaN
    else trapStartBN[1],
    Double.NaN);
def trapAge = if !IsNaN(trapStartBN) then bn - trapStartBN else Double.NaN;
def labelCountdown = CompoundValue(1,
    if bullTrapTrigger or bearTrapTrigger then labelBars
    else if labelCountdown[1] > 0 then labelCountdown[1] - 1
    else 0,
    0);
def cleared =
    (activeDir == 1  and !IsNaN(clearanceLevel) and close > clearanceLevel) or
    (activeDir == -1 and !IsNaN(clearanceLevel) and close < clearanceLevel);
def finalActive = CompoundValue(1,
    if activeDir == 0 or labelCountdown == 0 then 0
    else if cleared then 0
    else activeDir,
    0);
AddLabel(finalActive == 1 and labelCountdown > 0, "Bull Trap", Color.GRAY);
AddLabel(finalActive == -1 and labelCountdown > 0, "Bear Trap", Color.GRAY);
# ─── Extreme Label ─────────────────────────────────────────────────────────
def isBullExtreme = TrueMomentum > 69;
def isBearExtreme = TrueMomentum < 31;
def bothBullExtreme = isBullExtreme and EMA > 69;
def bothBearExtreme = isBearExtreme and EMA < 31;
AddLabel(bothBullExtreme, "Extreme", CreateColor(0, 115, 255));
AddLabel(bothBearExtreme, "Extreme", CreateColor(0, 115, 255));
```

## 10. Swing Levels

```thinkscript
input lookForward = 100;
input lookBackward = 100;
def fLow = Lowest(low, lookForward)[-lookForward];
def bLow = Lowest(low, lookBackward)[1];
def sLow = if low < fLow and low <= bLow then 1 else 0;
def fHigh = Highest(high, lookForward)[-lookForward];
def bHigh= Highest(high, lookBackward)[1];
def sHigh = if high > fHigh and high >= bHigh then 1 else 0;
def priorSL = if IsNaN(close[-lookForward]) then priorSL[1] else if sLow then low else priorSL[1];
def priorSH = if IsNaN(close[-lookForward]) then priorSH[1] else if sHigh then high else priorSH[1];
plot swingHigh = if !IsNaN(close) then priorSH else double.nan;
plot swingLow = if !IsNaN(close) then priorSL else double.nan;
swingHigh.SetDefaultColor(color.white);
swingHigh.SetPaintingStrategy(paintingStrategy.HORIZONTAL);
swingHigh.setLineWeight(5);
swingLow.SetDefaultColor(color.white);
swingLow.SetPaintingStrategy(paintingStrategy.HORIZONTAL);
swingLow.setLineWeight(5);
```

## 11. True Momentum Score

```thinkscript
declare upper;
################# TREND LOGIC
def EMA10 = ExpAverage(close,10);
def EMA20 = ExpAverage(close,20);
def SMA50 = Average(close,50);
def SMA200 = Average(close,200);
def hasEnoughBarsFor200 = !IsNaN(SMA200);
def bull1 = EMA10 > EMA20;
def bull2 = EMA10 > SMA50;
def bull3 = EMA20 > SMA50;
def bull4 = if hasEnoughBarsFor200 then SMA50 > SMA200 else 0;
def bullCount = 
                (if bull1 then 2 else 0) +
                (if bull2 then 3 else 0) +
                (if bull3 then 3 else 0) +
                (if bull4 then 2 else 0);
def bear1 = EMA20 > EMA10;
def bear2 = SMA50 > EMA10;
def bear3 = SMA50 > EMA20;
def bear4 = if hasEnoughBarsFor200 then SMA200 > SMA50 else 0;
def bearCount = 
                (if bear1 then 2 else 0) +
                (if bear2 then 3 else 0) +
                (if bear3 then 3 else 0) +
                (if bear4 then 2 else 0);
def Bull_MA = if !hasEnoughBarsFor200 then
                  (if bullCount >= 7 then 35
                   else if bullCount >= 5 then 25
                   else if bullCount >= 3 then 10
                   else if bullCount >= 1 then 0
                   else 0)
              else
                  (if bullCount == 10 then 35
                   else if bullCount >= 7 then 30
                   else if bullCount >= 5 then 20
                   else if bullCount >= 3 then 10
                   else if bullCount >= 1 then 5
                   else 0);
def Bear_MA = if !hasEnoughBarsFor200 then
                  (if bearCount >= 7 then -35
                   else if bearCount >= 5 then -25
                   else if bearCount >= 3 then -10
                   else if bearCount >= 1 then 0
                   else 0)
              else
                  (if bearCount == 10 then -35
                   else if bearCount >= 7 then -30
                   else if bearCount >= 5 then -20
                   else if bearCount >= 3 then -10
                   else if bearCount >= 1 then -5
                   else 0);
################# ATR LOGIC
def ATRStop = ATRTrailingStop("atr period" = 10, "atr factor" = 3.1, "average type" = AverageType.EXPONENTIAL);
def ATR_Value = if close > ATRStop then 5 else -5;
################# MACD LOGIC
def fastLength = 55;
def slowLength = 75;
def macdLength = 55;
def averageType = AverageType.EXPONENTIAL;
def MACDLine = MovingAverage(averageType, close, fastLength) - MovingAverage(averageType, close, slowLength);
def SignalLine = MovingAverage(averageType, MACDLine, macdLength);
def MACDHistogram = MACDLine - SignalLine;
################# TRUE MOMENTUM INPUTS
script TO_X {
input preset = aggregationPeriod.DAY;
def higherTimeFrame;
def L1;
def L2;
if preset >= AggregationPeriod.QUARTER {
    higherTimeFrame = AggregationPeriod.QUARTER;
    L1 = 20;
    L2 = 30;
} else if preset >= AggregationPeriod.MONTH {
    higherTimeFrame = AggregationPeriod.QUARTER;
    L1 = 20;
    L2 = 23;
} else if preset >= AggregationPeriod.WEEK {
    higherTimeFrame = AggregationPeriod.MONTH;
    L1 = 15;
    L2 = 18;
} else if preset >= AggregationPeriod.THREE_DAYS {
    higherTimeFrame = AggregationPeriod.WEEK;
    L1 = 30;
    L2 = 100;
} else if preset >= AggregationPeriod.TWO_DAYS {
    higherTimeFrame = AggregationPeriod.WEEK;
    L1 = 30;
    L2 = 80;
} else if preset >= AggregationPeriod.DAY {
    higherTimeFrame = AggregationPeriod.WEEK;
    L1 = 21;
    L2 = 21;
} else if preset >= AggregationPeriod.FOUR_HOURS {
    higherTimeFrame = AggregationPeriod.THREE_DAYS;  
    L1 = 30;
    L2 = 35;
} else if preset >= AggregationPeriod.TWO_HOURS {
    higherTimeFrame = AggregationPeriod.THREE_DAYS;
    L1 = 30;
    L2 = 30;
} else if preset >= AggregationPeriod.HOUR {
    higherTimeFrame = AggregationPeriod.DAY;
    L1 = 30;
    L2 = 21;
} else if preset >= AggregationPeriod.THIRTY_MIN {
    higherTimeFrame = AggregationPeriod.FOUR_HOURS;
    L1 = 33;
    L2 = 40;
} else if preset >= AggregationPeriod.FIFTEEN_MIN {
    higherTimeFrame = AggregationPeriod.HOUR;
    L1 = 30;
    L2 = 30;
} else if preset >= AggregationPeriod.TEN_MIN {
    higherTimeFrame = AggregationPeriod.HOUR;
    L1 = 30;
    L2 = 30;
} else if preset >= AggregationPeriod.FIVE_MIN {
    higherTimeFrame = AggregationPeriod.THIRTY_MIN;
    L1 = 50;
    L2 = 50;
} else if preset >= AggregationPeriod.THREE_MIN {
    higherTimeFrame = AggregationPeriod.FIFTEEN_MIN;
    L1 = 50;
    L2 = 25;
} else if preset >= AggregationPeriod.TWO_MIN {
    higherTimeFrame = AggregationPeriod.TEN_MIN;
    L1 = 50;
    L2 = 30;
} else if preset >= AggregationPeriod.MIN {
    higherTimeFrame = AggregationPeriod.TEN_MIN;
    L1 = 50;
    L2 = 30;
} else {
    higherTimeFrame = AggregationPeriod.DAY;
    L1 = 50;
    L2 = 30;
}
################# TRUE MOMENTUM LOGIC
def A1 = MovingAverage(AverageType.EXPONENTIAL, close(period = higherTimeFrame) - close(period = higherTimeFrame)[1], L1);
def A2 = MovingAverage(AverageType.EXPONENTIAL, AbsValue(close(period = higherTimeFrame) - close(period = higherTimeFrame)[1]), L1);
def A3 = if A2 != 0 then A1 / A2 else 0;
def TrueMomentum = 50 * (A3 + 1);
def EMA = ExpAverage(TrueMomentum, L2);
def BullishOverride = (TrueMomentum - EMA) >= 10;
def BearishOverride = (TrueMomentum - EMA) <= -10;
def ExtremeBull = TrueMomentum >= 65 and EMA >= 65;
def ExtremeBear = TrueMomentum <= 35 and EMA <= 35;
def DeltaBull = TrueMomentum >= 60 and EMA >= 60;
def DeltaBear = TrueMomentum <= 40 and EMA <= 40;
def TO_EMA_Delta = AbsValue(TrueMomentum - EMA);
def TO_A = if TO_EMA_Delta >= 1.4 then (if TrueMomentum > EMA then 15 else -15)
           else if ExtremeBull and TrueMomentum > EMA and TO_EMA_Delta >= 0.1 then 15
           else if ExtremeBear and TrueMomentum < EMA and TO_EMA_Delta >= 0.1 then -15
           
           else if DeltaBull and TrueMomentum > EMA and TO_EMA_Delta >= 0.8 then 15
           else if DeltaBear and TrueMomentum < EMA and TO_EMA_Delta >= 0.8 then -15
          
           else 0;
def PosBias = if ExtremeBull and TO_EMA_Delta >= 0.1 and TrueMomentum > EMA then 20
              else if ExtremeBear and TO_EMA_Delta >= 0.1 and TrueMomentum < EMA then -20
              else if DeltaBull and TO_EMA_Delta >= 2.5 and TrueMomentum > EMA then 20
          else if DeltaBear and TO_EMA_Delta >= 2.5 and TrueMomentum < EMA then -20
    
              else if TrueMomentum >= 55 and EMA >= 55 and TO_EMA_Delta >= 3 and TrueMomentum > EMA then 20
              else if TrueMomentum >= 51 and EMA >= 51 and TO_EMA_Delta >= 3.5 and TrueMomentum > EMA then 20
              else if TrueMomentum <= 50 and EMA <= 49.9 and TO_EMA_Delta >= 1.4 and TrueMomentum < EMA then -20
              
              else if TrueMomentum >= 50 and EMA >= 50 and TO_EMA_Delta >= 3 and TrueMomentum > EMA then 10
              else if TrueMomentum <= 50 and EMA <= 49.9 and TO_EMA_Delta >= 1 and TrueMomentum < EMA then -10 
             
              else 0;
def OverrideBias = if BullishOverride then 10 else if BearishOverride then -10 else 0;
def TO_B = if OverrideBias != 0 and (PosBias == 0 or Sign(OverrideBias) != Sign(PosBias)) then OverrideBias else PosBias;
def TO_C = if TO_EMA_Delta >= 3.4 then if TrueMomentum >= 50.5 and EMA <= 50 then 10 else if TrueMomentum <= 49.5 and EMA >= 50 then -10 else 0 else 0;
plot CompositeScore = TO_A + TO_B + TO_C;
}
################# HILO INPUTS
script HLP_X {
input preset = aggregationPeriod.DAY;
def over_bought_XW = 80;
def over_sold_XW = 20;
def KPeriod_XW = 20;
def DPeriod_XW = 50;
def over_bought_XD = 80;
def over_sold_XD = 20;
def KPeriod_XD = 20;
def DPeriod_XD = 50;
def over_bought_XI = 80;
def over_sold_XI = 20;
def KPeriod_XI = 20;
def DPeriod_XI = 50;
def A1;
def A2;
def P1;
def P2;
def P3;
def OB1;
def OS1;
def OB2;
def OS2;
def OB3;
def OS3;
def OB4;
def OS4;
def OB5;
def OS5;
def OB6;
def OS6;
def OB7;
def OS7;
def OB8;
def OS8;
def OB9;
def OS9;
def OB10;
def OS10;
def OB11;
def OS11;
def OB12;
def OS12;
def OB13;
def OS13;
def OB14;
def OS14;
def OB15;
def OS15;
if preset > AggregationPeriod.DAY {
    A1 = 80;
    A2 = 20;
    P1 = 50;
    P2 = 3;
    P3 = 3;
    OB15 = 73.25;
    OB14 = 72.35;
    OB13 = 68.8;
    OB12 = 67.03;
    OB11 = 65.3;
    OB10 = 62.4;
    OB9 = 58.75;
    OB8 = 55.9;
    OB7 = 50.11;
    OB6 = 47.4;
    OB5 = 43.4;
    OB4 = 40;
    OB3 = 37.25;
    OB2 = 34.45;
    OB1 = 28.66;
    OS1 = 76.25;
    OS2 = 72.55;
    OS3 = 70.11;
    OS4 = 67.5;
    OS5 = 65.85;
    OS6 = 62.6;
    OS7 = 60.5;
    OS8 = 56.4;
    OS9 = 53;
    OS10 = 45.3;
    OS11 = 42.5;
    OS12 = 40;
    OS13 = 37.4;
    OS14 = 35.15;
    OS15 = 33.2;
} else if preset == AggregationPeriod.DAY {
    A1 = 80;
    A2 = 20;
    P1 = 99;
    P2 = 3;
    P3 = 3;
    OB15 = 73.6;
    OB14 = 71.9;
    OB13 = 68.24;
    OB12 = 65.75;
    OB11 = 62.67;
    OB10 = 59.7;
    OB9 = 55;
    OB8 = 52.5;
    OB7 = 49.2;
    OB6 = 43.9;  
    OB5 = 41.9;
    OB4 = 38.2;
    OB3 = 34.94;
    OB2 = 33;
    OB1 = 29.5;
    OS1 = 77.95;
    OS2 = 74;
    OS3 = 72.36;
    OS4 = 70; 
    OS5 = 67.07;
    OS6 = 66.22;
    OS7 = 65.5;
    OS8 = 64.5;
    OS9 = 63;
    OS10 = 60.3;
    OS11 = 57;
    OS12 = 51.67;
    OS13 = 44.25;
    OS14 = 41.95;
    OS15 = 40;
} else {
    A1 = 80;
    A2 = 20;
    P1 = 50;
    P2 = 3;
    P3 = 3;
    OB15 = 74.5;
    OB14 = 73;
    OB13 = 69.95;
    OB12 = 67.9;
    OB11 = 65.4;
    OB10 = 61;
    OB9 = 57.05;
    OB8 = 52.4;
    OB7 = 47.9;
    OB6 = 43.9;
    OB5 = 40;
    OB4 = 38;
    OB3 = 34.9;
    OB2 = 32;
    OB1 = 27.6;
    OS1 = 75.65;
    OS2 = 73.4;
    OS3 = 71.1;
    OS4 = 70;
    OS5 = 67.95;
    OS6 = 65.5;
    OS7 = 63.6;
    OS8 = 62.45;
    OS9 = 59.9;
    OS10 = 58.1;
    OS11 = 55.9;
    OS12 = 48.01;
    OS13 = 45;
    OS14 = 42;
    OS15 = 39.9;
 
}
################# OB/OS LEVELS
def SlowK = reference StochasticFull(A1, A2, P1, P2, high, low, close, P3, AverageType.EXPONENTIAL).FullK;
def SlowD = reference StochasticFull(A1, A2, P1, P2, high, low, close, P3, AverageType.EXPONENTIAL).FullD;
def OverBought = A1;
def OverSold = A2;
def OverBought1 = OB1;
def OverSold1 = OS1;
def upD1 = SlowD crosses above OverSold1;
def downD1 = SlowD crosses below OverBought1;
def OverBought2 = OB2;
def OverSold2 = OS2;
def upD2 = SlowD crosses above OverSold2;
def downD2 = SlowD crosses below OverBought2;
def OverBought3 = OB3;
def OverSold3 = OS3;
def upD3 = SlowD crosses above OverSold3;
def downD3 = SlowD crosses below OverBought3;
def OverBought4 = OB4;
def OverSold4 = OS4;
def upD4 = SlowD crosses above OverSold4;
def downD4 = SlowD crosses below OverBought4;
def OverBought5 = OB5;
def OverSold5 = OS5;
def upD5 = SlowD crosses above OverSold5;
def downD5 = SlowD crosses below OverBought5;
def OverBought6 = OB6;
def OverSold6 = OS6;
def upD6 = SlowD crosses above OverSold6;
def downD6 = SlowD crosses below OverBought6;
def OverBought7 = OB7;
def OverSold7 = OS7;
def upD7 = SlowD crosses above OverSold7;
def downD7 = SlowD crosses below OverBought7;
def OverBought8 = OB8;
def OverSold8 = OS8;
def upD8 = SlowD crosses above OverSold8;
def downD8 = SlowD crosses below OverBought8;
def OverBought9 = OB9;
def OverSold9 = OS9;
def upD9 = SlowD crosses above OverSold9;
def downD9 = SlowD crosses below OverBought9;
def OverBought10 = OB10;
def OverSold10 = OS10;
def upD10 = SlowD crosses above OverSold10;
def downD10 = SlowD crosses below OverBought10;
def OverBought11 = OB11;
def OverSold11 = OS11;
def upD11 = SlowD crosses above OverSold11;
def downD11 = SlowD crosses below OverBought11;
def OverBought12 = OB12;
def OverSold12 = OS12;
def upD12 = SlowD crosses above OverSold12;
def downD12 = SlowD crosses below OverBought12;
def OverBought13 = OB13;
def OverSold13 = OS13;
def upD13 = SlowD crosses above OverSold13;
def downD13 = SlowD crosses below OverBought13;
def OverBought14 = OB14;
def OverSold14 = OS14;
def upD14 = SlowD crosses above OverSold14;
def downD14 = SlowD crosses below OverBought14;
def OverBought15 = OB15;
def OverSold15 = OS15;
def upD15 = SlowD crosses above OverSold15;
def downD15 = SlowD crosses below OverBought15;
def priceH = high;
def priceL = low;
def priceC = close;
def averageType_X = AverageType.EXPONENTIAL;
def X1;
def X2;
def X3;
def X4;
if preset > AggregationPeriod.DAY {
    X1 = over_bought_XW;
    X2 = over_sold_XW;
    X3 = KPeriod_XW;
    X4 = DPeriod_XW;
} else if preset == AggregationPeriod.DAY {
    X1 = over_bought_XD;
    X2 = over_sold_XD;
    X3 = KPeriod_XD;
    X4 = DPeriod_XD;
} else {
    X1 = over_bought_XI;
    X2 = over_sold_XI;
    X3 = KPeriod_XI;
    X4 = DPeriod_XI;
}
def SlowK_X = reference StochasticFull(X1, X2, X3, X4, priceH, priceL, priceC, 3, AverageType.EXPONENTIAL).FullK;
def SlowD_X = reference StochasticFull(X1, X2, X3, X4, priceH, priceL, priceC, 3, AverageType.EXPONENTIAL).FullD;
def OverBought_X = X1;
def OverSold_X = X2;
################# THRUST ROC
def OBSell = SlowD >= 85.71 and SlowD <= 87.38 and SlowD-SlowD[1] <= -1.88;
def OBSell2 = SlowD >= 92.11 and SlowD <= 94.329 and SlowD-SlowD[1] <= -2.11; 
def OBSell3 = SlowD >= 80.6 and SlowD <= 100 and SlowD-SlowD[1] <= -2.73;
def OBSell4 = SlowD >= 87.39 and SlowD <= 91.08 and SlowD-SlowD[1] <= -2.11;
def OBBuy = SlowD >= 90.68 and SlowD <= 93.16 and SlowD-SlowD[1] >= 2.08;
def OBBuy2 = SlowD >= 87 and SlowD <= 96 and SlowD-SlowD[1] >= 2.5;
def OBBuy3 = SlowD >= 93.48 and SlowD <= 95.43 and SlowD-SlowD[1] >= 1.405;
def OBBuy4 = SlowD >= 81 and SlowD <= 100 and SlowD-SlowD[1] >= 3.14;
def OSSell = SlowD <= 24.6 and SlowD >= 12.75 and SlowD-SlowD[1] <= -3.3;
def OSSell2 = SlowD <= 76 and SlowD >= 1 and SlowD-SlowD[1] <= -4.6;
def OSSell3 = SlowD <= 100 and SlowD >= 1 and SlowD-SlowD[1] <= -6;
def OSBuy = SlowD <= 100 and SlowD >= 37.6 and SlowD-SlowD[1] >= 4;
def OSBuy2 = SlowD <= 100 and SlowD >= 20.5 and SlowD-SlowD[1] >= 5.05;
def DoubleBuy = SlowD >= SlowD[1] * 1.42 and SlowD >= 10; 
def DoubleBuy2 = SlowD >= SlowD[1] * 1.57 and SlowD >= 7.5 and SlowD < 10;
def DoubleSell = SlowD <= SlowD[1] * 0.86 and SlowD >= 10;
################# THRUST LOGIC
def anyBuy = upD1 or upD2 or upD3 or upD4 or upD5 or upD6 or upD7 or upD8 or upD9 or upD10 or upD11 or upD12 or upD13 or upD14 or upD15 or OBBuy or OBBuy2 or OBBuy3 or OBBuy4 or OSBuy or OSBuy2 or DoubleBuy or DoubleBuy2;
def anySell = downD1 or downD2 or downD3 or downD4 or downD5 or downD6 or downD7 or downD8 or downD9 or downD10 or downD11 or downD12 or downD13 or downD14 or downD15 or OSSell or OSSell2 or OSSell3 or OBSell or OBSell2 or OBSell3 or OBSell4 or DoubleSell;
def thrust = CompoundValue(1, if anyBuy then 1 else if anySell then -1 else thrust[1], 0);
def BullCycle = SlowD > SlowD_X;
def BearCycle = SlowD < SlowD_X;
def HLP_A = if thrust == 1 then 5 else if thrust == -1 then -5 else 0;
def HLP_B = if thrust == 1 and BullCycle then 15 else if thrust == -1 and BearCycle then -15 else 0;
plot HLP_Output = HLP_A + HLP_B;
}
################# TOTAL SCORE DEFS
def TrueMomentumScore = TO_X(GetAggregationPeriod());
def HiLoThrust   = HLP_X(GetAggregationPeriod());
def baseScore = TrueMomentumScore + HiLoThrust + Bull_MA + Bear_MA + ATR_Value + 
                (if MACDHistogram > 0 then 5 else if MACDHistogram < 0 then -5 else 0);
def isIntraday = GetAggregationPeriod() < AggregationPeriod.DAY;
def penaltyCondition = isIntraday and hasEnoughBarsFor200 and close < SMA200 and baseScore >= -95 and baseScore <= 100;
def totalScore = baseScore + (if penaltyCondition then -5 else 0);
################# TOTAL SCORE LABEL
AddLabel(yes,
    if totalScore >= 100 then "Max Bull: " + totalScore + "%"
    else if totalScore >= 75 then "Bull: " + totalScore + "%"
    else if totalScore >= 45 then "Neutral ▴ : " + totalScore + "%"
    else if totalScore >= -34 then "Neutral: " + totalScore + "%"
    else if totalScore <= -100 then "Max Bear: " + totalScore + "%"
    else if totalScore <= -75 then "Bear: " + totalScore + "%"
    else if totalScore <= -45 then "Neutral ▾ : " + totalScore + "%"
    else "Neutral: " + totalScore + "%",
    if totalScore >= 100 then CreateColor(8, 116, 4)
    else if totalScore >= 75 then CreateColor(0, 191, 0)
    else if totalScore >= 45 then CreateColor(0, 115, 255)
    else if totalScore <= -100 then CreateColor(170, 0, 0)
    else if totalScore <= -75 then Color.RED
    else if totalScore <= -45 then CreateColor(60, 60, 110)
    else Color.GRAY);
################# TREND LABEL
def TrueTrend = (Bull_MA + Bear_MA + ATR_Value) * 100 / 40;
def Trend = if penaltyCondition then TrueTrend - 5 else TrueTrend;
AddLabel(yes, "Trend",
         if Trend >= 100 then CreateColor(8, 116, 4)
         else if Trend >= 75 then CreateColor(0, 191, 0)
         else if Trend <= -100 then CreateColor(170, 0, 0)
         else if Trend <= -75 then Color.RED
         else if Trend >= 50 and Trend < 75 then CreateColor(0, 115, 255)
         else if Trend <= -50 and Trend > -75 then CreateColor(60, 60, 110)
         else Color.GRAY);
################# MOMO LABEL
def momo = (TrueMomentumScore + HiLoThrust + (if MACDHistogram > 0 then 5 else if MACDHistogram < 0 then -5 else 0)) * 100 / 60;
AddLabel(yes, "Momo",
    if momo >= 100 then CreateColor(8, 116, 4)
    else if momo <= -100 then CreateColor(170, 0, 0)
    else if momo <= -70 then Color.RED
    else if momo >= 70 then CreateColor(0, 191, 0)
    else if momo >= 25 and momo < 70 then CreateColor(0, 115, 255)
    else if momo <= -25 and momo > -70 then CreateColor(60, 60, 110)
    else Color.GRAY);
#################  CANDLE COLORS
DefineGlobalColor("MaxBull",   CreateColor(8, 116, 4));
DefineGlobalColor("Bull",      CreateColor(0, 191, 0));
DefineGlobalColor("NeutralUp", Color.GRAY);
DefineGlobalColor("Neutral",   Color.GRAY);
DefineGlobalColor("NeutralDn", Color.GRAY);
DefineGlobalColor("Bear",      Color.RED);
DefineGlobalColor("MaxBear",   CreateColor(170, 0, 0));
input ShowCandleColors = yes;
AssignPriceColor(
    if !ShowCandleColors then Color.CURRENT
    else if totalScore >= 95  then GlobalColor("MaxBull")
    else if totalScore >= 75  then GlobalColor("Bull")
    else if totalScore >= 45  then GlobalColor("NeutralUp")
    else if totalScore <= -95 then GlobalColor("MaxBear")
    else if totalScore <= -75 then GlobalColor("Bear")
    else if totalScore <= -45 then GlobalColor("NeutralDn")
    else GlobalColor("Neutral"));
################# PULLBACK BUY/SELL LOGIC
input ShowBubbles = yes;      
input ATRLength = 14;
input ATRMult10 = 0.33;
input ATRMult20 = 0.45;
input BubbleTextStyle = {default BuySell, Arrows, BS};
#input ShowLabels  = yes;        
def atrVal = ATR(length = ATRLength);
def near10_bull = AbsValue(low - EMA10) <= atrVal * ATRMult10;
def near20_bull = AbsValue(low - EMA20) <= atrVal * ATRMult20;
def near10_bear = AbsValue(high - EMA10) <= atrVal * ATRMult10;
def near20_bear = AbsValue(high - EMA20) <= atrVal * ATRMult20;
def MaxBullPullback = totalScore >= 95 and near10_bull;
def BullPullback    = totalScore >= 75 and totalScore < 100 and near20_bull;
def MaxBearRally    = totalScore <= -95 and near10_bear;
def BearRally       = totalScore <= -75 and totalScore > -100 and near20_bear;
def newMaxBullPB    = MaxBullPullback and !MaxBullPullback[1];
def newBullPB       = BullPullback    and !BullPullback[1];
def newMaxBearRally = MaxBearRally    and !MaxBearRally[1];
def newBearRally    = BearRally       and !BearRally[1];
################# REVERSAL BUY/SELL LOGIC
def FromMaxBullToWeak = totalScore[1] >= 95 and totalScore <= 65;
def FromBullToWeak    = totalScore[1] >= 75 and totalScore[1] < 95 and totalScore <= 55;
def FromMaxBearToWeak = totalScore[1] <= -95 and totalScore >= -65;
def FromBearToWeak    = totalScore[1] <= -75 and totalScore[1] > -95 and totalScore >= -55;
def NeutralUpToBull = totalScore[1] <= 45 and totalScore >= 75;
def NeutralDnToBear = totalScore[1] >= -35 and totalScore <= -80;
def OtherBubbleActive = newMaxBullPB or newBullPB or newMaxBearRally or newBearRally or FromMaxBearToWeak or FromBearToWeak or FromMaxBullToWeak or FromBullToWeak;
################# BUY/SELL BUBBLE LOGIC
AddChartBubble(ShowBubbles and newMaxBullPB, low,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Buy"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "^"
    else "B",
    GlobalColor("Bull"), no);
AddChartBubble(ShowBubbles and newBullPB, low,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Buy"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "^"
    else "B",
    GlobalColor("Bull"), no);
AddChartBubble(ShowBubbles and newMaxBearRally, high,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Sell"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "v"
    else "S",
    GlobalColor("Bear"), yes);
AddChartBubble(ShowBubbles and newBearRally, high,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Sell"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "v"
    else "S",
    GlobalColor("Bear"), yes);
AddChartBubble(ShowBubbles and FromMaxBearToWeak, low,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Buy"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "^"
    else "B",
    Color.WHITE, no);
AddChartBubble(ShowBubbles and FromBearToWeak, low,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Buy"     
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "^" else "B",
    Color.WHITE, no);
AddChartBubble(ShowBubbles and FromMaxBullToWeak, high,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Sell"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "v"
    else "S",
    Color.WHITE, yes);
AddChartBubble(ShowBubbles and FromBullToWeak, high,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Sell"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "v"
    else "S",
    Color.WHITE, yes);
AddChartBubble(ShowBubbles and NeutralUpToBull and !OtherBubbleActive, low,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Buy"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "^"
    else "B",
    GlobalColor("Bull"), no);
AddChartBubble(ShowBubbles and NeutralDnToBear and !OtherBubbleActive, high,
    if BubbleTextStyle == BubbleTextStyle.BuySell then "Sell"
    else if BubbleTextStyle == BubbleTextStyle.Arrows then "v"
    else "S",
    GlobalColor("Bear"), yes);
```

## 12. HiLo Elite

```thinkscript
declare lower;
plot _name = Double.NaN;
_name.SetDefaultColor(Color.WHITE);
_name.HideTitle();
_name.HideBubble();
def preset = GetAggregationPeriod();
DefineGlobalColor("Bull", CreateColor(0, 191, 0));
DefineGlobalColor("Bear", Color.RED);
DefineGlobalColor("Neutral", Color.BLACK);
DefineGlobalColor("Bull2", CreateColor(0, 115, 255));
DefineGlobalColor("Bear2", CreateColor(0, 115, 255));
################# Levels Def
def over_bought_XW = 80;
def over_sold_XW = 20;
def KPeriod_XW = 20;
def DPeriod_XW = 50;
def over_bought_XD = 80;
def over_sold_XD = 20;
def KPeriod_XD = 20;
def DPeriod_XD = 50;
def over_bought_XI = 80;
def over_sold_XI = 20;
def KPeriod_XI = 20;
def DPeriod_XI = 50;
################# HiLo Defs
def A1;
def A2;
def P1;
def P2;
def P3;
def OB1;
def OS1;
def OB2;
def OS2;
def OB3;
def OS3;
def OB4;
def OS4;
def OB5;
def OS5;
def OB6;
def OS6;
def OB7;
def OS7;
def OB8;
def OS8;
def OB9;
def OS9;
def OB10;
def OS10;
def OB11;
def OS11;
def OB12;
def OS12;
def OB13;
def OS13;
def OB14;
def OS14;
def OB15;
def OS15;
if preset > AggregationPeriod.DAY {
    A1 = 80;
    A2 = 20;
    P1 = 50;
    P2 = 3;
    P3 = 3;
    OB15 = 73.25;
    OB14 = 72.35;
    OB13 = 68.8;
    OB12 = 67.03;
    OB11 = 65.3;
    OB10 = 62.4;
    OB9 = 58.75;
    OB8 = 55.9;
    OB7 = 50.11;
    OB6 = 47.4;
    OB5 = 43.4;
    OB4 = 40;
    OB3 = 37.25;
    OB2 = 34.45;
    OB1 = 28.66;
    OS1 = 76.25;
    OS2 = 72.55;
    OS3 = 70.11;
    OS4 = 67.5;
    OS5 = 65.85;
    OS6 = 62.6;
    OS7 = 60.5;
    OS8 = 56.4;
    OS9 = 53;
    OS10 = 45.3;
    OS11 = 42.5;
    OS12 = 40;
    OS13 = 37.4;
    OS14 = 35.15;
    OS15 = 33.2;
} else if preset == AggregationPeriod.DAY {
    A1 = 80;
    A2 = 20;
    P1 = 99;
    P2 = 3;
    P3 = 3;
    OB15 = 73.6;
    OB14 = 71.9;
    OB13 = 68.24;
    OB12 = 65.75;
    OB11 = 62.67;
    OB10 = 59.7;
    OB9 = 55;
    OB8 = 52.5;
    OB7 = 49.2;
    OB6 = 43.9;  
    OB5 = 41.9;
    OB4 = 38.2;
    OB3 = 34.94;
    OB2 = 33;
    OB1 = 29.5;
    OS1 = 77.95;
    OS2 = 74;
    OS3 = 72.36;
    OS4 = 70; 
    OS5 = 67.07;
    OS6 = 66.22;
    OS7 = 65.5;
    OS8 = 64.5;
    OS9 = 63;
    OS10 = 60.3;
    OS11 = 57;
    OS12 = 51.67;
    OS13 = 44.25;
    OS14 = 41.95;
    OS15 = 40;
} else {
    A1 = 80;
    A2 = 20;
    P1 = 50;
    P2 = 3;
    P3 = 3;
    OB15 = 74.5;
    OB14 = 73;
    OB13 = 69.95;
    OB12 = 67.9;
    OB11 = 65.4;
    OB10 = 61;
    OB9 = 57.05;
    OB8 = 52.4;
    OB7 = 47.9;
    OB6 = 43.9;
    OB5 = 40;
    OB4 = 38;
    OB3 = 34.9;
    OB2 = 32;
    OB1 = 27.6;
    OS1 = 75.65;
    OS2 = 73.4;
    OS3 = 71.1;
    OS4 = 70;
    OS5 = 67.95;
    OS6 = 65.5;
    OS7 = 63.6;
    OS8 = 62.45;
    OS9 = 59.9;
    OS10 = 58.1;
    OS11 = 55.9;
    OS12 = 48.01;
    OS13 = 45;
    OS14 = 42;
    OS15 = 39.9;
}
plot SlowK = reference StochasticFull(A1, A2, P1, P2, high, low, close, P3, AverageType.EXPONENTIAL).FullK;
plot SlowD = reference StochasticFull(A1, A2, P1, P2, high, low, close, P3, AverageType.EXPONENTIAL).FullD;
plot OverBought = A1;
plot OverSold = A2;
OverBought.SetDefaultColor(Color.WHITE);
OverSold.SetDefaultColor(Color.WHITE);
OverBought.SetLineWeight(5);
OverSold.SetLineWeight(5);
OverBought.HideBubble();
OverSold.HideBubble();
OverBought.HideTitle();
OverSold.HideTitle();
################# Crossover Defs
def upD1 = SlowD crosses above OS1;
def downD1 = SlowD crosses below OB1;
def upD2 = SlowD crosses above OS2;
def downD2 = SlowD crosses below OB2;
def upD3 = SlowD crosses above OS3;
def downD3 = SlowD crosses below OB3;
def upD4 = SlowD crosses above OS4;
def downD4 = SlowD crosses below OB4;
def upD5 = SlowD crosses above OS5;
def downD5 = SlowD crosses below OB5;
def upD6 = SlowD crosses above OS6;
def downD6 = SlowD crosses below OB6;
def upD7 = SlowD crosses above OS7;
def downD7 = SlowD crosses below OB7;
def upD8 = SlowD crosses above OS8;
def downD8 = SlowD crosses below OB8;
def upD9 = SlowD crosses above OS9;
def downD9 = SlowD crosses below OB9;
def upD10 = SlowD crosses above OS10;
def downD10 = SlowD crosses below OB10;
def upD11 = SlowD crosses above OS11;
def downD11 = SlowD crosses below OB11;
def upD12 = SlowD crosses above OS12;
def downD12 = SlowD crosses below OB12;
def upD13 = SlowD crosses above OS13;
def downD13 = SlowD crosses below OB13;
def upD14 = SlowD crosses above OS14;
def downD14 = SlowD crosses below OB14;
def upD15 = SlowD crosses above OS15;
def downD15 = SlowD crosses below OB15;
################# OB/OS Levels + RoC
def OBSell = SlowD >= 85.71 and SlowD <= 87.38 and SlowD-SlowD[1] <= -1.88;
def OBSell2 = SlowD >= 92.11 and SlowD <= 94.329 and SlowD-SlowD[1] <= -2.11; 
def OBSell3 = SlowD >= 80.6 and SlowD <= 100 and SlowD-SlowD[1] <= -2.73;
def OBSell4 = SlowD >= 87.39 and SlowD <= 91.08 and SlowD-SlowD[1] <= -2.11;
def OBBuy = SlowD >= 90.68 and SlowD <= 93.16 and SlowD-SlowD[1] >= 2.08;
def OBBuy2 = SlowD >= 87 and SlowD <= 96 and SlowD-SlowD[1] >= 2.5;
def OBBuy3 = SlowD >= 93.48 and SlowD <= 95.43 and SlowD-SlowD[1] >= 1.405;
def OBBuy4 = SlowD >= 81 and SlowD <= 100 and SlowD-SlowD[1] >= 3.14;
def OSSell = SlowD <= 24.6 and SlowD >= 12.75 and SlowD-SlowD[1] <= -3.3;
def OSSell2 = SlowD <= 76 and SlowD >= 1 and SlowD-SlowD[1] <= -4.6;
def OSSell3 = SlowD <= 100 and SlowD >= 1 and SlowD-SlowD[1] <= -6;
def OSBuy = SlowD <= 100 and SlowD >= 37.6 and SlowD-SlowD[1] >= 4;
def OSBuy2 = SlowD <= 100 and SlowD >= 20.5 and SlowD-SlowD[1] >= 5.05;
def DoubleBuy = SlowD >= SlowD[1] * 1.42 and SlowD >= 10; 
def DoubleBuy2 = SlowD >= SlowD[1] * 1.57 and SlowD >= 7.5 and SlowD < 10;
def DoubleSell = SlowD <= SlowD[1] * 0.86 and SlowD >= 10;
################# Up/Down Defs
def anyBuy = upD1 or upD2 or upD3 or upD4 or upD5 or upD6 or upD7 or upD8 or upD9 or upD10 or upD11 or upD12 or upD13 or upD14 or upD15 or OBBuy or OBBuy2 or OBBuy3 or OBBuy4 or OSBuy or OSBuy2 or DoubleBuy or DoubleBuy2;
def anySell = downD1 or downD2 or downD3 or downD4 or downD5 or downD6 or downD7 or downD8 or downD9 or downD10 or downD11 or downD12 or downD13 or downD14 or downD15 or OSSell or OSSell2 or OSSell3 or OBSell or OBSell2 or OBSell3 or OBSell4 or DoubleSell;
################# Line Colors
def thrust = CompoundValue(1, if anyBuy then 1 else if anySell then -1 else thrust[1], 0);
SlowD.AssignValueColor(if thrust == 1 then CreateColor(0, 191, 0)
             else if thrust == -1 then Color.RED else Color.GRAY);
SlowD.SetLineWeight(5);
################# Thrust Helpers
def isNewBuyThrust  = thrust[1] != 1;
def isNewSellThrust = thrust[1] != -1;
################# Arrows
def buyArrowLevel =
    if upD1  and isNewBuyThrust then OS1
    else if upD2  and isNewBuyThrust then OS2
    else if upD3  and isNewBuyThrust then OS3
    else if upD4  and isNewBuyThrust then OS4
    else if upD5  and isNewBuyThrust then OS5
    else if upD6  and isNewBuyThrust then OS6
    else if upD7  and isNewBuyThrust then OS7
    else if upD8  and isNewBuyThrust then OS8
    else if upD9  and isNewBuyThrust then OS9
    else if upD10 and isNewBuyThrust then OS10
    else if upD11 and isNewBuyThrust then OS11
    else if upD12 and isNewBuyThrust then OS12
    else if upD13 and isNewBuyThrust then OS13
    else if upD14 and isNewBuyThrust then OS14
    else if upD15 and isNewBuyThrust then OS15
    else if OBBuy  and isNewBuyThrust then SlowD
    else if OBBuy2 and isNewBuyThrust then SlowD
    else if OBBuy3 and isNewBuyThrust then SlowD
    else if OBBuy4 and isNewBuyThrust then SlowD
    else if OSBuy  and isNewBuyThrust then SlowD
    else if OSBuy2 and isNewBuyThrust then SlowD
    else if DoubleBuy  and isNewBuyThrust then SlowD
    else if DoubleBuy2 and isNewBuyThrust then SlowD
    else Double.NaN;
def sellArrowLevel =
    if downD1  and isNewSellThrust then OB1
    else if downD2  and isNewSellThrust then OB2
    else if downD3  and isNewSellThrust then OB3
    else if downD4  and isNewSellThrust then OB4
    else if downD5  and isNewSellThrust then OB5
    else if downD6  and isNewSellThrust then OB6
    else if downD7  and isNewSellThrust then OB7
    else if downD8  and isNewSellThrust then OB8
    else if downD9  and isNewSellThrust then OB9
    else if downD10 and isNewSellThrust then OB10
    else if downD11 and isNewSellThrust then OB11
    else if downD12 and isNewSellThrust then OB12
    else if downD13 and isNewSellThrust then OB13
    else if downD14 and isNewSellThrust then OB14
    else if downD15 and isNewSellThrust then OB15
    else if OBSell  and isNewSellThrust then SlowD
    else if OBSell2 and isNewSellThrust then SlowD
    else if OBSell3 and isNewSellThrust then SlowD
    else if OBSell4 and isNewSellThrust then SlowD
    else if OSSell  and isNewSellThrust then SlowD
    else if OSSell2 and isNewSellThrust then SlowD
    else if OSSell3 and isNewSellThrust then SlowD
    else if DoubleSell and isNewSellThrust then SlowD
    else Double.NaN;
plot BuyArrow = buyArrowLevel;
BuyArrow.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
BuyArrow.SetDefaultColor(Color.WHITE);
BuyArrow.SetLineWeight(5);
BuyArrow.HideBubble();
BuyArrow.HideTitle();
plot SellArrow = sellArrowLevel;
SellArrow.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
SellArrow.SetDefaultColor(Color.WHITE);
SellArrow.SetLineWeight(5);
SellArrow.HideBubble();
SellArrow.HideTitle();
################# OB/OS Defs
plot OverBought1 = OB1;
plot OverSold1 = OS1;
plot UpSignal1 = Double.NaN;
plot DownSignal1 = Double.NaN;
SlowK.SetDefaultColor(GetColor(5));
SlowK.Hide();
OverBought1.SetDefaultColor(Color.WHITE);
OverSold1.SetDefaultColor(Color.WHITE);
OverBought1.SetLineWeight(3);
OverSold1.SetLineWeight(3);
OverBought1.Hide();
OverSold1.Hide();
UpSignal1.SetDefaultColor(Color.WHITE);
UpSignal1.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal1.SetDefaultColor(Color.WHITE);
DownSignal1.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal1.SetLineWeight(5);
DownSignal1.SetLineWeight(5);
UpSignal1.HideTitle();
DownSignal1.HideTitle();
UpSignal1.HideBubble();
DownSignal1.HideBubble();
plot OverBought2 = OB2;
plot OverSold2 = OS2;
plot UpSignal2 = Double.NaN;
plot DownSignal2 = Double.NaN;
OverBought2.SetDefaultColor(Color.WHITE);
OverSold2.SetDefaultColor(Color.WHITE);
OverBought2.SetLineWeight(5);
OverSold2.SetLineWeight(5);
OverBought2.Hide();
OverSold2.Hide();
UpSignal2.SetDefaultColor(Color.WHITE);
UpSignal2.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal2.SetDefaultColor(Color.WHITE);
DownSignal2.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal2.SetLineWeight(5);
DownSignal2.SetLineWeight(5);
UpSignal2.HideTitle();
DownSignal2.HideTitle();
UpSignal2.HideBubble();
DownSignal2.HideBubble();
plot OverBought3 = OB3;
plot OverSold3 = OS3;
plot UpSignal3 = Double.NaN;
plot DownSignal3 = Double.NaN;
OverBought3.SetDefaultColor(Color.WHITE);
OverSold3.SetDefaultColor(Color.WHITE);
OverBought3.SetLineWeight(3);
OverSold3.SetLineWeight(3);
OverBought3.Hide();
OverSold3.Hide();
UpSignal3.SetDefaultColor(Color.WHITE);
UpSignal3.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal3.SetDefaultColor(Color.WHITE);
DownSignal3.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal3.SetLineWeight(5);
DownSignal3.SetLineWeight(5);
UpSignal3.HideTitle();
DownSignal3.HideTitle();
UpSignal3.HideBubble();
DownSignal3.HideBubble();
plot UpSignal4 = Double.NaN;
plot DownSignal4 = Double.NaN;
UpSignal4.SetDefaultColor(Color.WHITE);
UpSignal4.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal4.SetDefaultColor(Color.WHITE);
DownSignal4.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal4.SetLineWeight(5);
DownSignal4.SetLineWeight(5);
UpSignal4.HideTitle();
DownSignal4.HideTitle();
UpSignal4.HideBubble();
DownSignal4.HideBubble();
plot UpSignal5 = Double.NaN;
plot DownSignal5 = Double.NaN;
UpSignal5.SetDefaultColor(Color.WHITE);
UpSignal5.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal5.SetDefaultColor(Color.WHITE);
DownSignal5.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal5.SetLineWeight(5);
DownSignal5.SetLineWeight(5);
UpSignal5.HideTitle();
DownSignal5.HideTitle();
UpSignal5.HideBubble();
DownSignal5.HideBubble();
plot UpSignal6 = Double.NaN;
plot DownSignal6 = Double.NaN;
UpSignal6.SetDefaultColor(Color.WHITE);
UpSignal6.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal6.SetDefaultColor(Color.WHITE);
DownSignal6.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal6.SetLineWeight(5);
DownSignal6.SetLineWeight(5);
UpSignal6.HideTitle();
DownSignal6.HideTitle();
UpSignal6.HideBubble();
DownSignal6.HideBubble();
plot UpSignal7 = Double.NaN;
plot DownSignal7 = Double.NaN;
UpSignal7.SetDefaultColor(Color.WHITE);
UpSignal7.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal7.SetDefaultColor(Color.WHITE);
DownSignal7.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal7.SetLineWeight(5);
DownSignal7.SetLineWeight(5);
UpSignal7.HideTitle();
DownSignal7.HideTitle();
UpSignal7.HideBubble();
DownSignal7.HideBubble();
plot UpSignal8 = Double.NaN;
plot DownSignal8 = Double.NaN;
UpSignal8.SetDefaultColor(Color.WHITE);
UpSignal8.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal8.SetDefaultColor(Color.WHITE);
DownSignal8.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal8.SetLineWeight(5);
DownSignal8.SetLineWeight(5);
UpSignal8.HideTitle();
DownSignal8.HideTitle();
UpSignal8.HideBubble();
DownSignal8.HideBubble();
plot UpSignal9 = Double.NaN;
plot DownSignal9 = Double.NaN;
UpSignal9.SetDefaultColor(Color.WHITE);
UpSignal9.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal9.SetDefaultColor(Color.WHITE);
DownSignal9.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal9.SetLineWeight(5);
DownSignal9.SetLineWeight(5);
UpSignal9.HideTitle();
DownSignal9.HideTitle();
UpSignal9.HideBubble();
DownSignal9.HideBubble();
plot UpSignal10 = Double.NaN;
plot DownSignal10 = Double.NaN;
UpSignal10.SetDefaultColor(Color.WHITE);
UpSignal10.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal10.SetDefaultColor(Color.WHITE);
DownSignal10.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal10.SetLineWeight(5);
DownSignal10.SetLineWeight(5);
UpSignal10.HideTitle();
DownSignal10.HideTitle();
UpSignal10.HideBubble();
DownSignal10.HideBubble();
plot UpSignal11 = Double.NaN;
plot DownSignal11 = Double.NaN;
UpSignal11.SetDefaultColor(Color.WHITE);
UpSignal11.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal11.SetDefaultColor(Color.WHITE);
DownSignal11.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal11.SetLineWeight(5);
DownSignal11.SetLineWeight(5);
UpSignal11.HideTitle();
DownSignal11.HideTitle();
UpSignal11.HideBubble();
DownSignal11.HideBubble();
plot UpSignal12 = Double.NaN;
plot DownSignal12 = Double.NaN;
UpSignal12.SetDefaultColor(Color.WHITE);
UpSignal12.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal12.SetDefaultColor(Color.WHITE);
DownSignal12.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal12.SetLineWeight(5);
DownSignal12.SetLineWeight(5);
UpSignal12.HideTitle();
DownSignal12.HideTitle();
UpSignal12.HideBubble();
DownSignal12.HideBubble();
plot UpSignal13 = Double.NaN;
plot DownSignal13 = Double.NaN;
UpSignal13.SetDefaultColor(Color.WHITE);
UpSignal13.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal13.SetDefaultColor(Color.WHITE);
DownSignal13.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal13.SetLineWeight(5);
DownSignal13.SetLineWeight(5);
UpSignal13.HideTitle();
DownSignal13.HideTitle();
UpSignal13.HideBubble();
DownSignal13.HideBubble();
plot UpSignal14 = Double.NaN;
plot DownSignal14 = Double.NaN;
UpSignal14.SetDefaultColor(Color.WHITE);
UpSignal14.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal14.SetDefaultColor(Color.WHITE);
DownSignal14.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal14.SetLineWeight(5);
DownSignal14.SetLineWeight(5);
UpSignal14.HideTitle();
DownSignal14.HideTitle();
UpSignal14.HideBubble();
DownSignal14.HideBubble();
plot UpSignal15 = Double.NaN;
plot DownSignal15 = Double.NaN;
UpSignal15.SetDefaultColor(Color.WHITE);
UpSignal15.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
DownSignal15.SetDefaultColor(Color.WHITE);
DownSignal15.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
UpSignal15.SetLineWeight(5);
DownSignal15.SetLineWeight(5);
UpSignal15.HideTitle();
DownSignal15.HideTitle();
UpSignal15.HideBubble();
DownSignal15.HideBubble();
plot fifty = 50;
fifty.SetDefaultColor(Color.WHITE);
fifty.SetLineWeight(5);
fifty.HideBubble();
fifty.HideTitle();
##################################### Data Defs & Plots
def X1 = if preset > AggregationPeriod.DAY then over_bought_XW else if preset == AggregationPeriod.DAY then over_bought_XD else over_bought_XI;
def X2 = if preset > AggregationPeriod.DAY then over_sold_XW else if preset == AggregationPeriod.DAY then over_sold_XD else over_sold_XI;
def X3 = if preset > AggregationPeriod.DAY then KPeriod_XW else if preset == AggregationPeriod.DAY then KPeriod_XD else KPeriod_XI;
def X4 = if preset > AggregationPeriod.DAY then DPeriod_XW else if preset == AggregationPeriod.DAY then DPeriod_XD else DPeriod_XI;
plot SlowK_X = reference StochasticFull(X1, X2, X3, X4, high, low, close, 3, AverageType.EXPONENTIAL).FullK;
plot SlowD_X = reference StochasticFull(X1, X2, X3, X4, high, low, close, 3, AverageType.EXPONENTIAL).FullD;
plot OverBought_X = X1;
plot OverSold_X = X2;
SlowK_X.SetDefaultColor(GetColor(5));
SlowD_X.AssignValueColor(if SlowD > SlowD_X then CreateColor(0, 191, 0) else Color.RED);
SlowK_X.SetLineWeight(5);
SlowD_X.SetLineWeight(5);
SlowK_X.Hide();
SlowD_X.Hide();
OverBought_X.SetDefaultColor(GetColor(1));
OverSold_X.SetDefaultColor(GetColor(1));
OverBought_X.Hide();
OverSold_X.Hide();
OverBought_X.HideTitle();
OverSold_X.HideTitle();
SlowD_X.HideBubble();
SlowD_X.HideTitle();
################# Double Thrust Signal
def buyCount = (if upD1   and isNewBuyThrust then 1 else 0) +
               (if upD2   and isNewBuyThrust then 1 else 0) +
               (if upD3   and isNewBuyThrust then 1 else 0) +
               (if upD4   and isNewBuyThrust then 1 else 0) +
               (if upD5   and isNewBuyThrust then 1 else 0) +
               (if upD6   and isNewBuyThrust then 1 else 0) +
               (if upD7   and isNewBuyThrust then 1 else 0) +
               (if upD8   and isNewBuyThrust then 1 else 0) +
               (if upD9   and isNewBuyThrust then 1 else 0) +
               (if upD10  and isNewBuyThrust then 1 else 0) +
               (if upD11  and isNewBuyThrust then 1 else 0) +
               (if upD12  and isNewBuyThrust then 1 else 0) +
               (if upD13  and isNewBuyThrust then 1 else 0) +
               (if upD14  and isNewBuyThrust then 1 else 0) +
               (if upD15  and isNewBuyThrust then 1 else 0) +
               (if OBBuy  and isNewBuyThrust then 1 else 0) +
               (if OBBuy2 and isNewBuyThrust then 1 else 0) +
               (if OBBuy3 and isNewBuyThrust then 1 else 0) +
               (if OBBuy4 and isNewBuyThrust then 1 else 0) +
               (if OSBuy  and isNewBuyThrust then 1 else 0) +
               (if OSBuy2 and isNewBuyThrust then 1 else 0) +
               (if DoubleBuy and isNewBuyThrust then 1 else 0) +
               (if DoubleBuy2 and isNewBuyThrust then 1 else 0);
def sellCount = (if downD1   and isNewSellThrust then 1 else 0) +
                (if downD2   and isNewSellThrust then 1 else 0) +
                (if downD3   and isNewSellThrust then 1 else 0) +
                (if downD4   and isNewSellThrust then 1 else 0) +
                (if downD5   and isNewSellThrust then 1 else 0) +
                (if downD6   and isNewSellThrust then 1 else 0) +
                (if downD7   and isNewSellThrust then 1 else 0) +
                (if downD8   and isNewSellThrust then 1 else 0) +
                (if downD9   and isNewSellThrust then 1 else 0) +
                (if downD10  and isNewSellThrust then 1 else 0) +
                (if downD11  and isNewSellThrust then 1 else 0) +
                (if downD12  and isNewSellThrust then 1 else 0) +
                (if downD13  and isNewSellThrust then 1 else 0) +
                (if downD14  and isNewSellThrust then 1 else 0) +
                (if downD15  and isNewSellThrust then 1 else 0) +
                (if OBSell   and isNewSellThrust then 1 else 0) +
                (if OBSell2  and isNewSellThrust then 1 else 0) +
                (if OBSell3  and isNewSellThrust then 1 else 0) +
                (if OBSell4  and isNewSellThrust then 1 else 0) +
                (if OSSell   and isNewSellThrust then 1 else 0) +
                (if OSSell2  and isNewSellThrust then 1 else 0) +
                (if OSSell3  and isNewSellThrust then 1 else 0) +
                (if DoubleSell and isNewSellThrust then 1 else 0);
def upArrowsThisBar = buyCount;
def downArrowsThisBar = sellCount;
def strongUpTrigger = upArrowsThisBar >= 2;
def strongDownTrigger = downArrowsThisBar >= 2;
def strongDirection = CompoundValue(1,
    if strongUpTrigger then 1
    else if strongDownTrigger then -1
    else if strongDirection[1] == 1 and downArrowsThisBar >= 1 then 0
    else if strongDirection[1] == -1 and upArrowsThisBar >= 1 then 0
    else strongDirection[1], 0);
def isStrong = strongDirection != 0;
################# OB and OS Levels
plot OverBoughtSell = Double.NaN;
OverBoughtSell.SetDefaultColor(Color.WHITE);
OverBoughtSell.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
OverBoughtSell.SetLineWeight(5);
OverBoughtSell.HideBubble();
OverBoughtSell.HideTitle();
plot OverBoughtSell2 = Double.NaN;
OverBoughtSell2.SetDefaultColor(Color.WHITE);
OverBoughtSell2.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
OverBoughtSell2.SetLineWeight(5);
OverBoughtSell2.HideBubble();
OverBoughtSell2.HideTitle();
plot OverBoughtSell3 = Double.NaN;
OverBoughtSell3.SetDefaultColor(Color.WHITE);
OverBoughtSell3.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
OverBoughtSell3.SetLineWeight(5);
OverBoughtSell3.HideBubble();
OverBoughtSell3.HideTitle();
plot OverBoughtSell4 = Double.NaN;
OverBoughtSell4.SetDefaultColor(Color.WHITE);
OverBoughtSell4.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
OverBoughtSell4.SetLineWeight(5);
OverBoughtSell4.HideBubble();
OverBoughtSell4.HideTitle();
plot OverBoughtBuy = Double.NaN;
OverBoughtBuy.SetDefaultColor(Color.WHITE);
OverBoughtBuy.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
OverBoughtBuy.SetLineWeight(5);
OverBoughtBuy.HideBubble();
OverBoughtBuy.HideTitle();
plot OverBoughtBuy2 = Double.NaN;
OverBoughtBuy2.SetDefaultColor(Color.WHITE);
OverBoughtBuy2.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
OverBoughtBuy2.SetLineWeight(5);
OverBoughtBuy2.HideBubble();
OverBoughtBuy2.HideTitle();
plot OverBoughtBuy3 = Double.NaN;
OverBoughtBuy3.SetDefaultColor(Color.WHITE);
OverBoughtBuy3.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
OverBoughtBuy3.SetLineWeight(5);
OverBoughtBuy3.HideBubble();
OverBoughtBuy3.HideTitle();
plot OverBoughtBuy4 = Double.NaN;
OverBoughtBuy4.SetDefaultColor(Color.WHITE);
OverBoughtBuy4.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
OverBoughtBuy4.SetLineWeight(5);
OverBoughtBuy4.HideBubble();
OverBoughtBuy4.HideTitle();
plot OverSoldSell = Double.NaN;
OverSoldSell.SetDefaultColor(Color.WHITE);
OverSoldSell.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
OverSoldSell.SetLineWeight(5);
OverSoldSell.HideBubble();
OverSoldSell.HideTitle();
plot OverSoldSell2 = Double.NaN;
OverSoldSell2.SetDefaultColor(Color.WHITE);
OverSoldSell2.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
OverSoldSell2.SetLineWeight(5);
OverSoldSell2.HideBubble();
OverSoldSell2.HideTitle();
plot OverSoldBuy = Double.NaN;
OverSoldBuy.SetDefaultColor(Color.WHITE);
OverSoldBuy.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
OverSoldBuy.SetLineWeight(5);
OverSoldBuy.HideBubble();
OverSoldBuy.HideTitle();
plot OverSoldBuy2 = Double.NaN;
OverSoldBuy2.SetDefaultColor(Color.WHITE);
OverSoldBuy2.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
OverSoldBuy2.SetLineWeight(5);
OverSoldBuy2.HideBubble();
OverSoldBuy2.HideTitle();
plot UpSignalDouble = Double.NaN;
UpSignalDouble.SetDefaultColor(Color.WHITE);
UpSignalDouble.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
UpSignalDouble.SetLineWeight(5);
UpSignalDouble.HideBubble();
UpSignalDouble.HideTitle();
plot UpSignalDouble2 = Double.NaN;
UpSignalDouble2.SetDefaultColor(Color.WHITE);
UpSignalDouble2.SetPaintingStrategy(PaintingStrategy.ARROW_UP);
UpSignalDouble2.SetLineWeight(5);
UpSignalDouble2.HideBubble();
UpSignalDouble2.HideTitle();
plot DownSignalDouble = Double.NaN;
DownSignalDouble.SetDefaultColor(Color.WHITE);
DownSignalDouble.SetPaintingStrategy(PaintingStrategy.ARROW_DOWN);
DownSignalDouble.SetLineWeight(5);
DownSignalDouble.HideBubble();
DownSignalDouble.HideTitle();
################# Slingshot & Strong Labels
def lastBuyBar = CompoundValue(1, if anyBuy then BarNumber() else lastBuyBar[1], 0);
def lastSellBar = CompoundValue(1, if anySell then BarNumber() else lastSellBar[1], 0);
def validZone = (SlowD <= 40) or (SlowD >= 60);
def bullSlingshotEvent = anyBuy and (BarNumber() - lastSellBar <= 2) and validZone;
def bearSlingshotEvent = anySell and (BarNumber() - lastBuyBar <= 2) and validZone;
def bullSlingshotSticky = CompoundValue(1, if bullSlingshotEvent then 1 else if anySell then 0 else bullSlingshotSticky[1], 0);
def bearSlingshotSticky = CompoundValue(1, if bearSlingshotEvent then 1 else if anyBuy then 0 else bearSlingshotSticky[1], 0);
AddLabel(yes,
    if bullSlingshotSticky and isStrong then "Strong Thrust *"
    else if bearSlingshotSticky and isStrong then "Strong Thrust *"
    else if bullSlingshotSticky then "Thrust *"
    else if bearSlingshotSticky then "Thrust *"
    else if isStrong then "Strong Thrust"
    else if thrust == 1 or thrust == -1 then "Thrust"
    else "",
    if thrust == 1 or bullSlingshotSticky then CreateColor(0, 191, 0)
    else if thrust == -1 or bearSlingshotSticky then Color.RED
    else Color.GRAY
);
################# Aligned Label
def BullCycle = SlowD > SlowD_X;
def BearCycle = SlowD < SlowD_X;
AddLabel((thrust == 1 and BullCycle) or (thrust == -1 and BearCycle), "Confirmed",
    if BullCycle then GlobalColor("Bull")
    else if BearCycle then GlobalColor("Bear")
    else GlobalColor("Neutral"));
def not_confirmed_thrust = !(thrust == 1 and BullCycle) and !(thrust == -1 and BearCycle);
AddLabel(not_confirmed_thrust, "Unconfirmed", Color.GRAY);
################# Extreme Label
def BullCycle2 = SlowD_X > 80;
def BearCycle2 = SlowD_X < 20;
AddLabel(BullCycle2 or BearCycle2, "Extreme", if BullCycle2 then GlobalColor("Bull2") else GlobalColor("Bear2"));
```

---

## Provenance addendum — 2026-07-30 operator upload (Monster MOMO deck)

Operator upload 2026-07-30 (in-session), Monster MOMO deck: two studies,
"Momentum Continuation" and "Momentum Reversal". A line-by-line diff against
the 2026-06-03 upload confirmed the supplied script text is **byte-identical**
to the blocks already pinned above as §4 (Momentum Continuation) and §5
(Momentum Reversal) — including source quirks such as
`MovingAverage(AverageType.SIMPLE,close, 20)` and `def PL= if low <= LowerBand`.
The script blocks are therefore NOT duplicated here: §4/§5 remain the single
canonical ground-truth copies, now carrying dual provenance (2026-06-03
verification upload; 2026-07-30 Monster MOMO deck upload).

What this upload establishes (it carried no new script text) is the Monster
MOMO deck ↔ script mapping for the sleeve roster: the `Monster-MOMO` (H1) and
`MOMO-intraday` (H0) systems in `docs/sleeves/catalog.md` are sourced by
§4 + §5, clearing their `blocked-on-source` status as of 2026-07-30. System
encoding remains pending the operator's trade-management spec (exit policy,
structure menu, DTE band, frequency) — per LOCK-034 D2, system/roster PRs are
their own ceremony.

Operator clarification 2026-07-31 (no script text; an entry-filter note, not an
upload): the Monster MOMO deck's chart also carries an EMA(8)-of-close
component beyond the two captured studies — the TOS **built-in**
MovAvgExponential ("like in TOS") — confirming the catalog thesis
"volume-driven momentum continuation above rising EMA8"; the mechanical entry
filter is continuation buy (§4) AND close above a rising EMA8, encoded
clean-room as `optionsr.indicators.tos.mov_avg_exponential`
(`above_rising`) with deck constant `length=8`.
