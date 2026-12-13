"""Escalation rules (testable on their own). Sources are cited in README."""
import re

YELLOW = r"yellow|पील|peel[ae]|pila|pili"
WHOLE = r"(whole|entire|all over)\b.{0,15}(field|plot|farm|crop)|(field|plot|farm) is (all|completely)|(पूर[ेाी]|सार[ेाी]|पुर[ेा])\s*(के\s*)?(पूरे\s*)?(खेत|फसल|प्लॉट)|(poor[ea]|pur[ea]|saar[ea])\s+(khet|fasal|plot)"
WILT = r"wilt|मुरझ|murjh|drooping|झुक गए"
SUDDEN = r"sudden|overnight|अचानक|achanak|achaanak|एकदम|ekdam|रातों.?रात"
SWARM = r"swarm|locust|टिड्ड|tidd|(कीड़|कीट|pest|insect|keed|kide).{0,20}(झुंड|jhund)|(झुंड|jhund).{0,20}(कीड़|कीट|keed|kide)"
NEGATION = r"\bnot\b|\bno\b|n't|नहीं|\bnahi"


def check(text: str, context: str = "") -> list[str]:
    parts = re.split(r"[.,!?;।]|\bbut\b|लेकिन|\blekin\b", text.lower())
    said = " . ".join(p for p in parts if not re.search(NEGATION, p))
    both = said + " . " + context.lower()
    has = lambda pattern, s: re.search(pattern, s) is not None
    signs = []
    if has(WHOLE, said) and has(YELLOW, both):
        signs.append("whole_plot_yellowing")
    if has(WILT, both) and has(SUDDEN, both) and (has(WILT, said) or has(SUDDEN, said)):
        signs.append("sudden_wilting")
    if has(SWARM, said):
        signs.append("pest_swarm")
    return signs


def retracted(text: str) -> list[str]:
    """Signs the farmer explicitly takes back."""
    parts = re.split(r"[.,!?;।]", text.lower())
    if any(re.search(WHOLE, p) and re.search(NEGATION, p) for p in parts):
        return ["whole_plot_yellowing"]
    return []
