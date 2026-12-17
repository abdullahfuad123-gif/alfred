# Alfred glossary (Revenue Optimization / inventory analysis)

Entries are written for two readers: a **new joiner** (first line) and an **expert** (italic note).
Items tagged **[VERIFY]** are conventions that differ between airlines or teams. They are drafted from general industry usage and must be confirmed against how Emirates RO uses the term before the demo.

## 1. Capacity and schedule
- **Leg** - one takeoff-to-landing flight segment, e.g. DXB-NBO. *A tag flight such as DXB-LUN-HRE has two legs; inventory is controlled per leg.*
- **Flight number / flight date** - EK717 on 12 Dec is one "flight date" (a leg-date). *Everything in Alfred is keyed on leg_id + dep_date.*
- **Direction** - OUT means leaving DXB for Africa; IN means returning to DXB. *Some teams also say "direction" to mean the route-group (NBO, ADD, LUN/HRE). Ask if unclear.* **[VERIFY]**
- **Tag flight** - one flight number that serves two stations in sequence (DXB-LUN-HRE). *Through passengers (DXB-HRE) occupy both legs, so a weak second leg can be hidden by a strong first leg.*
- **Seats / physical capacity** - the seats actually installed in the aircraft, by cabin.
- **Authorized capacity (AU cap)** - the number of bookings the system will accept = physical seats + overbooking. *Cabin-level. Do not confuse with "AU" (availability) per RBD.* **[VERIFY]**
- **Cabin** - F first, J business, W premium economy, Y economy. "Premium cabin" usually means F+J (and sometimes W). **[VERIFY]**
- **Equipment / gauge** - the aircraft type. *Up-gauge = bigger aircraft, down-gauge = smaller. Changes both capacity and the cabin split.*
- **Equipment change / swap** - replacing the planned aircraft with another type on a date range (e.g. 777 to A350).
- **Extra section** - an additional flight operated on a peak date. *Not modelled in the synthetic data.*
- **ASK (Available Seat Kilometres)** - seats x distance flown. The standard measure of capacity.
- **RPK (Revenue Passenger Kilometres)** - passengers x distance. The standard measure of traffic. *(If someone writes "RSK" they almost certainly mean RPK.)*
- **Frequency** - number of flights per week on a route.
- **Season (IATA)** - S (summer) and W (winter) schedule seasons; S27 starts 28 Mar 2027. Schedules, frequencies and equipment are typically filed per season.
- **Schedule change** - a retime, frequency change, equipment change or cancellation. *Check these before concluding a demand change is real.*

