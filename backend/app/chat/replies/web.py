"""A short briefing from the results of a web search."""

from typing import Any, Dict, List


def web_reply(results_to_use: List[Dict[str, Any]], is_bn: bool) -> str:
    if not results_to_use:
        if is_bn:
            return "🌐 ইন্টারনেটে এই মুহূর্তে কোনো নির্দিষ্ট ফলাফল খুঁজে পাওয়া যায়নি। অনুগ্রহ করে আপনার সার্চের বিষয়টি আরেকটু নির্দিষ্ট করে লিখুন।"
        else:
            return "🌐 No specific live search results were found at this moment. Please refine or broaden your search keywords."

    if is_bn:
        resp_lines = [
            f"🌐 **লাইভ ওয়েব সার্চ ফলাফল ও সর্বশেষ আপডেট:**\n",
            f"ইন্টারনেট ও আন্তর্জাতিক সংবাদ মাধ্যম থেকে সংগৃহীত সর্বশেষ তথ্য:\n"
        ]
        for i, r in enumerate(results_to_use[:4], 1):
            src_tag = f" — *{r['source']}*" if r.get('source') else ""
            date_tag = f" ({r['date']})" if r.get('date') else ""
            resp_lines.append(f"{i}. **{r['title']}**{src_tag}{date_tag}")
            if r.get('snippet'):
                resp_lines.append(f"   _{r['snippet']}_\n")

        resp_lines.append("💡 *সরাসরি বিস্তারিত পড়ার জন্য নিচে উল্লেখিত সোর্স লিঙ্কে ক্লিক করুন।*")
        return "\n".join(resp_lines)
    else:
        resp_lines = [
            f"🌐 **Real-Time Web Search Results & Briefing:**\n",
            f"Here are the latest updates retrieved from live web and news feeds:\n"
        ]
        for i, r in enumerate(results_to_use[:4], 1):
            src_tag = f" — *{r['source']}*" if r.get('source') else ""
            date_tag = f" ({r['date']})" if r.get('date') else ""
            resp_lines.append(f"{i}. **{r['title']}**{src_tag}{date_tag}")
            if r.get('snippet'):
                resp_lines.append(f"   _{r['snippet']}_\n")

        resp_lines.append("💡 *Click on the source citations below to read the full articles.*")
        return "\n".join(resp_lines)
