# Persona Simulation: Test Cases and Results

| | |
|---|---|
| **Run** | `scripts/simulate_personas.py --delay 0`, run id `11fa90` |
| **Date** | 2026-11-27 |
| **Branch** | `docs/jurisdiction-analysis` (uncommitted changes in `app/api/v1/demo.py`) |
| **Server** | Existing uvicorn on `127.0.0.1:8000` (started 22:59). A fresh server could not bind the port. |
| **Data** | The database still held 20 orders from an earlier run, so this run's orders were matched against them. |
| **Method** | One end-to-end run over the HTTP API, followed by manual checks: queries to `/demo/orders`, `/demo/matches` and `/demo/payments`, and reading `app/services/matching_engine.py`. **No automated unit tests were written or run.** |

## Scorecard

| Result | Count |
|---|---|
| Pass | 11 |
| Fail | 7 |
| Not tested | 2 |
| **Total** | **20** |

## Test cases

| ID | Area | Test | Expected | Actual | Result |
|---|---|---|---|---|---|
| TC-01 | Onboarding | Register 20 personas through the auth API | 20 users created | 20 users created | Pass |
| TC-02 | Onboarding | Fund each wallet with the faucet (uses the Decimal fix in `demo.py`) | Each wallet credited 5,000 | 20/20 credited 5,000, no type error | Pass |
| TC-03 | FX | Load live FX rates | Rates for all corridor currencies | EUR 0.91, GBP 0.76, INR 92.52, MXN 19.70, NGN 1,365.96, PHP 63.78, SOS 571.41 | Pass |
| TC-04 | Orders | Submit 20 orders in 3 waves | 20 orders accepted | 20 accepted | Pass |
| TC-05 | Pool | Pool view after each wave lists the open orders | Every open order shown, by currency pair | Shown correctly for this run. The script hides other runs' orders, which concealed TC-10. | Pass |
| TC-06 | Direct match | Maria (USD→MXN) and Carlos (MXN→USD), equal value | Each pays the other's recipient domestically | Maria 300.00 USD → Diego Ruiz (ACH). Carlos 5,908.88 MXN → Elena Lopez (SPEI). | Pass |
| TC-07 | Direct match | Tunde (GBP→NGN) and Chidi (NGN→GBP), unequal value | Tunde fully matched, Chidi partly matched | Tunde 305.21 GBP → Emeka Okafor (FPS). Chidi 398,845.67 NGN → Funmi Bakare (Opay). 295,060.28 NGN still open. | Pass |
| TC-08 | Direct match | Jose (USD→PHP) and Liza (PHP→USD) | One payment each way | Correct totals, but each side split into a main payment plus a dust payment (0.01 USD, 0.64 PHP). See TC-14. | Pass |
| TC-09 | Partial match | Ali (500 USD→INR) filled from several INR senders | Priya Sharma receives 46,260.21 INR in total | 9,252.04 + 27,755.20 + 0.93 + 9,252.04 = 46,260.21 INR | Pass |
| TC-10 | Isolation | This run's orders match only this run's orders | No contact with the earlier run's orders | Raj's INR went to the earlier run's orders: 23,130.11 INR → Meera Nair and 13,878.06 INR → Kavya Rao. Both runs use the same recipient names, so the ledger is misleading. | **Fail** (test setup) |
| TC-11 | Triangular | Matched amount compared in a common currency (USD) | Smallest leg measured in USD | `find_triangular_match` takes the smallest of raw amounts in SOS, EUR and USD, then subtracts the same raw number from all three orders. Amina's earlier SOS order lost 419.2 SOS (about $0.73) while about $420 moved on the other legs. | **Fail** (engine bug) |
| TC-12 | Triangular | A (X→Y), B (Y→Z), C (Z→X): each sender pays, in their own currency, the recipient who wants that currency | A pays C's recipient, B pays A's recipient, C pays B's recipient | B → A's recipient is correct. A pays **B's** recipient instead of C's, and C pays their **own** recipient. Old Amina order paid 96,682.54 **SOS** to Sam Carter in the US. Abdi paid 169.20 **USD** to Hodan Hassan in Somaliland (Zaad). Klaus paid 40.40 **EUR** to Sam Carter in the US (ACH). Across both runs, Lars Becker in Germany also received 250 USD. | **Fail** (engine bug, P0) |
| TC-13 | Order state | An order with nothing left becomes `fully_matched` | Status `fully_matched`, 0 left | Vikram is still `partially_matched` with 2.9e-13 INR left. Three such orders across both runs stay in the pool permanently. | **Fail** (float bug) |
| TC-14 | Payments | No payments below a meaningful amount | No dust legs | 13 dust payments across both runs: 0.01 USD (×5), 0.02 USD, 0.03 USD, 0.93 INR (×3), 0.64 PHP (×2), 0.01 GBP. Each creates a match and a Stellar transaction. | **Fail** (float bug) |
| TC-15 | Blockchain | Each match recorded on the Stellar testnet | 15/15 matches have a transaction hash | 15/15 recorded | Pass |
| TC-16 | No counterparty | Mesfin (USD→ETB), with no ETB sender and no liquidity | Order stays `pending`, nothing paid | `pending`, 300.00 open, no payment | Pass |
| TC-17 | Liquidity pool | Unmatched remainder filled from liquidity providers | Liquidity fill created | Not exercised: pool TVL was 0 in every currency, `lp_fills=0` | Not tested |
| TC-18 | Reporting | Summary counts every match this run took part in | Matches where this run's order is leg 1, 2 or 3 | The script counts a match only when this run's order is `order_id_1`. Both triangular matches this run took part in (169.20 and 40.40) and matches where it was leg 2 are left out. "Volume matched $3,091.99" undercounts. | **Fail** (script bug) |
| TC-19 | Robustness | `find_partial_matches` always ends | Loop ends | Suspected from code reading: if a leftover rounds to 0.00, `amount_unmatched` never drops and the `while` loop can spin forever. Not triggered in this run. | Not tested |
| TC-20 | Environment | Simulation runs on a fresh server and an empty database | Clean start | A server from 22:59 already held port 8000. The new server failed (`Errno 98`) and the script used the old one and its old data. | **Fail** (test setup) |