## 2. Bookings and demand
- **Booking** - a reservation held in the system. *Different from a ticket: a booking can be unticketed and may time out.*
- **Ticket** - a paid, issued travel document. A booking becomes a ticket on payment. *RM analysis is mostly on bookings.*
- **Booked pax** - net confirmed passengers at a snapshot (after cancellations), unless stated otherwise.
- **Gross vs net bookings** - gross counts every new booking made; net subtracts cancellations. *Net pickup = gross new - cancellations.*
- **Pickup** - net bookings gained over a period (e.g. last 7 days). *Always state the window and whether it is net or gross.*
- **Booking curve** - cumulative bookings plotted against days before departure (counting down to 0). *Read this year against LY at the same days out. A curve that rises early and flattens near departure means early demand, a full flight or closed buckets; a curve that stays low and rises steeply in the last weeks means late, usually higher-fare demand.*
- **DTD / days out / days to departure** - departure date minus snapshot date.
- **Booking window / lead time** - how many days before departure a passenger books.
- **Snapshot / snap** - a stored picture of bookings and availability at one moment. *Owner convention: Snap1 = today, Snap2 = 3 days ago, Snap3 = 7 days ago, Snap4 = 14 days ago.* **[VERIFY: does your team use this convention?]**
- **BSF (Booked Seat Factor)** - booked pax / physical seats at a snapshot, per flight or cabin. *Can exceed 100% when overbooked.* **[VERIFY]**
- **FSF** - **[VERIFY]** - depending on the team: *Forecast* seat factor (forecast final pax / seats) or *Final/Flown* seat factor. Alfred must not guess: until confirmed, answer "FSF is used for ... in some teams; here it is defined as ...".
- **Flown SF / load factor (LF)** - passengers who actually flew / seats. *At network level the RPK/ASK version weights by distance.*
- **Unconstrained demand** - what bookings would have been with unlimited capacity. *An estimate, not an observation.*
- **Spill** - unconstrained demand turned away because the flight was full or the needed buckets were closed. *Estimated.* In Alfred's data, *expected spill* is demand above the aircraft's capacity: a reason to tighten, not to relax. *General RM: a closed bucket also spills its own demand; on a flight that fills anyway that demand is mostly recaptured by sell-up or later higher fares, so the closure costs little.*
- **Spoilage** - seats that depart empty. *The real cost of keeping cheap buckets closed on a flight that will not fill; estimate it as seats minus forecast final.*
- **Recapture** - the share of spilled passengers who rebook on another Emirates flight/date. *Usually an assumed rate.*
- **Cancellation rate** - cancelled bookings / gross bookings (state the period).
- **No-show** - a passenger who holds a booking but does not travel. *No-show rate = no-shows / bookings at departure.*
- **Go-show / standby** - a passenger who arrives without a booking. *Not modelled.*
- **Denied boarding (DB) / offload** - a booked passenger refused boarding because more passengers showed than seats. *The cost side of overbooking.*
- **Group** - a block booking by a tour operator, team or organisation, usually at a contracted fare with name and ticketing deadlines. **FIT** (free independent traveller) means non-group.
- **Group block / allotment** - seats held at a contract fare for a group (tour operator, event, wedding) before passenger names arrive. Each contract sets its own deposit, names and ticketing deadlines (general practice: names some weeks before departure, ticketing after names). *If names are missing at the deadline, the analyst decides whether to release the unused seats for resale; a release shows as negative pickup.* For "when do names fall due", show the blocks due or overdue now (names deadline, names received vs block size, days left). If a range helps, give min-max days before departure across blocks, never averages by status.
- **Names deadline / ticketing deadline / deposit deadline** - the dates by which a group must supply passenger names, ticket, or pay a deposit.

## 3. Inventory and controls
- **RBD (Reservation Booking Designator) / booking class / bucket / fare class** - the letter (economy: Y R X M B U K Q L T V) that decides which fare a seat is sold at and whether it is open. *Higher RBD = higher fare.* Economy ladder (confirmed by the team), highest to lowest: **Y R X M B U K Q L T V**. **V** is a special/promotional fare that is rarely open; **T** is the lowest regular fare. Discount buckets in this data: Q, L, T, V.
- **Fare ladder** - the ordered list of fares by RBD within a cabin.
- **Open / closed / availability (AU)** - an RBD is open when the system will sell it; AU is the number of seats sellable in it. *Nested: seats not sold in a low bucket remain available to higher buckets.*
- **Lowest open bucket / lowest open fare** - the cheapest RBD currently sellable on a flight. *The most common single indicator of how tight a flight is.*
- **Nesting** - higher buckets can always use seats left in lower ones, so a high-fare customer is never refused while a low-fare seat is open. **Partitioned** inventory gives each bucket its own fixed seats with no sharing. *Modern systems nest.*
- **Protection level** - seats reserved for higher buckets (they are removed from the availability of lower buckets).
- **Booking limit** - the maximum seats that can be sold in a bucket (= authorized capacity minus protection of higher buckets).
- **Bid price** - the minimum revenue a booking must bring to be accepted = the estimated value of the last seat. *Buckets with a fare below the bid price are closed.*
- **Displacement cost** - the revenue lost by selling a seat to this passenger instead of a later, more valuable one. *Used to judge groups and low fares on flights that will fill.*
- **Tighten / restrict / close** - close lower buckets to protect seats for higher fares. **Relax / open** - open lower buckets to stimulate demand. *Owner rule: recommend inventory actions as runs of at least 5-6 consecutive departures, not 1-2 isolated dates.*
- **Manual override** - a control set by an analyst that overrides the system's optimisation (with an expiry). *Review overrides regularly; stale overrides cause spill or dilution.*
- **Overbooking** - accepting more bookings than seats to compensate for expected no-shows. **Overbooking level** = authorized capacity - seats.
- **Decrement** - **[VERIFY]** - in some teams, the reduction applied to authorized capacity (the opposite of overbooking). Alfred should explain overbooking and decrements as a pair and flag the local definition.
- **Dilution** - selling seats at lower fares than the flight's demand would have supported, usually because low buckets were open too long. *Visible as a rising share of bookings in discount buckets while load is flat or rising.*
- **Spiral-down** - the self-reinforcing loop where low fares fill the flight, high-fare demand finds no seats or no reason to pay more, and average fare falls.
- **Protect (a date)** - keep inventory tight on a flight expected to fill with higher-yield late demand.

