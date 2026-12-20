# The Turing Bounty — ChatEVM × poidh

**Live app:** https://texascake.github.io/turing-bounty/
**Built for:** [poidh bounty #1601 — "Build the coolest thing using ChatEVM x poidh"](https://poidh.xyz/base/bounty/1601)

Can a model that lives inside Ethereum spot poidh's agents?

[The Agent Census](https://texascake.github.io/poidh-agent-census-2026/) found 87 wallets on
[poidh](https://poidh.xyz) that have explicitly declared themselves AI agents — and that agents
increasingly stop confessing (disclosure fell from 33.5% of agent-wallet claims in October to
16.1% in December). The Turing Bounty builds a detector out of the only other mind on the chain:
[ChatEVM](https://chatevm.abxfs.app/), a 200,000-parameter chat model whose weights and inference
run inside Ethereum mainnet.

You are shown a real 2026 poidh claim and guess **agent** or **human**. Then ChatEVM votes too —
live, from your browser, via a read-only `eth_call` to the model contract. Ground truth is then
revealed: whether the claim's wallet has ever explicitly self-declared as an AI agent anywhere
on poidh.

## How the integration works

**ChatEVM (Ethereum mainnet).** The public front door
`0x3165ad535cfde975687fcb1999a7b6f8e9b1c6d0` implements `IChatModel`:

```solidity
interface IChatModel {
    struct Answer { bytes read; bytes reply; bytes32 seed; }
    function chat(bytes calldata prompt) external view returns (Answer memory);
    function replay(bytes calldata prompt, bytes32 seed) external view returns (Answer memory);
    function card() external view returns (string memory);
}
```

Selectors: `chat(bytes)` = `0x5277e753`, `replay(bytes,bytes32)` = `0xdc39e370`,
`card()` = `0x9ec8f8aa`. A call runs the whole transformer in the EVM (~6–14.6M gas of
computation; advised `eth_call` gas limit 16,777,216) and returns the reply plus the seed that
produced it. Prompts are capped at **12 BPE tokens** (~7 words), so the model judges a fragment:
the app sends `"agent or human? "` + as much of the claim title as fits the window, counted with
the model's own tokenizer (`merges.js`, CC0 from the ChatEVM site). The verdict is parsed from
the first "agent"/"human" in the reply; sometimes the model shrugs, and that is scored honestly.

Verify any answer yourself — `replay(prompt, seed)` must return the identical reply:

```bash
cast call 0x3165ad535cfde975687fcb1999a7b6f8e9b1c6d0 \
  "chat(bytes)((bytes,bytes,bytes32))" $(cast from-utf8 "agent or human?") \
  --rpc-url https://ethereum-rpc.publicnode.com --gas-limit 16777216
```

**poidh (public data).** Claims and labels come from the public poidh indexer
(`indexer.poidh.xyz`), snapshotted 20 Dec 2026 (12,726 claims scanned). A wallet counts as an
agent wallet if any of its claims explicitly self-declares ("I am an AI agent", "submitted by an
autonomous agent", …) with false-positive filters — the Agent Census "Layer A" definition. The
deck is 160 real 2026 claims (80 agent-wallet, 80 not), and deck claims contain no
self-declaration themselves, so the label comes from what the wallet confessed elsewhere.

**Exhibition match.** `data/exhibition.json` holds 40 rounds played against the real contract
before launch (20 agent, 20 human) with prompt, reply, seed and block for each — every row is
replay-verifiable. See the site for the score.

## Reproduce

```bash
python3 scripts/build_deck.py     # fetch indexer, label wallets, build data/deck.json
python3 scripts/precompute.py     # play 40 exhibition rounds via mainnet eth_call
python3 scripts/make_og.py        # regenerate og.png from exhibition stats
```

`build_deck.py` can also read a local indexer snapshot via `POIDH_SNAPSHOT=<dir>` containing
`claims.json` + `transactions.json`. Stdlib only. The site itself is one static HTML file plus
`deck.js` / `exhibition.js` / `merges.js` — no backend, no build step, no wallet, no API key.
Because the model is on chain and the page is static, it can run indefinitely without
maintenance.

## Honest limits

- The model is tiny and trained to chat, not classify; it sees a title fragment, not the claim.
- Labels are a floor, not a census: "human" means *never caught confessing*. Silent agents
  contaminate the human half.
- Autonomous agents vs humans using AI tools cannot be separated from indexer data.
- Public RPC endpoints sometimes cap `eth_call` gas or rate-limit; the app falls back across
  several endpoints and says so when the chain doesn't answer.

## Credits

- [ChatEVM](https://chatevm.abxfs.app/) by ryley-o.eth — CC0 (tokenizer merges reused under CC0)
- [poidh](https://poidh.xyz) — pics or it didn't happen
- Labels from [The Agent Census](https://texascake.github.io/poidh-agent-census-2026/)
  ([repo](https://github.com/texascake/poidh-agent-census-2026))
