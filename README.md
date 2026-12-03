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

The ST7789 settings retained from the working smoke test are SPI2, 10 MHz, RGB565, RGB element order, color inversion enabled, 240x320 geometry, and 40-line DMA stripes. The display is cleared to black during startup. Since BL is hard-wired, firmware can blank the pixels but cannot physically switch off the backlight.

### Console

The command REPL uses the ESP32-S3 USB Serial/JTAG peripheral. The configured prompt is `cgnix> `.

Initial commands:
- `help` — list commands
- `uname` — show CGNIX/platform information
- `mem` — report heap, internal RAM, DMA RAM and PSRAM
- `ps` — report FreeRTOS task count and current task
- `screen [black|on|off]` — clear the screen or enable/disable panel output
- `reboot` — restart the board

`screen off` disables panel output; it cannot turn off the hard-wired backlight. `screen black` restores the black idle screen.

## Build

Use the ESP-IDF environment and the `idf` wrapper if that is your local workflow:

```sh
idf set-target esp32s3
idf reconfigure
idf build
```

Flash and monitor using the serial device exposed by the board, for example:

```sh
idf -p /dev/ttyACM0 flash monitor
```

The project uses standard ESP-IDF CMake components and does not depend on Gentoo-specific tooling. The generated local `sdkconfig` is intentionally ignored by Git; `sdkconfig.defaults` records target, flash and PSRAM defaults.

## Context and hardware discipline

Before hardware-related changes, read `CONTEXTS/README.md`, every part fact sheet and every entry under `CONTEXTS/QUIRKS/`. Consult the original source documents and board schematic. Preserve the distinction between documented specifications, physical observations, measurements, assumptions and tested workarounds.

## Scope and validation

The source preserves the supplied project configuration and existing tested display pin assignments. Compile validation should be performed with ESP-IDF 6.1.1 before changing the known-good baseline. New OS layers are to be added incrementally and validated on the target; this README does not claim those future layers are already implemented.