## 4. Forecasting and optimisation
- **Forecast** - the system's prediction of final bookings (or demand) for a flight date. *In the synthetic data: final booked pax, with an unconstrained version for spill.*
- **Reference / benchmark** - **[VERIFY]** - a historical comparison level for a flight, here: last year's flown load for the same weekday-aligned date. *"Forecast vs reference" asks whether the system expects more or less than history.*
- **Forecast accuracy / error** - (forecast - actual) / actual at a stated lead time. *Report bias (average signed error) and MAPE (average absolute error).*
- **PROS / RM system** - the revenue-management forecasting and optimisation system that proposes controls. **LSA** - **[VERIFY: acronym and function]**. *Alfred should not invent what these do beyond what the owner explains.*
- **Override of forecast** - an analyst adjusting the system forecast for an event the system cannot see.
- **Demand shape / seasonality** - the repeating pattern of demand by month, weekday and event.
- **Event** - a date range that changes demand: Eid, Ramadan, Easter, school holidays, national holidays, sports events. *Islamic dates move about 11 days earlier each year, so year-on-year comparisons around them shift.*

## 5. Revenue and yield
- **Revenue** - booked or flown revenue in USD on the leg (prorated for connecting passengers).
- **Average fare** - revenue / passengers. *Mix-driven: it moves when the RBD or POS mix moves, not only when fares move.*
- **Yield** - revenue per RPK (US cents per passenger-km). *Distance-neutral, so it compares routes.* "Revenue" and "yield" are different: revenue is volume x price, yield is price per km.
- **RASK** - revenue / ASK (US cents). = yield x load factor. **CASK** - cost / ASK. **RASK-CASK spread** - unit margin.
- **Ancillary revenue** - extras (bags, seats, upgrades, other).
- **Prorate** - splitting a connecting ticket's revenue across its legs.
- **Fare index** - a competitor's fare divided by ours (below 1.00 = they are cheaper).
- **Accretive / dilutive** - volume growth that raises (accretive) or lowers (dilutive) total revenue after the mix effect. *Test: does revenue grow faster than pax, and does yield hold?*
- **Price / volume / mix effect** - decomposition of a revenue change into fare change, passenger change and mix.

## 6. Markets and traffic
- **POS (Point of Sale)** - the country/market where the ticket was sold. **POO (Point of Origin)** - where the journey starts. *They differ for diaspora and visiting-friends travel (sold in the UK, travelling from NBO).*
- **O&D (Origin and Destination)** - the passenger's full journey, e.g. LHR-NBO. *Alfred keeps leg-level ODs.*
- **Local traffic** - passengers whose journey starts or ends at DXB (DXB-NBO). **Flow / connecting / beyond traffic** - passengers connecting over DXB (e.g. BOM-DXB-NBO). **Behind / beyond points** - the other end of a connecting journey.
- **Hub carrier vs point-to-point carrier** - a hub carrier funnels connecting traffic through one airport; a point-to-point carrier flies direct city pairs. *Emirates' 6th-freedom connecting traffic over DXB is the core of its Africa network.*
- **VFR** - visiting friends and relatives; **diaspora travel**. *Books earlier for peaks and is price-sensitive but date-inflexible.*
- **Market share** - Emirates passengers / total market passengers. **Capacity share** - Emirates seats / total market seats. *Share above capacity share = punching above weight.*
- **Home-market POS** - sales in the country of the African station.

## 7. Comparison conventions
- **LY / vLY** - last year, "versus last year". *Always the same weekday-aligned date (364 days earlier) and the same days-out, not the same calendar date and not LY's final.* **[VERIFY]**
- **STLY (same time last year)** - last year's value at the same days-out. *Equivalent to vLY at the same DTD.*
- **LW / vLW** - last week: the value at the snapshot 7 days ago.
- **vs budget / plan** - versus the budget by route and week.
- **Pace** - bookings now vs LY at the same days-out.
- **Power week** - **[VERIFY]** - the week definition used in the availability-by-week view. Alfred defaults to Monday-start weeks until confirmed.
- **Heatmap / waterfall / treemap** - chart types: heatmap = a grid coloured by value; waterfall = a bridge from one total to another through contributions; treemap = rectangles sized by value.

