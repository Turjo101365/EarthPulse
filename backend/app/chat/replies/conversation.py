"""Greetings, questions about the copilot itself and feedback."""

def conversation_reply(message: str, is_bn: bool) -> str:
    lower = message.lower()
    # Inquiry about knowledge base limitations (e.g. "always je knowledgebase thekei answer korbe emon to na")
    if any(w in lower for w in ["knowledgebase", "knowledge base"]) and any(w in lower for w in ["theke", "always", "shob", "sob", "shudu", "shudhu", "only"]):
        if is_bn:
            return (
                "না, একেবারেই না! 😊\n\n"
                "আমি শুধু নির্দিষ্ট নলেজবেসের নথিপত্র মুখস্থ বলে দেওয়ার জন্য তৈরি নই। আমি একটি পূর্ণাঙ্গ **ইন্টেলিজেন্ট AI Copilot**।\n\n"
                "১. **নলেজবেস (RAG-এর ভূমিকা):** নাসা (NASA) এর MODIS, VIIRS, FIRMS, MCD14ML ডেটাসেট এবং EarthPulse-এর জটিল গাণিতিক ও বৈজ্ঞানিক অ্যালগরিদম (H3 হেক্সাগন, DBSCAN ক্লাস্টারিং, XGBoost মডেল) নিয়ে প্রশ্ন করলে আমি নলেজবেসের সত্যনিষ্ঠ তথ্য দিয়ে একদম নির্ভরযোগ্য উত্তর দিই যাতে কোনো বিভ্রান্তি (hallucination) না ঘটে।\n"
                "২. **সাধারণ জ্ঞান ও বিজ্ঞান:** পৃথিবী (Earth), আবহাওয়া, জলবায়ু পরিবর্তন, মহাকাশ বিজ্ঞান, স্যাটেলাইট প্রযুক্তি, কিংবা ভৌগোলিক যেকোনো বিষয়ে আপনি আমাকে স্বাভাবিকভাবেই প্রশ্ন করতে পারেন।\n"
                "৩. **স্বাভাবিক কথোপকথন:** আপনি মানুষের মতোই আমার সাথে বাংলা, ইংরেজি বা বাংলিশে কথা বলতে পারেন, শুভেচ্ছা জানাতে পারেন বা কোনো জিজ্ঞাসা করতে পারেন।\n\n"
                "আপনি এখন কী জানতে চান বলুন, আমি সুন্দর ও বিস্তারিতভাবে বুঝিয়ে দিচ্ছি!"
            )
        else:
            return (
                "Not at all! 😊\n\n"
                "I am not restricted to just regurgitating knowledge base snippets. I am a full **AI Copilot** designed for interactive dialogue.\n\n"
                "1. **RAG Grounding:** When you ask about specialized NASA datasets (MODIS, VIIRS, FIRMS, MCD14ML) or EarthPulse algorithms (H3 binning, DBSCAN, XGBoost), I cite our verified knowledge base to guarantee 100% factual accuracy and prevent hallucinations.\n"
                "2. **Broad Earth & Space Science:** You can ask about general satellite orbits, climate change, weather, environmental ecology, wildfire management, and geography.\n"
                "3. **Conversational Assistance:** I can chat naturally, help navigate the 3D globe, and assist you in English, Bangla, or Banglish.\n\n"
                "What would you like to explore today?"
            )

    # Language capability check (e.g. "tumi ki bangla bolte paro", "tuti ki bangla bolti par")
    if ("bangla" in lower or "bengali" in lower) or (
        any(w in lower for w in ["bolti", "bolte", "bolchi", "bolsi"]) and any(w in lower for w in ["par", "paro", "tuti", "tumi"])
    ):
        return (
            "হ্যাঁ, আমি অবশ্যই বাংলায় কথা বলতে পারি! 🇧🇩\n\n"
            "আমি **EarthPulse AI Copilot** — নাসা (NASA) এর MODIS এবং VIIRS স্যাটেলাইটের লাইভ ডেটা, "
            "দাবানল ও সক্রিয় হটস্পট পর্যবেক্ষণ এবং ফায়ার-রিস্ক প্রেডিকশন অ্যাসিস্ট্যান্ট।\n\n"
            "আপনি আমাকে স্বাভাবিক বাংলা বা বাংলিশে যেকোনো প্রশ্ন করতে পারেন! যেমন:\n"
            "1. 🇧🇩 **বাংলাদেশ বা নির্দিষ্ট এলাকা:** *'বাংলাদেশে এখন কয়টি হটস্পট আছে?'* বা *'সুন্দরবনে কি কোনো আগুন শনাক্ত হয়েছে?'*\n"
            "2. 🔥 **সর্বোচ্চ তীব্রতার আগুন:** *'বর্তমানে বিশ্বের সবচেয়ে বড় আগুন কোথায়?'* (বললে 3D গ্লোবে সরাসরি নিয়ে যাব!)\n"
            "3. 🛰️ **স্যাটেলাইট ও বিজ্ঞান:** *'MODIS আর VIIRS এর মধ্যে পার্থক্য কী?'* বা *'FRP কী এবং কীভাবে কাজ করে?'*\n"
            "4. 🚀 **3D গ্লোব নেভিগেশন:** *'Fly to Amazon'* বা *'Fly to California'* বললে গ্লোব ক্যামেরা সেখানে চলে যাবে।\n"
            "5. 🧠 **আগুনের ঝুঁকি পূর্বাভাস:** *'ক্যালিফোর্নিয়ায় আগুন ছড়ানোর সম্ভাবনা কত?'*\n\n"
            "আপনি এখন কী জানতে চান বলুন, আমি সুন্দর ও সহজভাবে বুঝিয়ে দিচ্ছি!"
        )

    # Feedback or difficulty conversing (e.g. "kothopokothon kora jacche na", "thikmoto answer diche na", "user friendly na")
    if any(w in lower for w in ["thikmoto", "friendly", "answer", "diche na", "baje", "bujhlam na", "problem", "kothopokothon", "jacche na", "kotha"]):
        if is_bn:
            return (
                "আমি আন্তরিকভাবে দুঃখিত যে আপনার সাথে ঠিকমতো কথোপকথন করতে অসুবিধা হচ্ছিল! 🙏\n\n"
                "আমি এখন আপনার সাথে একদম সহজ, পরিষ্কার ও স্বাভাবিক ভাষায় কথা বলতে সম্পূর্ণ প্রস্তুত।\n\n"
                "EarthPulse প্ল্যাটফর্মে আপনি যা যা করতে পারেন:\n"
                "• **লাইভ স্যাটেলাইট ডেটা:** *'বাংলাদেশে কয়টা হটস্পট আছে?'* বা *'এখনকার আগুনের অবস্থা কী?'*\n"
                "• **3D গ্লোব নেভিগেশন:** *'Fly to California'* বা *'Fly to Pantanal'* বললে গ্লোব ক্যামেরা স্বয়ংক্রিয়ভাবে সেই স্থানে চলে যাবে।\n"
                "• **নাসা স্যাটেলাইট তথ্য:** *'MODIS এবং VIIRS এর রেজোলিউশন পার্থক্য কী?'*\n"
                "• **সাধারণ আলোচনা:** পৃথিবী, স্যাটেলাইট বা জলবায়ু নিয়ে যেকোনো প্রশ্ন করতে পারেন।\n\n"
                "আপনি ঠিক কী জানতে চান আমাকে সরাসরি বলুন, আমি একদম সহজ ও বন্ধুসুলভভাবে বুঝিয়ে বলছি!"
            )
        else:
            return (
                "I sincerely apologize that conversing was difficult earlier! 🙏\n\n"
                "I am fully ready to help you with clear, direct, and conversational guidance. Here is what you can ask:\n"
                "• **Live Fire Telemetry:** *'How many hotspots are active right now?'*\n"
                "• **NASA Science:** *'What is the difference between MODIS and VIIRS?'*\n"
                "• **3D Navigation:** *'Fly to California'* or *'Fly to Amazon'*\n"
                "• **Fire Physics:** *'How does FRP estimate burned biomass?'*\n\n"
                "How can I assist you right now?"
            )

    # Greetings check
    if any(w in lower for w in ["hi", "hello", "hey", "kemon acho", "kemon achen", "salam"]):
        if is_bn:
            return (
                "নমস্কার / আসসালামু আলাইকুম! কেমন আছেন? 🛰️\n\n"
                "আমি **EarthPulse AI Copilot**। নাসা স্যাটেলাইটের বৈশ্বিক দাবানল ও হটস্পট ডেটা বিশ্লেষণে "
                "আমি আপনাকে সাহায্য করতে পারি। আপনি বাংলা বা ইংরেজিতে যেকোনো প্রশ্ন করতে পারেন!"
            )
        else:
            return (
                "Hello! 👋 I am the **EarthPulse AI Copilot**.\n\n"
                "I'm here to assist you with NASA MODIS/VIIRS active-fire detections, live telemetry, "
                "and wildfire risk forecasting. How can I help you today?"
            )

    # General capability / help
    if is_bn:
        return (
            "আমি **EarthPulse AI Copilot**! 🛰️\n\n"
            "আমি নাসা MODIS ও VIIRS স্যাটেলাইটের লাইভ হটস্পট পর্যবেক্ষণ, "
            "আগুনের তীব্রতা (FRP) বিশ্লেষণ, এবং 3D ইন্টারেক্টিভ গ্লোব নেভিগেশনে সহায়তা করি।\n\n"
            "আপনি যেকোনো প্রশ্ন করতে পারেন, যেমন: *'বাংলাদেশে কয়টি আগুন শনাক্ত হয়েছে?'* বা *'MODIS বনাম VIIRS'!।*"
        )
    else:
        return (
            "I am the **EarthPulse AI Copilot**! 🛰️\n\n"
            "I provide real-time NASA MODIS & VIIRS active fire analysis, "
            "FRP calculations, and interactive 3D Cesium globe control. Ask me anything!"
        )
