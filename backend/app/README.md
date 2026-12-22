# NEXUS Laptop Testing Mode

This package is a hardware-free testing layer. Camera frames are real webcam input.
All sensor values are explicitly marked `SIMULATED_SENSOR`.

## Structure

- `common/camera/` — webcam discovery and JPEG preview
- `common/simulation/` — scenarios, manual values, start/pause/resume/reset
- `common/audio/` — local alarm tone
- `common/state.py` — thread-safe runtime snapshot
- `modules/module_1_low_visibility/` — simulated LDR processing
- `modules/module_2_night_vehicle_detection/` — model-dependent status
- `modules/module_3_accident_risk_estimation/` — experimental rule-based risk
- `modules/module_4_driver_drowsiness/` — real OpenCV face/eye monitoring
- `modules/module_5_privacy_preservation/` — metadata retention and deletion
- `modules/module_6_people_animals_detection/` — model-dependent status

## Run on Windows

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
python -m pip install -r requirements.txt

python -m backend.main
python -m roadguard
```

Open `http://127.0.0.1:5000/dashboard` and `http://127.0.0.1:8001/docs`.

Webcam index 0 is only a default. Select a detected index in the dashboard or call:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8001/api/camera/start" `
  -ContentType "application/json" -Body '{"camera_index":0}'
```

The M2 and M6 modules remain NOT_CONFIGURED without verified object-detection models.
