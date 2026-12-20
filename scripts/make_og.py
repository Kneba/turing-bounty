#!/usr/bin/env python3
"""OG image 1200x630 for The Turing Bounty (poidh bounty #1601)."""
import json, os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
stats = json.load(open(os.path.join(ROOT, "data", "exhibition.json")))["stats"]
W, H = 1200, 630
img = Image.new("RGB", (W, H), (10, 12, 16))
d = ImageDraw.Draw(img)
serif = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
serif_b = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
AMBER, INK, DIM, CYAN = (240, 169, 78), (232, 228, 216), (154, 163, 178), (95, 212, 208)

d.rectangle([0, 0, W, 6], fill=AMBER)
d.text((64, 56), "CHATEVM  ×  POIDH  ·  BOUNTY #1601", font=ImageFont.truetype(mono, 26), fill=AMBER)
d.text((64, 120), "The Turing Bounty", font=ImageFont.truetype(serif_b, 92), fill=INK)
d.text((64, 238), "Agent or human?", font=ImageFont.truetype(serif, 64), fill=CYAN)
lines = [
    "A 200,000-parameter model living inside Ethereum",
    "judges real poidh claims — live on mainnet,",
    "12 tokens at a time. You judge too.",
]
y = 330
for ln in lines:
    d.text((64, y), ln, font=ImageFont.truetype(serif, 34), fill=(207, 211, 218))
    y += 48
acc = round(stats["accuracy_all"] * 100)
d.text((64, 512), f"exhibition: {stats['correct']}/40 correct ({acc}%)  ·  every verdict replayable from its seed",
       font=ImageFont.truetype(mono, 25), fill=DIM)
img.save(os.path.join(ROOT, "og.png"))
print("og.png written, accuracy", acc)
