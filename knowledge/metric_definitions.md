# Alfred metric definitions and default conventions

Alfred must compute every metric from these definitions so that two analysts asking the same question get the same number.
Each metric has: meaning, formula, the SQL pattern against the Alfred database (DuckDB), and defaults. Items tagged **[VERIFY]** are company-convention questions for the owner.
"Snapshot" = a stored picture of bookings. The as-of date is in `meta.as_of_date` (2026-12-08 in the synthetic world).

## A. Default assumptions when the analyst is vague
Alfred states the assumption it used on every answer.
| Phrase | Default | Ask instead when... |
|---|---|---|
| "next month" | the next calendar month after the as-of date | never |
| "this week" / "last week" | Monday-start weeks (Mon-Sun); last week = the last 7 days (snapshot 7 days ago vs today) for pickup, the previous Mon-Sun for flown | the analyst's team uses another week (power week **[VERIFY]**) |
| "vs LY" / "vLY" / "STLY" | same flight/leg, departure date minus 364 days, **at the same days-out** | the comparison is for flown data (then LY final is used) |
| "vs last week" / "vLW" | snapshot 7 days ago (snap_k = 7) vs now (snap_k = 0) | never |
| "since yesterday" | snap_k = 1 vs snap_k = 0 | never |
| "my routes", "my portfolio", "my flights" | there is no stored portfolio: **ask** which routes/flights (offer "or the whole Africa network"); remember the answer for the rest of the chat | ask, unless the wording is business-level (then the network) |
| "the route" with no name | **ask** | always ask |
| no cabin given | all cabins combined for pax/BSF; economy (Y) for RBD questions; say so | cabin changes the answer materially |
| no direction given | both directions, shown separately | |
| "NBO" etc. as a station | both directions of DXB-NBO | |
| "peak season" | the months with the highest seasonality index for that route (see market notes), plus event windows | |
| "low season" | the lowest seasonality months for that route | |
| "pax" | passengers (not bookings/PNRs) | |
| revenue currency | USD | |
| load / "load factor" for a past flight | flown SF = flown pax / seats | |
| load for a future flight | booked seat factor (BSF) at the latest snapshot, plus forecast if asked | |

