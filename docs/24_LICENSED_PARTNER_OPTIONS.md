# 24: Licensed Partner Options, and What the Crypto Escrow Does (and Doesn't) Solve

**Research date:** Dec 7, 2026. **Not legal advice.** Web research for preparing partner and counsel
conversations. Sources are mostly secondary (vendor blogs, law-firm summaries, news), so confirm
every claim with the partner or with counsel before relying on it. Builds on doc 20 (money-transmitter
analysis) and doc 22 (jurisdiction).

---

## Part A: Isn't the crypto escrow the reason we didn't need a license?

**No.** The escrow solves a different problem.

| Problem | What solves it | Does crypto escrow solve it? |
|---|---|---|
| **Trust:** one side pays, the other doesn't (hawala's core risk) | Funds locked until both legs are matched | **Yes.** This is what `Escrow.sol` is for |
| **Permission:** who may move other people's money | A license, or operating under a licensed partner | **No** |

Four reasons the escrow doesn't remove the license requirement:

1. **Dollars and rupees aren't crypto.** Ali has USD in a bank; his mother needs INR in a bank.
   Someone must turn USD into a stablecoin and the stablecoin into INR. Both ramps are regulated
   activities. The escrow sits only in the middle.

2. **FinCEN's own guidance (FIN-2019-G001, May 2019).** As summarized by Sidley and CoinDesk: "when a
   DApp performs money transmission, the definition of money transmitter will apply to the DApp, the
   owners/operators of the DApp, or both." The carve-out is for platforms that **only match** bids
   and offers while the parties settle **independently of the platform** (Katten, Sidley summaries).
   **The irony:** doc 20's best defense was "Ha_Chain never touches funds." An escrow that holds and
   releases funds is exactly what removes that defense. The feature that fixes trust is the feature
   that makes you a transmitter.

3. **The "immutable code" defense has weakened since doc 07 was written.**
   - *Van Loon v. Treasury* (5th Cir. 2024) held that immutable contracts aren't "property" under
     **sanctions** law. It said nothing about **money-transmission** law.
   - Tornado Cash developer **Roman Storm was convicted** (Aug 6, 2025) of conspiring to run an
     unlicensed money transmitting business (18 U.S.C. §1960). His acquittal motion was argued in
     April 2026; no ruling found. Retrial on the other counts: April 2027.
   - The **Blockchain Regulatory Certainty Act** (S.3611, Jan 2026) would exempt *non-controlling*
     developers. It is **not law**, and CLARITY (which carried the same idea) failed cloture
     Sep 15, 2026. Even if passed, it protects developers who don't control funds. A company that
     runs the app, the KYC and the matching engine is an operator, not just a developer.

4. **India's law applies to the people in India regardless of technology.** FEMA §3 bars a resident
   from making a payment on behalf of a non-resident except through an authorised person. Raj paying
   INR to Ali's mother, in exchange for dollars paid in the US, is that pattern (it's why hawala is
   illegal in India). Sources say §3(a) contraventions **cannot be compounded** and go to the
   Enforcement Directorate. Separately, the RBI remains hostile to stablecoins (Dec 2025 Financial
   Stability Report: risks "outweigh their purported benefits"; government discussion paper delayed
   five times).

**Consequence for CLAUDE.md:** "Layer 1: Immutable Protocol (Cannot be regulated)" overstates the
position. The escrow is still worth keeping, for settlement safety, not as a legal shield.

---

## Part B: The partner models

| Model | How it works | You get | Main risk |
|---|---|---|---|
| **1. Licensed transmitter as agent** ("licensing-as-a-service") | You become the partner's authorized delegate. They keep the license and the regulator relationship | Fastest legal start in the US | You must follow their compliance program; they can drop you |
| **2. Sponsor bank / BaaS** | A bank holds the charter; a BaaS platform supplies APIs | Bank accounts, ACH, cards | Relationships end with little notice; the Synapse collapse (2024) froze end users' money for months |
| **3. Embedded cross-border API** (e.g. Wise Platform) | Partner performs the whole remittance; you are the front end | Licensed in both countries on day one | Little room for your own matching model |
| **4. Stablecoin orchestration + licensed payout** (e.g. Bridge, Zero Hash, Circle CPN) | USD → USDC (US-licensed partner) → INR payout (India-side licensed partner) | Closest to the Ha_Chain architecture | India side still goes through authorised channels; RBI stance |

