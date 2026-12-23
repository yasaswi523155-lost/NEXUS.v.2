# NEXUS engineering rules

- Inspect existing files before editing; preserve working features and avoid unrelated changes.
- Implement one project phase at a time and verify it before moving on.
- Keep camera, sensor, GPIO, serial, AI, web, and persistence responsibilities modular.
- Treat sensor values as untrusted input; validate shape, range, units, timestamps, and stale readings.
- Process camera data locally. Never transmit or store an unfiltered frame; default to anonymous event metadata.
- Do not add facial recognition or individual identity tracking.
- Treat a single stationary frame as insufficient evidence of an incident.
- Never describe demo/simulated values, fallback rules, or untrained models as real sensor data or trained-model results.
- Report metrics only when produced by an executed evaluation on documented data.
- Make hardware outputs fail safe, configurable, and disabled in simulation unless explicitly enabled.
- Handle camera, sensor, model, and serial failures explicitly; expose UNKNOWN, NOT CONNECTED, or NOT TRAINED states.
- Keep secrets in environment variables; never commit credentials or personal data.
- Add focused tests for new behavior and run the narrowest applicable checks.
- Document Windows simulation and Raspberry Pi-specific setup separately.
