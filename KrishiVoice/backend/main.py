import copy, json, uuid
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile, WebSocket
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import database, gnani, logic, pdf

app = FastAPI(title="KrishiVoice")
SYSTEM = """You are KrishiVoice, a patient and practical agricultural field-report conversation assistant for Indian farmers.
Your job is to UNDERSTAND what the farmer means, not merely repeat or transcribe words.

Return one valid JSON object only, with exactly these keys:
{
 "updates": {"crop": "", "sowing_date": "", "growth_stage": "", "symptom": "", "area_affected": "", "duration": ""},
 "signs": [],
 "clarification": "",
 "acknowledgement": "",
 "intent": "answer|correction|unknown|off_topic|confirmation|clarification"
}

CONVERSATION UNDERSTANDING RULES:
- Read the latest farmer utterance together with the current question, saved report and recent conversation history.
- Resolve ordinary conversational answers, short replies, colloquial phrasing, Hindi, English and Hinglish.
- If the farmer says "it's mustard", "sarson hai", "गेहूँ बोया है", extract crop.
- If the farmer gives multiple facts in one sentence, extract every fact that is clearly stated, not only the field currently asked.
- Understand corrections such as "no, not five acres, two", "मतलब पूरे खेत में नहीं, बस एक हिस्से में".
- Resolve references like "that started last week" only when the conversation context makes the referent clear.
- Preserve the farmer's actual certainty. "Likely January", "around January", "शायद जनवरी" means an approximate January, NOT unknown. "I don't know", "not sure", "पता नहीं" means unknown.
- Do not treat hesitation words such as "maybe" as an unknown answer when a usable value is present.
- Do not invent dates, units, crop varieties, symptoms, quantities or diagnoses.
- If the meaning is genuinely ambiguous and the field matters, set clarification to ONE short, specific question in the same language. Do not ask a generic question or repeat the entire previous question.
- If the farmer says they do not know, set intent="unknown", leave updates empty for that field, and do not ask them the same thing again.
- If the farmer asks an unrelated question, respond with a brief, polite redirect through acknowledgement; do not fabricate report data.
- Use acknowledgement as a short natural response to what was understood, not a long explanation.
- signs are suggestions only: whole_plot_yellowing, sudden_wilting, pest_swarm. Never diagnose. Do not infer whole-plot extent from partial-field descriptions or negated symptoms.
- Never provide pesticide names, doses, fertilizer instructions, treatment instructions or a definitive diagnosis.
- All values should be short, structured and in the farmer's language where practical.
- Do not write the next interview question in the JSON; the application controls the interview flow.
"""


class Turn(BaseModel):
    session: str | None = None
    text: str = Field(min_length=1, max_length=1000)
    lang: str = "hi-IN"


class Edit(BaseModel):
    field: str
    value: str = Field(max_length=120)


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    lang: str = "hi-IN"


def get(sid):
    state = database.load(sid)
    if state is None:
        raise HTTPException(404, "Report not found")
    return {**logic.new_state(), **state}


def view(sid, state, **extra):
    return {**state, "session": sid, "status": logic.status(state), "escalation_status": bool(state["signs"]), **extra}


def commit(sid, old, new, heard="", reply=""):
    new = logic.record(old, new, heard, reply)
    if new["confirmed"] and not new["ref"]:
        new["ref"], new["submitted_at"] = database.next_ref(), logic.now()
    database.save(sid, new)
    return new


@app.post("/api/turn")
async def turn(t: Turn):
    lang = t.lang if t.lang in logic.TEXT else "hi-IN"
    sid = t.session or uuid.uuid4().hex
    state = get(t.session) if t.session else logic.new_state()
    out, error = {}, ""
    try:
        recent = (state.get("transcript") or [])[-12:]
        prompt = json.dumps({
            "language": "Hindi" if lang == "hi-IN" else "English",
            "current_question": state.get("question", ""),
            "current_field": state.get("current_field", ""),
            "saved_report": state["report"],
            "known_unknown_fields": state.get("skipped_fields", []),
            "recent_conversation": recent,
            "latest_farmer_utterance": t.text,
            "task": "Extract every clearly stated fact from the latest utterance using conversation context. Do not ask the next question."
        }, ensure_ascii=False)
        out = await gnani.llm(SYSTEM, prompt)
    except Exception as e:
        error = str(e)
    old = copy.deepcopy(state)
    state, reply = logic.apply_turn(state, t.text, lang, out)
    state = commit(sid, old, state, t.text, reply)
    return view(sid, state, reply=reply, error=error)


@app.post("/api/reports")
def create():
    sid, state = uuid.uuid4().hex, logic.new_state()
    database.save(sid, state)
    return view(sid, state)


