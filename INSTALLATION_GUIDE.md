# Installation Guide

Windows 11 PowerShell:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set only local values in `.env`. Start the Flask UI:

```powershell
python -m roadguard
```

Start the FastAPI backend in a second terminal:

```powershell
$env:ROADGUARD_API_PORT="8001"
python -m backend.main
```

Open `http://127.0.0.1:5000`, `http://127.0.0.1:8001/docs`, and `http://127.0.0.1:8001/health`.

## ESP32 connection preparation

The ESP32 and laptop must be on the same trusted Wi-Fi network. Find the laptop's LAN address with `ipconfig`, create `roadguard_config.py` on the ESP32 from `esp32_firmware/roadguard_config.example.py`, and set the board's SSID, password, and `SERVER_URL` using that LAN address. Keep the example's `roadguard_config.py` out of source control.

To allow LAN access, start FastAPI in PowerShell with:

```powershell
$env:ROADGUARD_API_HOST="0.0.0.0"
$env:ROADGUARD_API_PORT="8001"
python -m backend.main
```

Allow port 8001 only on a trusted private network. Verify `http://127.0.0.1:8001/health` on the laptop before starting the ESP32. The board requires working NTP to send timestamps accepted by the backend. Hardware readings and wiring must be checked on the actual device; laptop simulation is not a hardware test.
