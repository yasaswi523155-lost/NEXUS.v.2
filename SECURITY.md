# Security

- Operator passwords are hashed with Werkzeug password hashing.
- Set unique secrets and API credentials in environment variables.
- Do not commit `.env` or personal device data.
- Live network access should remain loopback-only until authentication and TLS are reviewed.
- Raw camera frames are not stored by default.
- ESP32 payloads require fields, ranges, freshness, and sequence validation.
- Physical outputs remain disabled until explicitly enabled and hardware is verified.
- Audit and data-retention controls must be applied before a deployed system stores sensitive data.
