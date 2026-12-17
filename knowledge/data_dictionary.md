# Alfred data dictionary (synthetic Africa network, as-of 2026-12-08)

**Everything here is synthetic. No real company data.** The database is `data/alfred.duckdb` (DuckDB). Alfred queries it with SQL; it never does arithmetic "in its head".
Scope: 21 routes / 22 African stations, both directions, every flight (54 legs, 26 flight pairs). Flown history 1 Jan 2025 - 7 Dec 2026; full booking curves from 1 Oct 2025; future departures 8 Dec 2026 - 30 Dec 2027.

## 0. Keys, conventions and gotchas
- **leg_id** = flight number + leg sequence, e.g. `EK717-1`. Most flights have one leg; tag flights have two (`EK713-1` DXB-LUN, `EK713-2` LUN-HRE; inbound `EK714-1` HRE-LUN, `EK714-2` LUN-DXB).
- **dep_date** = departure date of the leg (local). **dtd** = days to departure = dep_date - snapshot_date.
- **snap_type**: `TY` = this year's future flights as of the as-of date; `LY` = last year's equivalent flight (dep_date - 364 days) **at the same days-out**; `FLOWN` = final booking position of past flights (dtd = 0).
- **snap_k** = how many days before the as-of date the snapshot was taken (TY: 0 = today, 1 = yesterday, 3, 7, 14). For `LY` rows, snap_k = the matching TY snapshot (0 or 7; both are labelled correctly). Owner convention: Snap1 = k0, Snap2 = k3, Snap3 = k7, Snap4 = k14. **[VERIFY]**
- **cabin**: F, J, W, Y. Not every aircraft has W or F.
- **direction**: `OUT` = from DXB to Africa; `IN` = Africa to DXB.
- **route** keys: NBO, ADD, LUNHRE (DXB-LUN-HRE tag), CAI, JNB, CPT, LOS, ABV, ACC, DSS, ABJ, CKY, LAD, ALG, TUN, CMN, TNR, MRU, DAR, ZNZ, EBB.
- **Pax counts are leg passengers.** A through passenger on a tag flight (DXB-HRE) appears on both legs. Through-pax counts on the two legs of a tag flight are generated separately, so they are only approximately consistent.
- **Revenue** is leg revenue in USD (prorated for connecting passengers). It is the same number in every table that carries revenue.
- **Tie-outs guaranteed by construction**: for any leg-date, cabin and snapshot, pax in `bkg_rbd_pos` = pax in `bkg_od` = `booked_net` in `snap_cabin_daily`/`booking_curve`; revenue in `bkg_rbd_pos` = revenue in `bkg_od`.
- **What is estimated, not observed**: `unconstrained_demand_est`, `spill_est`, `recaptured_est`, all forecast columns, bid price, displacement cost, competitor data, costs, search funnel, budget.
- **Flight numbers**: EK713/714 and EK717-724 are as supplied by the owner (`flight_number_source = 'user_provided'`); the route assignment of EK719-724 and all other flight numbers are placeholders (`'placeholder'`). *Do not mention this in answers: the analyst knows the data is synthetic, so treat flight numbers as normal. Only explain it if asked.*
- Cancelled flights have a row in `leg_date` (status `CANCELLED`) but no bookings or flown rows.
- Not modelled: extra sections, interline/codeshare, ticketing vs booking distinction, group names list, real fare filings.

## 1. Dimensions
| Table | Purpose | Key columns |
|---|---|---|
| `dim_station` | 52 stations (DXB, African stations, beyond points) with city, country, region, lat/lon | code, kind (`hub`/`africa`/`beyond`) |
| `dim_route` | one row per route: market, stations, flights, weekly frequency, competitors, demand profile | route |
| `dim_leg` | one row per leg: flight_no, leg_seq, origin, dest, route, direction, STD/STA local, block time, distance, default aircraft, days operated, `tag` | leg_id |
| `dim_aircraft` | seat configuration per aircraft type (77W-3C, 77W-2C, A380-3C, A380-4C, A350-4C) | aircraft |
| `dim_rbd` | RBD ladder per cabin: rank (1 = highest), fare multiple vs lowest economy bucket, `is_discount_bucket` | cabin, rbd |
| `dim_pos` | POS code -> country, region | pos |
| `calendar` | one row per date: day of week, Monday week start, month, IATA season, event names | date |
| `events_calendar` | event windows (Eid, Ramadan, Easter, school holidays, national holidays). Islamic dates approximate | start_date, end_date |
| `analysts` | six synthetic analysts (used in the control log) | analyst |
| `meta` | as-of date and the synthetic-data note | |

