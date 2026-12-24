"""Confirms a move of the 3D globe, or says why it was not possible."""

from typing import Any, Dict, Optional


def navigation_reply(action: Optional[Dict[str, Any]], is_bn: bool) -> Optional[str]:
    atype = (action or {}).get("type")
    params = (action or {}).get("params") or {}

    if atype == "unresolved_location":
        q = params.get("query", "")
        if params.get("reason") == "no_hotspot":
            return (
                "🔥 এই মুহূর্তে কোনো লাইভ হটস্পট লোড হয়নি, তাই পিক ফায়ারে নিয়ে যেতে পারছি না। আগে FIRMS লাইভ ডেটা সিঙ্ক করুন, তারপর আবার বলুন।"
                if is_bn else
                "🔥 No live hotspots are loaded right now, so there is no peak fire to fly to. Sync live FIRMS data first, then try again."
            )
        return (
            f"🗺️ দুঃখিত, **\"{q}\"** নামে কোনো স্থান ম্যাপে খুঁজে পাইনি। বানানটা একটু দেখে নিন, অথবা দেশের নাম যোগ করে বলুন — যেমন *'Fly to Paris, France'* বা *'Fly to 40.71, -74.00'*।"
            if is_bn else
            f"🗺️ Sorry, I couldn't find a place called **\"{q}\"** on the map. Check the spelling or add a country — e.g. *'Fly to Paris, France'* — or give coordinates like *'Fly to 40.71, -74.00'*."
        )

    if atype in ("fly_to_coords", "fly_to_preset"):
        lat, lon = params.get("lat"), params.get("lon")
        place = params.get("place_name") or action.get("label", "").replace("Fly to ", "", 1)
        coord_str = ""
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            coord_str = f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"
        if is_bn:
            return (
                f"🚀 **{place}**-এ নিয়ে যাচ্ছি!\n\n"
                + (f"📍 স্থানাঙ্ক: `{coord_str}`\n\n" if coord_str else "")
                + "💡 এই এলাকার আগুনের অবস্থা জানতে বলুন: *'এখানে কোনো হটস্পট আছে?'*"
            )
        return (
            f"🚀 Flying to **{place}**.\n\n"
            + (f"📍 Coordinates: `{coord_str}`\n\n" if coord_str else "")
            + "💡 Want to know about fire activity here? Ask *'Any hotspots in this area?'*"
        )

    if action:
        act_label = action.get("label", action.get("type"))
        if is_bn:
            return f"🚀 **3D অ্যাকশন:** {act_label} — সম্পন্ন হচ্ছে।"
        return f"🚀 **Executing 3D Action:** {act_label}."

    return (
        "🗺️ কোথায় যেতে চান বলুন — যেমন *'Fly to New York'* বা *'সিলেটে নিয়ে যাও'*।"
        if is_bn else
        "🗺️ Where would you like to go? Try *'Fly to New York'* or *'Fly to Tokyo'*."
    )
    return None
