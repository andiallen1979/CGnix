# CGNIX active project context

**Project:** CGNIX — Multi-MCU NIX  
**First slogan:** **Small footprint. Full capability. Deliberate engineering.**  
**Current working target:** YD-ESP32-23 / ESP32-S3  
**Current build platform:** ESP-IDF with FreeRTOS  
**Context snapshot date:** 2026-12-03

## Project identity

CGNIX is a multi-MCU embedded operating environment. ESP32-S3 is the current working platform, not the architectural limit. Use the facilities of the current platform fully while keeping CGNIX's architecture and reusable hardware knowledge portable across MCUs with compatible capabilities.

## Engineering philosophy

- Small footprint; full capability; deliberate engineering.
- Allocate only what the selected hardware stack needs.
- Avoid gratuitous fixed memory reservations, unnecessary services, unused drivers, and needless background work.
- Minimalism must not hide or discard useful hardware capabilities.
- Profiles direct the build; the firmware is the compiled result of the selected configuration.

## Hardware configuration direction

The current repository has SoC, board, add-on, and composed-target profile work. The intended evolution is a reusable hardware component catalog plus independent software-component configurations.

Hardware component profiles should preserve complete known operational information: identity/revision, electrical requirements, interfaces, reference wiring, initialization sequence and ordering, timings, geometry, orientation, inversion/color order, power behavior, detection limits, compatibility, evidence, and verification status.

Board target profiles supply actual board wiring, GPIO assignments, bus selection, power integration, and signal polarity. Component knowledge must remain reusable across boards and MCU families when capabilities match.

## Configuration utility

The profile creator is a native utility in the CGNIX source tree and runs on the developer's build machine. It is not a web service and is not included in embedded firmware.

The derive operation makes a complete resolved snapshot of a selected profile revision. The new profile is independent; its source reference is provenance only. The developer edits the new version and may submit it back to the same repository. Original profiles are never overwritten.

The selected profile is an explicit, versioned build input. The build generates a kernel-style configuration fragment and specializes the firmware to the selected hardware. Required-but-disabled facilities are enabled with a clear warning; unused facilities are excluded; unsatisfied requirements fail with a diagnostic.

## Driver strategy

Keep reusable driver families in the source tree, but compile/link only the selected controller/backend and required support into a particular firmware image. For displays, keep common display behavior, controller implementation, panel configuration, and board wiring separate. The same pattern should extend to sensors, radios, storage, audio, power and other devices.

Portable component data does not imply identical driver code. MCU-specific adapters use the actual platform's peripherals and facilities.

## Runtime and persistence discipline

Allocate only the runtime memory required by selected components. Do not reserve a large fixed block without need. Keep critical constraints in suitable internal memory and use PSRAM only where present and useful. Persist only settings/state that must survive reset; do not rely exclusively on a graceful shutdown to save important changes.

Display rotation (0/90/180/270) and font size are separate settings. Backlight GPIO and active polarity belong to the board target; the display service uses logical enable/disable operations.

## Implementation status boundary

The above is the accepted design direction, not a claim that all planned utilities, catalogs, driver families, or MCU adapters are implemented. The current working platform remains ESP32-S3 / ESP-IDF / FreeRTOS. Existing repository implementation status is described in the root README and architecture documents.

See [hardware integration and configuration architecture](../docs/architecture/hardware-integration-and-configuration.md) and the dated snapshot in `snapshots/2026-12-03-cgnix-design-direction.md`.
