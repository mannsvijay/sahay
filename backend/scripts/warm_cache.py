"""Demo safety (PRD 9.2): run the demo conversations once so LLM replies are cached in SQLite.

Run this shortly before a live demo with your real GROQ_API_KEY:
    python scripts/warm_cache.py
"""
from __future__ import annotations

import asyncio

from _common import BACKEND  # noqa: F401
from app.services.agent_runner import AgentRunner

DEMOS = [
    ["Main 42 saal ki vidhwa hoon, ghar sambhalti hoon, 2 bachche hain, saal ki kamai 60 hazar hai, BPL card hai", "RJ"],
    ["Main 45 saal ka kisan hoon, 5 bigha zameen hai, Rajasthan se hoon, saal ki kamai 80 hazar", "nahi", "nahi"],
    ["I am a 20 year old SC student in class 12 from Jaipur, family income 1.5 lakh a year"],
    ["मैं 67 साल का हूँ, गाँव में रहता हूँ, राजस्थान, बीपीएल कार्ड है, कोई कमाई नहीं, रिटायर्ड हूँ"],
    ["PM Free Laptop Yojana kya hai?"],
    ["Ayushman card ke liye kaunse documents chahiye?"],
]


async def main() -> None:
    runner = AgentRunner()
    for convo in DEMOS:
        sid = None
        for msg in convo:
            out = await runner.chat(sid, msg)
            sid = out["session_id"]
            print(f"[{out['intent']}] {msg[:50]} -> {out['reply'][:80]}")
    print("LLM stats:", runner.llm.stats.__dict__)


if __name__ == "__main__":
    asyncio.run(main())
