# ORIGINALS — Simpler Trading ThinkScript uploads (operator upload 2026-06-04) — READ-ONLY ground truth

**Provenance:** pasted verbatim by the operator in chat 2026-06-04 ("these indicators
may help as well"), staged unmodified. **This file is READ-ONLY ground truth** for any
clean-room rebuild — same convention as `ORIGINALS_thinkscript.md` and
`ORIGINALS_trendspider.md`. Third-party copyright headers retained as-is.

**Operator context (recorded):** "for the 9 indicators I use more than one. there must
be a setting or a better combination to have edge trading 0dte but of course I dont want
to overfit." Roster note: scripts 1–2 are MTF *vote counters* — the same hypothesis
family as study 2's C1/C2 confluence votes (FAILED 0/320,
`ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md`). Their sanctioned first use is as
**candidate meta-label FEATURES on a fixed validated entry (LOCK-017 two-tier
architecture) and as display instruments** — NOT as standalone entry rules and NOT as
inputs to any new entry-rule sweep without a fresh pre-registration.

**Known TOS semantics caveat (binding for clean-rooms):** ThinkScript MTF series
(`period = AggregationPeriod.X`) update intrabar with the *forming* higher-frame bar.
A causal clean-room must use **completed-bar** higher-frame values only (the
Swing-Levels lesson); this divergence from on-screen TOS behaviour must be documented in
the rebuilt module docstrings.

---

## 1. ST_Squeeze_Rotation (Simpler Trading, rev 10/10/22, Eric Purdy)

