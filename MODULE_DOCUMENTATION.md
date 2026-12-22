# Module Documentation

## M1 — Low-visibility status

Uses LDR raw 12-bit values only. It reports night/dusk/day-style status and warnings. It never claims fog detection.

## M2 — Night vehicle detection

Optional OpenCV module. It reports NOT CONFIGURED until a camera and a verified, documented vehicle model are configured.

## M3 — Rule-based accident risk

Uses distance, acceleration magnitude, angular movement, and low ambient light thresholds. It outputs LOW, MEDIUM, HIGH, or UNKNOWN with reasons.

## M4 — Driver drowsiness

NOT CONFIGURED until a local camera and suitable landmark model are verified. No identity recognition is implemented.

## M5 — Privacy

Stores anonymous event metadata, with raw image storage disabled. No facial identity recognition.

## M6 — People and animals

NOT CONFIGURED until a local camera and verified object model are configured. No detection counts or bounding boxes are fabricated.
