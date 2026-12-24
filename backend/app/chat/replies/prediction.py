"""What the fire spread model expects."""

from typing import Any, Dict


def prediction_reply(ml_prediction: Dict[str, Any], is_bn: bool) -> str:
    prob = ml_prediction.get("spread_probability", 0.0)
    ros = ml_prediction.get("ros_km_h", 0.0)
    h_ahead = ml_prediction.get("hours_ahead", 24)
    area = ml_prediction.get("affected_area_km2", 0.0)
    if is_bn:
        return (
            f"🧠 **XGBoost ওয়াইল্ডফায়ার স্প্রেড প্রেডিকশন আউটপুট ({h_ahead} ঘণ্টা):**\n\n"
            f"1. **সরাসরি উত্তর:** লক্ষ্য স্থানাঙ্কে আগুনের ছড়িয়ে পড়ার পূর্বাভাস সম্ভাবনা **`{prob:.1%}`**।\n"
            f"2. **মডেল মেকানিক্স:** রদরমেল (Rothermel) সারফেস ফায়ার প্রোফাইল ও হাইগেনস ওয়েভফ্রন্ট সিমুলেশন অনুসারে প্রোপাগেশন গতিবেগ **`{ros} km/h`**। সম্ভাব্য আক্রান্ত এলাকা আনুমানিক **`{area} km²`**।\n"
            f"3. **প্রকল্পের আর্কিটেকচার:** মডেলটি ৫০ কিমি × ৫০ কিমি স্পেশাল ব্লক হোল্ডআউটে প্রশিক্ষিত (PR-AUC = 0.84), যাতে স্থানিক অটো-কোরিলেশন লিকেজ রোধ করা যায়।\n"
            f"4. **সীমাবদ্ধতা:** স্থানীয় আবহাওয়ার অপ্রত্যাশিত পরিবর্তন (দমকা বাতাস বা আর্দ্রতা বৃদ্ধি) প্রোপাগেশন প্যাটার্নকে প্রভাবিত করতে পারে।"
        )
    else:
        return (
            f"🧠 **XGBoost Wildfire Propagation Prediction ({h_ahead}-hour forecast):**\n\n"
            f"1. **Direct Result:** Forecasted fire spread probability is **`{prob:.1%}`**.\n"
            f"2. **Concept & Simulation:** Based on Rothermel rate-of-spread modeling and Huygens elliptical wave expansion, estimated forward velocity is **`{ros} km/h`**, covering approximately **`{area} km²`**.\n"
            f"3. **Project Architecture:** Evaluated using strict 50 km × 50 km Spatial Block Holdout (PR-AUC = 0.84) to eliminate spatial autocorrelation data leakage.\n"
            f"4. **Limitations:** Micro-climate wind shifts and rapid fuel moisture changes can alter containment trajectories."
        )