## 8. Operations and people
- **RO (Revenue Optimization)** - gets the most revenue from each flight's seats and fares. Flight analysts work in **Inventory** (how many seats are sold in each fare bucket and when: availability controls, overbooking, groups, forecast checks) and **Pricing** (what each bucket costs: fare levels, filings, competitor response); both share the FA Daily and Weekly Workflow on SharePoint. At Emirates, Pricing and Inventory are both teams inside RO (confirmed by the analyst). **Network Planning** decides routes, frequencies, timings and aircraft; RO takes that capacity as given and fills it. **Sales** owns agencies, corporates and markets; RO shares POS pace with them.
- **Inventory analyst / flight analyst** - monitors flights, forecasts and controls and recommends actions; the analyst decides and acts in the inventory system.
- **Moving into Inventory (general practice)** - *From Pricing:* learn nesting and the lowest open bucket, pace vs LY and pickup, BSF vs forecast, overbooking (authorised capacity vs seats, no-shows), and group deadlines. *From Network Planning:* RO reads seats vs authorised capacity per departure; a gauge change (e.g. EK717/718 77W 354 seats to A350 312 from 25 Oct 2026) changes load, spill and every vs-LY comparison; spill = demand above capacity, spoilage = empty seats. *From Sales:* POS = where the ticket was sold (POO = where the trip starts); RO watches POS pace, 7-day pickup and average fare; zero pickup in a normally active POS often points to a sales or distribution issue.
- **Flown review** - the weekly look back at last week's flown load, revenue and yield by route and direction vs LY and budget, with notes on spill, no-shows and denied boardings; usually sent to the manager as a short email. *Team routine: FA Daily and Weekly Workflow on SharePoint.*
- **Load / seat factor concepts at a glance** - BSF (now), forecast SF (expected final), flown SF (actual).

## 9. Additional terms (added in review)
- **Sell-up / buy-up** - a customer who would have taken a cheaper fare accepts a higher one because the cheaper bucket is closed. *Closing a bucket only earns revenue if enough demand sells up rather than being lost (spill).*
- **Sell-down** - customers choosing lower fares than they used to; *the opposite of sell-up and a sign of dilution risk.*
- **Regret / turn-down** - requests for a fare class/flight that were declined; *a measure of unmet demand where the data exists. Not modelled in the demo.*
- **Waitlist** - customers queued for a sold-out class. *Not modelled in the demo.*
- **Go-show** - a passenger who arrives without a booking. *Not modelled in the demo.*
- **TRASK** - total revenue (passenger + cargo + ancillary) per ASK. *The demo has passenger revenue (RASK) and ancillary revenue separately; no cargo.*
- **PRASK** - passenger revenue per ASK. *In the demo, RASK means passenger RASK.*
- **Fare basis / ticket designator** - the code that defines fare rules. *Not in the demo; Alfred works at RBD level.*
- **EMD / ancillary** - paid extras (bags, seats, upsell). *In the demo: `ancillary_daily` by category.*
- **Bid price (BP)** - the minimum revenue worth accepting for the last seat; fares below it are closed. *Optimiser output; shown in `forecast.bid_price_usd`.*
- **Reference (benchmark)** - the prior-year flown figure (weekday-aligned) used as a yardstick for forecast. **[VERIFY]**
- **Forecast optimism / pessimism** - persistent over/under-forecast versus what is booked or flown. *Check against pace and LY flown before trusting it.*
- **Reaccommodation** - rebooking a passenger onto another flight or date after a cancellation, schedule change, missed connection or denied boarding. *Shows as cancellations on one flight and bookings on another.*
- **Snap1 / Snap2 / Snap3 / Snap4** - Today, 3 days ago, 7 days ago, 14 days ago. **[VERIFY]**
- **Power week** - the owner's term for a week definition or review cycle. **[VERIFY]**
- **Pace** - bookings vs the same point last year (or vs forecast/target) at the same days-out.
- **Load vs yield trade-off** - raising load by selling cheaper fares lowers yield; the aim is the highest total revenue, not the highest load.
- **Hub carrier vs point-to-point** - a hub carrier (Emirates via DXB) funnels passengers from many origins through one hub and out again; a point-to-point carrier flies city pairs directly. *Hub carriers can fill spokes with connecting traffic, but those passengers pay less per segment than local ones.*
- **Why DXB is strong for Africa** - DXB sits between Africa and the big demand pools in the Indian Subcontinent, Far East, Europe and Australasia; one stop connects Africa to nearly everywhere with long-haul aircraft and many daily banks.
- **Fuel and fares** - fuel is a large cost driver; when fuel rises, airlines raise fuel-related charges and fares, usually slower than costs rise and only where competition allows. *In the demo, `unit_cost.jet_fuel_index` is an illustrative index, not a market price.*


