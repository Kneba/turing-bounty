#!/usr/bin/env python3
"""Run exhibition rounds against the real ChatEVM front door on Ethereum
mainnet via read-only eth_call, and store verifiable proof (prompt, reply,
seed, block). Anyone can re-check a round with replay(prompt, seed)."""
import json, os, re, sys, time, urllib.request, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDR = "0x3165ad535cfde975687fcb1999a7b6f8e9b1c6d0"
RPCS = [
    "https://ethereum-rpc.publicnode.com",
    "https://eth.drpc.org",
    "https://rpc.mevblocker.io",
    "https://eth.llamarpc.com",
    "https://rpc.ankr.com/eth",
    "https://cloudflare-eth.com",
    "https://mainnet.gateway.tenderly.co",
    "https://ethereum.blockpi.network/v1/rpc/public",
]

SELECTORS = {"chat(bytes)": "5277e753", "replay(bytes,bytes32)": "dc39e370", "card()": "9ec8f8aa"}
def sel(sig):
    return SELECTORS[sig]  # keccak256(sig)[:4], verified 20 Dec 2026

def enc_bytes(b):
    pad = (32 - len(b) % 32) % 32
    return format(len(b), "064x") + b.hex() + "00" * pad

def rpc_call(rpc, method, params):
    payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    req = urllib.request.Request(rpc, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "turing-bounty"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

def dec_answer(hexstr):
    h = hexstr[2:]
    words = [h[i:i + 64] for i in range(0, len(h), 64)]
    base = int(words[0], 16) // 32
    def get(off):
        n = int(words[off], 16)
        raw = bytes.fromhex("".join(words[off + 1:off + 1 + (n + 31) // 32]))[:n]
        return raw.decode("utf-8", "replace")
    return (get(base + int(words[base], 16) // 32),
            get(base + int(words[base + 1], 16) // 32),
            "0x" + words[base + 2])

def verdict(reply):
    r = reply.lower()
    m = re.search(r"\b(agent|human)\b", r)
    return m.group(1) if m else "shrug"

def chat(prompt, start=0):
    data = "0x" + sel("chat(bytes)") + format(32, "064x") + enc_bytes(prompt.encode())
    last = None
    for i in range(len(RPCS) * 2):
        rpc = RPCS[(start + i) % len(RPCS)]
        try:
            block = int(rpc_call(rpc, "eth_blockNumber", [])["result"], 16)
            res = rpc_call(rpc, "eth_call",
                           [{"to": ADDR, "data": data, "gas": hex(16777216)}, "latest"])
            if "error" in res:
                last = res["error"]; continue
            read, reply, seed = dec_answer(res["result"])
            return {"read": read, "reply": reply, "seed": seed, "block": block, "rpc": rpc}
        except Exception as e:
            last = str(e); time.sleep(1.5)
    raise RuntimeError(f"all RPCs failed: {last}")

def main():
    deck = json.load(open(os.path.join(ROOT, "data", "deck.json")))["deck"]
    agents = [d for d in deck if d["label"] == "agent"][::4][:20]
    humans = [d for d in deck if d["label"] == "human"][::4][:20]
    rounds = []
    for i, d in enumerate(agents + humans):
        r = chat(d["prompt"], start=i)
        v = verdict(r["reply"])
        rounds.append({
            "claim_id": d["id"], "chainId": d["chainId"], "title": d["title"],
            "label": d["label"], "prompt": d["prompt"],
            "read": r["read"], "reply": r["reply"], "seed": r["seed"],
            "block": r["block"], "verdict": v,
            "correct": v == d["label"],
            "asked_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        })
        print(i + 1, d["label"], "->", v, repr(r["reply"][:70]))
        time.sleep(0.4)
    decided = [r for r in rounds if r["verdict"] != "shrug"]
    stats = {
        "rounds": len(rounds),
        "decided": len(decided),
        "shrugs": len(rounds) - len(decided),
        "correct": sum(r["correct"] for r in rounds),
        "accuracy_all": round(sum(r["correct"] for r in rounds) / len(rounds), 4),
        "accuracy_decided": round(sum(r["correct"] for r in decided) / len(decided), 4) if decided else None,
        "agent_recall": round(sum(r["correct"] for r in rounds if r["label"] == "agent") / 20, 4),
        "human_recall": round(sum(r["correct"] for r in rounds if r["label"] == "human") / 20, 4),
        "contract": ADDR,
        "note": "Real eth_call responses from Ethereum mainnet, 20 Dec 2026. Verify any round: replay(prompt, seed) on the contract returns the same reply.",
    }
    json.dump({"stats": stats, "rounds": rounds},
              open(os.path.join(ROOT, "data", "exhibition.json"), "w"), indent=1)
    print(json.dumps(stats, indent=1))

if __name__ == "__main__":
    main()