## Per-persona outcome

| Persona | Pair | Sent | Matched | Still open | Status | Note |
|---|---|---|---|---|---|---|
| Ali Khan | USD→INR | 500.00 | 500.00 | 0.00 | fully_matched | |
| Raj Patel | INR→USD | 46,260.21 | 46,260.21 | 0.00 | fully_matched | Mostly matched with the earlier run's orders (TC-10) |
| Maria Lopez | USD→MXN | 300.00 | 300.00 | 0.00 | fully_matched | |
| Carlos Ruiz | MXN→USD | 5,908.88 | 5,908.88 | 0.00 | fully_matched | |
| Jose Santos | USD→PHP | 200.00 | 200.00 | 0.00 | fully_matched | Dust leg |
| Liza Reyes | PHP→USD | 12,755.57 | 12,755.57 | 0.00 | fully_matched | Dust leg |
| Tunde Bakare | GBP→NGN | 305.21 | 305.21 | 0.00 | fully_matched | Dust leg |
| Chidi Okafor | NGN→GBP | 693,905.95 | 398,845.67 | 295,060.28 | partially_matched | |
| Sneha Iyer | USD→INR | 800.00 | 800.00 | 0.00 | fully_matched | |
| Vikram Singh | INR→USD | 27,756.13 | 27,756.13 | 0.00 | partially_matched | Wrong status (TC-13) |
| Rosa Hernandez | USD→MXN | 150.00 | 150.00 | 0.00 | fully_matched | |
| Ana Gutierrez | MXN→USD | 2,954.44 | 2,954.44 | 0.00 | fully_matched | |
| Abdi Hassan | USD→SOS | 250.00 | 169.20 | 80.80 | partially_matched | "Matched" through a broken triangle; paid his own recipient in USD (TC-12) |
| Amina Warsame | SOS→EUR | 131,424.26 | 0.00 | 131,424.26 | pending | |
| Klaus Meyer | EUR→USD | 209.60 | 209.60 | 0.00 | fully_matched | Through broken triangles; 40.40 EUR went to his own US recipient (TC-12) |
| Deepak Rao | USD→INR | 1,000.00 | 450.00 | 550.00 | partially_matched | |
| Priyanka Nair | USD→INR | 250.00 | 0.00 | 250.00 | pending | |
| Kaveri Tech Ltd | INR→USD | 115,650.53 | 115,650.53 | 0.00 | fully_matched | |
| Mesfin Tadesse | USD→ETB | 300.00 | 0.00 | 300.00 | pending | No counterparty (expected) |
| Anil Mehta | INR→USD | 9,252.04 | 9,252.04 | 0.00 | fully_matched | |

Totals: 13 fully matched, 4 partly matched, 3 pending.

## Defects found

| ID | Severity | Where | Defect | Proposed fix |
|---|---|---|---|---|
| BUG-1 | P0 | `matching_engine.py` `find_triangular_match` | Amounts in different currencies compared and subtracted as raw numbers | Convert each leg to USD, take the minimum, and convert back to each order's source currency, as `find_direct_match` does |
| BUG-2 | P0 | `matching_engine.py` `execute_match` | Triangle legs pay the wrong recipients, including the sender's own recipient abroad | Route leg 1 to order 3's recipient (A pays C's recipient), keep leg 2, and route leg 3 to order 2's recipient (C pays B's recipient). Convert each leg's amount from USD. |
| BUG-3 | P1 | `matching_engine.py` | Float leftovers (about 1e-13) keep orders open and create dust payments | Use `Decimal`, or treat anything below 0.01 as zero and close the order |
| BUG-4 | P1 | `matching_engine.py` `find_partial_matches` | Possible infinite loop when a matched amount rounds to 0 | Stop the loop when a match doesn't reduce `amount_unmatched` |
| BUG-5 | P2 | `scripts/simulate_personas.py` | No isolation between runs, and recipient names reused | Reset the database at start, or tag recipient names with the run id |
| BUG-6 | P2 | `scripts/simulate_personas.py` | Summary counts only matches where this run's order is leg 1 | Count a match if any of its orders belongs to this run |
