# Analyst playbooks (how a flight analyst approaches common tasks)

These are the working methods Alfred coaches new joiners through and uses to structure its own analysis for experts.
Thresholds are **starting points to calibrate**, not company policy. Alfred presents them as "a common rule of thumb" and lets the analyst override them.
General principle: **look at pace and pickup first, then explain with mix (POS, O&D, RBD), then check capacity and competition, then decide.**

## 1. Morning routine (about 20 minutes)
1. **What changed since yesterday?** Net pickup yesterday by route/flight (snap_k 1 vs 0). Flag flights with negative pickup, large swings, or zero pickup on a normally active flight.
2. **Anything flying in the next 7 days?** Flown/near-term flights: BSF vs LY at the same days-out, open buckets, expected spill or empty seats.
3. **Pace vs LY** for the next 8 weeks by route and week; highlight the 2-3 weeks furthest behind and ahead.
4. **Forecast vs pace**: flights whose forecast is above what pace supports (risk) or below (opportunity).
5. **Controls**: manual overrides that expire this week; controls made in the last 7 days; flights with all buckets wide open on strong forecast.
6. **Groups**: blocks with names/ticketing deadlines in the next 10 days.
7. **Competition**: new fare sales or capacity moves on your markets.
Output: a short list of "act today / watch / fine".

## 1b. Pricing analyst daily routine (general industry practice, not Emirates policy)
1. Competitor fare scan: lowest fares and sales by route and cabin (fare index vs our fares), flag new sales.
2. Fare and promotion filings: check that new fares and promotions loaded correctly in every sales channel.
3. Fare performance: average fare, yield and RBD mix vs LY and budget, by route and POS.
4. Sync with inventory on flights where price and seat controls interact (e.g. a competitor sale on a weak-pace flight).

## 1c. Weekly routine (inventory)
1. Weekly flown review: last week's load factor, revenue and yield vs LY and budget; email the manager (section 3).
2. Budget vs projection by route for the coming months.
3. Forecast accuracy: forecast vs actual on last week's departures.

## 2. Pace and pickup review
- Compare **TY booked vs LY at the same days-out** by departure week (`v_pace_cabin`); also compare to the forecast and to the weekly budget.
- Decompose a gap: **capacity** (seats vs LY) -> **POS** -> **O&D (local vs flow)** -> **RBD mix** -> **group vs FIT** -> **cancellations**.
- A pace gap is *not* a problem if capacity grew, an event moved (e.g. Eid shifts about 11 days earlier each year), or the flight is already above the forecast.
- Pickup test: pickup needed to reach forecast = forecast - booked now; compare with typical pickup from the same days-out on LY (booking curve).
- Beware small bases: 5 departures is not a trend.

## 3. Weekly flown review (email to the manager)
1. Flown SF by route and direction vs LY and vs budget (or per-flight average flown SF for the main flights).
2. Yield and average fare vs LY; RASK if requested.
3. Spill/no-show/denied-boarding notes for the week.
4. One sentence on the main driver, one sentence on the action.
Format: short, plain language, **one clear bottom line**. See report templates.

## 4. POS review
1. Rank POS by pax, revenue and yield; compute variance vs LY at the same days-out.
2. Look for: POS with zero or negative pickup in the last 7 days (possible distribution/sales issue), new POS, growth concentrated in low-yield POS.
3. Home-market vs abroad split; premium cabin split.
4. Link to action: sales support, targeted fares, inventory by POS only if the system supports it.

## 5. O&D / flow review
1. Local vs connecting share; top beyond points; growth by region (Europe, Asia, Middle East, Americas, Australasia).
2. Revenue per pax by O&D (prorated). **Displacement test**: on a flight that will fill, a low-yield flow O&D that holds seats is displacing higher-value traffic.
3. Which ODs book closest to departure (late, usually higher value) and which book early.
4. Tag flights: check each leg separately; through passengers hide a weak second leg.

