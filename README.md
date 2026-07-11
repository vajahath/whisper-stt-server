# Whisper STT Server

A self-hosted speech-to-text server powered by [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Whisper large-v3), exposing an **OpenAI-compatible API** (`/v1/audio/transcriptions`) over your local network. GPU-accelerated via CUDA.

Built to pair with **[vocamac-lite](https://github.com/vajahath/vocamac-lite)** — a macOS menu-bar dictation app that records audio locally and sends it to a remote STT server like this one. You can also point any other OpenAI-compatible STT client at it (e.g. [Vocalinux](https://vocalinux.com/) on Linux).

> **Pairing:** run this server on a machine with a good NVIDIA GPU, then point vocamac-lite (or any OpenAI-API-compatible client) at `http://<this-machine-ip>:8000`.

---

## Requirements

| Requirement | Notes |
|---|---|
| OS | Windows 11 (tested); should work on Windows 10 |
| GPU | NVIDIA GPU with recent driver (CUDA 12.x support) — tested on RTX 5070 Ti |
| NVIDIA Driver | ≥ 572 |
| CUDA Toolkit | 12.x |
| cuBLAS | for CUDA 12 |
| cuDNN | 9.x for CUDA 12 |
| Python | 3.9+ (tested on 3.12) |
| Disk space | ~3 GB for the large-v3 model, cached after first download |
| Network | Server and client machines on the same LAN (or reachable via VPN) |

CPU-only execution is possible (`WHISPER_DEVICE=cpu`) but will be significantly slower than GPU inference.

---

## Reference Hardware

This was built and tested on:

| Component | Details |
|---|---|
| CPU | AMD Ryzen 9 9900X |
| RAM | 32 GB |
| GPU | RTX 5070 Ti (16 GB VRAM) |
| OS | Windows 11 |
| Model | Whisper large-v3 |
| API Port | 8000 |

---

## Files

| File | Purpose |
|---|---|
| `start_server.ps1` | Launch script — run this every time |
| `server.py` | The FastAPI server (no need to edit) |
| `requirements.txt` | Python dependencies |

---

## Starting the Server

Open **PowerShell** in this folder and run:

```powershell
.\start_server.ps1
```

**First run only:** creates a Python venv, installs packages, and downloads the model (~3 GB). Takes a few minutes.

**Every run after that:** starts in seconds.

You will see your IP address printed in the console, e.g.:
```
http://192.168.1.105:8000
```
Give this URL to your client machine (e.g. as the "Remote Server" address in vocamac-lite or Vocalinux).

---

## Verify the Server is Running

Open these in your browser (on this PC):
- `http://localhost:8000/health` → should return `{"status":"ok",...}`
- `http://localhost:8000/docs` → Swagger UI with the API
- `http://localhost:8000/v1/models` → confirms OpenAI-compatible model listing

---

## Connecting a Client

Replace `192.168.1.105` with the IP shown when you start the server.

### From vocamac-lite (macOS)

In vocamac-lite's server settings:
- **API Endpoint format:** OpenAI (`/v1/audio/transcriptions`)
- **Remote Server:** `http://192.168.1.105:8000`
- **API key:** leave empty (not required)

See [vocamac-lite's README](https://github.com/vajahath/vocamac-lite) for client install instructions.

### From Vocalinux (Linux)

- Speech engine: **Remote API**
- API Endpoint: **OpenAI (`/v1/audio/transcriptions`)**
- Remote Server: `http://192.168.1.105:8000`
- API key: leave empty

### Option A — curl (any OS)

```bash
curl http://192.168.1.105:8000/v1/audio/transcriptions \
  -F file=@your_audio.mp3 \
  -F model=Systran/faster-whisper-large-v3
```

### Option B — Python

```bash
pip install openai
```

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://192.168.1.105:8000/v1",
    api_key="not-needed"
)

with open("your_audio.mp3", "rb") as f:
    result = client.audio.transcriptions.create(
        model="Systran/faster-whisper-large-v3",
        file=f,
    )

print(result.text)
```

### Supported Audio Formats

mp3, mp4, mpeg, mpga, m4a, wav, webm, ogg, flac

---

## Firewall

The startup script automatically opens port 8000 in Windows Firewall **the first time it's run as Administrator**. If it wasn't run as admin, do it manually once:

```powershell
netsh advfirewall firewall add rule name="Whisper STT Server" dir=in action=allow protocol=TCP localport=8000
```

This is permanent — you never need to repeat it.

---

## Changing the Model

Edit `start_server.ps1` and change the `WHISPER_MODEL` line:

| Model | Accuracy | Speed | VRAM | Auth needed? |
|---|---|---|---|---|
| `Systran/faster-whisper-large-v3` | Highest (default) | Fast | ~10 GB | No |
| `Systran/faster-whisper-large-v3-turbo` | Very high | Faster | ~6 GB | Yes — see below |
| `Systran/faster-whisper-medium` | Good | Very fast | ~3 GB | No |

### Enabling the turbo model (optional)

The turbo model is gated on HuggingFace and requires a free account:

1. Create an account at https://huggingface.co
2. Generate a read token at https://huggingface.co/settings/tokens
3. Log in once: `huggingface-cli login` (from the activated venv)
4. Change `WHISPER_MODEL` in `start_server.ps1` to `Systran/faster-whisper-large-v3-turbo`

---

## Troubleshooting

**`RuntimeError: Library cublas64_12.dll is not found or cannot be loaded`**
- CTranslate2 bundles `cudnn64_9.dll` but not `cublas64_12.dll`. Point `start_server.ps1`'s `$env:PATH` addition at a folder containing `cublas64_12.dll` (e.g. a CUDA toolkit `bin` directory, or a conda env with `libcublas` installed).

**Server starts but uses CPU instead of GPU:**
- Confirm cuBLAS and cuDNN 9 DLLs are reachable on PATH
- Run `nvidia-smi` to confirm the GPU is visible
- Try `$env:WHISPER_COMPUTE = "int8_float16"` in `start_server.ps1`

**Port already in use:**
```powershell
netstat -ano | findstr :8000   # find the PID
Stop-Process -Id <PID> -Force
```

**Client cannot connect:**
- Check the Windows Firewall rule above
- Make sure both machines are on the same network
- Try pinging the server machine from the client: `ping 192.168.1.105`

**500 Internal Server Error with no details in the log:**
- The server logs full tracebacks at DEBUG level (already enabled in `server.py`). Check the PowerShell window running the server for the actual exception.

---

## Related Project

- **[vocamac-lite](https://github.com/vajahath/vocamac-lite)** — macOS menu-bar dictation client designed to work with this server. Hold a hotkey, speak, and your words are typed wherever your cursor is.