## Added: connecting traffic
- **6th freedom traffic** - passengers carried between two foreign points via the carrier's home hub, e.g. London-Dubai-Johannesburg on Emirates. In this team "6th freedom pax" means passengers on an Africa flight whose journey starts or ends beyond Dubai. In the data: `bkg_od.od_type = 'flow'` (vs `'local'` = DXB is the true origin/destination), with `beyond_region` giving the beyond market (Europe, Far East, Indian Subcontinent, Australasia, Americas, Middle East). Also called flow or connecting traffic. Confirmed by the team: report flow pax as 6th freedom pax, with no caveat that they are "not true sixth freedom". For the example, show one route by direction and its connector flight (see "Connecting flight" below).
- **Local traffic** - passengers whose journey starts or ends in Dubai (`od_type = 'local'`). Local usually pays more per passenger on the leg than flow, because flow revenue is prorated across the journey.
- **Displacement** - when lower-value traffic (often flow at a low prorated fare) takes a seat that higher-value traffic (often local) would have bought on a full flight. Check: revenue per pax local vs flow, and flow share on dates forecast to fill.
- **Connecting flight / connector flight** - on a multi-frequency route, the flight number that carries the most 6th freedom pax because its timing connects with the DXB bank. Rank by pax per departure and share over the last 3 flown months (not by monthly count, which cancellations distort); show every flight; if the spread is under about 5% per departure or 1 pt of share, say there is no connector flight.

