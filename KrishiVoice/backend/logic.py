"""Report rules with no web or API code, so they can be tested alone."""
import re
from datetime import datetime
import escalation

FIELDS = ["crop", "sowing_date", "growth_stage", "symptom", "area_affected", "duration"]
TEXT = {
 "hi-IN": {"labels": ["फसल", "बुवाई की तारीख", "बढ़वार की अवस्था", "लक्षण", "प्रभावित क्षेत्र", "कब से"],
  "ask": ["कौन सी फसल है?", "बुवाई कब की थी?", "फसल किस अवस्था में है?", "क्या लक्षण दिख रहे हैं?", "कितने क्षेत्र में समस्या है?", "यह कब से हो रहा है?"],
  "whole_plot_yellowing": "क्या पूरे खेत के पत्ते पीले हो गए हैं?", "sudden_wilting": "क्या पौधे अचानक मुरझाए हैं?", "pest_swarm": "क्या कीड़ों का बड़ा झुंड आया है?",
  "warn": "चेतावनी: अभी अपने स्थानीय कृषि अधिकारी से संपर्क करें। ", "check": " क्या यह सही है? गलत हो तो बताइए।", "done": "रिपोर्ट की पुष्टि हो गई।"},
 "en-IN": {"labels": ["Crop", "Sowing date", "Growth stage", "Symptom", "Area affected", "Duration"],
  "ask": ["Which crop is it?", "When did you sow it?", "What growth stage is it at?", "What symptoms do you see?", "How much area is affected?", "How long has this been happening?"],
  "whole_plot_yellowing": "Are the leaves yellow across the whole field?", "sudden_wilting": "Did the plants wilt suddenly?", "pest_swarm": "Has a large swarm of pests arrived?",
  "warn": "Warning: contact your local agriculture officer now. ", "check": " Is this correct? If not, tell me what to change.", "done": "Report confirmed."}}
SIGNS = ["whole_plot_yellowing", "sudden_wilting", "pest_swarm"]

MONTHS = {
    "january":"January", "jan":"January", "february":"February", "feb":"February",
    "march":"March", "mar":"March", "april":"April", "apr":"April",
    "may":"May", "june":"June", "jun":"June", "july":"July", "jul":"July",
    "august":"August", "aug":"August", "september":"September", "sep":"September",
    "october":"October", "oct":"October", "november":"November", "nov":"November",
    "december":"December", "dec":"December",
    "जनवरी":"जनवरी", "फरवरी":"फरवरी", "मार्च":"मार्च", "अप्रैल":"अप्रैल",
    "मई":"मई", "जून":"जून", "जुलाई":"जुलाई", "अगस्त":"अगस्त",
    "सितंबर":"सितंबर", "अक्टूबर":"अक्टूबर", "नवंबर":"नवंबर", "दिसंबर":"दिसंबर"
}
APPROX = re.compile(r"\b(likely|probably|around|approximately|approx\.?|maybe|perhaps|i think|roughly|about)\b|लगभग|शायद|करीब|आसपास", re.I)

def approximate_sowing_month(text, lang):
    """Keep a farmer's approximate month as useful information, not as an unknown answer."""
    if not APPROX.search(text):
        return ""
    lower = text.lower()
    for token, month in MONTHS.items():
        if token.lower() in lower:
            return f"लगभग {month}" if lang == "hi-IN" else f"Around {month} (approx.)"
    return ""

UNSAFE = r"spray|pesticid|dose|\bml\b|fertili|urea|दवा|छिड़क|कीटनाशक|खाद|यूरिया"
YES = r"^\s*(हाँ|हां|जी|सही|ठीक|haan|yes|sahi|correct)"
NO = r"नहीं|गलत|\bnahi|\bno\b|\bnot\b|wrong"
PARTIAL = r"कुछ|थोड़|\bsome\b|\bfew\b|\bkuch\b|patch"


def now():
    return datetime.now().isoformat(timespec="seconds")


def new_state():
    return {"report": {}, "signs": [], "question": "", "pending": "", "current_field": "", "skipped_fields": [], "asked": [], "confirmed": False,
            "ref": "", "farmer": "Farmer", "reviewed": False, "history": [], "transcript": [], "submitted_at": "",
            "created_at": now(), "updated_at": now(), "clarification_count": {}, "location": ""}


