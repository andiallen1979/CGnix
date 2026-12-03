# Hardware quirks and workarounds

This directory is a growing, evidence-tracked register of non-obvious hardware behavior, board deviations, workarounds, and integration hazards.

The purpose is to preserve these findings now so they can later be reviewed and compiled into a larger **CGNIX hardware quirks and fixes** reference. Do not prematurely turn an observation into a universal fix.

## Mandatory handling

- Read this file and every entry before changing affected hardware support.
- Record the exact board/module model and revision.
- Label each item as one of:
  - **Manufacturer/documented** — stated by the manufacturer or source schematic.
  - **Observed** — seen on the physical unit, but not yet independently measured.
  - **Measured** — verified with an instrument; record setup and values.
  - **Tested workaround** — workaround demonstrated on the identified hardware/revision.
  - **Reported/unverified** — reported by a third party or source project, not verified on our unit.
- Preserve the source URL/document, revision, and relevant page/section.
- State the practical impact and safe handling guidance.
- Do not apply a workaround automatically to other revisions or boards.
- When a quirk is resolved, retain its history and add the tested resolution rather than deleting the finding.
- Keep electrical safety warnings visible. Never treat an absolute maximum rating as an operating recommendation.

## Current entries

- `yd-esp32-23.md` — YD-ESP32-23 board-specific quirks and cautions.
- `gmt020-02-display.md` — GMT020-02-8P display-module quirks and integration notes.

## Later compilation

When this register is mature, compile it into a consolidated reference grouped by:
1. Board and silicon revision.
2. Peripheral/module.
3. Electrical and power issues.
4. Pin muxing and jumper/strap behavior.
5. Firmware/driver workarounds.
6. Verification status and known-good fixes.

Keep links back to the individual evidence records so the compiled guide never loses provenance.
