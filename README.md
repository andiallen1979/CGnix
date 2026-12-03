# CGNIX — Multi-MCU NIX

> **Small footprint. Full capability. Deliberate engineering.**

CGNIX is being developed as a **full, modular embedded operating environment** for small resource-constrained devices. Its purpose is to provide a consistent local test, diagnostic, configuration and service environment for connected equipment and hardware interfaces.

The first implementation target is the YD-ESP32-23 ESP32-S3 board. That board is the first platform used to develop and validate the architecture; it does not define the limits or permanent shape of CGNIX.

The architecture is multi-MCU from the outset. ESP32-S3 and ESP-IDF are the current working build platform, not the architectural boundary. The hardware-profile and build-configuration direction is described in [the hardware integration and configuration architecture](docs/architecture/hardware-integration-and-configuration.md).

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

The composed profile `targets/yd-esp32-23.profile.json` is now the default build input. The older inline target `targets/yd-esp32-23.json` remains available as a compatibility path while the profile-driven path is validated on the actual ESP-IDF toolchain.

Start with:

```sh
./cgnix targets list
./cgnix profiles validate --spec targets/yd-esp32-23.profile.json
./cgnix profiles resolve --spec targets/yd-esp32-23.profile.json
./cgnix configure
```

The profile configure step validates and resolves the composed target, then generates files under `build/generated/`:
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

The initial catalog contains drafts for the ESP32-S3 SoC, YD-ESP32-23 board variant and GMT020-02-8P display add-on. Reusable SoC, board, add-on and composed-target templates are provided under `targets/templates/` and `targets/composed-target-v2.template.json`. `targets/yd-esp32-23.profile.json` composes those profiles and declares SPI2 once (10 MHz, mode 0); the headless variant is `targets/yd-esp32-23-headless.profile.json`. The existing `targets/yd-esp32-23.json` remains the legacy generator input while the new profile model is validated. The resolver checks profile references, board/SoC consistency, required add-on signal mappings, declared power rails and voltage ranges, GPIO bonding, board reservations, duplicate claims, selected buses, and current USB/JTAG/UART pin use. It retains conditional flash/PSRAM pin cautions and unverified board quirks. Physical PSRAM presence is separate from whether PSRAM support is enabled in the selected image. The ESP32-S3 profile now describes 45 bonded GPIOs, the GPIO Matrix (175 peripheral inputs / 184 outputs), direct IO-MUX as a separate pin-specific route, major SoC peripheral counts, and conditional VDD_SPI-related GPIOs. The validator accepts the current SPI2 GPIO-Matrix wiring and simple GPIO outputs but rejects undocumented direct IO-MUX assignments. Complete peripheral-signal route tables and the exact N16R8 memory-pin mapping remain open. GPIO48's conditional supply domain is surfaced as a warning for the YD onboard RGB.

The resolver emits a **pre-build profile-resolution manifest** and human-readable report. The profile configure step translates the composed target into ESP-IDF sdkconfig defaults and the generated board configuration header consumed by the existing ST7789 driver. Display pins, SPI clock/mode, geometry, DMA stripe size, RGB order and color inversion come from the selected add-on and composed bus configuration. It also writes a build-configuration record containing source profile hashes and generated settings.

The profile build path then reconfigures ESP-IDF and compares the resulting target-specific `sdkconfig` against the selected profile. A mismatch stops the build. A successful configuration attestation generates a machine-readable manifest, human-readable report and `cgnix_hardware_truth.h` containing the manifest JSON and hashes. The `cgnix_hw_profile` component exposes this embedded data through a read-only C API. Device states remain `not-probed` until firmware startup; driver link state is not claimed by sdkconfig attestation alone. Runtime discovery will populate a separate expected-versus-found overlay.


The profile tools can be used independently:

```sh
./cgnix profiles validate --spec targets/yd-esp32-23.profile.json
./cgnix profiles resolve --spec targets/yd-esp32-23.profile.json
./cgnix profiles configure --spec targets/yd-esp32-23.profile.json
```

The `profiles attest` subcommand is normally called by the v2 build wrapper after ESP-IDF reconfiguration. It may also be used to verify an existing resolved profile against a known sdkconfig:

```sh
./cgnix profiles attest \
  --resolved build/profile-resolution/cgnix-hardware-truth.json \
  --sdkconfig build/generated/sdkconfig.yd-esp32-23.<spec-hash>
```


The resolver writes `build/profile-resolution/cgnix-hardware-truth.json` and `cgnix-hardware-truth.txt`. Profile configuration writes `build/generated/sdkconfig.defaults.generated`, `sdkconfig.filename`, `idf-target.txt`, `cgnix_board_config.h` and `cgnix-build-configuration.json`. The headless example demonstrates that the same profile architecture permits a target with no attached add-ons or configured buses. The pre-build resolution report is not itself the final attested manifest. The attestor verifies the selected ESP-IDF target, flash, PSRAM, console and display Kconfig values before generating the embedded truth header. The running OS can query the read-only metadata through `cgnix_hw_profile.h`. The CI workflow exercises this hand-off with synthetic sdkconfig fixtures for both display and headless targets; those fixtures are explicitly not captured from physical hardware. The normal build wrapper now performs the attestation before compilation, but no ESP-IDF firmware compile or board flash has yet validated this integration.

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


The attested embedded manifest intentionally does not include the final firmware binary's hash: that would be self-referential because the manifest itself is embedded in the binary. The build identity instead covers the selected target/profile hashes, composed target hash, resolved sdkconfig hash, ESP-IDF version/target and source revision. A separate post-build result record can carry final artifact hashes.


Profile compatibility is explicit: each SoC, board and add-on carries a `profile_revision`; each composed target locks those revisions and has its own revision. The resolver rejects mismatches. Optional add-on drivers may be compiled even when the module is not fitted or connected; boot initialization is a separate selection and requires connected hardware.