def summary(report, lang):
    return ". ".join(f"{TEXT[lang]['labels'][i]}: {report[f]}" for i, f in enumerate(FIELDS) if report.get(f)) + "."


def set_field(state, field, value):
    value = str(value).strip()
    if field not in FIELDS or len(value) > 120:
        raise ValueError("Unknown field or value too long")
    if value != state["report"].get(field, ""):
        state["report"][field], state["confirmed"] = value, False
        if field == "symptom":
            state["signs"] = sorted(set(state["signs"]) | set(escalation.check(value)))


UNKNOWN = re.compile(r"\b(i\s+)?(don't know|do not know|not sure|no idea|unsure|can't remember|cannot remember|don't remember|forgot|skip|unknown)\b|पता नहीं|याद नहीं|नहीं मालूम|मालूम नहीं|नहीं पता|छोड़ दो|छोड़िए|pata nahi|nahi pata|maloom nahi|yaad nahi|skip kar do", re.I)

QUESTIONS = {
 "hi-IN": {
  "crop": "आप किस फसल की रिपोर्ट दर्ज कर रहे हैं? जैसे गेहूँ, सरसों, धान या कपास।",
  "sowing_date": "इस फसल की बुवाई किस तारीख या किस महीने में हुई थी? अनुमानित महीना भी बता सकते हैं।",
  "growth_stage": "अभी फसल किस अवस्था में है? जैसे अंकुर निकलना, बढ़वार, फूल आना, दाना बनना या पकना।",
  "symptom": "पौधों में आपने क्या बदलाव देखा है? जैसे पत्तों का पीला होना, धब्बे, मुरझाना या कीड़े। कहाँ दिखाई दे रहा है?",
  "area_affected": "समस्या कितने क्षेत्र में है? एकड़ या बीघा में बताइए। क्या यह पूरे खेत में है या केवल कुछ हिस्से में?",
  "duration": "यह समस्या पहली बार कब दिखी? आज, कुछ दिन पहले या कितने हफ्तों से?"
 },
 "en-IN": {
  "crop": "Which crop is this report about? For example, wheat, mustard, rice or cotton.",
  "sowing_date": "When was this crop sown? Give the date or approximate month if you are unsure.",
  "growth_stage": "What stage is the crop at now: seedling, vegetative growth, flowering, grain formation or maturity?",
  "symptom": "What changes have you noticed in the plants? For example, yellow leaves, spots, wilting or insects. Where are they visible?",
  "area_affected": "How much land is affected? Please use acres or bigha. Is it the whole field or only some patches?",
  "duration": "When did you first notice this problem: today, a few days ago or how many weeks ago?"
 }
}

