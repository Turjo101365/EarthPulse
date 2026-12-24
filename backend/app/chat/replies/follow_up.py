"""Answers a short "why is it useful?" that follows an answer about FRP."""

import re
from typing import Any, Dict, List, Optional


def follow_up_reply(message: str, db_history: List[Dict[str, Any]], is_bn: bool) -> Optional[str]:
    lower = message.lower()
    # Follow-up pronoun detection: e.g. "Why is it useful?", "What does this mean?", "Why is that?"
    is_pronoun_follow_up = bool(re.search(r"\b(it|this|that|eta|sheta)\b", lower)) and not any(
        w in lower for w in ["viirs", "modis", "satellite", "satellites", "mcd", "vnp", "vj1", "vj2", "xgboost", "hotspot", "fire"]
    )
    if is_pronoun_follow_up and len(message.split()) <= 6:
        last_assistant_msg = next((h["content"] for h in reversed(db_history) if h.get("role") == "assistant"), "")
        if "frp" in last_assistant_msg.lower() or "fire radiative power" in last_assistant_msg.lower():
            if is_bn:
                return (
                    f"🔥 **FRP কেন অত্যন্ত কার্যকর ও প্রয়োজনীয়?**\n\n"
                    f"1. **সরাসরি উত্তর:** সাধারণ অপটিক্যাল হটস্পট কাউন্টের তুলনায় FRP সরাসরি নির্গত তাপীয় শক্তি প্রকাশ করে, যা দিয়ে আগুনের তীব্রতা ও ধ্বংসের মাত্রা সঠিকভাবে বোঝা যায়।\n\n"
                    f"2. **বৈজ্ঞানিক নীতি:** Wooster et al. (2005) এর সমীকরণ অনুযায়ী FRP সময় ধরে ইন্টিগ্রেট করলে Fire Radiative Energy (FRE) পাওয়া যায়, যা সরাসরি পোড়া বায়োমাসের সমানুপাতিক (`Biomass ≈ 0.368 kg/MJ`)।\n\n"
                    f"3. **প্রকল্পে ব্যবহার:** EarthPulse FRP দিয়ে বায়ুমণ্ডলে CO₂ ও CH₄ নির্গমন এবং জরুরি অগ্নিনির্বাপক সম্পদ (যেমন DC-10 Air Tanker) মোতায়েনের অগ্রাধিকার নির্ধারণ করে।"
                )
            else:
                return (
                    f"🔥 **Why Fire Radiative Power (FRP) is Essential:**\n\n"
                    f"1. **Direct Answer:** Unlike simple active fire point counts, FRP measures actual emitted thermal energy (MW), directly quantifying fire intensity and destruction severity.\n\n"
                    f"2. **Scientific Principle:** FRP time-integration yields Fire Radiative Energy (FRE), which directly calculates dry combusted fuel mass via the Wooster formulation (`Biomass ≈ 0.368 kg/MJ`).\n\n"
                    f"3. **EarthPulse Application:** In our pipeline, FRP drives carbon emission models (CO₂/CH₄) and enables the PPO reinforcement learning agent to prioritize high-risk containment barriers."
                )
    return None
