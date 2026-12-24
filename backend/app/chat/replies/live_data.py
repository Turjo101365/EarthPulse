"""The current numbers: Bangladesh, the strongest fire or the whole world."""

from typing import Any, Dict


def live_data_reply(message: str, telemetry: Dict[str, Any], is_bn: bool) -> str:
    lower = message.lower()
    if any(w in lower for w in ["bangladesh", "বাংলাদেশ", "dhaka", "ঢাকা"]):
        bd_c = telemetry["bangladesh_count"]
        if is_bn:
            return (
                f"🇧🇩 **বাংলাদেশ সেক্টরে সক্রিয় স্যাটেলাইট হটস্পট টেলিমেট্রি:**\n\n"
                f"- **বর্তমান সনাক্তকৃত হটস্পট সংখ্যা:** `{bd_c}` টি।\n"
                f"- **প্রধান উৎস:** ফসল কাটার পরবর্তী নাড়া পোড়ানো (Crop residue burning) এবং চট্টগ্রাম পার্বত্য অঞ্চলের (CHT) জুম চাষ।\n"
                f"- **গড় তীব্রতা (FRP):** ১৫–৪৫ MW (নিম্ন থেকে মাঝারি তীব্রতা)।\n"
                f"- **সুন্দরবন স্ট্যাটাস:** ম্যানগ্রোভ ফরেস্টের বাফার জোনে সার্বক্ষণিক স্যাটেলাইট নজরদারি সক্রিয় রয়েছে।\n\n"
                f"💡 *মনে রাখবেন: স্যাটেলাইট হটস্পট মানেই নিশ্চিত দাবানল নয়; এটি একটি থার্মাল অ্যানোমালি ডিটেকশন।*"
            )
        else:
            return (
                f"🇧🇩 **Bangladesh Sector Live Fire Telemetry:**\n\n"
                f"- **Active Satellite Hotspots:** `{bd_c}` detections in sector.\n"
                f"- **Primary Sources:** Post-harvest agricultural residue clearing and localized shifting cultivation in Chittagong Hill Tracts (CHT).\n"
                f"- **Typical FRP Profile:** 15–45 MW (low-to-moderate severity).\n"
                f"- **Sundarbans Biosphere:** Automated telemetry buffer monitoring active for mangrove fringe protection.\n\n"
                f"💡 *Note: An active satellite hotspot represents an anomalous thermal emission pixel, not an automatic confirmed structural disaster.*"
            )

    if any(w in lower for w in ["highest", "peak", "worst", "max frp", "সর্বোচ্চ", "সবচেয়ে বড়"]):
        hh = telemetry.get("highest_hotspot") or {}
        frp = hh.get("harmonized_frp", telemetry["max_frp"])
        lat = hh.get("latitude", 0.0)
        lon = hh.get("longitude", 0.0)
        sensor = hh.get("sensor", "VIIRS")
        if is_bn:
            return (
                f"🔥 **বর্তমান বিশ্বের সর্বোচ্চ তীব্রতার আগুন (Peak FRP Hotspot):**\n\n"
                f"- **সর্বোচ্চ ফায়ার রেডিয়েটিভ পাওয়ার (FRP):** `{frp:.1f} MW`\n"
                f"- **ভৌগোলিক স্থানাঙ্ক:** `{lat:.3f}° N, {lon:.3f}° E`\n"
                f"- **সনাক্তকারী সেন্সর:** `{sensor}`\n"
                f"- **ঝুঁকির শ্রেণী:** `CRITICAL`\n\n"
                f"👉 3D গ্লোবে সরাসরি দেখতে বলুন: **'Fly to peak fire'**।"
            )
        else:
            return (
                f"🔥 **Global Peak FRP Wildfire Hotspot:**\n\n"
                f"- **Maximum Radiative Power:** `{frp:.1f} MW`\n"
                f"- **Coordinates:** `{lat:.3f}° N, {lon:.3f}° E`\n"
                f"- **Detecting Sensor:** `{sensor}`\n"
                f"- **Risk Classification:** `CRITICAL`\n\n"
                f"👉 Say **'Fly to peak fire'** to center the 3D globe camera on this event."
            )

    # General global summary
    tot = telemetry["total_hotspots"]
    m_c = telemetry["modis_count"]
    v_c = telemetry["viirs_count"]
    avg = telemetry["avg_frp"]
    max_f = telemetry["max_frp"]
    burn = telemetry["burned_area_sqkm"]
    co2 = telemetry["carbon_co2_mt"]
    if is_bn:
        return (
            f"🌍 **প্ল্যানেটারি ওয়াইল্ডফায়ার ও হটস্পট লাইভ সারাংশ:**\n\n"
            f"- **মোট সক্রিয় স্যাটেলাইট হটস্পট:** `{tot:,}` টি ডিটেকশন (MODIS: `{m_c:,}` | VIIRS: `{v_c:,}`)\n"
            f"- **গড় অগ্নিকিরণ শক্তি (FRP):** `{avg} MW`\n"
            f"- **সর্বোচ্চ FRP তীব্রতা:** `{max_f} MW`\n"
            f"- **আনুমানিক পোড়া অঞ্চল:** `{burn:,.1f} km²`\n"
            f"- **বায়ুমণ্ডলে কার্বন নিঃসরণ:** `{co2:.2f} Mt CO₂`\n"
            f"- **মোট থার্মাল রেডিয়েশন:** `{telemetry['total_energy_gw']:.1f} GW`"
        )
    else:
        return (
            f"🌍 **Global Wildfire Mission Control Live Summary:**\n\n"
            f"- **Active Satellite Hotspots:** `{tot:,}` detections (MODIS: `{m_c:,}` | VIIRS: `{v_c:,}`)\n"
            f"- **Mean Fire Radiative Power (FRP):** `{avg} MW`\n"
            f"- **Peak FRP Surge:** `{max_f} MW`\n"
            f"- **Estimated Burned Area:** `{burn:,.1f} km²`\n"
            f"- **Atmospheric Carbon Released:** `{co2:.2f} Mt CO₂`\n"
            f"- **Radiative Thermal Output:** `{telemetry['total_energy_gw']:.1f} GW`"
        )
