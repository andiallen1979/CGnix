# CGNIX — portable embedded operating environment

CGNIX is being developed as a **full, modular embedded operating environment** for small resource-constrained devices. Its purpose is to provide a consistent local test, diagnostic, configuration and service environment for connected equipment and hardware interfaces.

The first implementation target is the YD-ESP32-23 ESP32-S3 board. That board is the first platform used to develop and validate the architecture; it does not define the limits or permanent shape of CGNIX.

## Design direction

- One coherent OS/userland architecture, with platform-specific implementations selected by hardware capability.
- Use available hardware and memory where they exist; do not compile or start features that a target cannot support or does not need.
- Keep core runtime, shell, applets, service management, transports, drivers and filesystems as distinct layers.
- Provide a familiar terminal-oriented command environment over supported local transports such as USB, Wi-Fi and BLE.
- Keep hardware-specific details behind platform and device interfaces.
- Make service availability, configured enablement, runtime state and administrative hard-disable separate concepts. A hard-disabled service must not initialize or activate.
- Treat quirks, workarounds, measurements and board-specific hazards as maintained engineering data, not informal chat history.
- Preserve a small-target discipline: predictable resource use, selectable features, explicit dependencies and graceful degradation.

## Current first-platform milestone

The current firmware milestone is ESP-IDF / FreeRTOS startup, a USB Serial/JTAG command console, and the existing ST7789 display initialized to black.

### Existing display wiring (preserved)

| GMT020-02 signal | YD-ESP32-23 GPIO / rail |
|---|---:|
| BL | Existing tested hard-wired backlight connection (not GPIO-controlled) |
| CS | GPIO10 |
| DC | GPIO9 |
| SDA / MOSI | GPIO11 |
| SCL / SCLK | GPIO12 |
| RESET | GPIO14 |
| VCC | 3.3 V |
| GND | GND |

The current board-profile ST7789 backend uses SPI2, 10 MHz, RGB565, RGB element order, color inversion enabled, 240x320 geometry, and 40-line DMA stripes. A compact 6x8 text renderer presents 40 columns by 40 rows. The display driver can be excluded from the image with `display.build: false`; `display.boot_enable` independently controls startup initialization. A failed optional display initialization does not stop USB console startup. The display is cleared to black during startup. Since BL is hard-wired, firmware can blank the pixels but cannot physically switch off the backlight.

### Console

The command REPL uses the ESP32-S3 USB Serial/JTAG peripheral. The configured prompt is `cgnix> `. Command output is sent through a bounded shared scrollback buffer and mirrored to the configured display when it is active. USB Serial/JTAG remains the independent administration path.

Initial commands:
- `help` — list commands
- `uname` / `version` — show OS and firmware identity
- `uptime` — show time since boot
- `echo TEXT` — write text through the shared console
- `mem` — report heap, internal RAM, DMA RAM and PSRAM
- `ps` — report FreeRTOS task count and current task
- `screen [status|black|on|off]` — inspect or control panel output
- `clear` — clear console scrollback and display
- `reboot` — restart the board

`screen off` disables panel output; it cannot turn off the hard-wired backlight. `screen black` restores the black idle screen.

## Hardware target specifications

Each firmware build is driven by one target specification in `targets/*.json`. The specification is the authoritative record for board identity, SoC, flash/PSRAM, connected peripherals, buses, pin assignments and build selections.

Start with:

```sh
./cgnix targets list
./cgnix spec validate --spec targets/yd-esp32-23.json
./cgnix configure --spec targets/yd-esp32-23.json
./cgnix build --spec targets/yd-esp32-23.json
```

The configure step validates the target and generates files under `build/generated/`:
- ESP-IDF sdkconfig defaults;
- board/pin configuration header;
- machine-readable capability manifest;
- human-readable target report;
- SHA-256 identity for the input specification;
- a separate sdkconfig state name for that exact specification revision.

Generated files are disposable build products. Edit the target JSON, not generated output. A different specification hash receives a separate ESP-IDF sdkconfig state, so one board's menuconfig changes are not silently reused for another target.

