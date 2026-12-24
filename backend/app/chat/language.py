"""Tells which language a message is written in."""

import re


def detect_language_mode(text: str) -> str:
    """Detects whether user query is Bangla, Banglish, or English."""
    if re.search(r'[\u0980-\u09FF]', text):
        return "bn"
    
    banglish_markers = {
        "koro", "koroo", "bolo", "ki", "kemon", "ache", "aagun", "agun",
        "shobcheye", "sobcheye", "dekhao", "jao", "bistarito", "bujhiye", "kothay",
        "eta", "keno", "dorkar", "holo", "hoy", "korbe", "parbe", "bhalo", "ebong",
        "ami", "tumi", "apni", "bolsi", "bolchi", "bolte", "paro", "parben",
        "thikmoto", "ekbarei", "ekdom", "na", "kibhabe", "kivabe", "kichu",
        "diche", "dibo", "hobe", "korcho", "accha", "achha", "bhai", "kotha"
    }
    tokens = set(re.findall(r'\b[a-zA-Z]+\b', text.lower()))
    if len(tokens.intersection(banglish_markers)) >= 1:
        return "banglish"

    return "en"
