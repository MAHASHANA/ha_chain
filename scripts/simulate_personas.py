"""Simulate 20 personas using Ha_Chain end to end, over the real HTTP API.

Flow:
  1. Register 20 personas (auth API) and fund their demo wallets (faucet).
  2. Submit their orders in 3 waves. After each wave, print the live pool,
     then trigger a matching cycle and print what got matched.
  3. Print every local payment (the "money sent" legs) and a per-persona
     ledger showing that each recipient was paid domestically.

Run the server first, in demo mode with an admin token (the script reads the
all-users demo views and triggers matching, which need it):
    DEMO_MODE=true DEMO_ADMIN_TOKEN=local-sim venv/bin/uvicorn app.main:app --port 8000
Then:
    DEMO_ADMIN_TOKEN=local-sim venv/bin/python scripts/simulate_personas.py \
        [--base http://127.0.0.1:8000] [--delay 3]

Each persona registers, auto-approves demo KYC and funds their own wallet with
their own JWT, then places orders with it, exactly like the web UI.

Open http://127.0.0.1:8000 while it runs to watch the pool in the web UI.
Everything here is simulated: demo balances, mock local rails, Stellar testnet.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import uuid

import httpx

# ---------------------------------------------------------------------------
# 20 personas. Each one sends `amount` of `src` so a recipient gets `tgt`.
# The mix is chosen to exercise every path in the matching engine:
#   - USD<->INR: 4 senders vs 3 (+1 late) -> direct + partial matches
#   - USD<->MXN, USD<->PHP, GBP<->NGN: balanced pairs -> direct matches
#   - USD->SOS, SOS->EUR, EUR->USD: no direct pair -> triangular match
#   - USD->ETB: no counterparty at all -> stays in the pool (flow imbalance)
# ---------------------------------------------------------------------------
PERSONAS = [
    # wave, name, country, src, tgt, usd_value (converted at live FX), recipient name, recipient account, rail, story
    (1, "Ali Khan",         "USA", "USD", "INR", 500,     "Priya Sharma",    "priya@upi",        "upi",    "Software engineer in Austin, supports parents in Pune"),
    (1, "Raj Patel",        "IND", "INR", "USD", 500,   "Mike Johnson",    "+14155559999",     "ach",    "Pays son's rent at NC State"),
    (1, "Maria Lopez",      "USA", "USD", "MXN", 300,     "Elena Lopez",     "CLABE-0123456789", "spei",   "Nurse in Charlotte, sends to mother in Puebla"),
    (1, "Carlos Ruiz",      "MEX", "MXN", "USD", 300,    "Diego Ruiz",      "+17045550101",     "ach",    "Monterrey exporter paying a US freelancer"),
    (1, "Jose Santos",      "USA", "USD", "PHP", 200,     "Ana Santos",      "+639171234567",    "mobile_money:GCash",  "Caregiver in Raleigh, family in Cebu"),
    (1, "Liza Reyes",       "PHL", "PHP", "USD", 200,   "Mark Reyes",      "+19195550188",     "ach",    "Manila BPO manager paying US software subscription"),
    (1, "Tunde Bakare",     "GBR", "GBP", "NGN", 400,     "Funmi Bakare",    "0803-555-0101",    "mobile_money:Opay", "Accountant in London, sister in Lagos"),

    (2, "Chidi Okafor",     "NGA", "NGN", "GBP", 508,  "Emeka Okafor",    "GB29NWBK60161331", "sepa:FPS",    "Lagos parent paying UK university fees"),
    (2, "Sneha Iyer",       "USA", "USD", "INR", 800,     "Lakshmi Iyer",    "lakshmi@upi",      "upi",    "Data scientist in Seattle, parents in Chennai"),
    (2, "Vikram Singh",     "IND", "INR", "USD", 300,   "Arjun Singh",     "+12065550123",     "ach",    "Pays daughter's living costs in Seattle"),
    (2, "Rosa Hernandez",   "USA", "USD", "MXN", 150,     "Pablo Hernandez", "CLABE-9876543210", "spei",   "Construction worker in Durham, brother in Jalisco"),
    (2, "Ana Gutierrez",    "MEX", "MXN", "USD", 150,    "Sofia Gutierrez", "+19195550177",     "ach",    "Guadalajara family paying US exchange-program fee"),
    (2, "Abdi Hassan",      "USA", "USD", "SOS", 250,     "Hodan Hassan",    "+252634000001",    "mobile_money:Zaad",   "Minneapolis driver, family in Hargeisa"),
    (2, "Amina Warsame",    "SOM", "SOS", "EUR", 230,  "Lars Becker",     "DE89370400440532", "sepa",   "Hargeisa importer paying a German supplier"),
    (2, "Klaus Meyer",      "DEU", "EUR", "USD", 230,     "Sam Carter",      "+19805550144",     "ach",    "Berlin startup paying a US contractor"),

    (3, "Deepak Rao",       "USA", "USD", "INR", 1000,    "Kavya Rao",       "kavya@upi",        "upi",    "Doctor in Atlanta, funds sister's wedding"),
    (3, "Priyanka Nair",    "USA", "USD", "INR", 250,     "Meera Nair",      "meera@upi",        "upi",    "Grad student in Chapel Hill, sends to grandmother"),
    (3, "Kaveri Tech Ltd",  "IND", "INR", "USD", 1250,  "US Contractors",  "+15125550100",     "ach",    "Indian IT firm paying US-based contractors (B2B reverse flow)"),
    (3, "Mesfin Tadesse",   "USA", "USD", "ETB", 300,     "Selam Tadesse",   "+251911000001",    "mobile_money:Telebirr","DC taxi driver, family in Addis Ababa"),
    (3, "Anil Mehta",       "IND", "INR", "USD", 100,    "Rohan Mehta",     "+19195550166",     "ach",    "Pays son's textbooks at Duke"),
]


def hr(title: str = "") -> None:
    print("\n" + "=" * 92)
    if title:
        print(f"  {title}")
        print("=" * 92)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--delay", type=float, default=3.0, help="seconds to pause between steps")
    ap.add_argument("--admin-token", default=os.environ.get("DEMO_ADMIN_TOKEN", ""),
                    help="server's DEMO_ADMIN_TOKEN (default: $DEMO_ADMIN_TOKEN)")
    args = ap.parse_args()
    if not args.admin_token:
        print("Set DEMO_ADMIN_TOKEN (or --admin-token) to the server's demo admin token.")
        return 1

    api = args.base.rstrip("/") + "/api/v1"
    client = httpx.Client(timeout=300, headers={"X-Demo-Admin-Token": args.admin_token})
    run_tag = uuid.uuid4().hex[:6]

    try:
        client.get(args.base + "/health").raise_for_status()
    except Exception as exc:  # noqa: BLE001
        print(f"Server not reachable at {args.base}: {exc}")
        return 1

    # ---------------------------------------------------------------- 1. personas
    hr(f"STEP 1  Registering {len(PERSONAS)} personas  (run {run_tag})")
    users: dict[str, dict] = {}
    for i, (_, name, country, src, *_rest) in enumerate(PERSONAS):
        slug = name.lower().replace(" ", ".")
        r = client.post(f"{api}/auth/register", json={
            "email": f"{slug}.{run_tag}@sim-hachain.com",
            "phone": f"+1555{run_tag[:3].encode().hex()[:3]}{i:04d}",
            "password": "simulate-1234",
            "full_name": name,
            "country_code": country,
            "default_currency": src,
        })
        if r.status_code >= 400:
            print(f"  ! register failed for {name}: {r.status_code} {r.text[:200]}")
            return 1
        uid = str(r.json()["id"])
        auth = {"Authorization": f"Bearer {r.json()['access_token']}"}
        for step, resp in (
            ("kyc", client.post(f"{api}/demo/kyc-verify", headers=auth)),
            ("faucet", client.post(f"{api}/demo/faucet", headers=auth,
                                   params={"amount": 5000, "currency": "USDC"})),
        ):
            if resp.status_code >= 400:
                print(f"  ! {step} failed for {name}: {resp.status_code} {resp.text[:200]}")
                return 1
        users[name] = {"id": uid, "country": country, "auth": auth}
        print(f"  + {name:<17} {country}  id={uid[:8]}  wallet funded 5,000 USDC (demo)")

    # Live FX: personas think in USD value, pay in their own currency
    fx = {c: client.get(f"{api}/demo/fx-rate", params={"source": "USD", "target": c}).json()["rate"]
          for c in {p[3] for p in PERSONAS}}
    print("  Live FX (per 1 USD): " + ", ".join(f"{c} {r:,.2f}" for c, r in sorted(fx.items())))
    sent_amount: dict[str, float] = {}

    order_ids: dict[str, str] = {}
    name_by_order: dict[str, str] = {}
    auth_by_order: dict[str, dict] = {}

    # ---------------------------------------------------------------- 2. waves
    for wave in (1, 2, 3):
        time.sleep(args.delay)
        hr(f"STEP 2.{wave}  Wave {wave}: personas submit orders")
        for (w, name, _c, src, tgt, usd_value, rname, racct, rail, story) in PERSONAS:
            if w != wave:
                continue
            amount = round(usd_value * fx[src], 2)
            method, _, provider = rail.partition(":")
            rail = provider or method
            r = client.post(
                f"{api}/matching/orders",
                headers=users[name]["auth"],
                json={
                    "source_currency": src,
                    "target_currency": tgt,
                    "amount": amount,
                    "recipient_info": {"name": rname, "account": racct, "method": method, "provider": rail},
                    "max_wait_hours": 24,
                },
            )
            if r.status_code >= 400:
                print(f"  ! order failed for {name}: {r.status_code} {r.text[:200]}")
                continue
            oid = r.json()["id"]
            order_ids[name] = oid
            sent_amount[name] = amount
            name_by_order[oid] = name
            auth_by_order[oid] = users[name]["auth"]
            print(f"  -> {name:<17} {amount:>11,.2f} {src} -> {tgt:<3} for {rname:<16} via {rail:<8} | {story}")

        time.sleep(args.delay)
        print_pool(client, api, name_by_order, f"LIVE POOL after wave {wave} (before matching)")

        time.sleep(args.delay)
        hr(f"Matching cycle {wave}")
        stats = client.post(f"{api}/demo/match-now").json()
        print("  " + ", ".join(f"{k}={v}" for k, v in stats.items()))
        print_pool(client, api, name_by_order, f"LIVE POOL after matching cycle {wave}")

    # ---------------------------------------------------------------- 3. money sent
    time.sleep(args.delay)
    hr("STEP 3  Money sent: every leg is a DOMESTIC payment (nothing crosses a border)")
    payments = client.get(f"{api}/demo/payments", params={"limit": 200}).json()
    mine = [p for p in payments if p["order_id"] in name_by_order]
    mine.sort(key=lambda p: p["executed_at"] or "")
    print(f"  {'paid by':<17} {'amount':>14}      {'to recipient':<17} {'rail':<9} {'tx ref':<22} status")
    order_detail = {oid: client.get(f"{api}/matching/orders/{oid}", headers=auth_by_order[oid]).json()
                    for oid in name_by_order}
    for p in mine:
        payer = name_by_order[p["order_id"]]
        to = recipient_for_payment(client, api, p, name_by_order)
        print(f"  {payer:<17} {p['amount']:>14,.2f} {p['currency']:<4} -> {to:<17} {(p.get('recipient_info') or {}).get('provider') or p['payment_method'] or '-':<9} "
              f"{(p['tx_reference'] or '-')[:22]:<22} {p['status']}")

    matches = client.get(f"{api}/demo/matches", params={"limit": 200}).json()
    my_matches = [m for m in matches if m["order_id_1"] in name_by_order]
    on_chain = [m for m in my_matches if m.get("stellar_tx_hash")]

    # ---------------------------------------------------------------- 4. ledger
    hr("STEP 4  Per-persona outcome")
    print(f"  {'persona':<17} {'pair':<9} {'sent':>12} {'matched':>12} {'still in pool':>14}  status")
    for (_, name, _c, src, tgt, _usd, *_r) in PERSONAS:
        oid = order_ids.get(name)
        if not oid:
            continue
        amount = sent_amount[name]
        o = order_detail[oid]
        print(f"  {name:<17} {src}>{tgt:<5} {amount:>12,.2f} {o['amount_matched']:>12,.2f} "
              f"{o['amount_unmatched']:>14,.2f}  {o['status']}")

    total_usd = sum(m["amount"] for m in my_matches)
    fees = sum(m["protocol_fee"] or 0 for m in my_matches)
    hr("SUMMARY")
    kinds: dict[str, int] = {}
    for m in my_matches:
        kinds[m["match_type"]] = kinds.get(m["match_type"], 0) + 1
    print(f"  Personas: {len(users)}   Orders: {len(order_ids)}   Matches: {len(my_matches)} {kinds}")
    print(f"  Local payments executed: {len(mine)}   Volume matched: ${total_usd:,.2f}   Protocol fees (0.05%): ${fees:,.2f}")
    print(f"  Interface fees at $0.99/order: ${0.99 * len(order_ids):,.2f}")
    print(f"  Matches recorded on Stellar testnet: {len(on_chain)}/{len(my_matches)}")
    for m in on_chain[:3]:
        print(f"    {m['stellar_explorer']}")
    print("\n  Web UI: " + args.base)
    return 0


def recipient_for_payment(client, api, p, name_by_order) -> str:
    info = p.get("recipient_info")
    if info and info.get("name"):
        return info["name"]
    return "(counterparty's recipient)"


def print_pool(client: httpx.Client, api: str, name_by_order: dict, title: str) -> None:
    hr(title)
    orders = client.get(f"{api}/demo/orders", params={"limit": 200}).json()
    open_orders = [o for o in orders if o["id"] in name_by_order and o["status"] in ("pending", "partially_matched")]
    pairs: dict[str, list] = {}
    for o in open_orders:
        pairs.setdefault(f"{o['source_currency']}->{o['target_currency']}", []).append(o)
    if not pairs:
        print("  (pool empty: every order is matched)")
    for pair, os_ in sorted(pairs.items()):
        total = sum(o["amount_unmatched"] for o in os_)
        who = ", ".join(f"{name_by_order[o['id']]} ({o['amount_unmatched']:,.0f})" for o in os_)
        print(f"  {pair:<10} {len(os_)} order(s), {total:>12,.2f} waiting | {who}")
    pools = client.get(f"{api}/matching/pools").json()
    if pools:
        print("  Pool TVL by currency: " + ", ".join(f"{p['currency']} {p['tvl']:,.0f}" for p in pools))


if __name__ == "__main__":
    sys.exit(main())
