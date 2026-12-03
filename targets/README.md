# CGNIX hardware profile catalog

CGNIX uses three reusable hardware layers plus one selected composed build target:

1. **SoC target** — silicon capabilities and hard restrictions (`targets/soc/`).
2. **Board target** — exact PCB/clone, population, wiring, power, connectors and board quirks (`targets/boards/`).
3. **Add-ons** — attached modules and expansion hardware (`targets/addons/`).

A composed build target selects one SoC profile, one board profile and zero or more add-ons. The build target is explicit; runtime detection never chooses or silently changes it.

## Catalog

- `soc/esp32s3.json` — initial ESP32-S3 SoC profile draft.
- `soc/esp32s31.json` — research-only future SoC profile; not a supported CGNIX build target.
- `boards/yd-esp32-23.json` — YD-ESP32-23 board variant.
- `addons/gmt020-02-8p.json` — GMT020-02-8P display add-on.
- `yd-esp32-23.profile.json` — composed profile for the YD board with the display add-on and SPI2 configuration.\n- `yd-esp32-23-headless.profile.json` — headless variant with no add-ons or configured buses.\n- `composed-target-v2.template.json` — starting point for a new composed target.
- `templates/` — reusable SoC, board and add-on profile templates.
- `profile-model-v1.schema.json` — shared SoC/board/add-on profile envelope schema.
- `composed-target-v2.schema.json` — schema for the selected composed target.
- `yd-esp32-23.json` — legacy inline target still consumed by the current generator.

The old `modules/gmt020-02-8p.json` is retained as the initial module-profile draft for history; the canonical add-on location is now `addons/`.

## Implementation status

The stdlib-only profile resolver at `tools/cgnix_profile.py` now resolves the SoC, board and add-on references and performs an initial semantic validation pass. It checks profile consistency, required connections, power-rail compatibility, GPIO bonding and reservations, duplicate pin claims, explicit bus/controller instances and configurations, peripheral signal-to-bus compatibility, and board-resident pin conflicts. It emits a pre-build hardware manifest/report and keeps requested driver inclusion distinct from compiled state.

The resolver is not yet the production build input. The legacy generator still consumes `yd-esp32-23.json`. Do not switch the firmware build over until the profile model has complete target-schema validation, broader electrical/peripheral-route coverage, profile-to-sdkconfig integration, and reconciliation against the actual build configuration.

## Evidence discipline

A syntactically valid profile is not proof that the hardware is electrically safe or physically verified. Incomplete SoC pin data must not be used as a final electrical validator. Keep manufacturer facts, schematic facts, observations, measurements, upstream reports and tested workarounds distinguishable.

Before adding a target, read:
- `CONTEXTS/README.md`
- every relevant `CONTEXTS/parts/` fact sheet
- every relevant `CONTEXTS/QUIRKS/` entry
- applicable board schematic, pinout and manufacturer datasheets

The ESP32-S31 profile is explicitly research-only. Espressif's Linux branch is a developer preview; it is retained as a future platform reference, not a current CGNIX target. See `docs/research/esp32s31-platform-profile.md`.

See `docs/research/hardware-description-models.md` for source-derived architectural ideas and the CGNIX decisions based on them.


## Resolver commands

```sh
./cgnix profiles validate --spec targets/yd-esp32-23.profile.json
./cgnix profiles resolve --spec targets/yd-esp32-23.profile.json
python -m unittest discover -s tests -v
```

The resolver output is a pre-build profile-resolution preview. Runtime devices are marked `not-probed`; successful validation does not assert electrical verification, driver compilation, or hardware initialization.


## Explicit bus configuration

A bus belongs to the composed target, not to an individual device profile. For example, the YD display target defines SPI2 once with the current tested controller, 10 MHz clock and SPI mode 0. Add-on signal connections refer to `spi2`; the resolver verifies the controller is declared by the selected SoC profile and that interface signal roles match the bus type. Signal pin assignments remain target-specific.

This is the beginning of shared-bus modeling. Chip-select lines remain device-specific; subsequent work must describe bus signal nets and multi-device sharing explicitly before claiming complete electrical/topology validation.


## Physical memory versus image configuration

Board profiles may record the physically populated flash and PSRAM devices. The composed target repeats the hardware expectation and separately selects the image configuration. For PSRAM, `present` is physical inventory and `build_enable` selects whether this image initializes/enables PSRAM support. A target may therefore describe physically populated PSRAM while choosing not to use it in a lean image. The resolver cross-checks target capacity/type against the selected board profile.


To start a new hardware family, copy the relevant file from `targets/templates/` into its canonical profile directory, then record exact evidence and revision details. Unknown board connector maps must remain explicitly incomplete. The template directory includes a short workflow guide.


## GPIO routing model

The ESP32-S3 profile now distinguishes the general GPIO Matrix from direct IO-MUX routes. The current display wiring explicitly selects GPIO Matrix routes for SPI2 SCLK, MOSI and CS, and simple GPIO-output functions for DC and RESET. Direct IO-MUX routing is rejected until the selected SoC profile contains the exact signal-to-pin route entry.

GPIO48's YD onboard RGB entry carries a conditional VDD_SPI/VDD3P3_CPU voltage-domain warning. The actual domain on the physical YD module remains unverified; consult `CONTEXTS/QUIRKS/yd-esp32-23.md` before electrical changes.

See `docs/research/esp32s3-gpio-routing.md` for the source-derived GPIO population, matrix counts, direct mux distinction and power-domain caveats.


## Revision and optional-driver policy

Every SoC, board and add-on profile has a `profile_revision`. Every composed target has its own `target.revision` and locks the exact SoC, board and add-on profile revisions it selects. The resolver rejects mismatches. SHA-256 hashes still identify the exact content; the revision number is the human-maintained compatibility marker.

Optional add-on drivers may be included in an image even when the physical module is absent or disconnected. Use `present`, `connected`, `driver.build` and `driver.boot_enable` independently. Automatic initialization is only valid when the target declares the device present and connected.
