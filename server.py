import os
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

logging.basicConfig(level=logging.DEBUG)

MODEL_NAME    = os.getenv("WHISPER_MODEL",   "Systran/faster-whisper-large-v3")
DEVICE        = os.getenv("WHISPER_DEVICE",  "cuda")
COMPUTE_TYPE  = os.getenv("WHISPER_COMPUTE", "float16")

print(f"Loading model: {MODEL_NAME}  device={DEVICE}  compute={COMPUTE_TYPE}")
model = WhisperModel(MODEL_NAME, device=DEVICE, compute_type=COMPUTE_TYPE)
print("Model ready.")

app = FastAPI(title="Whisper STT Server")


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
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="debug")