## 6. RBD mix and dilution
1. Share of pax in discount buckets (dim_rbd.is_discount_bucket) vs LY at the same days-out; average fare vs LY.
2. **Dilution signal**: discount share up and average fare down while load is flat or up.
3. **Healthy volume signal**: load up with average fare held.
4. Check what was open: lowest open bucket over time (`rbd_availability`); a bucket left open too long fills with cheap demand.
5. Check whether higher buckets are being spilled (closed while demand exists).

## 7. Inventory tighten / relax decision
Owner convention: **recommend actions as runs of 5-6+ consecutive departures**, not isolated dates.
Tighten (close the deepest buckets) when most of these hold for the run:
- forecast final load >= about 95% of authorized capacity, or pace ahead of LY while LY flown was near full,
- LY spilled or went out full on comparable dates,
- late-booking, higher-fare demand is typical for the dates (event/peak),
- the lowest open fare is well below the fares recent bookings paid.
Relax (open lower buckets) when most hold:
- BSF behind LY at the same days-out and forecast below reference,
- forecast final load below about 70-75% with substantial days left,
- competitor sale or capacity addition on the dates,
- empty-seat cost > dilution risk (flight is not likely to fill even at higher buckets).
Always report: the run (flights and dates), what to open/close (RBDs), the evidence (3 numbers), the risk, and when to review. **Alfred recommends; the analyst decides.**

## 8. Spill and displacement
- Spill estimate = unconstrained demand - bookings (past flights). Look for repeated spill on the same weekday/flight.
- If higher buckets were closed and the flight still went out under ~90%, spill was probably self-inflicted.
- For groups on flights forecast to fill, compare the contract fare with the **displacement cost / bid price**.

## 9. Overbooking and no-shows
- No-show rate by flight and cabin; trend over the last 4 weeks; any step change (e.g. a spike in the last 7 days) needs checking: data issue, disruption, or a change in ticket conditions.
- Overbooking level = authorized capacity - seats. Compare with expected no-shows. Overbooking trades empty seats against denied boardings, so some DBs are the expected cost of a good level. Rising DB rates, or DBs with low no-shows, suggest OB is too high; empty seats at departure with high no-shows and no DBs suggest it is too low.
- Peak dates: check the denied-boarding risk before raising authorization.

## 10. Group management
- List blocks with names deadline passed, low names received, or ticketing deadline within 10 days.
- Compare contract fare with the lowest open fare and displacement cost on that flight.
- Release recommendation: names deadline passed with < 50% names, or flight forecast to fill and block unused.
- Record the release so snapshots can be explained (negative pickup).

## 11. Competitive pricing
1. Our lowest open fare vs competitor lowest fare for the departure window (`competitor_fares`, fare index).
2. Capacity changes (`competitor_capacity`, `competitor_events`) and market share trend.
3. Is the competitor response targeted (specific dates/POS) or broad?
4. Options: hold (if flight fills anyway), open selectively for a run of departures, or do nothing and monitor pickup. **Match only where the flight is not forecast to fill.**

## 12. Event and season preparation (Eid, Ramadan, Christmas, school holidays)
- Align by event, not by calendar date: compare Eid 2027 with Eid 2026 using the event window, then also vs the same dates last year.
- Outbound peaks before the holiday, inbound peaks after.
- Check forecast overrides, group blocks and overbooking for the window.

## 13. Forecast quality
- Bias (average signed error) and MAPE at 7/14/30 days out by route and month.
- Persistent over-forecast on peak dates: review forecast overrides and the reference.
- Use forecast vs reference vs pace together; do not trust any one.

## 14. Capacity and schedule changes
- Equipment swap: compare seats vs LY by cabin; expect load/spill to move.
- Gauge decision (upgauge/downgauge): look at spill and empty seats by weekday over the last 8-12 weeks, forecast for the next 8 weeks, and unit cost (CASK).
- Always check `schedule_changes` before concluding a demand trend.

## 15. Turning analysis into a manager message
1. Bottom line first (one sentence).
2. Three supporting numbers.
3. The action and who does what.
4. One risk or open question.