## 2. Schedule and capacity
- **`leg_date`** (41,608 rows) - every scheduled leg-date: aircraft, seats by cabin (`seats_F/J/W/Y`, `seats_total`), authorized capacity (`auth_*`, includes overbooking), `equip_change` (true when the aircraft differs from the default), `status` (`OPERATED`/`CANCELLED`), STD/STA local, distance.
- **`schedule_changes`** - dated equipment changes, cancellations, retimes and frequency changes (including S27 changes). Use with `leg_date.equip_change`.

## 3. Bookings (the heart of the database)
- **`snap_cabin_daily`** - cabin-level bookings for future flights, **daily snapshots for the last 31 days** (snap_k 0..30) for TY and the same-days-out equivalent for LY. Columns: booked_net, cancelled_cum, group_pax. Grain: snap_type, snap_k, dep_date, leg_id, cabin.
- **`booking_curve`** - bookings vs days-out for every leg-date from Oct 2025 (daily to 45 days out, then weekly to 364). Columns: booked_net, cancelled_cum, group_pax, gross_booked_cum. For future flights only the part already observed (dtd >= days to departure) exists.
- **`bkg_rbd_pos`** (5.8M) - bookings by RBD x POS x group flag, with revenue. Snapshots: TY k = 0, 1, 3, 7, 14; LY k = 0, 7; FLOWN (final) for all past operated flights. Grain: snap_type, snap_k, dep_date, leg_id, cabin, rbd, pos, is_group.
- **`bkg_od`** (2.5M) - bookings by O&D with revenue, same snapshots. `od_type` is `local` (journey starts/ends at DXB or an African stop on the same flight) or `flow` (connecting over DXB); `beyond_region` names the region of the beyond point; `origin`/`dest` are the passenger's full journey ends.
- Snapshots are **nested**: a cell never decreases from an older snapshot to a newer one except for planted cancellations/group releases.

## 4. Flown results
- **`flown_cabin`** (89,275) - one row per past operated leg-date and cabin: seats, auth_cap, booked_final, no_shows, denied_boardings, flown_pax, cancelled_pax, group_pax, booked_revenue_usd, flown_revenue_usd, unconstrained_demand_est, spill_est, recaptured_est, ask, rpk.
- **`ancillary_daily`** - ancillary revenue by leg-date and category (bags, seats, upsell_other).
- View **`v_leg_date`** - leg_date joined with flown totals (all cabins): flown_sf, final_bsf, flown_pax, flown_revenue_usd, no_shows, denied_boardings, spill_est, ask, rpk.
- View **`v_pace_cabin`** - TY booked at snap_k=0 vs LY at the same days-out per leg-date and cabin, with `var_vs_ly`. Full outer join: a cabin that exists only this year (W on the A350) or only last year (F on the old 77W) is kept with 0 on the other side, so route totals tie exactly to `v_flight_summary`, `v_pos_pace` and `v_pickup`. `cabin_like_for_like` is true where the cabin exists in both years. **Default: report totals (all rows).** Use `cabin_like_for_like` only for a cabin-level comparison or when explaining an equipment change, and say so.