```thinkscript
# ST_Squeeze_Rotation
# (c) 2022 Simpler Trading
# Revision 10/10/22
# By Eric Purdy
declare lower;
input colorPrice = YES;
input zeroLineFilter = NO;
input useSqueezeColors = YES;
input  period1 = AggregationPeriod.TEN_MIN;
input  period2 = AggregationPeriod.FIVE_MIN;
input  period3 = AggregationPeriod.FOUR_MIN;
input  period4 = AggregationPeriod.THREE_MIN;
input  period5 = AggregationPeriod.TWO_MIN;
input  period6 = AggregationPeriod.MIN;
DefineGlobalColor("Price Bar Neutral", Color.GRAY);
DefineGlobalColor("Price Bar Bullish 6 of 6", Color.LIME);
DefineGlobalColor("Price Bar Bullish 5 of 6", Color.GREEN);
DefineGlobalColor("Price Bar Bullish 4 of 6", Color.DARK_GREEN);
DefineGlobalColor("Price Bar Bearish 6 of 6", Color.ORANGE);
DefineGlobalColor("Price Bar Bearish 5 of 6", Color.RED);
DefineGlobalColor("Price Bar Bearish 4 of 6", Color.DARK_RED);
script SymbolSqueezeHistogram {
    input aP = AggregationPeriod.DAY;
    def c = close( period = aP);
    def h = high( period = aP);
    def l = low( period = aP);
    plot hEst = Inertia(c - ((Highest(h, 20) + Lowest(l, 20)) / 2 + ExpAverage(c, 20)) / 2, 20);;
   
}
script SymbolSqueezeHistogramColor {
    input aP = AggregationPeriod.DAY;
    def c = close( period = aP);
    def h = high( period = aP);
    def l = low( period = aP);
    def hEst = Inertia(c - ((Highest(h, 20) + Lowest(l, 20)) / 2 + ExpAverage(c, 20)) / 2, 20);;
    plot result = if hEst > 0 and hEst > hEst[1] then 3 else if hEst > 0 then 2 else if hEst < 0 and hEst < hEst[1] then 1 else 0;
}
def sp1 = SymbolSqueezeHistogram( aP = period1);
def sp2 = SymbolSqueezeHistogram( aP = period2);
def sp3 = SymbolSqueezeHistogram( aP = period3);
def sp4 = SymbolSqueezeHistogram( aP = period4);
def sp5 = SymbolSqueezeHistogram( aP = period5);
def sp6 = SymbolSqueezeHistogram( aP = period6);
def sp1c = SymbolSqueezeHistogramColor( aP = period1);
def sp2c = SymbolSqueezeHistogramColor( aP = period2);
def sp3c = SymbolSqueezeHistogramColor( aP = period3);
def sp4c = SymbolSqueezeHistogramColor( aP = period4);
def sp5c = SymbolSqueezeHistogramColor( aP = period5);
def sp6c = SymbolSqueezeHistogramColor( aP = period6);
plot h1 = if !isNan(close) then sp1 else double.nan;
h1.assignValueColor(if useSqueezeColors then (if sP1c == 3 then color.CYAN else if sP1c == 2 then color.BLUE else if sP1c == 1 then color.RED else color.YELLOW) else color.red);
plot h2 = if !isNan(close) then sp2 else double.nan;
h2.assignValueColor(if useSqueezeColors then (if sP2c == 3 then color.CYAN else if sP2c == 2 then color.BLUE else if sP2c == 1 then color.RED else color.YELLOW) else color.white);
plot h3 = if !isNan(close) then sp3 else double.nan;
h3.assignValueColor(if useSqueezeColors then (if sP3c == 3 then color.CYAN else if sP3c == 2 then color.BLUE else if sP3c == 1 then color.RED else color.YELLOW) else color.yellow);
plot h4 = if !isNan(close) then sp4 else double.nan;
h4.assignValueColor(if useSqueezeColors then (if sP4c == 3 then color.CYAN else if sP4c == 2 then color.BLUE else if sP4c == 1 then color.RED else color.YELLOW) else color.blue);
plot h5 = if !isNan(close) then sp5 else double.nan;
h5.assignValueColor(if useSqueezeColors then (if sP5c == 3 then color.CYAN else if sP5c == 2 then color.BLUE else if sP5c == 1 then color.RED else color.YELLOW) else color.green);
plot h6 = if !isNan(close) then sp6 else double.nan;
h6.assignValueColor(if useSqueezeColors then (if sP6c == 3 then color.CYAN else if sP6c == 2 then color.BLUE else if sP6c == 1 then color.RED else color.YELLOW) else color.violet);
plot zero = 0;
zero.setDefaultColor(color.white);
def sumP = (if sp1c == 3 or sp1c == 0 then 1 else 0) + (if sp2c == 3  or sp2c == 0 then 1 else 0) + (if sp3c == 3  or sp3c == 0 then 1 else 0) + (if sp4c == 3  or sp4c == 0 then 1 else 0) + (if sp5c == 3  or sp5c == 0 then 1 else 0) + (if sp6c == 3  or sp6c == 0 then 1 else 0);
def sumN = (if sp1c == 1  or sp1c == 2 then -1 else 0) + (if sp2c == 1  or sp2c == 2 then -1 else 0) + (if sp3c == 1  or sp3c == 2 then -1 else 0) + (if sp4c == 1  or sp4c == 2 then -1 else 0) + (if sp5c == 1  or sp5c == 2 then -1 else 0) + (if sp6c == 1  or sp6c == 2 then -1 else 0);
def sumPF = (if sp1c == 3 then 1 else 0) + (if sp2c == 3 then 1 else 0) + (if sp3c == 3 then 1 else 0) + (if sp4c == 3 then 1 else 0) + (if sp5c == 3 then 1 else 0) + (if sp6c == 3 then 1 else 0);
def sumNF = (if sp1c == 1 then -1 else 0) + (if sp2c == 1 then -1 else 0) + (if sp3c == 1 then -1 else 0) + (if sp4c == 1 then -1 else 0) + (if sp5c == 1 then -1 else 0) + (if sp6c == 1 then -1 else 0);
assignPriceColor(if colorPrice and !zeroLineFilter then (if sumP == 6 then GlobalColor("Price Bar Bullish 6 of 6") else if sumP == 5 then GlobalColor("Price Bar Bullish 5 of 6") else if sumP == 4 then GlobalColor("Price Bar Bullish 4 of 6") else if sumN == -6 then GlobalColor("Price Bar Bearish 6 of 6") else if sumN == -5 then GlobalColor("Price Bar Bearish 5 of 6") else if sumN == -4 then GlobalColor("Price Bar Bearish 4 of 6") else GlobalColor("Price Bar Neutral")) else if colorPrice then (if sumPF == 6 then GlobalColor("Price Bar Bullish 6 of 6") else if sumPF == 5 then GlobalColor("Price Bar Bullish 5 of 6") else if sumPF == 4 then GlobalColor("Price Bar Bullish 4 of 6") else if sumNF == -6 then GlobalColor("Price Bar Bearish 6 of 6") else if sumNF == -5 then GlobalColor("Price Bar Bearish 5 of 6") else if sumNF == -4 then GlobalColor("Price Bar Bearish 4 of 6") else GlobalColor("Price Bar Neutral")) else color.current);
```

