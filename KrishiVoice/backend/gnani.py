"""Gnani API calls (docs.gnani.ai). The key stays on the server."""
import asyncio, io, json, os, re, time, wave
import httpx, websockets
from dotenv import load_dotenv

load_dotenv()
KEY = os.getenv("GNANI_API_KEY", "")
BASE = "https://api.vachana.ai"
HEAD = {"X-API-Key-ID": KEY}


async def _post(path, **kw):
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(BASE + path, headers=HEAD, **kw)
    if r.is_error:
        raise RuntimeError(f"Gnani {path} returned {r.status_code}: {r.text[:200]}")
    return r


async def llm(system, user):
    r = await _post("/v1/chat/completions", json={"model": "evon-v3.5", "reasoning_effort": "none", "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    text = r.json()["choices"][0]["message"]["content"]
    return json.loads(re.search(r"\{.*\}", text, re.S).group())


async def tts(text, lang):
    r = await _post("/api/v1/tts/inference", json={"text": text, "voice": "Shivani", "model": "timbre-v3.0", "language": lang,
        "audio_config": {"sample_rate": 44100, "num_channels": 1, "sample_width": 2, "encoding": "linear_pcm", "container": "wav"}})
    return r.content


async def stt_file(pcm, lang):
    """REST fallback: wraps 16 kHz mono PCM in a WAV."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    r = await _post("/stt/v3", data={"model": "prisma-v3.0", "language_code": lang},
                    files={"audio_file": ("speech.wav", buf.getvalue(), "audio/wav")})
    return r.json().get("transcript", "")


async def stt_stream(browser, lang):
    # The docs differ on header names (quick start vs realtime page), so both documented forms are sent.
    headers = {"x-api-key-id": KEY, "model": "prisma-v3.0", "x-model": "prisma-v3.0",
               "lang_code": lang, "language_code": lang, "x-sample-rate": "16000", "x-format": "transcribe"}
    async with websockets.connect("wss://api.vachana.ai/stt/v3/stream", additional_headers=headers) as ws:
        queue, last = asyncio.Queue(), [time.monotonic()]

        async def from_browser():
            buf = b""
            while True:
                m = await browser.receive()
                if m.get("bytes"):
                    buf += m["bytes"]
                    while len(buf) >= 1024:
                        queue.put_nowait(buf[:1024]); buf = buf[1024:]
                else:  # stop button or disconnect
                    break
            for _ in range(32):  # 1 s of silence closes the last segment
                queue.put_nowait(bytes(1024))
            queue.put_nowait(None)

        async def to_gnani():
            while (frame := await queue.get()) is not None:
                await ws.send(frame)
                await asyncio.sleep(0.032)  # real-time pacing

        async def from_gnani():
            async for raw in ws:
                last[0] = time.monotonic()
                m = json.loads(raw)
                if m.get("type") in ("transcript", "error"):
                    await browser.send_json(m)

        reader = asyncio.create_task(from_gnani())
        try:
            await asyncio.gather(from_browser(), to_gnani())
            last[0] = time.monotonic()
            while time.monotonic() - last[0] < 2.5 and not reader.done():
                await asyncio.sleep(0.2)
        finally:
            reader.cancel()
