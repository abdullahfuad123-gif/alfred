# Africa market notes (synthetic world - plausible, not company data)

Alfred uses these notes to explain *why* a route behaves the way it does and what to check. Everything here is **demo content built from generally known travel patterns**; the owner should replace it with real market knowledge.
Tag flights: **LUN-HRE** is one flight number pair (EK713/714) with two legs; always analyse each leg separately.

## Regional groups, demand character and what drives them
| Group | Stations | Character | Peaks | Main flow beyond Dubai |
|---|---|---|---|---|
| East Africa | NBO, DAR, EBB, ZNZ | VFR + business + safari/leisure; strong connecting traffic to Indian Subcontinent, Europe, Far East | Jul-Aug, Dec-Jan (Kenya school holidays 24 Oct-4 Jan) | India, UK/Europe, China |
| Ethiopia | ADD | Hub for Ethiopian Airlines (strong local competitor); diaspora; China/India flow | Jan (Genna 7 Jan, Timkat 19-20 Jan), Aug, Dec | India, China, Europe, Americas |
| Southern Africa | JNB, CPT, LUN-HRE, LAD | JNB/CPT: leisure + business, premium cabins; Dec-Jan is the biggest peak. LUN/HRE: thinner, mid-week weak | Dec (1.22-1.35 index), Jan; low May | Australasia and Europe (JNB/CPT) |
| Egypt | CAI | Tourism inbound, expat outbound, religious calendar | Jun-Aug, Dec; Eid | Far East, India, Europe |
| West Africa | LOS, ABV, ACC, DSS, ABJ, CKY | Diaspora, business, oil and mining; higher fares, higher no-show and overbooking | Aug, Dec | India, Far East |
| North Africa | ALG, TUN, CMN | Diaspora to Europe with Dubai connection; religious holidays, summer | Jun-Aug (index 1.25), Eid | Far East, Europe |
| Indian Ocean | MRU, TNR | MRU leisure; TNR thin | Jul-Aug, Dec-Jan | Europe, India |

## Seasonality (index by month, 1.00 = average)
Alfred reads these from the data (`calendar`, or computed from `flown_cabin`), not from this table; the table is for explanations.
- JNB: Dec 1.22 / Jan 1.12 / May 0.88. CPT: Dec 1.35 / Jan 1.22 / May 0.85.
- NBO/EA: Aug 1.12, Dec 1.14, May 0.92.
- ADD: Jan 1.08, Aug 1.10, Dec 1.12.
- CAI: Jun-Aug about 1.15, Dec 1.10.
- North Africa: Jul-Aug 1.25, Dec 1.00.
Day-of-week: from Dubai, Friday/Saturday strongest; from Africa, Sunday strongest.

## Events (dates approximate; verify)
- **Ramadan** 2027: 8 Feb - 9 Mar; **Eid al-Fitr** 10-13 Mar 2027; **Eid al-Adha** 14-19 May 2027. Islamic holidays move about 11 days earlier each year, so compare by event, then by calendar date. Demand dips during Ramadan and spikes just before and after Eid.
- **Christmas / New Year** 15 Dec - 5 Jan. **South Africa summer school holidays** 5 Dec - 15 Jan. **Kenya school holidays** 24 Oct - 4 Jan.
- **Ethiopian Christmas (Genna)** 6-7 Jan, **Timkat** 19-20 Jan: diaspora peaks into ADD.
- **Easter 2027** 26-29 Mar; **Ethiopian Easter (Fasika)** 30 Apr - 3 May.

## Competitors (synthetic)
- NBO: Kenya Airways (home carrier, adding 10% seats from Jan 2027), flydubai (fare sale for December), Qatar, Ethiopian, Turkish.
- ADD: Ethiopian Airlines (home carrier with a promo for 5 Jan - 15 Feb 2027 and +8% seats from Dec), flydubai, Qatar, Turkish, Saudia.
- JNB: Qatar (upgauge from Jan 2027), Etihad, Ethiopian, Turkish, SAA. CPT: Qatar, Turkish, BA.
- CAI: EgyptAir, Air Arabia (additional frequencies SHJ-CAI from Dec), flydubai, Qatar.
- LUN/HRE: Ethiopian, Kenya, Qatar, SAA.
Typical competitor behaviours: low-cost carriers sale outbound leisure/VFR fares; home carriers protect local share with fares and capacity; Gulf carriers fight for connecting traffic to Asia.

## Booking behaviour by market type
- **VFR (NBO, EBB, DAR, ACC, LOS):** books earlier in school-holiday windows; heavy group/family share; higher no-show.
- **Leisure (JNB, CPT, MRU, ZNZ):** long lead time for peak dates, premium cabin demand; sensitive to fares in the shoulder.
- **Business/corporate (CAI, LOS, JNB):** later booking, higher-fare buckets, Monday/Thursday flights.
- **Connecting (all):** flow share 30-42% of the flight; connecting passengers from India and Far East book earlier and at lower prorated revenue.

## POS notes
- Home market (e.g. KE for NBO, ET for ADD) is the largest POS; AE, IN, GB, US, CN, DE, SA, PK are the main others.
- Zero or negative pickup in one POS while others book normally (the demo shows CN on ADD/NBO) usually means a distribution, ticketing or data problem, not demand.