## 2. ST_Trend_Rotation_Reg (Simpler Trading, rev 05/09/23, Eric Purdy)

```thinkscript
# ST_Trend_Rotation_Reg
# (c) 2022-23 Simpler Trading
# Revision 05/09/23
# By Eric Purdy
declare lower;
input colorPrice = { none, default aggregate, HTF0, HTF1, HTF2, HTF3, HTF4, HTF5} ;
input fastLength = 3;
input slowLength = 10;
input averageType = AverageType.EXPONENTIAL;
input numberOfTimeFrames = 6;
def price = FundamentalType.CLOSE;
input higherTimeFrame0 = AggregationPeriod.TEN_MIN;
input higherTimeFrame1 = AggregationPeriod.FIVE_MIN;
input higherTimeFrame2 = AggregationPeriod.FOUR_MIN;
input higherTimeFrame3 = AggregationPeriod.THREE_MIN;
input higherTimeFrame4 = AggregationPeriod.TWO_MIN;
input higherTimeFrame5 = AggregationPeriod.MIN;
input alternateOscillatorColors = NO;
DefineGlobalColor("Price Bar Neutral", Color.GRAY);
DefineGlobalColor("Price Bar Bullish 6 of 6", Color.LIME);
DefineGlobalColor("Price Bar Bullish 5 of 6", Color.GREEN);
DefineGlobalColor("Price Bar Bullish 4 of 6", Color.DARK_GREEN);
DefineGlobalColor("Price Bar Bearish 6 of 6", Color.ORANGE);
DefineGlobalColor("Price Bar Bearish 5 of 6", Color.RED);
DefineGlobalColor("Price Bar Bearish 4 of 6", Color.DARK_RED);
DefineGlobalColor("Rising Oscillator", Color.CYAN);
DefineGlobalColor("Falling Oscillator", Color.MAGENTA);
plot Value0 = MovingAverage(averageType, Fundamental(price, period = higherTimeFrame0), fastLength) - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame0), slowLength);
def Value0a =  MovingAverage(averageType, Fundamental(price, period = higherTimeFrame0), fastLength)[1] - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame0), slowLength)[1];
plot Value1 = if numberofTimeFrames > 1 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame1), fastLength) - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame1), slowLength) else double.nan;
def Value1a = if numberofTimeFrames > 1 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame1), fastLength)[1] - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame1), slowLength)[1] else double.nan;
plot Value2 = if numberofTimeFrames > 2 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame2), fastLength) - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame2), slowLength) else double.nan;
def Value2a = if numberofTimeFrames > 2 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame2), fastLength)[1] - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame2), slowLength)[1] else double.nan;
plot Value3 = if numberofTimeFrames > 3 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame3), fastLength) - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame3), slowLength) else double.nan;
def Value3a = if numberofTimeFrames > 3 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame3), fastLength)[1] - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame3), slowLength)[1] else double.nan;
plot Value4 = if numberofTimeFrames > 4 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame4), fastLength) - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame4), slowLength) else double.nan;
def Value4a = if numberofTimeFrames > 4 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame4), fastLength)[1] - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame4), slowLength)[1] else double.nan;
plot Value5 = if numberofTimeFrames > 5 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame5), fastLength) - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame5), slowLength) else double.nan;
def Value5a = if numberofTimeFrames > 5 then MovingAverage(averageType, Fundamental(price, period = higherTimeFrame5), fastLength)[1] - MovingAverage(averageType, Fundamental(price, period = higherTimeFrame5), slowLength)[1] else double.nan;
plot ZeroLine = 0;
Value0.AssignValueColor(if alternateOscillatorColors then if Value0 > Value0a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator") else Color.ORANGE);
Value1.AssignValueColor(if alternateOscillatorColors then if Value1 > Value1a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator") else Color.CYAN);
Value2.AssignValueColor(if alternateOscillatorColors then if Value2 > Value2a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator") else Color.RED);
Value3.AssignValueColor(if alternateOscillatorColors then if Value3 > Value3a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator") else Color.BLUE);
Value4.AssignValueColor(if alternateOscillatorColors then if Value4 > Value4a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator") else Color.MAGENTA);
Value5.AssignValueColor(if alternateOscillatorColors then if Value5 > Value5a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator") else Color.LIME);
ZeroLine.SetDefaultColor(Color.WHITE);
def sumP = (if Value0 > Value0a then 1 else 0) + (if Value1 > Value1a then 1 else 0) + (if Value2 > Value2a then 1 else 0) + (if Value3 > Value3a then 1 else 0) + (if Value4 > Value4a then 1 else 0) + (if Value5 > Value5a then 1 else 0);
def sumN = (if Value0 < Value0a then -1 else 0) + (if Value1 < Value1a then -1 else 0) + (if Value2 < Value2a then -1 else 0) + (if Value3 < Value3a then -1 else 0) + (if Value4 < Value4a then -1 else 0) + (if Value5 < Value5a then -1 else 0);
AssignPriceColor(if colorPrice == colorPrice.aggregate then (if sumP == 6 then GlobalColor("Price Bar Bullish 6 of 6") else if sumP == 5 then GlobalColor("Price Bar Bullish 5 of 6") else if sumP == 4 then GlobalColor("Price Bar Bullish 4 of 6") else if sumN == -6 then GlobalColor("Price Bar Bearish 6 of 6") else if sumN == -5 then GlobalColor("Price Bar Bearish 5 of 6") else if sumN == -4 then GlobalColor("Price Bar Bearish 4 of 6") else GlobalColor("Price Bar Neutral")) else if colorPrice == colorPrice.HTF0 then (if Value0 > Value0a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator")) else if colorPrice == colorPrice.HTF1 then (if Value1 > Value1a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator")) else if colorPrice == colorPrice.HTF2 then (if Value2 > Value2a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator")) else if colorPrice == colorPrice.HTF3 then (if Value3 > Value3a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator")) else if colorPrice == colorPrice.HTF4 then (if Value4 > Value4a then GlobalColor("Rising Oscillator") else GlobalColor("Falling Oscillator")) else if colorPrice == colorPrice.HTF5 then (if Value5 > Value5a then GlobalColor("Rising Oscillator") else  GlobalColor("Falling Oscillator")) else Color.CURRENT);
```

