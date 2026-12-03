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
- `yd-esp32-23.profile.json` — composed profile-model draft for the current YD board/display combination.
- `profile-model-v1.schema.json` — shared SoC/board/add-on profile envelope schema.
- `composed-target-v2.schema.json` — schema for the selected composed target.
- `yd-esp32-23.json` — legacy inline target still consumed by the current generator.

The old `modules/gmt020-02-8p.json` is retained as the initial module-profile draft for history; the canonical add-on location is now `addons/`.

## Implementation status

The stdlib-only profile resolver at `tools/cgnix_profile.py` now resolves the SoC, board and add-on references and performs an initial semantic validation pass. It checks profile consistency, required connections, power-rail compatibility, GPIO bonding and reservations, duplicate pin claims, peripheral bus references, and board-resident pin conflicts. It emits a pre-build hardware manifest/report and keeps requested driver inclusion distinct from compiled state.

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
