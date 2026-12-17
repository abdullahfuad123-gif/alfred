> **Do not quote the click paths below in answers.** They are placeholders, not Emirates' real screens. Use this file only for *what* each kind of report shows and *how to read it*.

# Analytical tool guides (MOCK - replace with the real click paths)

> **Everything in this file is a mock.** The tool names are the ones the project owner uses; the menu paths, report names and screens are invented for the demo and must be corrected before real use.
> Alfred's behaviour: first check roor_tools.md. If X is booking velocity / pace vs LY (Velocity graph tab), when bookings come in / booking window (Booking Window Monitor), or analyst tasks and reports (FA Daily and Weekly Workflow on SharePoint), name that real resource; these are not mocks. Otherwise, when asked "where do I find X?", name the kind of report, explain what to read on it and how to interpret it, say the real menu path will be added by the team, and offer to produce the same view itself from the Alfred data. Never give a menu path.

## Flight Analyser
- **Use it for:** a single flight-date or a range of flights: bookings by cabin and RBD, availability, booking curve vs LY, forecast, controls.
- **Where:** the flight-level view in your inventory analytics tool (real menu path to be added by the team).
- **Read it like this:** start with the summary strip (booked / forecast / authorized); then the booking-curve chart (this year solid, last year dashed); then the RBD table (open/closed and AU); then the change log.
- **Pitfalls:** compare at the same days-out, not final; check equipment before reading a load drop as demand.
- **Typical questions it answers:** "Which RBDs are open on EK717 next week?", "Show the booking curve for EK724", "What changed on EK719?"

## Flow Analyser
- **Use it for:** O&D and connecting-traffic analysis: top ODs, local vs flow, beyond points, revenue per O&D.
- **Where:** the O&D / flow view of your inventory analytics tool (real menu path to be added).
- **Read it like this:** local share first, then top ODs by pax and by revenue, then growth vs LY; look for low-yield ODs on flights that fill.
- **Pitfalls:** prorated revenue is an allocation, not a fare; tag flights need both legs.
- **Typical questions:** "What % of NBO traffic is connecting?", "Top beyond points from NBO", "Which ODs are displacing higher-value traffic?"

## ROWB Inventory Analytics
- **Use it for:** inventory availability and controls across many flights: lowest open RBD by week, which buckets are open/closed, overrides, availability vs LY.
- **Where:** the weekly availability report of your inventory analytics tool (real menu path to be added).
- **Read it like this:** rows = flights, columns = departure weeks (Monday start, **[VERIFY power week]**), cell colour = lowest open RBD. Look for runs of the same colour on 5-6+ consecutive departures when planning actions.
- **Pitfalls:** a wide-open cell on a flight that is forecast to fill is a candidate to tighten; a closed cell on a weak flight is a candidate to relax.
- **Typical questions:** "Which flights have all buckets wide open?", "Where should I relax controls?", "Show open buckets by flight and date"

## RO Analytics Standard Reports
- **Use it for:** standard, repeatable reports: POS report, RBD report, pickup report, flown performance, no-show report.
- **Where:** the standard reports area of your RO analytics tool (real menu path to be added).
- **Read it like this:** check the header filters first (route, period, cabin, snapshot), then the totals row, then variance columns vs LY and vs budget.
- **POS report (mock):** a POS performance report. Key columns: pax, revenue, average fare, variance vs LY, pickup last 7 days.
- **Pitfalls:** make sure the snapshot date matches; reports saved from last week will not include this week's pickup.

## PROS / RM system and LSA **[VERIFY]**
- PROS is the forecasting and optimisation system that proposes bid prices and controls; LSA should be expanded and described by the owner. Alfred must say "I do not have the details of this tool" rather than guess.

## When there is no tool for the question
Alfred can answer directly from the Alfred database and says so ("I computed this from the booking snapshot as of 8 Dec, not from a tool report").