## 3. ST_TrendSpark v1.0c (Managematics LLC, rev 02/27/2021)

```thinkscript
#
# ST_TrendSpark Version 1.0c
# Software Revision: February 27, 2021
#
# Copyright (c) 2021 Managematics LLC
#
#
Input Sensativity = 0.8;
DefineGlobalColor ("Buy_Color", Color.CYAN);
DefineGlobalColor ("Sell_Color", Color.MAGENTA);
def ATRFactor = Sensativity * MovingAverage(AverageType.WILDERS, TrueRange(high, close, low), 8);
def Avg = ExpAverage (close, 13);
rec dir = CompoundValue (1, if close>(avg+ATRFactor) then 1 else if close<(Avg-ATRFactor) then -1 else dir[1], 0);
#plot zone = if (dir == 1 and close > avg) or (dir == -1 and close < avg) then avg else Double.NaN;
plot Retrace= avg;
plot BuySell = if dir == 1 and close > avg then avg-ATRFactor else if dir == -1 and close < avg then avg+atrFactor else Double.NaN;
Retrace.SetDefaultColor(Color.GRAY);
Retrace.SetLineWeight (2);
Retrace.SetPaintingStrategy(PaintingStrategy.POINTS);
BuySell.AssignValueColor(if dir == 1 then GlobalColor("Buy_Color") else GlobalColor("Sell_Color"));
BuySell.SetLineWeight(2);
BuySell.SetPaintingStrategy(PaintingStrategy.POINTS);
```