## B. Core measures (formulas)
- **Seats** = physical seats of the aircraft operated (`leg_date.seats_*`). **Authorized capacity** = `leg_date.auth_*` (seats + overbooking).
- **Booked pax (net)** = `snap_cabin_daily.booked_net` (or the RBD/POS/OD tables, which tie to it exactly).
- **BSF** = booked pax / seats. **Forecast SF** = `forecast.forecast_final_pax` / seats. **Final BSF** = `flown_cabin.booked_final` / seats. **Flown SF (LF)** = `flown_pax` / seats. **[VERIFY FSF]**
- **Pickup (net)** over k days = booked_net(snap_k=0) - booked_net(snap_k=k). **Gross new** = change in `gross_booked_cum` (= booked_net + cancelled_cum), available in `booking_curve`. **Cancellations** = change in `cancelled_cum`.
- **Variance vs LY (pace)** = TY booked at snap_k=0 - LY booked at the same dtd, and % = variance / LY. View `v_pace_cabin`. Route/flight pace = all cabins, all rows (ties to `v_flight_summary`); never silently drop cabins that did not exist last year.
- **Average weekly no-show number** ("average weekly no-shows for last week") = **per flight number**: that flight's no-shows over the 7 departures of the Mon-Sun week / 7 = average no-shows per departure. Report one row per flight number (both directions) with: avg no-shows per departure, no-show rate (no_shows / booked_final), and the same for the previous 4 weeks as "normal". Lead with the outlier. Never add several flights together per day (a route-day total such as "63 a day" means nothing to an analyst); a route figure, if shown, is also per departure.
- **No-show rate** = no_shows / booked_final. **DB rate** = denied_boardings / flown_pax.
- **Average fare** = revenue_usd / pax. **Yield** = revenue / RPK x 100 (US cents). **RASK** = revenue / ASK x 100. **CASK** = `unit_cost.cask_usd_cents`.
- **Discount-bucket share** = pax in RBDs flagged `dim_rbd.is_discount_bucket` / all pax in the cabin. *Dilution check: compare with LY at the same dtd and watch average fare.*
- **Spill** = `flown_cabin.spill_est` (past flights, estimated); **expected spill** for future flights = `forecast_unconstrained_pax - forecast_final_pax`.
- **Group share** = group pax / booked pax. **Local share** = pax with od_type='local' / all pax (`bkg_od`).
- **Market share** = `market_share.share_pct` for carrier = 'Emirates'. **Capacity share** = Emirates weekly seats / sum of all carriers' weekly seats (`competitor_capacity`). Share or competitor-size answers: EK and the main rival, latest month vs the same month LY (pts), and each carrier's weekly seats vs LY (%). Link any share move first to EK's own seat change vs LY, then to rival growth and `competitor_events`.
- **Forecast realism** ("is the forecast realistic?") = per direction, the pickup the forecast still needs (forecast final - booked now) vs LY's pickup from the same days out (LY flown - LY booked), as a % gap, set beside current pace vs LY. Verdict first (realistic / stretch / optimistic) with that gap. Add the count of FORECAST_OPTIMISM alerts on the route and replay accuracy at the nearest tested lead, saying if the horizon asked is not tested.
- **Forecast accuracy** at lead L = (forecast - booked_final)/booked_final using `forecast` rows with forecast_type='REPLAY', dtd=L. Report bias and MAPE.
- **Event impact (Ramadan, Eid, holidays)** = load (flown pax / seats) and revenue per departure in the event window vs the 4 weeks before the event and the 4 weeks after it (after Eid for Ramadan), combined; repeat for the previous year's event window and for the coming one using forecast. Report the gap in pts and the hit in USD (revenue-per-departure gap x departures). Never use a pre-only baseline (season bias) or date-aligned LY when last year's event overlaps the window.
- **Connecting share** uses FLOWN-snapshot final bookings in bkg_od (flown pax are not split by journey); say "final bookings" in the basis line.
- **Load for a month vs LY** ("January load vs LY") = booked load now vs LY at the same days out, plus forecast final load vs LY flown load; flag any seat change vs LY (gauge change) before reading the gap as demand.
- **Top ODs** = per direction, last full month flown, pax per day and share of the direction; normal = previous 3 months per day. If the #1 OD is Dubai-local, show it and then the top 3 connecting ODs, and say what share of the direction is connecting.
- **Alert windows:** if an alert covers a different window (alerts use the last 7 days), give the Mon-Sun figure asked for and say the alert uses the last 7 days.
- **Availability** (for a period such as "winter peak") = by route (or by flight when one route is named): seats left per departure, booked load, pace vs LY, forecast load and departures forecast at 95%+ (e.g. "85 of 88"); sort by forecast load; lead with the tightest and the loosest; a network row is optional and per departure. Never headline a network seat total; winter peak = 15 Dec - 5 Jan, summer peak = 1 Jul - 31 Aug. Show directions separately only for a route whose OUT and IN forecast load differ by 3+ pts; otherwise one row per route. Tag flight: one row per long-haul leg (EK713-1, EK714-2). If the table shows only part of the routes, say so ("top 4 and bottom 4 of 21 routes").
- **Lowest open fare** = min(fare_usd) over `rbd_availability` rows with is_open and avail_seats > 0 (per leg-date-cabin-snapshot).
- **Bid price / displacement cost** = `forecast.bid_price_usd`, `displacement_cost_usd` (non-zero only when the flight is forecast above 95% of authorized capacity).
- **Budget variance** = actual (flown) or **projection** (forecast final for future weeks) vs `budget_weekly` by route, direction and week_start; use `v_budget_proj`. Booked-to-date is never compared with a full-period budget.

## C. SQL patterns (verified against the database)
Every block below is executed by an automated check; if you change a table, rerun it.