@app.get("/api/reports")
def reports():
    return [view(r["id"], {**logic.new_state(), **r}) for r in database.history()]


@app.get("/api/reports/{sid}")
def read(sid: str):
    return view(sid, get(sid))


@app.patch("/api/reports/{sid}")
def edit(sid: str, e: Edit):
    state = get(sid)
    old = copy.deepcopy(state)
    if e.field == "farmer":
        state["farmer"] = e.value.strip() or "Farmer"
    elif e.field == "location":
        state["location"] = e.value.strip()[:160]
    else:
        try:
            logic.set_field(state, e.field, e.value)
        except ValueError as err:
            raise HTTPException(422, str(err))
    state = commit(sid, old, state)
    return view(sid, state)


@app.post("/api/reports/{sid}/confirm")
def confirm(sid: str):
    state = get(sid)
    if not all(state["report"].get(f) for f in logic.FIELDS):
        raise HTTPException(409, "Fill all six fields before confirming")
    return view(sid, commit(sid, copy.deepcopy(state), {**state, "confirmed": True}))


@app.post("/api/reports/{sid}/review")
def review(sid: str):
    state = get(sid)
    if logic.status(state) != "submitted":
        raise HTTPException(409, "Only a submitted report can be marked reviewed")
    state.update(reviewed=True, updated_at=logic.now(), history=state["history"] + [{"at": logic.now(), "event": "Marked reviewed"}])
    database.save(sid, state)
    return view(sid, state)


@app.get("/api/reports/{sid}/pdf")
def download(sid: str):
    state = get(sid)
    if not state["ref"]:
        raise HTTPException(409, "Confirm the report before downloading")
    return Response(pdf.build(state), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{state["ref"]}.pdf"'})




@app.get("/api/outbreaks")
def outbreaks():
    """Provisional clusters from submitted reports with explicit location and symptom data."""
    from collections import defaultdict
    import re
    from datetime import datetime, timedelta

    cutoff = datetime.now() - timedelta(days=14)
    groups = defaultdict(list)
    for report in database.history():
        if not report.get("confirmed"):
            continue
        location = str(report.get("location") or "").strip()
        crop = str((report.get("report") or {}).get("crop") or "").strip()
        symptom = str((report.get("report") or {}).get("symptom") or "").strip()
        if not (location and crop and symptom):
            continue
        stamp = report.get("submitted_at") or report.get("updated_at") or ""
        try:
            when = datetime.fromisoformat(stamp)
        except (TypeError, ValueError):
            continue
        if when < cutoff:
            continue
        norm = lambda value: " ".join(re.findall(r"[a-zA-Z\\u0900-\\u097f]+", value.lower()))
        key = (norm(crop), norm(location), norm(symptom))
        groups[key].append({
            "id": report.get("ref") or report.get("id"),
            "crop": crop, "location": location, "symptom": symptom,
            "date": stamp, "session": report.get("id")
        })
    clusters = []
    for (crop_key, location_key, symptom_key), items in groups.items():
        count = len(items)
        if count < 2:
            continue
        level = "CRITICAL" if count >= 5 else "ALERT" if count >= 3 else "WATCH"
        clusters.append({
            "crop": items[0]["crop"], "location": items[0]["location"],
            "symptom": items[0]["symptom"], "reports": items,
            "count": count, "level": level, "provisional": True,
            "first_report": min(x["date"] for x in items),
            "latest_report": max(x["date"] for x in items),
            "evidence": f"{count} submitted reports with matching crop, location and symptom in the last 14 days."
        })
    clusters.sort(key=lambda c: ({"CRITICAL":3,"ALERT":2,"WATCH":1}[c["level"]], c["count"]), reverse=True)
    return {"window_days": 14, "clusters": clusters,
            "note": "Provisional monitoring signals only. They are not confirmed outbreaks or diagnoses."}

@app.get("/api/health")
def health():
    return {"key": gnani.KEY not in ("", "paste_your_key_here")}


@app.post("/api/tts")
async def speak(s: Speech):
    try:
        return Response(await gnani.tts(s.text, s.lang), media_type="audio/wav")
    except Exception as e:
        raise HTTPException(502, str(e))


@app.post("/api/stt")
async def transcribe(audio: UploadFile = File(...), lang: str = Form("hi-IN")):
    try:
        return {"text": await gnani.stt_file(await audio.read(), lang)}
    except Exception as e:
        raise HTTPException(502, str(e))


@app.websocket("/ws/stt")
async def stream(ws: WebSocket, lang: str = "hi-IN"):
    await ws.accept()
    try:
        await gnani.stt_stream(ws, lang)
    except Exception as e:
        print("Streaming STT failed:", e)
    try:
        await ws.close()
    except Exception:
        pass


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent.parent / "frontend" / "index.html")
