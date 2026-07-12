import os
import sys
import ctypes
import tempfile
import contextlib
import time
import logging
import traceback
from typing import Annotated

import uvicorn
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from faster_whisper import WhisperModel

logging.basicConfig(level=logging.INFO)
logging.getLogger("faster_whisper").setLevel(logging.WARNING)

# ── Keep the machine awake while the server is running ────────────────────────
# Windows suspends the machine on its idle timeout, which would kill the server.
# SetThreadExecutionState with ES_SYSTEM_REQUIRED tells Windows to stay running;
# omitting ES_DISPLAY_REQUIRED still lets the monitor sleep. The request is held
# by this process and auto-released when it exits, so normal sleep resumes then.
ES_CONTINUOUS      = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def _keep_awake():
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        )
        logging.info("Sleep inhibited: system will stay awake while server runs (display may still sleep).")
    except Exception:
        logging.warning("Could not inhibit sleep:\n" + traceback.format_exc())


def _allow_sleep():
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        logging.info("Sleep restored: normal power management resumed.")
    except Exception:
        logging.warning("Could not restore sleep:\n" + traceback.format_exc())

MODEL_NAME    = os.getenv("WHISPER_MODEL",   "Systran/faster-whisper-large-v3")
DEVICE        = os.getenv("WHISPER_DEVICE",  "cuda")
COMPUTE_TYPE  = os.getenv("WHISPER_COMPUTE", "float16")

print(f"Loading model: {MODEL_NAME}  device={DEVICE}  compute={COMPUTE_TYPE}")
model = WhisperModel(MODEL_NAME, device=DEVICE, compute_type=COMPUTE_TYPE)
print("Model ready.")

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    _keep_awake()
    try:
        yield
    finally:
        _allow_sleep()


app = FastAPI(title="Whisper STT Server", lifespan=lifespan)


@app.get("/")
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_NAME, "device": DEVICE}


@app.get("/v1/models")
def list_models():
    return {
        "object": "list",
        "data": [
            {
                "id": MODEL_NAME,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "faster-whisper",
            }
        ],
    }


@app.post("/v1/audio/transcriptions")
async def transcribe(
    file: Annotated[UploadFile, File()],
    model: Annotated[str, Form()] = MODEL_NAME,
    language: Annotated[str | None, Form()] = None,
    response_format: Annotated[str, Form()] = "json",
):
    suffix = os.path.splitext(file.filename or "audio.wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        segments, info = globals()["model"].transcribe(
            tmp_path,
            language=language or None,
            beam_size=5,
        )
        text = "".join(seg.text for seg in segments)
    except Exception as e:
        logging.error("Transcription failed:\n" + traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)

    if response_format == "text":
        return text
    return JSONResponse({"text": text.strip()})


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning", access_log=False)
