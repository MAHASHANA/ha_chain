# 24: Escrow, Cost and Direction

*December 14, 2026. Draft for discussion.*

## Summary

Ha_Chain aims to make transfers between the US and India cheaper for ordinary people, in both directions. The idea is to match people with opposite needs, so dollars stay in the US and rupees stay in India.

The proposal is to launch a free US-India cost comparison tool first, then add transfers through a licensed partner. Nothing here is final. Costs marked as estimates need real quotes, and the legal points need qualified counsel.

## Where the project stands

There is a working prototype, but it is not ready for real money.

- **Built:** a backend, a matching engine, Stellar testnet recording, five Solidity contracts, a web demo page and a 10-screen mobile app.
- **Simulated:** the local payments (UPI, ACH and others) always succeed, and the Stellar escrow is an in-memory stand-in.
- **Missing before launch:** escrow in the matching flow, real sanctions screening with an audit trail, suspicious-activity reporting, and a contract audit.

## Escrow

Escrow stops one person paying while the other walks away. The matching engine has none today: it triggers both payments, then records the match on Stellar.

The difficulty is that dollars in a US bank and rupees in an Indian bank are off-chain. A smart contract cannot hold them unless both people first convert to tokens.

| Option | How it works | Strength | Weakness |
| --- | --- | --- | --- |
| A. Collect, then pay out | Each side pays into a local account; payouts start only when both arrive | Works with ordinary bank money | Someone licensed must hold the funds |
| B. On-chain escrow | Both sides deposit stablecoins in a contract | Least trust in a company | Needs crypto ramps; no established regulated rupee stablecoin that we know of |
| C. Hybrid | Dollars locked as USDC, rupees confirmed by a partner | One side is on-chain | Trust moves to whoever confirms |
| D. Bonded agents | Agents pay out first, backed by collateral | Fast payouts | Losses covered only up to the collateral |

**Recommendation:** option A, with a licensed partner holding the money. Smart-contract escrow stays a later option for stablecoin flows.

Any option also needs an exchange rate fixed at match time, automatic refunds, handling for one failed payout, and daily reconciliation. The current contract matches amounts 1:1 with no currency conversion.

## Cost and how this compares with Wise

The cheapest way to offer transfers is to build the software and let a licensed partner collect, hold and pay out.

| Route | Rough upfront cost (estimate, no quotes yet) |
| --- | --- |
| Own US licenses, state by state | $1M+ and 1–2 years |
| On-chain escrow | Tens of thousands for the audit, plus ramps and legal |
| Licensed partner | $10,000–50,000, plus per-transaction fees |

Wise already pays out from local accounts, so keeping money in-country is not unique to Ha_Chain. Project notes put Wise at $6.43 per $1,000, which caps what a Wise user could save. An unmatched partner transfer might cost us $3–5, an estimate that implies a saving of roughly $1–3.

Matching can cut costs further, but flows are lopsided. Project research ([doc 16](16_MATHEMATICAL_BREAKTHROUGH.md)) puts USA-to-India at 22 times the reverse, so about 4.5% of remittance volume could be matched directly. The same research argues for 70–85% if business payments and 20+ corridors are included; that is a model, not a tested result.

A flat $0.99 for everyone is therefore not a promise we can make today. Larger savings may exist for people using banks or high-markup apps, and for Indian families sending money to the US.

## Proposed path

Start with something that helps people save without touching their money.

1. **Free comparison tool.** Enter an amount and direction, and see what actually arrives with each provider, including the exchange-rate markup. Estimated launch cost: under about $100.
2. **Build trust and learn.** See who sends, how much and which way. Any referral fees are disclosed and never affect rankings.
3. **Add transfers through a licensed partner.** Match where possible, use normal currency exchange for the rest, and always show the full cost.

Similar comparison sites exist. Ours would focus on US-India in both directions, in plain language and Indian languages.

## Open questions

- **Demand:** would people you know switch providers to save a few dollars per transfer? What would make them trust a new name?
- **Direction:** is the comparison tool the right first step, or should we go straight to a partner?
- **Partners:** do you know a licensed US or Indian payments company that might support matching?
- **US law:** project research ([doc 20](20_B2C_LEGAL_FRAMEWORK.md)) says Ha_Chain is very likely a money transmitter. What changes if a partner holds the funds?
- **Indian law:** transfers must go through authorised dealer banks. Can matched transfers be structured that way?
- **Budget:** how much should be spent before there is proof of demand?

## Reading list

Start with the first two: they test the cost claim from opposite sides.

| Order | Paper | Why read it |
| --- | --- | --- |
| 1 | [Competing rails: cross-border payments](https://www.bis.org/publications/working-paper-1385-competing-rails-crossborder-payments-banks-fintechs-and-stablecoins) (Du, Huang, Scharfstein; BIS) | Compares all-in costs of banks, fintechs such as Wise, and stablecoins. Finds stablecoins are "not a panacea" |
| 2 | [On-chain Foreign Exchange and Cross-border Payments](https://www.circle.com/blog/on-chain-foreign-exchange-and-cross-border-payments) (Adams and others, 2023) | The optimistic case: up to 80% lower remittance cost. Written by Uniswap and Circle, who have a commercial interest |
| 3 | [Stablecoin arrangements in cross-border payments](https://www.bis.org/cpmi/publ/d220.htm) (CPMI, 2023) | What regulators worry about |
| 4 | [Atomic Cross-Chain Swaps](https://arxiv.org/abs/1801.09515) (Herlihy, 2018) | The theory behind "both sides pay or neither does". Covers on-chain assets, not bank money |
| 5 | [A Survey of Attacks on Ethereum Smart Contracts](https://doi.org/10.1007/978-3-662-54455-6_8) (Atzei, Bartoletti, Cimoli, 2017) | Common contract flaws, useful before reviewing our escrow code |
| 6 | [SoK: Decentralized Finance](https://arxiv.org/abs/2101.08778) (Werner and others, 2022) | Overview of protocol types and their technical and economic risks |
| 7 | [Project Mariana](https://www.bis.org/publ/othp75.htm) (BIS and three central banks, 2023) | An experiment in currency exchange using smart contracts |