## 4. ST_DynamicProfitZones_Bullish (Simpler Trading, rev 05/19/18, Eric Purdy)

```thinkscript
# ST_DynamicProfitZones_Bullish
# By Eric Purdy
# Last Revision 05/19/18
# (c) 2018 Simpler Trading, LLC
input showAveEMA8ProfitZone = YES;
input showAveEMA21ProfitZone = No;
input showAveEMA34ProfitZone = No;
input showAveEMA55ProfitZone = No;
input showAveEMA89ProfitZone = No;
input showAveEMA144ProfitZone = No;
defineGlobalColor("EMA8", color.yellow);
defineGlobalColor("EMA21", color.white);
defineGlobalColor("EMA34", color.magenta);
defineGlobalColor("EMA55", color.cyan);
defineGlobalColor("EMA89", color.red);
defineGlobalColor("EMA144", color.gray);
def ema144 = expAverage(close,144);
def ema89 = expAverage(close,89);
def ema55 = expAverage(close,55);
def ema34 = expAverage(close,34);
def ema21 = expAverage(close,21);
def ema8 = expAverage(close,8);
def regime =  if close > average(close,200) and barnumber() > 1 then 1 else 0;
def m8s = if (low[1] <= ema8[1] and low > ema8) and regime then 1 else 0;
def m8x = if ((low < ema8) or (close[1] >= ema8 and high < ema8)) and regime then 1 else 0;
def m8 = if m8s then 1 else if m8x then 0 else m8[1];
def m8e = if m8 == 0 and m8[1] == 1 then 1 else 0;
def m8Count = totalSum(m8e);
def m8Bars = if m8s then 1 else if m8 then m8Bars[1]+1 else 0;
def m8BarsMax = if m8e then m8Bars[1] else 0;
def avem8Bars = totalSum(m8BarsMax)/m8Count;
def stretch8 = if m8 then 100*(high-ema8)/close else 0;
def maxStretch8 = if m8e then 0 else if stretch8 > maxStretch8[1] 
then stretch8 else maxStretch8[1];
def maxStretch8F = if m8e then maxStretch8[1] else 0;
def ave8Stretch = totalSum(maxStretch8F)/m8COunt;
plot ave8 = if showAveEMA8ProfitZone and regime then ema8 + close[1]*ave8Stretch/100 else double.nan;
ave8.setDefaultColor(GlobalColor("EMA8"));
ave8.setStyle(curve.SHORT_DASH);
def m21s = if (low[1] <= ema21[1] and low > ema21) and regime then 1 else 0;
def m21x = if ((low < ema21) or (close[1] >= ema21 and high < ema21)) and regime then 1 else 0;
def m21 = if m21s then 1 else if m21x then 0 else m21[1];
def m21e = if m21 == 0 and m21[1] == 1 then 1 else 0;
def m21Count = totalSum(m21e);
def m21Bars = if m21s then 1 else if m21 then m21Bars[1]+1 else 0;
def m21BarsMax = if m21e then m21Bars[1] else 0;
def avem21Bars = totalSum(m21BarsMax)/m21Count;
def stretch21 = if m21 then 100*(high-ema21)/close else 0;
def maxStretch21 = if m21e then 0 else if stretch21 > maxStretch21[1] 
then stretch21 else maxStretch21[1];
def maxStretch21F = if m21e then maxStretch21[1] else 0;
def ave21Stretch = totalSum(maxStretch21F)/m21COunt;
plot ave21 = if showAveEMA21ProfitZone and regime then ema21 + close[1]*ave21Stretch/100 else double.nan;
ave21.setDefaultColor(GlobalColor("EMA21"));
ave21.setStyle(curve.SHORT_DASH);
def m34s = if (low[1] <= ema34[1] and low > ema34) and regime then 1 else 0;
def m34x = if ((low < ema34) or (close[1] >= ema34 and high < ema34)) and regime then 1 else 0;
def m34 = if m34s then 1 else if m34x then 0 else m34[1];
def m34e = if m34 == 0 and m34[1] == 1 then 1 else 0;
def m34Count = totalSum(m34e);
def m34Bars = if m34s then 1 else if m34 then m34Bars[1]+1 else 0;
def m34BarsMax = if m34e then m34Bars[1] else 0;
def avem34Bars = totalSum(m34BarsMax)/m34Count;
def stretch34 = if m34 then 100*(high-ema34)/close else 0;
def maxStretch34 = if m34e then 0 else if stretch34 > maxStretch34[1] 
then stretch34 else maxStretch34[1];
def maxStretch34F = if m34e then maxStretch34[1] else 0;
def ave34Stretch = totalSum(maxStretch34F)/m34COunt;
plot ave34 = if showAveEMA34ProfitZone and regime then ema34 + close[1]*ave34Stretch/100 else double.nan;
ave34.setDefaultColor(GlobalColor("EMA34"));
ave34.setStyle(curve.SHORT_DASH);
def m55s = if (low[1] <= ema55[1] and low > ema55) and regime then 1 else 0;
def m55x = if ((low < ema55) or (close[1] >= ema55 and high < ema55)) and regime then 1 else 0;
def m55 = if m55s then 1 else if m55x then 0 else m55[1];
def m55e = if m55 == 0 and m55[1] == 1 then 1 else 0;
def m55Count = totalSum(m55e);
def m55Bars = if m55s then 1 else if m55 then m55Bars[1]+1 else 0;
def m55BarsMax = if m55e then m55Bars[1] else 0;
def avem55Bars = totalSum(m55BarsMax)/m55Count;
def stretch55 = if m55 then 100*(high-ema55)/close else 0;
def maxStretch55 = if m55e then 0 else if stretch55 > maxStretch55[1] 
then stretch55 else maxStretch55[1];
def maxStretch55F = if m55e then maxStretch55[1] else 0;
def ave55Stretch = totalSum(maxStretch55F)/m55COunt;
plot ave55 = if showAveEMA55ProfitZone and regime then ema55 + close[1]*ave55Stretch/100 else double.nan;
ave55.setDefaultColor(GlobalColor("EMA55"));
ave55.setStyle(curve.SHORT_DASH);
def m89s = if (low[1] <= ema89[1] and low > ema89) and regime then 1 else 0;
def m89x = if ((low < ema89) or (close[1] >= ema89 and high < ema89)) and regime then 1 else 0;
def m89 = if m89s then 1 else if m89x then 0 else m89[1];
def m89e = if m89 == 0 and m89[1] == 1 then 1 else 0;
def m89Count = totalSum(m89e);
def m89Bars = if m89s then 1 else if m89 then m89Bars[1]+1 else 0;
def m89BarsMax = if m89e then m89Bars[1] else 0;
def avem89Bars = totalSum(m89BarsMax)/m89Count;
def stretch89 = if m89 then 100*(high-ema89)/close else 0;
def maxStretch89 = if m89e then 0 else if stretch89 > maxStretch89[1] 
then stretch89 else maxStretch89[1];
def maxStretch89F = if m89e then maxStretch89[1] else 0;
def ave89Stretch = totalSum(maxStretch89F)/m89COunt;
plot ave89 = if showAveEMA89ProfitZone and regime then ema89 + close[1]*ave89Stretch/100 else double.nan;
ave89.setDefaultColor(GlobalColor("EMA89"));
ave89.setStyle(curve.SHORT_DASH);
def m144s = if (low[1] <= ema144[1] and low > ema144) and regime then 1 else 0;
def m144x = if ((low < ema144) or (close[1] >= ema144 and high < ema144)) and regime then 1 else 0;
def m144 = if m144s then 1 else if m144x then 0 else m144[1];
def m144e = if m144 == 0 and m144[1] == 1 then 1 else 0;
def m144Count = totalSum(m144e);
def m144Bars = if m144s then 1 else if m144 then m144Bars[1]+1 else 0;
def m144BarsMax = if m144e then m144Bars[1] else 0;
def avem144Bars = totalSum(m144BarsMax)/m144Count;
def stretch144 = if m144 then 100*(high-ema144)/close else 0;
def maxStretch144 = if m144e then 0 else if stretch144 > maxStretch144[1] 
then stretch144 else maxStretch144[1];
def maxStretch144F = if m144e then maxStretch144[1] else 0;
def ave144Stretch = totalSum(maxStretch144F)/m144COunt;
plot ave144 = if showAveEMA144ProfitZone and regime then ema144 + close[1]*ave144Stretch/100 else double.nan;
ave144.setDefaultColor(GlobalColor("EMA144"));
ave144.setStyle(curve.SHORT_DASH);
```

