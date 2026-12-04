"""Speech-to-text for the AI interview: one NeMo ASR model behind an OpenAI-compatible route, so the LiveKit worker uses it through the
`openai.STT` plugin. Default: Bangla FastConformer (hybrid RNNT/CTC, `ehzawad/fastconformer-hybrid-rnnt-ctc-large-bn-BD`); the same server runs
an English NeMo model (e.g. `nvidia/parakeet-tdt-0.6b-v2`) with BN_STT_MODEL_ID, BN_STT_MODEL_FILE and BN_STT_LANGUAGE=en.

Runs on the GPU server, in its own environment (NeMo pins its own torch/CUDA): see docs/BILINGUAL_INTERVIEW.md.

    BN_STT_API_KEY=... HF_TOKEN=... uvicorn server:app --host <lan-ip> --port 8001

Utterance by utterance (not streaming): the worker's VAD cuts the speech, this returns the text of one utterance.
Inference code follows fastconformer_hybrid_rnnt_ctc_large_bn_BD.ipynb (restore_from, optional CTC decoder, transcribe a 16 kHz mono WAV file).
"""
import asyncio
import hmac
import io
import logging
import os
import tempfile
import time
from contextlib import asynccontextmanager

import librosa
import soundfile as sf
import torch
from fastapi import FastAPI, Form, Header, HTTPException, UploadFile

MODEL_ID = os.environ.get("BN_STT_MODEL_ID", "ehzawad/fastconformer-hybrid-rnnt-ctc-large-bn-BD")
MODEL_FILE = os.environ.get("BN_STT_MODEL_FILE", "fastconformer-hybrid-rnnt-ctc-large-bn-BD.nemo")
MODEL_PATH = os.environ.get("BN_STT_MODEL_PATH", "")  # a .nemo already on disk; empty: download (gated: HF_TOKEN, licence accepted)
DECODER = os.environ.get("BN_STT_DECODER", "rnnt")  # rnnt (more accurate) | ctc (faster)
API_KEY = os.environ.get("BN_STT_API_KEY", "")
LANGUAGE = os.environ.get("BN_STT_LANGUAGE", "bn")  # the one language this model transcribes
MAX_BYTES = 10 * 1024 * 1024
MAX_SECONDS = 60
RATE = 16000

log = logging.getLogger("bn_stt")
state: dict = {}
lock = asyncio.Lock()  # one transcription at a time: the model is not thread-safe, and the GPU is shared with the LLM and TTS


def load():
    from huggingface_hub import hf_hub_download
    from nemo.collections.asr.models import ASRModel
    device = "cuda" if torch.cuda.is_available() else "cpu"
    path = MODEL_PATH or hf_hub_download(MODEL_ID, MODEL_FILE)
    model = ASRModel.restore_from(path, map_location=device)
    if DECODER == "ctc":  # hybrid RNNT/CTC models only
        model.change_decoding_strategy(decoder_type="ctc")
    model.to(device)
    model.eval()
    return model, device


@asynccontextmanager
async def lifespan(_app):
    if not API_KEY:
        raise RuntimeError("set BN_STT_API_KEY: this service listens on the LAN")
    t = time.monotonic()
    state["model"], state["device"] = await asyncio.to_thread(load)
    log.warning("loaded %s (%s decoder) on %s in %.1fs", MODEL_ID, DECODER, state["device"], time.monotonic() - t)
    yield
    state.clear()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


app = FastAPI(title="Bangla STT", lifespan=lifespan, docs_url=None, redoc_url=None)


def check_key(authorization: str | None) -> None:
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given, API_KEY):
        raise HTTPException(401, "invalid api key")


def transcribe(data: bytes) -> str:
    try:
        audio, _ = librosa.load(io.BytesIO(data), sr=RATE, mono=True)  # any rate or channel count in, 16 kHz mono out
    except Exception as exc:
        raise HTTPException(400, "could not read the audio (send WAV, FLAC or OGG)") from exc
    if audio.size == 0:
        return ""
    if audio.size > RATE * MAX_SECONDS:
        raise HTTPException(413, f"audio longer than {MAX_SECONDS} s")
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:  # a file path is what every NeMo version's transcribe() accepts
        sf.write(f.name, audio, RATE, subtype="PCM_16")
        with torch.no_grad():
            result = state["model"].transcribe([f.name], batch_size=1, verbose=False)
    if isinstance(result, tuple):  # older NeMo: (best, all) for RNNT
        result = result[0]
    first = result[0]
    return (first.text if hasattr(first, "text") else str(first)).strip()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    if "model" not in state:
        raise HTTPException(503, "model not loaded")
    return {"status": "ready", "model": MODEL_ID, "language": LANGUAGE, "decoder": DECODER, "device": state["device"]}


@app.post("/v1/audio/transcriptions")
async def transcriptions(file: UploadFile, model: str = Form(""), language: str = Form(""), response_format: str = Form("json"),
                         authorization: str | None = Header(None)):
    """OpenAI-compatible: multipart `file`, returns {"text": ...} (or plain text for response_format=text). Only this model's language."""
    check_key(authorization)
    if language and language.split("-")[0] != LANGUAGE:
        raise HTTPException(400, f"this server transcribes {LANGUAGE} only")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "audio file too large")
    if "model" not in state:
        raise HTTPException(503, "model not loaded")
    t = time.monotonic()
    async with lock:
        try:
            text = await asyncio.to_thread(transcribe, data)
        except torch.cuda.OutOfMemoryError as exc:
            torch.cuda.empty_cache()
            raise HTTPException(503, "GPU out of memory, try again") from exc
    log.info("transcribed %d bytes in %.2fs", len(data), time.monotonic() - t)  # never the text: it is what a candidate said
    if response_format == "text":
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(text)
    return {"text": text}
