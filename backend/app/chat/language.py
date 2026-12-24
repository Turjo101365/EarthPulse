"""Tells which language a message is written in."""

import re


def detect_language_mode(text: str) -> str:
    """Detects whether user query is Bangla, Banglish, or English."""
    if re.search(r'[\u0980-\u09FF]', text):
        return "bn"
    
    banglish_markers = {
        "koro", "koroo", "bolo", "ki", "kemon", "aagun", "agun",
        "shobcheye", "sobcheye", "dekhao", "jao", "bistarito", "bujhiye", "kothay",
        "keno", "dorkar", "holo", "hoy", "korbe", "parbe", "bhalo", "ebong",
        "ami", "tumi", "apni", "bolsi", "bolchi", "bolte", "paro", "parben",
        "thikmoto", "ekbarei", "ekdom", "kibhabe", "kivabe", "kichu",
        "diche", "dibo", "hobe", "korcho", "accha", "achha", "bhai", "kotha"
    }
    # These are also English words ("ETA", "ache", "N/A"), so one of them alone says nothing.
    ambiguous_markers = {"eta", "na", "ache"}
    tokens = set(re.findall(r'\b[a-zA-Z]+\b', text.lower()))
    if tokens & banglish_markers or len(tokens & ambiguous_markers) >= 2:
        return "banglish"

    return "en"