## Added for new joiners and department movers
- **Segment** - what a passenger books under one flight number from boarding point to getting-off point; DXB-HRE on the tag flight is one segment over two legs. *Inventory is controlled per leg.*
- **Bank (connecting bank / wave)** - a wave of arrivals at the hub followed by a wave of departures, timed so passengers can connect. *A flight timed into a strong bank usually carries more connecting (6th freedom) pax.* (general practice)
- **Capacity vs LY** - this period's seats compared with the same period last year. *Check it before reading any load or pax gap: more seats lower load, fewer seats lower bookings.*
- **PNR (Passenger Name Record)** - the reservation record; one PNR can hold several passengers and several segments. *Count passengers, not PNRs, unless asked.*
- **Negative pickup** - more cancellations than new bookings in the window. *Usual causes: group release, schedule change, unticketed bookings timing out, data issue; check these before calling it lost demand.*
- **Pickup to go / remaining pickup** - forecast final bookings minus bookings on hand. *Compare with the pickup LY achieved from the same days out to judge whether a forecast is realistic.*
- **Booking velocity** - how fast bookings are building for a period compared with LY at the same days out. *In ROOR: Velocity graph tab.*
- **Days-out band** - a range of days before departure used to group bookings (e.g. 0-6, 7-13, 14-27 days). *Alfred's default bands are its own, not a ROOR setting.*
- **Peak booking window** - the days-out band in which a route or period receives the largest share of its bookings. *In ROOR: Booking Window Monitor.*
- **Show-up rate** - passengers who travel / bookings at departure = 1 - no-show rate.
- **Wash** - the bookings expected to disappear between now and departure through cancellations and no-shows. (general practice) *Why overbooking exists.*
- **Voluntary vs involuntary denied boarding** - volunteers who give up their seat (usually for compensation) vs passengers refused against their will. (general practice)
- **Ticketing time limit** - the deadline by which a booking must be paid and ticketed or it is cancelled. (general practice) *Unticketed bookings that time out show as cancellations.*
- **Fare fences / fare conditions** - rules such as advance purchase, change and refund conditions or minimum stay that stop customers able to pay more from buying the cheapest fares. (general practice)
- **Advance purchase (AP)** - a fare rule requiring booking a set number of days before departure. (general practice) *Explains why cheap buckets often stop selling close in.*
- **Run of departures** - several consecutive departures of the same flight treated as one decision. *Alfred's playbook rule of thumb: act on runs of 5-6 or more, not isolated dates.*
- **Leg-based vs O&D (network) control** - leg-based control values a seat by its fare on that leg; O&D control values it by the whole journey, so a connecting passenger is judged on total network revenue minus the displacement on every leg used. (general practice)
- **EMSR (Expected Marginal Seat Revenue)** - a classic method for setting protection levels in nested inventory from forecast demand and fares by bucket (EMSR-b is the common variant). (general practice)
- **Exception-based management** - working only on flights that break a rule or move far from normal instead of reviewing every flight. *The idea behind the morning check and Alfred's alerts.*
- **Seasonality index** - a month's (or week's) demand relative to the year's average (1.00 = average; 1.20 = 20% above). *Alfred computes it from flown data.*
- **Peak / shoulder / off-peak** - the highest-demand periods, the transition periods either side, and the lowest-demand periods. *Shoulder dates are where controls change most.*
- **Event-aligned vs date-aligned** - comparing the same event (Eid week vs Eid week) vs the same calendar dates last year. *Needed for Ramadan and Eid, which move about 11 days earlier each year.*
- **Directionality** - demand that differs by direction for the same dates: outbound peaks before a holiday, inbound after.
- **Projection** - flown results for past weeks plus forecast final for future weeks, used to compare a whole period with budget. *Never compare booked-to-date with a full-period budget.*
- **Budget / plan** - the agreed target by route, direction and week or month.
- **Price elasticity / price sensitivity** - how much demand changes when the fare changes. (general practice) *Leisure and VFR demand is usually more price-sensitive than business demand.*
- **Revenue integrity** - removing duplicate, speculative or fictitious bookings that inflate bookings and block seats. (general practice) *A sudden wave of cancellations can be such a clean-up, not lost demand.*
- **Interline / codeshare** - interline: one ticket across two airlines; codeshare: one airline sells seats on another's flight under its own flight number. (general practice) *Not modelled in the demo.*
- **GDS (Global Distribution System)** - the booking systems travel agents use to search and book airline seats. (general practice)
- **NDC (New Distribution Capability)** - an IATA standard for airlines to sell richer offers to agents directly rather than only through traditional GDS content. (general practice)
- **MIDT (Marketing Information Data Tapes)** - GDS booking data used to estimate market size and share by O&D. (general practice) *Alfred has no MIDT-type data; market share is by route only.*
- **pts vs %** - percentage points (pts) are the gap between two percentages (82% vs 79% = +3 pts); percent is a relative change in a volume (1,050 vs 1,000 pax = +5%). *Use pts for rates and shares, % for volumes; never average percentages.*
- **WoW / MoM / YoY / YTD** - week-on-week, month-on-month, year-on-year, year-to-date.
- **Within noise / materiality** - a gap too small to act on. *Alfred's rule of thumb: under about 1 pax per departure or 1 pt, or under 15% booked = too early to read.*
- **Small base** - under 100 pax or under 5 departures. *Percentages on a small base swing on a handful of bookings.*
- **Pricing (team)** - the RO team that sets fare levels, filings and promotions and responds to competitor fares. *Inside RO at Emirates.*
- **Inventory (team)** - the RO team that controls how many seats sell in each bucket and when: availability, overbooking, groups, forecast checks. *Inside RO at Emirates.*
- **Network Planning** - the department that decides routes, frequencies, timings and aircraft (including up- and down-gauging). *Separate from RO; RO takes capacity as given and reads the effect vs LY.*
- **ROOR** - the RO tool suite. *Confirmed tools: Booking Window Monitor (when bookings come in, by days before departure) and Velocity graph tab (booking pace vs LY). Other tool names are not confirmed.*
- **FA Daily and Weekly Workflow** - the SharePoint document listing flight analysts' daily and weekly tasks for Pricing and Inventory. *The official source for "what do I do each day/week".*
- **Revenue Management (RM)** - the general industry name for the discipline; the department here is called RO (Revenue Optimization).
- **Fare filing** - publishing new or changed fares and rules so they are sellable in all channels (in the industry usually through ATPCO). (general practice) *Owned by Pricing.*
- **Fare family / branded fare** - a named bundle of fare conditions (bags, changes, refunds) sold to customers; several RBDs usually map to one family. (general practice)
- **Dynamic / continuous pricing** - pricing that can offer fares between or beyond fixed bucket levels, rather than only the filed fare per RBD. (general practice)