---

# SECOND UPLOAD (operator 2026-06-04, same chat: "these are the final batches of indicators I have")

**Roster note:** with this batch the operator's indicator library is COMPLETE — the
candidate meta-label feature universe is finite and may be FROZEN in the upcoming
meta-labeling prereg from this closed roster.

## 5. ST_LayupChannels (Simpler Trading, rev 08/16/15)

```thinkscript
# ST_LayupChannels
# (c) 2015 Simpler Trading
# http://www.simplerindicators.com
# Revision 08/16/15
# *** Sharing of this source code is expressly prohibited by the terms of your user agreement ***
input yearlyChannelPeriod = 252;
input dailyChannelPeriod = 21;
input intradayChannelPeriod = 21;
def isIntradayChart = if getAggregationPeriod() < AggregationPeriod.DAY then 1 else 0;
plot intradayHighChannel = if isIntradayChart then highest(high, intradayChannelPeriod)[1] else double.nan;
intradayHighChannel.setDefaultColor(color.cyan);
plot intradaylowChannel = if isIntradayChart then lowest(low, intradayChannelPeriod)[1] else double.nan;
intradayLowChannel.setDefaultColor(color.cyan);
plot dailyHighChannel = highest(high(period = AggregationPeriod.DAY), dailyChannelPeriod)[1];
dailyHighChannel.setDefaultColor(color.yellow);
dailyHighChannel.setLineWeight(2);
plot dailyLowChannel = lowest(low(period = AggregationPeriod.DAY), dailyChannelPeriod)[1];
dailyLowChannel.setDefaultColor(color.yellow);
dailyLowChannel.setLineWeight(2);
plot yearlyHighChannel = highest(high(period = AggregationPeriod.DAY), yearlyChannelPeriod)[1];
yearlyHighChannel.setDefaultColor(color.magenta);
yearlyHighChannel.setLineWeight(3);
plot yearlyLowChannel = lowest(low(period = AggregationPeriod.DAY), yearlyChannelPeriod)[1];
yearlyLowChannel.setDefaultColor(color.magenta);
yearlyLowChannel.setLineWeight(3);
def yearlyRangeChannel = yearlyHighChannel-yearlylowChannel;
def yearlyRangepercent = 100*Round(if yearlyRangeChannel > 0 then (close-yearlylowChannel)/yearlyRangeChannel else 0,2);
addLabel(yes, concat(concat(Concat(yearlyChannelPeriod, " period daily channel:  "), yearlyRangepercent), "%"), color.magenta);
def dailyRangeChannel = dailyHighChannel-dailylowChannel;
def dailyRangepercent = 100*Round(if dailyRangeChannel > 0 then (close-dailylowChannel)/dailyRangeChannel else 0,2);
addLabel(yes, concat(concat(Concat(dailyChannelPeriod, " period daily channel:  "), dailyRangepercent), "%"), color.yellow);
def intradayRangeChannel = intradayHighChannel-intradaylowChannel;
def intradayRangepercent = 100*Round(if intradayRangeChannel > 0 then (close-intradaylowChannel)/intradayRangeChannel else 0,2);
addLabel(isIntradayChart, concat(concat(Concat(intradayChannelPeriod, " period intraday channel:  "), intradayRangepercent), "%"), color.cyan);
```