Industry context: 49 states + DC require a money transmitter license (Montana excepted); estimates for
doing all of them yourself exceed $500K–$1M (doc 20). Law firms describe partner models as "a bridge
rather than a destination" (Taft, 2026).

---

## Part C: Companies (USA → India focus)

| Company | Model | What I could verify | Not verified |
|---|---|---|---|
| **Circle Payments Network (CPN)** | 4 | INR payouts via partner **Saber** over IMPS/RTGS/NEFT, announced Jan 27, 2026. **Nium** joined as payout partner May 27, 2026. 175+ institutions enrolled; ~$14.7B annualized volume (Q2 2026) | Fees (unpublished). Built for financial institutions, so Ha_Chain may need to come in through a member |
| **Bridge (Stripe)** | 4 | US state money transmitter licenses (NMLS #2450917); fiat ↔ stablecoin "Orchestration" API | 2026 license changes; India payout coverage |
| **Zero Hash** | 1 / 4 | Money transmitter coverage reported as 51 US jurisdictions; payouts to 200+ countries (vendor-sourced) | Any India-specific route |
| **Wise Platform** | 3 | Embedded cross-border API; IndusInd Bank is its India bank partner; hosted KYC in India for individuals only | Whether it takes early-stage fintechs |
| **Nium** | 3 / 4 | RBI in-principle approval for Payment Aggregator and PPI licenses (Feb 2024); India payout playbook; CPN payout partner | Whether those approvals became final; inbound remittance authorisation |
| **Indian partner bank via RDA** | India leg | Rupee Drawing Arrangement: overseas licensed exchange houses partner with AD Category-I banks; personal remittances (e.g. family maintenance) allowed; credits only to KYC-compliant accounts | 2026 rule changes |

Not researched yet: Thunes, TerraPay, BVNK, Conduit, Lead Bank, Column, Cross River.

---

## Part D: What a partner will ask of Ha_Chain

Typical requirements (confirm per partner):

- [ ] A US legal entity, founders' background checks and beneficial-ownership disclosure
- [ ] A written BSA/AML program and a **named compliance officer**
- [ ] KYC on senders (partner may provide it), sanctions screening (bhanu's branch is a start)
- [ ] Transaction monitoring and a path to escalate suspicious activity to the partner
- [ ] **CFPB Remittance Rule** (Reg E, Subpart B) handling: pre-payment disclosure, receipt,
      30-minute cancellation right, error resolution
- [ ] Complaint handling and record keeping
- [ ] Security posture (often SOC 2 expected later); no secrets in the repo (see `render.yaml`)
- [ ] For India: purpose codes, recipient accounts that are KYC-compliant
- [ ] Commercials: setup fees, minimum volumes, reserves

---

## Part E: What this means for the design

With a licensed partner, **the INR leg is paid through the partner's licensed Indian channel**, not
by a matched counterparty in India. So the matching idea changes role:

- **Before:** "Matching lets us move money without a license."
- **After:** "Matching is netting inside a licensed system." Opposite flows cancel in the partner's
  (or Ha_Chain's own, later) local pools, so less money is converted and wired. That is lawful when
  the netting entity is licensed in each country, and it is how **Wise** works: local accounts in
  each country, with flows netted internally. Wise is, in effect, the licensed version of this idea.

The differentiator becomes **better matching and lower cost**, not "no license needed." The
contracts, escrow and netting simulator all remain useful under that framing.

---

## Recommended next steps

1. Correct the "cannot be regulated" claim in CLAUDE.md and doc 07 (user decision).
2. Shortlist three partners: one embedded (Wise Platform), one stablecoin orchestrator (Bridge or
   Zero Hash), one India payout route (CPN via Saber/Nium).
3. Send each a one-page description and ask: Do you take pre-revenue startups? Agent or API model?
   India payout route? Fees and minimums? Can we net flows on our side?
4. Payments counsel before signing: doc 22's question list plus this doc's Part A.

---

## Sources
- Money transmitter licensing routes: [Finextra](https://www.finextra.com/blogposting/30783/money-transmitter-license-in-2026-requirements-costs-and-a-practical-roadmap-for-fintechs), [Lexology / Taft](https://www.lexology.com/library/detail.aspx?g=5402c4d0-eebd-42b9-836d-9cf9d1db8d32), [Taft (Oct 2026)](https://www.taftfintech.com/2026/10/fastest-route-to-market-money-transmission-licensing-roadmaps-for-fintechs-3/), [LaaS guide](https://www.fintegrationfs.com/post/license-as-a-service-fintech-guide)
- Circle CPN: [Circle on X (India payouts)](https://x.com/circle/status/2016239793949057248), [Circle CPN roadmap](https://www.circle.com/blog/cpn-momentum-and-upcoming-roadmap), [Nium + Circle](https://www.nium.com/newsroom/nium-circle-usdc-settlement-global-payouts), [Crypto Economy (175+ institutions)](https://crypto-economy.com/circles-payments-network-surpasses-175-institutions-as-cpn-wins-money20-20-bronze-award/), [StablecoinInsider (BVNK vs CPN)](https://stablecoininsider.org/bvnk-vs-circle-payments-network/)
- Bridge: [Bridge US licenses](https://www.bridge.xyz/legal/licenses/us-licenses-and-registrations), [Stripe Meow case study](https://stripe.com/us/customers/meow-spotlight)
- Zero Hash: [StablecoinInsider review](https://stablecoininsider.org/zero-hash-review-2026-the-regulated-infrastructure-platform-behind-wall-streets-crypto-ambitions/), [Protofire payout rails](https://protofire.io/guides/stablecoin-payout-rails/)
- Wise Platform: [IndusInd partnership](https://wise.com/in/blog/wise-platform-partners-with-indusind-bank), [Q4 2025 update](https://wise.com/gb/blog/wise-platform-mission-update-q4-2025), [Wise Platform](https://wise.com/platform)
- Nium India: [Inc42](https://inc42.com/buzz/nium-gets-rbi-nod-for-prepaid-payment-instrument-payment-aggregator-licences), [Nium India playbook](https://playbook.nium.com/country/india)
- RDA: [RBI FAQ](https://www.rbi.org.in/commonman/english/scripts/FAQs.aspx?Id=1692), [Decentro](https://decentro.tech/blog/foreign-inward-remittance-rbi-guidelines/)
- FinCEN 2019 guidance: [Sidley](https://www.sidley.com/ja/insights/newsupdates/2019/05/fincen-updates-guidance-regarding-convertible-virtual-currencies), [CoinDesk](https://www.Coindesk.Com/markets/2019/05/09/fincen-says-some-dapps-are-subject-to-us-money-transmitter-rules/), [Katten](https://katten.com/insights/advisories/fincen-publishes-guidance-pertaining-to-certain-business-models-involving-convertible-virtual-currencies)
- Roman Storm: [The Block (Apr 2026)](https://www.theblock.co/news/regulation/2026-04-09-tornado-cash-developer-roman-storms-fate-unclear-says-judge-failla-396922), [crypto.news (retrial Apr 2027)](https://crypto.news/tornado-cash-co-founder-roman-storm-retrial-pushed-to-april-2027/)
- BRCA: [S.3611 text](https://www.govtrack.us/congress/bills/119/s3611/text), [H.R.3533 text](https://www.congress.gov/bill/119th-congress/house-bill/3533/text)
- FEMA §3 / compounding: [ICAI FEMA notes](https://live.icai.org/bos/vcc/pdf/FEMA_Theory_Notes.pdf), [Legal Wires](https://legal-wires.com/india-rbi/why-fema-violations-get-compounded-not-prosecuted-the-quiet-settlement-system/)
- RBI on stablecoins: [Payment Expert (Jul 2026)](https://paymentexpert.com/2026/07/08/india-rbi-wants-ban-crypto-stablecoin/), [CryptoTimes (Apr 2026)](https://www.cryptotimes.io/2026/04/01/indias-crypto-policy-delayed-again-as-rbi-blocks-discussion-paper/), [CryptoTimes (Jul 2026)](https://www.cryptotimes.io/2026/07/01/from-genius-act-to-mica-indias-rbi-notes-global-regulatory-steps-on-stablecoins/)