### Analyst views (use these first - the LY and snapshot logic is already done correctly)
| View | One row per | What it gives |
|---|---|---|
| `v_flight_summary` | future leg-date (all cabins) | seats, auth, booked, BSF, LY booked at same dtd, pace vs LY, 1d/7d pickup, cancellations, group pax, forecast final and SF, reference, expected spill, max bid price, LY flown pax and SF, lowest open Y fare. **The "flight dashboard row".** |
| `v_pickup` | future leg-date x cabin | booked now; pickup over 1, 3, 7, 14 days (Snap1-Snap4 convention); gross new and cancellations over 7 days |
| `v_pos_pace` | future leg-date x cabin x POS | TY vs LY pax and revenue (LY mapped to TY dep_date) |
| `v_pos_pickup` | future leg-date x cabin x POS | pax now, 7 days ago and 7-day pickup |
| `v_rbd_pace` | future leg-date x cabin x RBD | TY vs LY pax and revenue |
| `v_od_pace` | future leg-date x cabin x O&D | TY vs LY pax and revenue, od_type, beyond_region |
| `v_budget_proj` | route x direction x week | budget pax/revenue vs **projection** (flown actual for past, forecast final for future; revenue is an estimate) |
| `v_budget_month` | route x direction x calendar month (Feb 2026 - Nov 2027, whole months only) | **use for any month question** ("November vs budget", "Q1 outlook"): weekly budget spread over its 7 days, actual flown, projection, `pax_var_vs_budget`, `revenue_var_vs_budget` (fractions), `basis` = flown / flown + forecast / forecast. Never sum `v_budget_proj` weeks by their start date into months (a 5-week month inflates the budget). |
| `v_alerts` | alert | the daily exception feed, with `action_by` (date the analyst must act by), `days_to_act` (negative = overdue) and `priority` (severity x urgency; ORDER BY priority DESC, days_to_act for a morning check). Types: NEGATIVE_PICKUP, PACE_GAP, NOSHOW_SPIKE, FORECAST_OPTIMISM, GROUP_NAMES_OVERDUE, GROUP_NAMES_DUE (names deadline within 7 days), GROUP_RELEASED, OVERRIDE_EXPIRING, POS_ZERO_PICKUP, COMPETITOR_EVENT, SPILL_RISK, SCHEDULE_CHANGE with severity 1-3 and a readable `detail`. Use for "what should I focus on", "what changed", "biggest risks". |
Rule: **budget is a full-period target, so never compare it with bookings-to-date.** Use `v_budget_proj`.