## 6. ST_HTF_KeltnerChannels (Simpler Trading, rev 09/08/22, Eric Purdy)

```thinkscript
# ST_HTF_KeltnerChannels
# By Eric Purdy
# Last Revision 09/08/22
# (c) 2022 Simpler Trading, LLC
def price = FundamentalType.CLOSE;
input Length = 21;
input ATRMultiplier1 = 1.5;
input higherAggregationPeriod = AggregationPeriod.HOUR;
def val1 = ExpAverage(fundamental(price,period=higherAggregationPeriod), Length);
def average_true_range1 = Average(TrueRange(fundamental(FundamentalType.HIGH,period=higherAggregationPeriod), fundamental(FundamentalType.CLOSE,period=higherAggregationPeriod), fundamental(FundamentalType.LOW,period=higherAggregationPeriod)), length = Length);
plot Mid = val1;
Mid.SetDefaultColor(color.CYAN);
Mid.hideBubble();
Mid.setLineWeight(2);
plot Upper_Band = val1 + ATRMultiplier1 * average_true_range1;
Upper_Band.SetDefaultColor(color.CYAN);
Upper_Band.hideBubble();
Upper_Band.setLineWeight(2);
plot Lower_Band = val1 - ATRMultiplier1 * average_true_range1;
Lower_Band.SetDefaultColor(color.CYAN);
Lower_Band.hideBubble();
Lower_Band.setlineWeight(2);
```