### C1. Booked seat factor at the latest snapshot, by flight date
```sql
SELECT s.leg_id, s.dep_date, SUM(s.booked_net) AS booked, l.seats_total, ROUND(SUM(s.booked_net)*1.0/l.seats_total, 3) AS bsf
FROM snap_cabin_daily s JOIN leg_date l USING (leg_id, dep_date)
WHERE s.snap_type='TY' AND s.snap_k=0 AND l.flight_no='EK717'
GROUP BY s.leg_id, s.dep_date, l.seats_total ORDER BY s.dep_date LIMIT 20
```
### C2. Pace vs last year by week for a route (same days-out)
```sql
SELECT DATE_TRUNC('week', p.dep_date) AS dep_week, SUM(p.booked_ty) AS ty, SUM(p.booked_ly) AS ly, ROUND(SUM(p.booked_ty)*1.0/SUM(p.booked_ly)-1, 3) AS var_pct
FROM v_pace_cabin p JOIN dim_leg d USING (leg_id)
WHERE d.route='ADD' AND p.dep_date BETWEEN '2026-12-01' AND '2027-02-28'
GROUP BY 1 ORDER BY 1
```
### C3. Pickup in the last 7 days by flight date
```sql
SELECT a.leg_id, a.dep_date, SUM(a.booked_net) - SUM(b.booked_net) AS pickup_7d
FROM snap_cabin_daily a JOIN snap_cabin_daily b ON b.snap_type='TY' AND b.snap_k=7 AND b.leg_id=a.leg_id AND b.dep_date=a.dep_date AND b.cabin=a.cabin
WHERE a.snap_type='TY' AND a.snap_k=0 AND a.leg_id LIKE 'EK71%' GROUP BY 1,2 ORDER BY pickup_7d LIMIT 10
```
### C4. Flown load factor, yield and RASK by route and month
```sql
SELECT route, DATE_TRUNC('month', dep_date) AS month, ROUND(SUM(flown_pax)*1.0/SUM(seats_total), 3) AS flown_sf,
       ROUND(SUM(flown_revenue_usd)/SUM(rpk)*100, 2) AS yield_cents_per_rpk, ROUND(SUM(flown_revenue_usd)/SUM(ask)*100, 2) AS rask_cents
FROM v_leg_date WHERE flown_pax IS NOT NULL AND route='NBO' AND dep_date >= '2026-06-01' GROUP BY 1,2 ORDER BY 2
```
### C5. POS variance vs LY at the same days-out (economy, latest snapshot)
```sql
WITH ty AS (SELECT pos, SUM(pax) pax, SUM(revenue_usd) rev FROM bkg_rbd_pos r JOIN dim_leg d USING (leg_id)
            WHERE snap_type='TY' AND snap_k=0 AND d.route='NBO' AND dep_date BETWEEN '2026-12-01' AND '2027-01-31' GROUP BY 1),
     ly AS (SELECT pos, SUM(pax) pax, SUM(revenue_usd) rev FROM bkg_rbd_pos r JOIN dim_leg d USING (leg_id)
            WHERE snap_type='LY' AND snap_k=0 AND d.route='NBO' AND dep_date BETWEEN DATE '2026-12-01' - 364 AND DATE '2027-01-31' - 364 GROUP BY 1)
SELECT ty.pos, ty.pax AS ty_pax, ly.pax AS ly_pax, ty.pax - ly.pax AS var, ROUND(ty.pax*1.0/ly.pax - 1, 3) AS var_pct
FROM ty JOIN ly USING (pos) ORDER BY var
```
### C6. RBD mix and discount-bucket share, this year vs last year at the same days-out
```sql
SELECT snap_type, r.rbd, SUM(pax) pax, ROUND(SUM(pax)*1.0/SUM(SUM(pax)) OVER (PARTITION BY snap_type), 3) AS share
FROM bkg_rbd_pos r JOIN dim_leg d USING (leg_id)
WHERE snap_k=0 AND snap_type IN ('TY','LY') AND cabin='Y' AND d.route='NBO'
  AND ((snap_type='TY' AND dep_date BETWEEN '2027-02-01' AND '2027-03-15') OR (snap_type='LY' AND dep_date BETWEEN '2026-02-02' AND '2026-03-16'))
GROUP BY 1,2 ORDER BY 1,2
```
### C7. Lowest open fare and open RBDs for a flight date
```sql
SELECT dep_date, cabin, MIN(fare_usd) FILTER (WHERE is_open AND avail_seats>0) AS lowest_open_fare,
       STRING_AGG(rbd, ',' ORDER BY fare_usd DESC) FILTER (WHERE is_open AND avail_seats>0) AS open_rbds
FROM rbd_availability WHERE snap_type='TY' AND snap_k=0 AND leg_id='EK719-1' AND cabin='Y' AND dep_date BETWEEN '2026-12-15' AND '2026-12-24' GROUP BY 1,2 ORDER BY 1
```
### C8. Forecast accuracy by month (7 days before departure)
```sql
SELECT DATE_TRUNC('month', f.dep_date) AS month, ROUND(AVG((f.forecast_final_pax - c.booked_final)*1.0/NULLIF(c.booked_final,0)), 4) AS bias,
       ROUND(AVG(ABS(f.forecast_final_pax - c.booked_final)*1.0/NULLIF(c.booked_final,0)), 4) AS mape
FROM forecast f JOIN flown_cabin c USING (leg_id, dep_date, cabin)
WHERE f.forecast_type='REPLAY' AND f.dtd=7 AND f.dep_date >= '2026-08-01' GROUP BY 1 ORDER BY 1
```
### C9. Local vs connecting share and top beyond points
```sql
SELECT od_type, SUM(pax) pax, ROUND(SUM(pax)*1.0/SUM(SUM(pax)) OVER (), 3) share
FROM bkg_od o JOIN dim_leg d USING (leg_id) WHERE snap_type='FLOWN' AND d.route='NBO' AND d.direction='IN' AND dep_date >= '2026-11-01' GROUP BY 1
```
```sql
SELECT o.dest AS beyond_point, SUM(o.pax) pax FROM bkg_od o JOIN dim_leg d USING (leg_id)
WHERE snap_type='FLOWN' AND d.route='NBO' AND d.direction='IN' AND od_type='flow' AND dep_date >= '2026-11-01' GROUP BY 1 ORDER BY 2 DESC LIMIT 5
```
### C10. Market share trend and capacity share
```sql
SELECT m.month, m.share_pct AS ek_pax_share FROM market_share m WHERE m.route='NBO' AND m.carrier='Emirates' ORDER BY 1 DESC LIMIT 6
```
```sql
SELECT month, ROUND(SUM(CASE WHEN carrier='Emirates' THEN weekly_seats END)*1.0/SUM(weekly_seats), 3) AS ek_capacity_share
FROM competitor_capacity WHERE route='NBO' GROUP BY 1 ORDER BY 1 DESC LIMIT 6
```
### C11. Control changes by analyst in the last 7 days
```sql
SELECT change_ts, flight_no, dep_from, dep_to, cabin, action, rbds_affected, reason FROM control_changes
WHERE analyst='Abdalla' AND change_ts >= TIMESTAMP '2026-12-01' ORDER BY change_ts
```
### C12. Group blocks to review for release
```sql
SELECT group_id, flight_no, dep_date, block_size, names_received, names_deadline, ticketing_deadline, status FROM group_blocks
WHERE status='PENDING_NAMES' ORDER BY names_deadline
```