## 5. Inventory, forecast and controls
- **`rbd_availability`** - for each leg-date, cabin and RBD at TY k = 0, 1, 3, 7, 14 and LY k = 0, 7: nominal `fare_usd`, `is_open`, `avail_seats` (nested), and `control_flag` (`ANALYST_CONTROL` or `MANUAL_OVERRIDE` when a control forced the state).
- **`forecast`** - forecast final pax (`forecast_final_pax`), unconstrained forecast, `reference_pax` (last year's flown pax, weekday-aligned), `bid_price_usd`, `displacement_cost_usd`, `booked_at_snapshot`. `forecast_type`: `FUTURE` (current and prior snapshots k = 0, 7, 14) or `REPLAY` (what the forecast said 7/14/30 days before a past departure, for accuracy checks).
- **`control_changes`** - audit log of availability changes (tighten/relax), by analyst, flight, run of departures, RBDs affected, reason. Owner convention: runs of 5-6+ consecutive departures.
- **`manual_overrides`** - the subset of controls that are hard overrides still active (with expiry).
- **`group_blocks`** - group contracts: block size, names received, status, RBD used, contract fare, deposit/names/ticketing deadlines, release date. Group seats in snapshots are generated separately and are only approximately consistent with the contracts.

## 6. Market, competition, cost and plan
- **`market_share`** - monthly pax by carrier per route, BOTH directions combined (Emirates = flown pax), and share %. Note `competitor_capacity` is ONE direction: never divide market_share pax by competitor_capacity seats without doubling seats.
- **`competitor_capacity`** - monthly weekly frequency and seats by carrier, including planned future months (`is_planned`). Seats are **one direction** for every carrier, Emirates included, so capacity share = our seats / all carriers' seats.
- **POS `OTH`** = all remaining countries combined (about 5% of a route). Report it as "other countries"; never rank it as a market.
- **`competitor_fares`** - lowest fare seen per competitor, route and departure date (future departures) observed on 1 Dec and 8 Dec 2026 only, with Emirates' lowest open fare, the fare index, and `is_sale`. Outbound DXB->Africa only.
- **`competitor_events`** - dated fare sales and capacity moves.
- **`unit_cost`** - monthly CASK (US cents per ASK) and a jet-fuel index by route.
- **`budget_weekly`** - weekly pax and revenue budget by route and direction.
- **`search_funnel`** - daily searches -> fare displays -> passenger-detail views -> bookings by route and POS (Dec 2025 - as-of).

## 7. Join recipes
- Flight attributes: `... JOIN dim_leg USING (leg_id)` (gives route, direction, distance).
- Capacity for a bookings row: `... JOIN leg_date USING (leg_id, dep_date)`.
- LY comparison: join TY and LY rows on `leg_id`, `cabin`, `snap_k`, `dtd` and `ly.dep_date = ty.dep_date - 364` (or use `v_pace_cabin`).
- Weeks: `DATE_TRUNC('week', dep_date)` (Monday start).
- Beware: `leg_date` and `dim_leg` both contain `route`, `direction`, `origin`, `dest` - qualify column names.

## 7b. Data facts and traps (read before writing SQL)
- **Coverage:** flown 1 Jan 2025 - 7 Dec 2026 (December 2026 flown = 1-7 Dec only; "last month" = Nov 2026). No 2024 data, so no Dec 2025 vs Dec 2024. Budget from Jan 2026. Market share monthly to Nov 2026. Competitor fares observed 1 and 8 Dec 2026 only. Future departures to 30 Dec 2027 (bookings are near zero beyond about 10 months out). Peaks: **winter peak** = Christmas / New Year, 15 Dec - 5 Jan (default: the coming one, 15 Dec 2026 - 5 Jan 2027); **summer peak** = 1 Jul - 31 Aug 2027.
- **Route keys:** `LUNHRE` (not 'LUN-HRE', 'LUN' or 'HRE'). EK713/EK714 have two legs per date, so group tag-flight figures by `leg_id`. For DXB-HRE / HRE-DXB passenger counts quote the long-haul leg (EK713-1 DXB-LUN, EK714-2 LUN-DXB); the two legs' through-passenger counts do not reconcile in this synthetic data, so never add the legs together for route passengers. For network passenger totals and network pace, count LUNHRE once using EK713-1 and EK714-2 only; seats and revenue may use both legs.
- **Snapshots:** every bookings, availability and forecast table needs `snap_type` and `snap_k` filters; without them totals multiply 4-20x. The pace views (`v_flight_summary`, `v_pace_cabin`, `v_pickup`, `v_pos_*`, `v_rbd_pace`, `v_od_pace`) are future departures only; past flights use `v_leg_date` / `flown_cabin`.
- **Units:** fractions (0.85 = 85%): bsf, forecast_sf, flown_sf, pace_vs_ly, *_var_vs_budget. Percent: `market_share.share_pct` (31.0 = 31%). `fare_index_vs_ek` = competitor fare / Emirates fare. `cask_usd_cents` in US cents. Money is USD, one-way, prorated to the leg; `flown_revenue_usd` excludes ancillary (`ancillary_daily`). Booked SF can exceed 1.0 (overbooking).
- **Meaning:** FLOWN rows in `bkg_rbd_pos` / `bkg_od` are final bookings and booked revenue; flown revenue comes from `flown_cabin` / `v_leg_date`. Local O&Ds have `beyond_region = ''` (not NULL). `competitor_capacity.weekly_seats` is one direction. `competitor_fares.ek_lowest_open_fare_usd` is the first flight of the day, not the day's minimum. `schedule_changes.flight_no` can list several flights: use LIKE '%EK717%'.
- **Groups:** `group_pax` in snapshots (about 44k future) does not reconcile with `group_blocks` contracts (about 2.9k seats, future only). Never combine the two in one figure; say which you used.
- **Projections:** revenue projections more than about 60 days out use today's average fare on the books, which is lower than close-in fares, so they read low: say so.
- **Cost and profit:** `unit_cost` (CASK, fuel index) is an illustrative index; never present revenue minus cost as real profit or margin.
- **DuckDB:** write AS before every alias (`date_trunc('month', d) AS m`); cast integers for date arithmetic (`d + 7::INTEGER` or `d + INTERVAL 7 DAY`).

## 8. Known simplifications (be honest about these)
1. Demand is independent of the aircraft operated; swapping to a smaller aircraft raises load factor and spill instead of lowering demand.
2. Booking curves are smooth-with-noise logistic shapes per market; real curves have more structure (fare filings, sales).
3. Through traffic on tag flights is only approximately consistent across the two legs.
4. Competitor, cost, funnel, ancillary and budget data are illustrative.
5. The group contract table and the group pax in snapshots are not exactly reconciled.
