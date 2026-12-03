# CGNIX hardware target specification

**Status:** proposed source-of-truth contract, revision 1  
**Purpose:** define one physical target and generate its build configuration

## Principle

A CGNIX build must have one authoritative hardware target specification. The specification describes the actual board, fitted peripherals, electrical connections and selected build capabilities. Build tooling consumes it to produce generated configuration; firmware source must not maintain a second, conflicting list of board facts.

The target specification is distinct from a feature profile:

- **Hardware facts** describe what physically exists and how it is wired.
- **Build selections** choose which supported capabilities are compiled into this image.
- **Runtime state** reports what initialized and is currently working.

A peripheral may be physically present but deliberately excluded from a build. A feature may be compiled but administratively disabled. Neither state should be confused with physical absence.

## Source-of-truth flow

```text
Hardware survey / user-filled target sheet
                 |
                 v
       targets/<target>.json
                 |
          schema validation
                 |
      board + pin + capability checks
                 |
          CGNIX configure
                 |
       generated build artifacts
          |        |        |
          v        v        v
      sdkconfig  board.h  capability
      defaults   pins     manifest
          |        |        |
          +--------+--------+
                   |
             ESP-IDF build
                   |
              firmware image
```

The checked-in target JSON is the source of truth. Generated artifacts are derived and should not be hand-edited. Every generated artifact should record the target identifier and a hash of its input specification so the resulting image can be traced back to the exact hardware description.

## Required specification sections

### 1. Target identity

- Stable target ID and human-readable name.
- Board manufacturer, model, revision and source references.
- MCU/SoC exact part and silicon variant.
- Target architecture and ESP-IDF target name.
- Specification revision and status (draft, reviewed, verified).

### 2. Memory and boot hardware

- Flash size, mode, frequency and supported boot configuration.
- PSRAM presence, type, mode, frequency and size.
- Boot straps, reset behavior and required board-level jumpers.
- External memory/storage devices and bus connections.

### 3. Pin and electrical inventory

Every assigned signal records:
- peripheral/device name and instance;
- signal name;
- GPIO or controller/bus assignment;
- direction and electrical role;
- voltage domain and level compatibility;
- pull-up/pull-down requirements;
- reset/boot-strapping constraints;
- whether the connection is fixed, jumper-selectable or user-configurable;
- source and verification status.

The validator must reject duplicate exclusive GPIO assignments, invalid pin numbers, unsupported peripheral routes and unresolved electrical-critical fields. It must not assume every pin is freely usable just because the SoC exposes it.

### 4. Peripheral inventory

Each peripheral is described separately from whether it is built:

- display: none or a supported controller/backend, interface, geometry, rotation, color format, pins, reset and backlight control;
- buses: I²C, SPI, UART, I²S, CAN/TWAI, USB, Ethernet and other supported controllers;
- sensors and converters: exact part, bus/address/chip-select, interrupt/data-ready pins and power;
- radios: Wi-Fi, BLE, 802.15.4 and external radio modules;
- storage: SD/MMC, USB mass storage, external bridges/controllers and attached media;
- audio: I²S controller, codec, clocks, data pins and direction;
- user controls: keys, encoders, LEDs, switches and indicators.

A screenless target is valid. A device attached to an I²C or SPI bus is not automatically identifiable; use explicit part/backend selection unless the hardware has a real, supported identification mechanism.

### 5. Build selections

For each capability:
- `hardware_present`: physically present/connected;
- `build`: include the driver or subsystem in this image;
- `boot_enable`: initialize automatically at startup;
- `default_state`: initial operational state where applicable.

These are separate fields. Build-time exclusion must remove code and dependencies where possible. Boot enablement must not imply permission to override an administrative hard-disable.

### 6. Validation and provenance

Each important fact should have:
- evidence class: manufacturer documented, schematic documented, observed, measured, or tested;
- source document/revision/page or URL;
- date and person/tool recording it;
- verification status and unresolved notes.

A draft sheet can be used for exploration, but a build that controls power, pin muxing or external electrical interfaces should require the relevant hardware facts to be reviewed. Unknown optional peripherals can remain absent; unknown electrical safety facts must not be guessed.

## Generated outputs

The initial generator should produce:

1. `sdkconfig.defaults.generated` — SoC, flash, PSRAM, console and selected ESP-IDF component options.
2. `cgnix_board_config.h` — compile-time board identity, GPIOs, bus instances and peripheral parameters.
3. `cgnix_capabilities.json` — machine-readable build capability inventory for diagnostics and future UI.
4. `target-report.txt` — human-readable summary, warnings, source provenance and validation results.
5. `target-spec.sha256` — hash binding the build artifacts to the exact input specification.

All generated files live under the build/generated directory and are disposable. The input specification remains under version control.

## Build interface

The intended workflow is:

```sh
./cgnix targets list
./cgnix spec validate targets/yd-esp32-23.json
./cgnix configure --spec targets/yd-esp32-23.json
./cgnix build
```

The build command must refuse to proceed if the selected target has not been validated or generated artifacts no longer match the specification hash.

## Initial implementation target

The first specification will describe the existing YD-ESP32-23 / ESP32-S3 N16R8 and GMT020-02-8P ST7789 wiring. It must preserve the existing tested pin assignments and configuration. A second example can be a headless ESP32-S3 target profile to prove that display support is truly optional.

## Design constraints

- Do not hard-code the current board's GPIOs into generic display or OS layers.
- Do not let a board JSON file silently override silicon-level pin restrictions.
- Do not conflate I²C/SPI bus presence with discovery of devices on those buses.
- Do not compile every available driver by default; select drivers from the target and build profile.
- Do not require a display, network interface, storage device or sensor for a valid CGNIX target.
- Do not claim electrical verification from a syntactically valid specification.
- Keep the raw user-entered sheet, generated report and final build identity traceable.
