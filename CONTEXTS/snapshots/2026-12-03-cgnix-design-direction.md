# CGNIX design-direction snapshot — 2026-12-03

This is an immutable milestone snapshot of the CGNIX design decisions recorded on 2026-12-03. Do not overwrite this file; add a new dated snapshot for later milestones.

## Identity and slogan

**CGNIX — Multi-MCU NIX**

**Small footprint. Full capability. Deliberate engineering.**

The project is intended for multiple MCU families. ESP32-S3 / YD-ESP32-23 is the current working target and ESP-IDF / FreeRTOS are the current build platform, not the architectural boundary.

## Hardware profiles are the build configuration screen

Profiles direct the build. They describe the selected hardware stack, required drivers and facilities, initialization behavior, component settings, and resource needs.

The intended layers are:

- SoC profile: silicon capabilities and restrictions.
- Board target profile: exact board/revision, physical wiring, connectors, power, GPIO assignments and polarity.
- Hardware component profile: reusable operational knowledge for a physical device/module.
- Software component configuration: driver/backend, build options, requirements and runtime settings.
- Composed target: selects the SoC, board and component/configuration set for a firmware build.

The repository currently implements SoC, board, add-on and composed-target profile work; the richer component-profile model is a planned extension.

## Component profiles

A component profile should include all known and verified information needed to integrate the exact device: identity, revision, electrical limits, interface, pin/reference wiring, initialization commands and ordering, reset and startup delays, geometry, orientation, inversion, color order, timing, power management, detection limits, compatibility, tests, provenance and known unknowns.

Component characteristics remain separate from board wiring. A panel profile describes the panel; the board target describes how that panel is wired on a particular board, including GPIO and backlight control polarity.

## Snapshot derivation

The configuration creator offers a derive operation that copies the complete resolved profile at creation time. The resulting profile is independent and self-contained. A source-profile/version reference is provenance only; it is not a live inheritance dependency.

Example: derive v1.4 from v1.3, edit the new profile to match a particular module/wiring/startup behavior, validate, save, and optionally submit it back to the same project repository. The source profile remains unchanged. A comparison view can show the changes without linking the new profile to its parent.

## Local configuration utility and build

The profile creator is a native utility in the CGNIX source tree, running on the developer's build machine. It is not a web application or firmware feature.

The utility lists/inspects profiles, derives snapshots, edits, validates, compares, selects and records exact profile versions, generates build configuration, and prepares community submissions.

The selected profile is an explicit build input. A kernel-style generated configuration fragment is suitable. Required-but-disabled facilities are enabled at configuration/build time with a warning explaining the correction. Unneeded facilities are excluded. Impossible requirements fail clearly. The generated/resolved configuration is recorded for reproducibility.

The source tree can contain a broad library of driver families; a particular firmware image only links the selected controller/backend and necessary support. For displays, separate common display behavior, controller implementation, panel-specific profile data, and board-specific integration. Apply the same strategy to other component families.

## Multi-MCU portability

Share component knowledge where devices and MCUs expose compatible facilities. Compatibility is based on declared capabilities and requirements, not MCU names. Platform adapters handle MCU-specific peripherals, DMA, interrupts, timers, memory, scheduling, RTOS and toolchain integration. Do not impose a lowest-common-denominator abstraction that hides useful hardware features. Use ESP-IDF/FreeRTOS fully on the current target.

## Resource discipline and runtime settings

Allocate only what the selected hardware stack needs. Avoid large fixed reservations without demonstrated need. Use internal RAM or PSRAM according to actual requirements and availability. Do not compile, link, initialize, or run unused facilities. Keep persistence limited to information that must survive reset and do not rely solely on graceful shutdown.

Display rotation (0°, 90°, 180°, 270°) and font size are independent settings. Board target profiles define physical backlight control GPIO and active polarity; display logic uses logical enable/disable behavior.

## Community contributions

Encourage contributors to submit component profiles and snapshot-derived variants to the same repository. Profiles retain exact hardware revision, provenance, source documents, evidence, verification state, limitations, and driver/test references. A provisional contribution can be useful when its unknowns are explicit. Contributions should reuse existing driver families rather than require core changes or duplicate drivers.

## Status discipline

These are design decisions and planned architecture, not a claim that all corresponding code or tools already exist. The current working implementation is ESP32-S3 / ESP-IDF / FreeRTOS with existing profile-resolution and ST7789 work. Future work should be incremental and validated against the actual target.