def apply_turn(state, text, lang, out):
    """Apply one farmer turn. Unknown answers are recorded explicitly and never re-asked."""
    state = {**new_state(), **state}
    t, report, pending = TEXT[lang], state["report"], state["pending"]
    negative = bool(re.search(NO, text, re.I))
    yes = bool(re.search(YES, text, re.I)) and not negative
    signs = set(state["signs"]) - set(escalation.retracted(text))
    signs |= set(escalation.check(text, report.get("symptom", "")))
    if pending and yes:
        signs.add(pending)
    changed = []

    # Resolve a clear "I don't know / skip" against the exact field asked.
    unknown = bool(UNKNOWN.search(text))
    current = state.get("current_field") or (next((f for f in FIELDS if not report.get(f)), "") if not pending else "")
    approximate_sowing = approximate_sowing_month(text, lang) if current == "sowing_date" else ""
    if unknown and current and not approximate_sowing:
        value = "पता नहीं" if lang == "hi-IN" else "Not known"
        if report.get(current) != value:
            report[current] = value
            changed.append(current)
        state["skipped_fields"] = sorted(set(state.get("skipped_fields", [])) | {current})
        state["confirmed"] = False

    for k, v in ({} if unknown or approximate_sowing else (out.get("updates") or {})).items():
        if k in FIELDS and isinstance(v, (str, int, float)) and str(v).strip() and str(v).strip() != report.get(k):
            report[k], state["confirmed"] = str(v).strip()[:120], False
            if k in state.get("skipped_fields", []):
                state["skipped_fields"].remove(k)
            changed.append(k)

    if approximate_sowing:
        if report.get("sowing_date") != approximate_sowing:
            report["sowing_date"] = approximate_sowing
            state["confirmed"] = False
            changed.append("sowing_date")
        if "sowing_date" in state.get("skipped_fields", []):
            state["skipped_fields"].remove("sowing_date")

    for changed_field in changed:
        state.setdefault("clarification_count", {}).pop(changed_field, None)

    # Only ask a deterministic clarification for a possible high-priority sign.
    doubts = [s for s in out.get("signs") or [] if s in SIGNS]
    said = f"{text} {report.get('symptom', '')}".lower()
    if re.search(escalation.YELLOW, said) and not re.search(PARTIAL + "|" + NO, text, re.I):
        doubts.append("whole_plot_yellowing")
    doubt = next((s for s in doubts if s not in signs and s not in state["asked"]), "")
    missing = [f for f in FIELDS if not report.get(f)]

    clarification = str(out.get("clarification") or "").strip()
    acknowledgement = str(out.get("acknowledgement") or "").strip()
    intent = str(out.get("intent") or "").strip().lower()

    if doubt:
        state["asked"].append(doubt)
        state["current_field"] = ""
        reply = t[doubt]
    elif clarification and missing and not unknown and not changed:
        # Ask one focused follow-up when Evon cannot confidently interpret the farmer.
        field = state.get("current_field") or missing[0]
        counts = state.setdefault("clarification_count", {})
        count = int(counts.get(field, 0))
        if count < 2:
            counts[field] = count + 1
            state["current_field"] = field
            reply = clarification[:240]
        else:
            state["current_field"] = field
            reply = ("कोई बात नहीं। आप चाहें तो इसे अभी छोड़ सकते हैं। " if lang == "hi-IN" else "That's okay. We can leave this unanswered for now. ") + QUESTIONS[lang][field]
    elif missing:
        field = missing[0]
        state["current_field"] = field
        # Evon extracts meaning; the deterministic interview controller chooses the next missing field.
        reply = QUESTIONS[lang][field]
        if acknowledgement:
            reply = acknowledgement[:140] + " " + reply
        if unknown and current:
            reply = ("कोई बात नहीं, इसे अभी अनजान रहने देते हैं। " if lang == "hi-IN" else "No problem, we can leave that as unknown for now. ") + reply
        elif changed and not approximate_sowing:
            reply = ("ठीक है। " if lang == "hi-IN" else "Got it. ") + reply
        elif approximate_sowing:
            reply = ("ठीक है, बुवाई का समय " + approximate_sowing + " दर्ज कर लिया। " if lang == "hi-IN" else "Got it, I have recorded the sowing time as " + approximate_sowing + ". ") + reply
    elif not state.get("confirmed") and yes and not changed and not pending:
        state["confirmed"], reply = True, t["done"]
        state["current_field"] = ""
    else:
        reply = summary(report, lang) + t["check"]
        state["current_field"] = ""
        if unknown:
            reply = ("कोई बात नहीं, इसे 'पता नहीं' के रूप में दर्ज कर दिया है। " if lang == "hi-IN" else "No problem. I have marked that detail as not known. ") + reply

    state.update(signs=sorted(signs), question=reply, pending=doubt, updated_at=now())
    return state, (t["warn"] if signs else "") + reply


def status(s):
    if not s.get("ref"):
        return "draft"
    if not s["confirmed"]:
        return "changed"
    return "reviewed" if s.get("reviewed") else "submitted"


def record(old, new, heard="", reply=""):
    """Adds what changed to the report's timeline and transcript."""
    events = [f"{f.replace('_', ' ').title()}: {new['report'][f]}" for f in FIELDS
              if new["report"].get(f) != old["report"].get(f)]
    events += [f"Escalation flagged: {s}" for s in set(new["signs"]) - set(old["signs"])]
    events += [f"Escalation withdrawn by farmer: {s}" for s in set(old["signs"]) - set(new["signs"])]
    if new["confirmed"] and not old["confirmed"]:
        events.append("Confirmed by farmer")
    if events:
        new["reviewed"] = False
    new["history"] = old.get("history", []) + [{"at": now(), "event": e} for e in events]
    new["transcript"] = old.get("transcript", []) + [{"who": w, "text": t} for w, t in (("Farmer", heard), ("KrishiVoice", reply)) if t]
    new["updated_at"] = now()
    return new
