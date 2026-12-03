# CGNIX project context — read this first

This directory is the hardware and project-context index for CGNIX. It is part of the project source of truth, not disposable notes.

## Mandatory context-refresh directive

Before changing firmware, pin assignments, peripheral drivers, electrical interfaces, board support, hardware-related configuration, or platform capability declarations:

1. Read this file.
2. Read **every current fact sheet and source note** under `CONTEXTS/`, including every file under `CONTEXTS/parts/` and `CONTEXTS/QUIRKS/`.
3. Read the original manufacturer/vendor documents linked or named by those fact sheets whenever they are present in the repository or supplied in the active conversation.
4. Check the board schematic and pinout before assigning or repurposing a GPIO.
5. Compare proposed changes against the currently recorded working hardware baseline and the source code.
6. If a required document is missing, unreadable, ambiguous, or does not match the physical revision, stop and ask for it. Do not fill gaps by guessing.
7. When new hardware is introduced, add its manufacturer documentation and a fact sheet here before relying on it in implementation.
8. When a hardware quirk, workaround, anomaly, limitation or revision-specific hazard is discovered, add or update its entry under `CONTEXTS/QUIRKS/` with evidence and verification status.

## Evidence and revision rules

- Separate **manufacturer-stated facts**, **observations from the actual board/photos**, **measured/tested behavior**, and **engineering assumptions**.
- Cite document name, revision/date, page, and section for datasheet facts.
- Never silently replace a manufacturer specification with a marketplace listing or an unrelated board revision.
- Record discrepancies between the physical board, schematic, silkscreen, and datasheet. Resolve them explicitly.
- Keep original source documents unchanged. Store project notes separately.
- Do not claim a feature or electrical limit is verified unless it has been measured or demonstrated on the actual hardware.
- Keep unresolved quirks visible during development; do not bury them in generic comments or silently convert them into assumptions.

## Current known hardware

- MCU development board: YD-ESP32-23, marked 2022-V1.3 / V2356; board source identifies the design as ESP32-S3 N16R8.
- Display module: GMT020-02-8P, marked VER:1.21; manufacturer specification is GMT020-02, Version V1, dated 2024-01-29, with ST7789 controller.
- The currently tested firmware baseline and its display GPIO assignments are recorded in `parts/yd-esp32-23.md` and `parts/gmt020-02-display.md`.

## Adding a part

Create `CONTEXTS/parts/<part-name>.md` with:
- exact marking/model and physical revision;
- manufacturer and source-document revision/date;
- original document filename and repository path (or authoritative URL);
- electrical limits and power requirements;
- interface, pinout, timing, and relevant configuration;
- board-level wiring and GPIO assignments;
- known conflicts, unknowns, and verification status;
- links to related driver/source files and test evidence.

Update this index when adding the fact sheet. Keep the document's provenance visible.

## Project direction and recovery context

- `ACTIVE-CONTEXT.md` is the current concise project handoff and design-direction record.
- `snapshots/` contains immutable dated milestone snapshots. Add a new snapshot at meaningful design milestones; do not overwrite older snapshots.
- The current design direction is documented in [the hardware integration and configuration architecture](../docs/architecture/hardware-integration-and-configuration.md).
- The first CGNIX slogan is **“Small footprint. Full capability. Deliberate engineering.”**
