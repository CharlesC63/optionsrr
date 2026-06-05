# OptionsRR_TradeAssistant — GENERATED, do not edit by hand.
# Layer-2 execution companion for 0DTE. Paste onto your 3/5/15m $SPX (or SPY) chart.
#
# Decision aid -- NOT a signal. Target/time rules are descriptive (EXIT_PLAYBOOK); the N>=30 paper log is the only validator.
# Set entry_price + direction + entry_time when you take a trade. The +10.00-pt target
# and the stop line are drawn; minute-in-trade marks the 10-min and 60-min checkpoints.
# The VALIDATED stop is the entry BAR's low (long) / high (short) — set stop_offset to
# that distance manually (this study cannot read your fill bar).

declare upper;

input entry_price = 0.0;                       # your fill (0 = flat, nothing drawn)
input direction = {default long, short};       # trade direction
input entry_time = 0945;                       # HHMM you entered (for the minute counter)
input target_pts = 10.00;                       # +pts favorable target (EXIT_PLAYBOOK)
input stop_offset = 6.0;                        # SPX pts to the invalidation (entry-bar-low distance)

def isLong = direction == direction.long;
def inTrade = entry_price > 0;
def target = if isLong then entry_price + target_pts else entry_price - target_pts;
def stop = if isLong then entry_price - stop_offset else entry_price + stop_offset;

plot Entry = if inTrade then entry_price else Double.NaN;
Entry.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
Entry.SetDefaultColor(Color.GRAY);
Entry.SetLineWeight(1);

plot Target = if inTrade then target else Double.NaN;
Target.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
Target.SetDefaultColor(Color.GREEN);
Target.SetLineWeight(2);

plot Stop = if inTrade then stop else Double.NaN;
Stop.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);
Stop.SetDefaultColor(Color.RED);
Stop.SetLineWeight(2);

# --- minutes in trade + the 10-min / 60-min checkpoints (EXIT_PLAYBOOK time-stop ladder)
def secs = SecondsFromTime(entry_time);
def mins = Floor(secs / 60);
def mark10 = inTrade and mins >= 10;
def mark60 = inTrade and mins >= 60;
AddLabel(inTrade, "IN TRADE " + mins + " min" +
    (if mark60 then "  >=60: HARD MAX, FLATTEN" else if mark10 then "  >=10: check time-stop ladder" else ""),
    (if mark60 then Color.RED else if mark10 then Color.YELLOW else Color.LIGHT_GRAY));
AddLabel(inTrade, "TARGET +" + target_pts + " @ " + Round(target, 2) +
    " | STOP @ " + Round(stop, 2) + " (" + (if isLong then "long" else "short") + ")", Color.CYAN);

# --- touch alerts
Alert(inTrade and (if isLong then high >= target else low <= target),
    "TradeAssistant: +" + target_pts + " TARGET touched", Alert.BAR, Sound.Ring);
Alert(inTrade and (if isLong then low <= stop else high >= stop),
    "TradeAssistant: STOP touched (entry-bar invalidation)", Alert.BAR, Sound.Bell);
Alert(mark60, "TradeAssistant: 60-min HARD MAX — flatten (0DTE)", Alert.ONCE, Sound.Chimes);

AddLabel(yes, "Decision aid -- NOT a signal. Target/time rules are descriptive (EXIT_PLAYBOOK); the N>=30 paper log is the only validator.", Color.DARK_GRAY);