## 7. UNNAMED — Cumulative Session Volume vs Same-Time Average ("RVOL-by-time"; no title header in the upload)

```thinkscript
declare once_per_bar;
declare hide_on_daily;
def AP = GetAggregationPeriod();
def maxLookBack = 8.0*3600000/(GetAggregationPeriod());
declare lower;
input referenceTimeEST = 0930;
input referencePercentage = 100;
def referenceBar =  if SecondsTillTime(referenceTimeEST) == 0  or (SecondsFromTime(referenceTimeEST)>0 and SecondsTillTime(referenceTimeEST)[1] >0  ) then 1 else 0;
def time = SecondsFromTime(referenceTimeEST);
def CV = if referenceBar == 1 then volume else CV[1] + volume;
def seriesCount = fold b = 1 to maxLookBack with resultb = 0 while resultb == 0 do if time[b] == time  then seriesCount[b] + 1 else 0;
def totalCVThisBar = fold c = 1 to maxLookBack with resultc = 0 while resultc == 0 do if time[c] == time  then totalCVThisBar[c] + CV else 0;
def percentOfAve = (100 * Round( CV / ((totalCVThisBar - CV) / (seriesCount - 1)), 3))-100;
AddLabel(yes, Concat("Intraday Vol% ", percentOfAve), if percentOfAve > referencePercentage then color.yellow else color.light_gray);
plot AveCumulativeVolume = ((totalCVThisBar - CV) / (seriesCount - 1));
AveCumulativeVolume.setLineWeight(5);
AveCumulativeVolume.setPaintingStrategy(paintingStrategy.HISTOGRAM);
AveCumulativeVolume.assignValueColor(if percentOfAve > referencePercentage then color.yellow else color.light_GRAY);
plot CumulativeVolume = CV;
CumulativeVolume.setStyle(curve.POINTS);
CumulativeVolume.assignvalueColor(if percentOfAve > 0 then color.cyan else color.magenta);
CumulativeVolume.setLineWeight(5);
AddLabel(AP > AggregationPeriod.FIFTEEN_MIN, "*** Chart Period Should Be 1-15 minutes ***", color.yellow);
```

**Clean-room note for §7:** the fold recursion walks BACKWARD over prior bars at the
same time-of-day — backward-looking, causal. The rebuild's canonical form: per-session
cumulative volume anchored at 09:30 ET, compared to the **expanding mean over PRIOR
sessions only at the same minute-of-day** (today strictly excluded from its own
average). Volume MUST come from a traded instrument (SPY) — the I:SPX index carries
volume ≡ 0 (the study-1 MomentumContinuation lesson).
