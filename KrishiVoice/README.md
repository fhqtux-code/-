# KrishiVoice — Voice-first crop health reporting

KrishiVoice is a voice-first crop-health reporting portal. It uses FastAPI, SQLite and the Gnani Prisma / Evon / Timbre APIs. The portal includes a dashboard, guided crop report, searchable report register, report details, history, escalation centre and downloadable PDF reports.

## One-click Windows launch

Double-click `START_KRISHIVOICE.bat` in the extracted `KrishiVoice` folder. It creates the virtual environment, installs dependencies, opens `backend\.env` in Notepad so you can paste your own Gnani key, then starts the server and opens Chrome. Keep the launcher window open while using the portal. The first run needs internet access.

## Windows setup

1. Extract the ZIP.
2. Open PowerShell in `KrishiVoice\backend`.
3. Create a virtual environment and install dependencies:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
notepad .env
```

4. Add your actual Gnani key to `.env`:

```text
GNANI_API_KEY=YOUR_ACTUAL_GNANI_API_KEY
```

Never share the key or upload screenshots showing it.

5. Start the app:

```powershell
.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

6. Open `http://127.0.0.1:8000` in Chrome.

Python 3.10+ is required. React is loaded from CDNs, so the first page load needs an internet connection. A phone needs an HTTPS address for microphone access; `localhost` works on the laptop itself.

## Test

In another PowerShell window, from `KrishiVoice\backend`:

```powershell
.venv\Scripts\python -m unittest -v
.venv\Scripts\python test_escalation.py
```

The tests cover report parsing, corrections, unknown answers, session isolation, escalation rules, report IDs and PDF generation.

## Voice conversation and understanding

- Questions are controlled by a specific field-by-field question bank; Evon extracts facts and does not invent the next question.
- Crop, sowing date, growth stage, symptoms, affected area and duration have more specific prompts and examples.
- “I don't know”, “not sure”, “no idea”, “skip”, “पता नहीं”, “मुझे नहीं पता” and common Hinglish equivalents mark the currently asked field as unknown and move to the next field instead of repeating it.
- The farmer can also use the visible “Not sure / Skip” control.
- Unknown values remain visible in the report and PDF; the farmer can edit them before confirmation.
- The microphone visualization reacts to captured microphone levels. During Timbre playback, the orb and waveform react to the actual audio signal.

## Voice and API verification limits

The app uses STT `prisma-v3.0`, LLM `evon-v3.5`, TTS `timbre-v3.0` and API base `https://api.vachana.ai`. The browser sends audio to the backend; the API key remains server-side. The voice UI visualizer is audio-reactive, but Timbre is still returned as a generated audio response; this build does not claim token-by-token live TTS streaming. Actual microphone, streaming STT, and live Gnani authentication/TTS must be tested with your own valid key and browser permissions.

## Getting started

1. Start a new report and speak the crop name.
2. For a field you cannot answer, say “I don't know” or press “Not sure / Skip”. The next field should be asked.
3. Give the sowing date, growth stage, symptom, affected area and duration.
4. Review and edit the six report fields.
5. Confirm the report. It receives a unique `KV-xxxxx` ID.
6. Open All Reports / History and download its PDF.
7. Try the escalation test phrases below.

## Escalation examples

- `पूरे खेत में पीलापन है` → whole-plot yellowing flag.
- `कुछ पौधों में पीलापन है` → no whole-plot yellowing flag.
- `पत्ते पीले नहीं हैं` → no yellowing flag.
- `रातों रात पूरी फसल मुरझा गई` → sudden wilting flag.
- `खेत में टिड्डियों का झुंड है` → pest swarm flag.

Escalation is based on deterministic rules, not an LLM-only decision. It advises contacting a local agriculture officer; it does not diagnose or recommend pesticides, doses or treatments.

## Data and privacy

Reports are stored in local SQLite database `backend/krishi.db`. Use synthetic farmer data for the project sample. Voice audio is sent to Gnani for speech processing. Do not enter real farmer personal information without appropriate consent and privacy safeguards.


### Context-aware farmer conversation (v7)
- Evon receives the current field, saved report and recent conversation turns, rather than an isolated transcript fragment.
- It is instructed to extract multiple facts from one utterance, interpret colloquial Hindi/English/Hinglish, understand corrections and resolve short references only when context supports them.
- It can ask one specific clarification question when meaning is genuinely ambiguous.
- The application still controls field progression and escalation deterministically; the LLM cannot invent missing report data or independently trigger an escalation.
- This improves conversational understanding but does not guarantee perfect recognition. Actual quality depends on the live Evon model response, microphone audio and Gnani connectivity.


## Outbreak Centre (provisional monitoring)
The Outbreak Centre groups confirmed reports from the most recent 14 days when crop, optional village/block location, and symptom text match. Two matching reports create a WATCH cluster, three create ALERT, and five or more create CRITICAL. These thresholds are simple configurable starter rules, not epidemiological validation. A cluster is always labelled provisional and must be reviewed by a qualified agriculture officer. Reports without a location are not geographically clustered.

Add a village or block to a report using the optional “Village / block” field. Do not enter precise home addresses or unnecessary personal information.

## Updated interface
The report workspace now displays the conversation transcript as chat bubbles, uses a refined typography system, and includes licensed-source agricultural landscape photography loaded from Unsplash. An internet connection is needed for external fonts and photographs.
