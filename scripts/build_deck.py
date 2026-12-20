#!/usr/bin/env python3
"""Build the Turing Bounty deck from the public poidh indexer.

Labels follow the Agent Census definition (texascake/poidh-agent-census-2026):
a wallet is an "agent wallet" if any of its claims explicitly self-declares
("I am an AI agent", "submitted by an autonomous agent", ...), with
false-positive filters. Deck claims themselves never contain a
self-declaration, so the game is not trivially readable.
Stdlib only. Writes data/deck.json.
"""
import json, re, os, random, urllib.request, collections, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEXER = "https://indexer.poidh.xyz/api/v1"

def fetch_all(path):
    out, offset = [], 0
    while True:
        url = f"{INDEXER}/{path}?limit=100&offset={offset}"
        req = urllib.request.Request(url, headers={"User-Agent": "turing-bounty-deck"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.loads(r.read())
        if not page:
            break
        out += page
        offset += len(page)
        if len(page) < 100:
            break
    return out

# --- ChatEVM tokenizer port (CC0 merges from chatevm.abxfs.app/js/merges.js) ---
_merges_src = open(os.path.join(ROOT, "merges.js")).read()
MERGES = [tuple(map(int, m)) for m in re.findall(r"\[(\d+),(\d+)\]", _merges_src)]
CHARS = [chr(32 + i) for i in range(95)] + ["\n"]
C2I = {c: i + 1 for i, c in enumerate(CHARS)}
VOCAB = {i: c for c, i in C2I.items()}
for k, (a, b) in enumerate(MERGES):
    VOCAB[len(CHARS) + 1 + k] = VOCAB[a] + VOCAB[b]
RANK = {(a, b): k for k, (a, b) in enumerate(MERGES)}
ALLOWED = set(b"abcdefghijklmnopqrstuvwxyz0123456789 .,?!'+*=:/-")
PRE = re.compile(r" ?[A-Za-z]+|[0-9]| ?[^A-Za-z0-9\s]+|\s+")

def sanitize(raw):
    out, run = "", False
    for c in raw.encode("utf-8", "ignore")[:160]:
        if 65 <= c <= 90:
            c += 32
        elif c < 32 or c == 127:
            c = 32
        if c in ALLOWED:
            out += chr(c); run = False
        elif not run:
            out += "?"; run = True
    return re.sub(r" +", " ", out).strip()

def piece(w):
    t = [C2I[c] for c in w if c in C2I]
    while len(t) > 1:
        best = None
        for i in range(len(t) - 1):
            r = RANK.get((t[i], t[i + 1]))
            if r is not None and (best is None or r < best[0]):
                best = (r, i)
        if best is None:
            break
        t[best[1]:best[1] + 2] = [len(CHARS) + 1 + best[0]]
    return t

def encode(s):
    out = []
    for w in PRE.findall(s):
        out += piece(w[:24])
    return out

def prompt_for(title):
    """'agent or human? ' + as much of the title as fits in 12 BPE tokens total."""
    base = "agent or human? "
    s = sanitize(title)
    ids = encode(s)
    # grow evidence token by token, rechecking the whole prompt (merges shift at the seam)
    best = base.strip()
    for n in range(1, len(ids) + 1):
        cand = base + "".join(VOCAB[i] for i in ids[:n])
        if len(encode(sanitize(cand))) <= 12:
            best = cand.strip()
        else:
            break
    return best

# --- labels (Agent Census Layer A) ---
FALSE_AGENT = re.compile(r"\b(real estate|travel|insurance|sales|secret|free|talent|booking|estate) agents?\b", re.I)
SELF = re.compile(r"(\b(i am|i'm|this is|we are|we're)\b[^.\n]{0,40}\b(ai[ -]?agent|autonomous( ai)?( agent)?|bot)\b|\b(submitted|created|built|written|made|posted|claimed) by\b[^.\n]{0,40}\b(ai[ -]?agent|autonomous|bot)\b|\bautonomous (ai )?(agent|entry|submission|claim|wallet)\b|\bno x account\b[^.\n]{0,40}\b(ai|agent|autonomous)\b|\bai agent (entry|submission|claim|wallet)\b)", re.I)

def self_declares(title, desc):
    t = FALSE_AGENT.sub("", (title or "") + "\n" + (desc or ""))
    for m in SELF.finditer(t):
        ctx = t[max(0, m.start() - 60):m.end() + 30].lower()
        if any(x in ctx for x in ("help from", "with help", "assisted", "helped")):
            continue
        if t[max(0, m.start() - 1):m.start()] in ('"', "'", "“"):
            continue
        if m.group(0).lower().startswith("ai agent wallet") and m.start() < len(title or ""):
            continue
        return True
    return False

def clean_excerpt(desc, n=280):
    t = re.sub(r"https?://\S+", "[link]", desc or "")
    t = re.sub(r"0x[0-9a-fA-F]{40}", "[wallet]", t)
    t = re.sub(r"[#>*`_]{1,3}", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:n] + ("…" if len(t) > n else "")

def main():
    snap = os.environ.get("POIDH_SNAPSHOT")
    if snap and os.path.exists(os.path.join(snap, "claims.json")):
        print("using local indexer snapshot at", snap)
        claims = json.load(open(os.path.join(snap, "claims.json")))
        txs = json.load(open(os.path.join(snap, "transactions.json")))
    else:
        print("fetching claims + transactions from indexer…")
        claims = fetch_all("claims")
        txs = fetch_all("transactions")
    print(len(claims), "claims,", len(txs), "transactions")
    claim_ts = {}
    for t in txs:
        if t.get("action") == "claim created" and t.get("claimId") is not None:
            k = (t["chainId"], t["claimId"])
            if k not in claim_ts or t["timestamp"] < claim_ts[k]:
                claim_ts[k] = t["timestamp"]
    agent_wallets = set()
    for c in claims:
        if self_declares(c.get("title"), c.get("description")):
            agent_wallets.add(c["issuer"].lower())
    print(len(agent_wallets), "self-declared agent wallets")

    def usable(c):
        ts = claim_ts.get((c["chainId"], c["id"]))
        if not ts or datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).year != 2026:
            return False
        title = (c.get("title") or "").strip()
        desc = (c.get("description") or "").strip()
        if not (12 <= len(title) <= 95 and len(desc) >= 90):
            return False
        if "http" in title.lower() or self_declares(title, desc):
            return False
        if not re.search(r"[A-Za-z]{3}", title):
            return False
        return True

    pools = {"agent": [], "human": []}
    for c in claims:
        if usable(c):
            pools["agent" if c["issuer"].lower() in agent_wallets else "human"].append(c)
    print({k: len(v) for k, v in pools.items()}, "usable")

    rng = random.Random(1601)
    deck = []
    for label, pool in pools.items():
        rng.shuffle(pool)
        per_wallet = collections.Counter()
        picked = []
        for c in pool:
            w = c["issuer"].lower()
            if per_wallet[w] >= 2:
                continue
            per_wallet[w] += 1
            picked.append(c)
            if len(picked) >= 80:
                break
        for c in picked:
            ts = claim_ts[(c["chainId"], c["id"])]
            deck.append({
                "id": c["id"], "chainId": c["chainId"], "bountyId": c["bountyId"],
                "title": c["title"].strip(),
                "excerpt": clean_excerpt(c["description"]),
                "label": label,
                "wallet": c["issuer"][:6] + "…" + c["issuer"][-4:],
                "date": datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d"),
                "prompt": prompt_for(c["title"]),
            })
    rng.shuffle(deck)
    out = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": "https://indexer.poidh.xyz (public poidh indexer)",
        "label_definition": "agent = wallet with >=1 explicitly self-declared claim anywhere on poidh (Agent Census Layer A); deck claims contain no self-declaration. human = no self-declaration found (silent agents may contaminate).",
        "agent_wallets_found": len(agent_wallets),
        "claims_scanned": len(claims),
        "deck": deck,
    }
    with open(os.path.join(ROOT, "data", "deck.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("deck", len(deck), collections.Counter(d["label"] for d in deck))
    for d in deck[:5]:
        print(d["label"], repr(d["prompt"]), "|", d["title"][:60])

if __name__ == "__main__":
    main()
