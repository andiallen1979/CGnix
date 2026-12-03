# CGNIX hardware targets

Each file in this directory describes one concrete board/target using the hardware target specification.

- `yd-esp32-23.json` — initial ESP32-S3 N16R8 board and existing ST7789 display baseline.

The target JSON is intended to become the single source of truth for hardware-dependent build configuration. Do not edit generated build artifacts as a substitute for updating the target specification.

Before adding a target, read:
- `CONTEXTS/README.md`
- every relevant `CONTEXTS/parts/` fact sheet
- every relevant `CONTEXTS/QUIRKS/` entry
- the applicable board schematic, pinout and manufacturer datasheets

A syntactically valid target file is not proof that the hardware is electrically safe or physically verified.