The display has separate `build` and `boot_enable` selections. If `display.build` is false, the real ST7789 driver is not linked; a small API stub preserves the headless build. If the driver is built but `boot_enable` is false, it remains available for later controlled initialization. A target with no display is valid.

Revision 1 of the generator supports the current ESP32-S3 target and the existing ST7789 SPI backend. Other screen controllers, I²C/SPI devices, sensors, storage and buses must be added as explicit supported backends as their fact sheets and drivers are implemented. Merely declaring a device in JSON does not create a driver or make an I²C/SPI device discoverable.

Read `docs/architecture/hardware-target-specification.md` before adding or changing target records. The first populated target is `targets/yd-esp32-23.json`.

## Hardware profiles and runtime truth

The hardware model uses three composable profile layers:
- `targets/soc/` — silicon capabilities and hard restrictions;
- `targets/boards/` — exact board/clone wiring, connectors, jumpers, power and quirks;
- `targets/addons/` — attached modules, daughterboards and expansion hardware.

A composed build target selects one SoC profile, one board profile and zero or more add-ons. It is the build selection, not a fourth hardware layer. Board-integrated components such as the YD RGB LED and CH343P USB-UART bridge stay in the board profile.

The initial catalog contains drafts for the ESP32-S3 SoC, YD-ESP32-23 board variant and GMT020-02-8P display add-on. `targets/yd-esp32-23.profile.json` demonstrates the composed profile form; the existing `targets/yd-esp32-23.json` remains the legacy generator input until the resolver is complete. These are profile data drafts, not yet a completed profile resolver or authoritative electrical validator. In particular, the ESP32-S3 per-pin mux/restriction table still needs to be sourced from the exact Espressif documentation before strict pin validation can be claimed.

The intended build output includes an immutable, machine-readable **hardware truth sheet** embedded in the firmware and a human-readable report. It records the exact selected SoC/board/module profile revisions, composed pin and bus map, compiled drivers, boot policy, provenance, quirks and build identity. The running OS reads that manifest as its hardware/build truth and maintains a separate runtime-state overlay for initialization results and permitted device discovery. Runtime probing does not choose or rewrite the build target.

Read `docs/architecture/hardware-profile-composition-and-truth-sheet.md` before extending these profiles. The original evidence remains in `CONTEXTS/`; profile records must preserve its verification boundaries rather than turning upstream reports into facts about every clone.

## Build

Use the target-aware build entry point for normal builds. It validates the hardware specification, generates target configuration, selects the ESP-IDF target and builds the image. The direct ESP-IDF commands below remain useful for manual development, but do not provide the same target-specification guarantees.

```sh
idf set-target esp32s3
idf reconfigure
idf build
```

Flash and monitor using the serial device exposed by the board, for example:

```sh
idf -p /dev/ttyACM0 flash monitor
```

The project uses standard ESP-IDF CMake components and does not depend on Gentoo-specific tooling. The generated per-specification `sdkconfig` is intentionally ignored by Git. Target-dependent flash, PSRAM, display and SoC defaults are generated from the selected target JSON.

## Context and hardware discipline

Before hardware-related changes, read `CONTEXTS/README.md`, every part fact sheet and every entry under `CONTEXTS/QUIRKS/`. Consult the original source documents and board schematic. Preserve the distinction between documented specifications, physical observations, measurements, assumptions and tested workarounds.

## Scope and validation

The source preserves the supplied project configuration and existing tested display pin assignments. Compile validation should be performed with ESP-IDF 6.1.1 before changing the known-good baseline. New OS layers are to be added incrementally and validated on the target; this README does not claim those future layers are already implemented.


See `docs/research/hardware-description-models.md` for the design ideas extracted from Linux Device Tree, Zephyr shields/Devicetree, NuttX board support and ESP-IDF Kconfig. CGNIX borrows the separation of concerns and generated hardware-description approach, not their driver implementations or configuration formats.
