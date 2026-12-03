# CGNIX hardware integration and configuration architecture

> **Small footprint. Full capability. Deliberate engineering.**

## Purpose

CGNIX is **Multi-MCU NIX**: a modular embedded operating environment intended to support multiple microcontroller families. The YD-ESP32-23 / ESP32-S3 is the current working development target. ESP-IDF and FreeRTOS are the current platform facilities to use fully; they are not the limits of the CGNIX architecture.

The hardware configuration system is intended to be a major adoption advantage: developers should be able to select known hardware, adapt an existing integration, and build a correctly configured firmware image without repeatedly reconstructing datasheets, wiring, initialization sequences, and driver settings.

This document records the intended architecture. Items described as planned are design direction, not claims that the corresponding tooling or abstractions are already implemented.

## Core model

Hardware profiles form the build configuration screen for a target. They describe the selected hardware stack and direct the build:

- what hardware is present and how it is connected;
- what software components and drivers are needed;
- which capabilities must be enabled or can be omitted;
- how components are initialized and in what order;
- which hardware-specific settings and operating modes apply;
- what resource requirements and compatibility constraints must be satisfied.

The firmware is the compiled result of the selected configuration. The firmware does not need to contain the profile editor or the full profile catalog.

### Profile and configuration layers

The intended model separates reusable physical knowledge from board wiring and software implementation:

1. **SoC profile** — MCU capabilities, peripheral instances, memory facilities, GPIO capabilities, and silicon restrictions.
2. **Board target profile** — the exact board/revision, physical wiring, connectors, power rails, GPIO assignments, signal polarity, and board-specific constraints.
3. **Hardware component profile** — reusable knowledge for a specific physical device or module: display, sensor, storage device, radio, controller, power device, or expansion module.
4. **Software component configuration** — selected driver/backend, build options, initialization integration, runtime settings, and component requirements.
5. **Composed target** — selects one SoC, one board, and the required/selected components and configurations. It is a build selection, not another reusable hardware layer.

The current repository already has SoC, board, add-on, and composed-target profile work under `targets/`. The richer reusable hardware-component catalog and component configuration model are planned extensions to that existing implementation.

## Hardware component profiles contain operational knowledge

A component profile should describe everything known and verified that is needed to integrate that particular device, not merely its name and bus type.

Depending on the device, that includes:

- identity, manufacturer, exact model and hardware revision;
- physical dimensions, connector and pin order;
- electrical rails, voltage limits, logic levels, current and power sequencing;
- supported interfaces and bus modes;
- reference pin assignments and signal polarity;
- controller/device initialization commands and exact ordering;
- reset sequencing, startup delays, command delays and shutdown ordering;
- geometry, resolution, offsets, native orientation and supported rotations;
- color format/order, inversion settings, timing limits and operating modes;
- sleep, wake, reset, backlight and other power-control behavior;
- detection/identification procedures and their limits;
- driver/backend compatibility, MCU/peripheral requirements and resource needs;
- validation procedures, evidence, known limitations and provenance.

Unknown values remain explicitly unknown. A profile must not invent electrical facts or turn an unverified assumption into a verified property.

### Component knowledge versus board wiring

The component profile describes the device and may provide reference wiring. The board target describes the actual implementation on that board.

For example, a display profile describes its controller, geometry, color behavior, initialization sequence and backlight electrical requirements. The board profile supplies the actual SPI instance, GPIO assignments, reset wiring, backlight switching circuit and active signal polarity.

This allows the same display component to be reused on different MCU families and boards without duplicating its hardware knowledge. The board-specific configuration can differ without changing the reusable component profile.

## Snapshot-derived configurations

The configuration utility should offer a **derive** operation.

Derivation is a one-time snapshot, not live inheritance:

1. Select the closest known component profile and exact revision.
2. Resolve its complete configuration.
3. Create a complete independent copy as a new profile.
4. Record the source profile and revision as provenance only.
5. Edit the new profile's wiring, startup sequence, timings, orientation, inversion, power control, and other specifics.
6. Validate and save it as its own version.
7. Optionally submit it to the same project repository for community review.

For example, a developer may derive version 1.4 from version 1.3, edit it to match a different module revision, and submit the new profile. The v1.4 profile contains all configuration it needs. It has no runtime, build, or resolution dependency on v1.3. The original v1.3 profile is never modified or destroyed.

The `derived_from` field is provenance, not an inheritance link. A comparison tool may show differences from the source profile, but parent changes must never silently alter the derived profile.

## Local source-tree configuration utility

The profile creator is a native utility in the CGNIX source tree and runs on the developer's build machine. It is not a web service and is not part of the embedded firmware.

Its intended operations include:

- list and inspect available profiles;
- find the closest existing component profile;
- derive an independent snapshot;
- edit component and board-specific configuration;
- validate electrical, capability, pin, ordering, and compatibility constraints;
- compare a derived profile with its recorded source;
- select/link or otherwise record the selected profile as an explicit source/build input;
- generate the build configuration consumed by the firmware build;
- package or prepare a community contribution for the same repository.

The selected profile must be pinned by stable identity and version/hash. Builds must not depend on an unpinned moving profile or a fragile filesystem link.

## Build-time selection and enforcement

The source tree may contain many controller drivers and component profiles. A particular firmware image should contain only the selected implementation and the required configuration.

The selected hardware stack directs build configuration:

- If a selected component requires a driver or facility that is disabled, the build configuration stage enables it and emits a clear warning explaining the correction.
- If a capability or component is not needed by the selected target, it should be excluded from that firmware image.
- If a requirement cannot be satisfied by the selected MCU, board, toolchain, or available implementation, configuration/build must fail with a specific diagnostic.
- The resolved configuration is recorded so the build is reproducible and auditable.

A kernel-style generated configuration fragment is a suitable model. The profile is the source of the decision; generated configuration is an output. Developers edit profiles and source configuration, not generated build artifacts.

## Reusable driver families and specialized firmware

A driver family should support a range of compatible devices through profile-supplied parameters and initialization data.

For displays, for example, separate:

- the common display API and rendering/core behavior;
- controller-specific implementation (ST7789, ILI9341, GC9A01, and others as added);
- panel-specific profile data (resolution, offsets, orientation, inversion, color order, timings, initialization sequence);
- board-specific integration (bus instance, pins, reset, backlight control and polarity).

The development source can contain the driver library. Build selection compiles and links only the required controller implementation and selected support. The embedded firmware does not need the full source catalog or the configuration creator.

The same pattern can apply to sensors, radios, storage controllers, audio devices, power management, and other component families. Portable hardware knowledge does not imply identical driver code: platform adapters use each MCU's actual peripheral facilities.

## Multi-MCU portability

CGNIX is not an ESP32-only project. Reusable component knowledge should be shared wherever devices expose sufficiently similar interfaces and facilities.

Compatibility is determined by declared capabilities and requirements, not by MCU name alone. A component may require SPI master, GPIO output, a minimum transfer rate, a reset line, DMA, memory, or other facilities. The resolver compares these requirements against the selected SoC and board.

Platform-specific implementations remain responsible for MCU-specific peripherals, DMA, interrupts, timers, memory allocation, scheduling, and RTOS/toolchain integration. Do not force a lowest-common-denominator abstraction that hides useful hardware features. Use ESP-IDF/FreeRTOS facilities fully on the current ESP32-S3 platform while keeping CGNIX interfaces and component knowledge portable.

## Resource discipline

CGNIX follows the project slogan: **Small footprint. Full capability. Deliberate engineering.**

- Allocate only resources required by the selected hardware and enabled features.
- Do not reserve large fixed memory regions without demonstrated need.
- Use internal RAM for requirements that need it; use PSRAM when present and appropriate.
- Avoid compiling, linking, initializing, or running unused components.
- Keep working sets, buffers, and background activity deliberate.
- Prefer predictable allocation and bounded resource use on constrained targets.
- Do not confuse minimalism with removing useful capabilities.

Runtime state and persistent configuration are separate concerns. Only the settings and state that must survive reset belong in persistent storage; persistence must not rely solely on receiving a graceful shutdown event.

## Runtime presentation settings

Display orientation and text size are independent settings. Rotation supports 0°, 90°, 180°, and 270° and changes logical geometry/layout. Font size independently controls text readability. Both should be handled through the display/console abstractions and configuration model, not as board-specific driver hacks.

For a panel with controllable backlight, the board target defines the physical control GPIO and active polarity. The logical display service requests backlight enable/disable without assuming active-high or active-low wiring. A permanently wired backlight remains a valid hardware configuration, with its limitation recorded.

## Community contribution and provenance

Community hardware profiles are first-class project contributions. Contributors should be able to submit a new profile or a snapshot-derived variant to the same repository.

Profiles should identify their source documents, exact device revision, evidence, verification state, known limitations, and relevant driver/test references. Validation should be automated where possible; review should distinguish provisional, experimental, verified, and deprecated status. An unverified but useful profile may be shared if its status and unknowns are explicit.

A contribution should improve the shared hardware library without requiring the contributor to modify CGNIX core code or duplicate a compatible driver.

## Current implementation boundary

The current working target is YD-ESP32-23 / ESP32-S3 with ESP-IDF and FreeRTOS. The repository already contains profile resolution and build-attestation work for the current target and an ST7789 backend. The broader component catalog, snapshot profile editor, generic driver-family selection, and multi-MCU adapters described above are architectural direction and must be implemented incrementally and validated. This document does not claim those planned facilities already exist.