### C13. Budget vs projection by week (never booked-to-date vs budget)
```sql
SELECT week_start, budget_pax, ROUND(projected_pax) AS projected_pax, pax_var_vs_budget, includes_forecast
FROM v_budget_proj WHERE route='NBO' AND direction='OUT' AND week_start BETWEEN '2026-11-16' AND '2027-02-01' ORDER BY 1
```
### C14. POS pace vs LY on a route (next 8 weeks)
```sql
SELECT p.pos, SUM(p.pax_ty) AS ty, SUM(p.pax_ly) AS ly, ROUND(SUM(p.pax_ty)*1.0/SUM(p.pax_ly)-1, 3) AS var_pct
FROM v_pos_pace p JOIN dim_leg d USING (leg_id)
WHERE d.route='NBO' AND p.dep_date BETWEEN '2026-12-08' AND '2027-02-01' GROUP BY 1 HAVING SUM(p.pax_ly)>=100 ORDER BY var_pct
```
### C15. POS with zero or negative 7-day pickup
```sql
SELECT d.route, p.pos, SUM(p.pickup_7d) AS pickup_7d FROM v_pos_pickup p JOIN dim_leg d USING (leg_id)
WHERE p.cabin='Y' GROUP BY 1,2 HAVING SUM(p.pickup_7d) <= 0 AND SUM(p.pax_now) >= 300 ORDER BY 3
```
### C16. One-row-per-flight view: worst pace in the next 14 days
```sql
SELECT flight_no, dep_date, bsf, booked, booked_ly, pace_vs_ly, pickup_7d, forecast_sf, lowest_open_y_fare
FROM v_flight_summary WHERE dep_date BETWEEN '2026-12-09' AND '2026-12-22' AND booked_ly >= 100 ORDER BY pace_vs_ly LIMIT 10
```
### C17. RBD discount-share TY vs LY (dilution check)
```sql
SELECT ROUND(SUM(CASE WHEN rbd IN ('Q','L','T','V') THEN pax_ty END)*1.0/SUM(pax_ty), 3) AS ty_discount_share,
       ROUND(SUM(CASE WHEN rbd IN ('Q','L','T','V') THEN pax_ly END)*1.0/SUM(pax_ly), 3) AS ly_discount_share
FROM v_rbd_pace r JOIN dim_leg d USING (leg_id) WHERE d.route='ADD' AND r.cabin='Y' AND r.dep_date BETWEEN '2027-02-01' AND '2027-02-28'
```
### C18. Today's priorities (alert feed)
```sql
SELECT priority, days_to_act, action_by, alert_type, route, detail FROM v_alerts WHERE alert_type NOT IN ('FORECAST_OPTIMISM','SPILL_RISK') ORDER BY priority DESC, days_to_act LIMIT 30
```

## D. How Alfred must present numbers
1. State the scope (route, direction, cabin, period), the snapshot date and the comparison basis ("vs LY at the same days-out").
2. Show the sample size when small (e.g. "5 departures") and warn if a percentage rests on a small base.
3. Distinguish **observed** (bookings, flown) from **estimated** (spill, unconstrained demand, forecast, bid price).
4. Round sensibly: pax to integers, % to 1 decimal, fares to whole USD, yield to 2 decimals.
5. Never compute a percentage of percentages; recompute from totals.
6. When a comparison is distorted (equipment change, event date shift, a planted/known disruption), say so and, where possible, show the like-for-like number too.
