# Hardware profile composition and the CGNIX truth sheet

**Status:** architecture direction, revision 1  
**Priority:** foundational platform/build work, before substantial userland expansion

## 1. Purpose

CGNIX must have one unambiguous, machine-readable description of the hardware target used to produce a firmware image. The build system validates and composes that description, selects implementations and compile-time options, and emits a **hardware truth sheet**. The running OS consumes the generated truth sheet rather than reconstructing board facts from scattered compile-time constants or guesses.

The truth sheet is an auditable statement of what the image was built for. It is not a claim that every peripheral initialized successfully, and it is not a substitute for live runtime status.

## 2. Profile composition: silicon is not the board

A target is composed from versioned layers. Do not create a separate complete profile for every clone if most of their silicon capabilities are shared.

### Layer A — SoC family / silicon profile

Example: `targets/soc/esp32s3.json`

Describes properties and restrictions of the actual SoC:
- architecture, cores, clocks and silicon capabilities;
- GPIO count and GPIO capability restrictions;
- peripheral instances and supported signal routing;
- strapping pins, input-only pins, reserved pins and other pin-mux constraints;
- internal memory, DMA constraints and supported external memory interfaces;
- USB, radio, timer, ADC, DAC, I²S, SPI, I²C, UART, TWAI/CAN and other silicon peripherals;
- silicon errata and references to technical documentation.

This profile describes what the chip can do. It does not describe which pins a board actually connects to a display, LED or connector.

### Layer B — board design / board variant profile

Example: `targets/boards/yd-esp32-23.json`

Describes the PCB design and its known variants:
- manufacturer, model, PCB revision and module population;
- USB connectors and their controllers;
- fixed wiring and genuinely board-owned/reserved GPIO assignments;
- solder jumpers, straps, power paths and connector routing;
- regulators, voltage domains, reset circuits and boot circuitry;
- onboard LEDs, buttons, sensors, displays and other populated devices;
- board-specific hazards, deviations and quirks;
- source schematic, upstream source and evidence status.

A clone is a board target, even when its schematic resembles an Espressif reference board. Two clones using the same SoC may have different GPIO wiring, USB routing, LEDs, power topology and populated components.

### Layer C — add-on profile

Example: `targets/addons/gmt020-02-8p.json`

Describes an attached component independently of the board:
- exact module/controller and physical revision;
- interface and electrical requirements;
- geometry, timing and operating parameters;
- signal definitions and required connections;
- reset, interrupt, enable and backlight behavior;
- datasheet provenance and verification status.

This layer can be reused on different boards, but its actual pin mapping belongs to the composed build target. Board-integrated components remain in the board profile, not the add-on catalog.

### Composed build target (selection, not a fourth hardware layer)

Example: `targets/yd-esp32-23.profile.json`

Selects exact profile revisions and records target-specific integration:
- SoC profile reference;
- board profile reference and exact revision/variant;
- add-on references and instance identifiers;
- any explicit, evidenced overrides;
- selected build features and drivers;
- build-time policy and console/recovery path.

The composed target is the user's chosen build target. The build must not infer a different target by probing hardware at runtime.

## 3. Precedence and conflict rules

Composition is explicit and deterministic:

1. SoC profile defines silicon facts and hard restrictions.
2. Board profile adds board wiring and may reserve or constrain SoC pins.
3. Add-on profiles define external device requirements and signal contracts.
4. The composed target binds add-on signals to board connectors/nets and SoC resources, declares bus instances/configuration once, and then selects build options.
5. Explicit overrides are allowed only with a recorded reason, evidence and provenance.

A lower layer cannot weaken a higher layer's hard silicon restrictions. A board cannot make an input-only or reserved SoC pin output-capable. An add-on cannot silently claim a GPIO already reserved by the board. External add-on pin assignments belong in the composed target; they must not be mislabeled as fixed board reservations. Duplicate exclusive pin assignments, incompatible voltage domains and unsupported routes must fail validation.

If two profiles conflict or the evidence is insufficient, configuration fails with a specific diagnostic. The generator must not choose whichever value happens to be encountered last.

## 4. Evidence is part of the data model

Every hardware fact that affects configuration or safety carries:
- value and units where applicable;
- evidence class: manufacturer documented, schematic documented, observed, measured, tested, or reported/unverified;
- source URL or repository path;
- document revision/date and page/section where applicable;
- applicable board/add-on revision;
- verification status and notes.

Do not promote a reported upstream quirk into a verified fact about every clone. Preserve the difference between a chip capability, an upstream reference-board implementation and the physical board in hand.

## 5. The generated hardware truth sheet

The build produces both a human-readable report and a machine-readable manifest, for example:

- `build/generated/cgnix-hardware-truth.json`
- `build/generated/cgnix-hardware-truth.txt`
- a generated C/compiled representation embedded in the firmware image;
- a manifest hash and build identity.

The compiled representation must be accessible through the CGNIX platform API at runtime. The human-readable report is for review, diagnostics and build archival. The manifest is generated from the validated composed target and the actual resolved build selections, not copied blindly from the user's input form.

### Required truth-sheet fields

- schema version and generator version;
- target ID, target revision and target-specification hash;
- selected SoC profile and exact silicon target;
- selected board profile, PCB revision and variant;
- selected add-on profiles and instances;
- flash, PSRAM, boot and console configuration;
- complete configured pin/net map, including reservations and alternate functions relevant to the build;
- buses and peripheral instances;
- peripherals declared present, drivers included, and startup policy;
- feature/component inclusion and relevant build-time settings;
- board/add-on quirks and evidence references;
- unresolved warnings and validation results;
- firmware/build identity and reproducibility inputs.

The manifest must distinguish:
- `physical_presence`: established by the selected hardware profile/evidence;
- `connected_or_wired`: wiring recorded for this target;
- `driver_compiled`: implementation included in the image;
- `boot_policy`: whether initialization is requested at startup;
- `runtime_state`: populated by the running OS, not asserted by the static build generator.

Do not claim that a bus device is physically detected merely because it is listed in the target specification.

## 6. Runtime state is a separate overlay

At boot, the OS loads the embedded build truth sheet and registers only the drivers/features included in that image. Device initialization then updates a runtime inventory:

- not attempted;
- initializing;
- ready;
- unavailable;
- failed (with error);
- administratively disabled;
- absent/not configured.

For discoverable buses, runtime probes are limited to explicitly enabled discovery policies and safe address/probe methods. A device found on a bus may be reported as discovered, but must not be assigned an arbitrary driver based only on an address response.

Runtime state must never mutate the immutable build truth sheet. The OS can expose a combined view while retaining the two sources and their timestamps/hashes.

## 7. Build target is selected, not autodetected

The selected build target controls:
- SoC-specific compiler and ESP-IDF target settings;
- board pin maps and electrical configuration;
- included peripheral drivers and middleware;
- compiled features and service definitions;
- memory and DMA allocation policies;
- boot-time initialization policy.

Runtime hardware detection is useful for status, optional hot-plug devices and diagnostics. It is not the mechanism for choosing the board profile or changing the build target. A clone with different wiring requires its own board profile, even when it shares the same SoC profile.

## 8. Full hardware inventory scope

The schema should cover these categories even when a particular target has none:

- compute: SoC, CPU cores, clocks, accelerators, silicon revision;
- memory: internal SRAM, cache, flash, PSRAM, external RAM;
- pin/electrical: GPIO, pin mux, voltage domains, pull-ups, straps, power rails;
- buses: I²C, SPI, UART, I²S, parallel, RMT, TWAI/CAN, USB, Ethernet and other supported buses;
- display: controller, interface, resolution, orientation, timing, pixel format, reset, touch, backlight;
- input/control: buttons, encoders, switches, ADC controls, key matrices;
- indicators: discrete LEDs, addressable LEDs, RGB status devices, buzzers;
- radio/network: Wi-Fi, BLE, Bluetooth Classic, 802.15.4, external radio modules, antennas;
- audio: codecs, microphones, DAC/ADC, I²S direction, clocks and channels;
- sensors: exact part, address/chip-select, interrupts, data-ready and power;
- storage: SD/MMC, USB mass storage, SPI flash, external bridges/controllers and media;
- power: regulators, battery/charger, power domains, USB VBUS routing, measurement points;
- debug/service: native USB, USB-UART bridges, JTAG, UART headers, recovery paths;
- expansion: headers, mezzanines, carrier boards and optional daughtercards.

A category being present in the schema does not imply that a driver exists yet. The build report must distinguish schema support, validated target data, available implementation and actual build inclusion.

## 9. Linux and other OS source research

Upstream Linux, Espressif's downstream Linux port, NuttX, Zephyr and vendor SDKs are research sources for:
- SoC peripheral inventories and signal-routing constraints;
- board descriptions and device-tree bindings;
- known errata and workarounds;
- driver initialization, DMA and interrupt patterns;
- peripheral capability boundaries and examples.

These sources are evidence and design references, not automatically CGNIX implementations. Preserve original license/provenance and inspect source before adapting routines. A Linux driver does not become an ESP-IDF/FreeRTOS driver merely by copying it. Keep SoC-level facts separate from board-level implementation details.

## 10. Initial YD-ESP32-23 profile example

The supplied YD board source describes the onboard RGB LED using `RGB_BUILTIN 48` and `neopixelWrite()`, and the project's quirks register records that it does not behave like a simple digital GPIO LED. This must be represented as a board-variant feature with its upstream evidence and current verification status, not as a universal ESP32-S3 rule.

The existing quirks entry labels the RGB behavior as reported/tested in the upstream board project but not yet verified on the CGNIX firmware. Preserve that exact evidence boundary in the profile and truth sheet.

The YD-ESP32-23 board's two USB-C connectors, CH343P bridge, native USB interface, IN-OUT jumper, USB-OTG jumper and uncertain 5V-pin report are also board-level facts/quirks, not SoC facts.

## 11. Implementation order

1. Define versioned schemas and profile composition rules.
2. Add the ESP32-S3 SoC base profile from authoritative Espressif documentation.
3. Add YD-ESP32-23 board profile using the existing fact sheet, schematic and quirks register.
4. Add GMT020-02-8P module profile from its manufacturer datasheet.
5. Convert the current composed target to reference those profiles without losing existing settings.
6. Validate pin, bus, electrical, memory and build-feature conflicts.
7. Generate the immutable truth manifest and human-readable report.
8. Embed the manifest in the firmware and expose a read-only OS API/command.
9. Add runtime device-state overlay.
10. Only then expand dependent userland utilities against the stable hardware/capability API.

## 12. Non-goals

- No runtime board autodetection that silently selects or rewrites the build target.
- No assumption that all ESP32-S3 boards share the same wiring.
- No assumption that an upstream Linux/NuttX feature is already implemented in CGNIX.
- No false assertion that reported quirks have been verified on this physical unit.
- No duplication of board pin assignments across generic driver source files.


## 13. Expected-versus-found inventory and boot diagnostics

The runtime hardware inventory is an overlay against the immutable build truth sheet. It is also a primary source for the CGNIX boot diagnostic log (`dmesg`-style), not a second independent hardware database.

For every expected device or capability, report:

- **Expected:** declared physical presence, wiring/profile instance, selected driver, build inclusion and boot policy.
- **Found:** whether initialization or an explicitly permitted discovery operation observed the device.
- **Result:** `matched`, `missing`, `unexpected`, `not-built`, `not-probed`, `initialization-failed`, `incompatible`, or `ready`.
- **Evidence:** detection/initialization method, timestamp or boot sequence number, returned identifier where available, error/status code and relevant measured values.
- **Provenance:** target/profile identity and manifest hash against which the comparison was made.

Do not collapse these states:
- Expected and not built is not a missing device.
- Expected and built but not initialized is not proof of physical absence.
- A failed bus transaction is not proof that the peripheral is absent.
- A responding address is not proof of exact device identity unless the protocol provides a reliable identification mechanism.
- A device not listed in the target is unexpected, not automatically safe to initialize.

### Boot log event model

Use structured events with stable event identifiers and severity, then render them as readable log lines. A useful event includes:
- monotonic sequence/time since boot (wall-clock time may not yet be valid);
- subsystem and device instance;
- event code and severity;
- expected configuration reference;
- observed result;
- error/status code;
- concise human-readable message.

The boot log should record at least:
1. Firmware/build identity and hardware truth-sheet schema/hash.
2. Selected SoC, board and add-on profiles.
3. Memory and console initialization.
4. Driver registration and feature inclusion.
5. Expected-device initialization attempts and results.
6. Bus discovery only where explicitly enabled and safe.
7. Missing, unexpected, incompatible and failed-device findings.
8. Runtime service readiness and recovery-path status.

The log should remain useful without a display or network. The primary early log path must work over the selected recovery/console transport, and later be available through the local shell/API and persistent log storage where configured.

### Example (illustrative, not actual hardware output)

```text
[0000.000] cgnix: build target=yd-esp32-23 spec=sha256:...
[0000.004] hw: SoC ESP32-S3 profile=esp32s3
[0000.006] hw: board YD-ESP32-23 revision=2022-V1.3/V2356
[0000.010] hw: addon GMT020-02-8P expected=present driver=st7789 built=yes
[0000.014] mem: flash=16MiB psram=8MiB status=ready
[0000.021] usb: native USB Serial/JTAG console=ready
[0000.030] display: SPI2 GPIO12/11/10/9/14 init=success result=matched
[0000.033] gpio: onboard RGB GPIO48 expected=board-profile-reported
[0000.034] gpio: onboard RGB runtime=not-tested reason=no-driver-init
```

This example deliberately does not claim GPIO48 was detected or tested. The profile's evidence status remains visible.

### Log retention and interfaces

The same event stream should feed:
- early boot console output;
- bounded in-memory ring buffer;
- persistent log backend when storage is available and configured;
- local shell command/API;
- future local management UI.

Transport formatting may differ, but event identity and semantics must remain the same. Logging must be bounded and must not block time-critical driver paths. High-frequency events require rate limiting or counters so diagnostics do not become a resource or denial-of-service problem.


## 14. Canonical three-layer terminology

The hardware catalog has exactly three reusable hardware profile classes:

1. **SoC target/profile** — silicon capabilities, routing rules and hard limits.
2. **Board target/profile** — exact board/clone revision, component population, fixed wiring, connectors, jumpers, power topology and board quirks.
3. **Add-on profile** — attached modules, daughterboards and expansion hardware.

A **composed build target** selects one profile from each applicable class and binds their interfaces. It is a build selection/instance, not a fourth reusable hardware layer.

Board-integrated devices (for example, the YD-ESP32-23 RGB LED and CH343P USB-UART bridge) belong to the board profile. A separately attached display, sensor board, codec board or storage module belongs to the add-on catalog.


## 15. Bus instances are composed-target resources

A bus controller is declared once in the composed target, not repeated as independent configuration on every add-on. Each configured bus has a stable target-local identifier, bus type, SoC controller instance, enablement and the settings relevant to that bus type. Devices reference the bus identifier from their signal connections.

For the current display target, `spi2` resolves to SoC controller `SPI2`, enabled at 10 MHz and SPI mode 0, matching the existing display driver source. The profile resolver checks that the controller exists in the selected SoC profile and that device signal roles match the declared bus type.

Chip-select, data/command, reset, power and other device-specific signals remain in the add-on connection map. A bus controller declaration does not imply every device on it has been detected or initialized.

This first pass does not yet model complete physical bus nets, all possible shared-bus electrical constraints, chip-select polarity/timing for every device, or the full GPIO-matrix route table. Shared bus signal assignments and connector wiring remain an area for further refinement.


## 16. Board-owned pins versus add-on pin assignments

A board profile's pin reservations describe signals that are fixed or unavailable because of the board itself: onboard devices, boot circuitry, fixed USB routing, power-control circuitry, or documented board-level constraints.

A pin used by an optional external display, sensor or other add-on is **not** a permanent board reservation. Its ownership comes from the selected add-on instance's connection map in the composed target. This means:
- a display-enabled target claims the display's GPIO assignments;
- a headless target does not claim those pins merely because the board could accept the display;
- other add-ons may use those GPIOs in a different composed target, subject to SoC and board constraints;
- conflicts between two selected add-ons are detected from their combined assignments.

This distinction is reflected in the YD-ESP32-23 profile: its current GMT020-02-8P pin use is declared by the display add-on instance, while the board profile retains only board-integrated devices such as the GPIO48 RGB LED.


## 17. Physical memory population versus build enablement

The board profile records physical memory population when it is known from the exact module marking, schematic or other evidence. The composed target records the same expected physical capacity and interface type, then separately selects which memory support is enabled in the image.

For PSRAM:
- `present` describes physical hardware presence;
- `size_mb` and `type` describe the physical memory;
- `build_enable` controls whether the image enables PSRAM support;
- `mode` and `frequency_mhz` describe the selected controller configuration when enabled.

A board may physically contain PSRAM while a particular image deliberately does not use it. Such a build must not report the memory as physically absent. The resolver compares the target's physical expectation against the selected board profile, but does not claim that the memory was electrically detected or passed a runtime test.


## 18. ESP-IDF sdkconfig attestation and embedded read-only API

For a composed v2 target, the build sequence is:
1. Resolve and validate the selected SoC, board, add-ons, buses, memory and pin mappings.
2. Generate target-specific sdkconfig defaults and board headers.
3. Let ESP-IDF resolve Kconfig and produce the selected target's actual sdkconfig.
4. Compare that sdkconfig against the composed target. Any mismatch aborts before compilation.
5. Generate the attested manifest, human-readable report and `cgnix_hardware_truth.h`.
6. Compile the image with that header embedded and expose it via the read-only `cgnix_hw_profile` component API.

The attestor checks the ESP-IDF target, flash size/mode/frequency, PSRAM enable/mode/type/speed, configured console transport and display build/boot options. This is configuration attestation, not proof of a completed compiler/linker run or physical hardware initialization. The manifest therefore records requested driver inclusion, not an unsupported claim that sdkconfig proves the driver was linked.

The header exposes the manifest JSON, target ID, truth-sheet hash and deterministic build identity. It is included only when generated by the v2 attestation path. Legacy/direct ESP-IDF builds continue to compile with the API reporting that no attested embedded profile is available; switching to a legacy target also removes a stale v2 header.

### Hash semantics

The build identity hashes the composed target ID/hash, SoC/board/add-on profile hashes, resolver version, selected ESP-IDF target/version, resolved sdkconfig hash and source revision. It excludes workspace paths.

The truth-sheet SHA256 is computed over canonical UTF-8 JSON (sorted keys, compact separators) before adding the truth-sheet digest fields themselves. The manifest carries the hash-scope description. It intentionally excludes the final firmware artifact hash to avoid a self-referential image.

CI uses synthetic sdkconfig fixtures to exercise the attestation contract. A real ESP-IDF configure/build and a physical boot are still required before this pipeline is hardware-validated.


## 19. SoC GPIO routing and board voltage-domain constraints

A GPIO assignment has more meaning than a pin number. The selected connection records whether it is:
- a general GPIO input/output;
- a peripheral signal routed through the GPIO Matrix;
- a direct IO-MUX peripheral route requiring a documented signal-to-pin mapping.

For ESP32-S3, the SoC profile records 45 GPIOs (GPIO0–21 and GPIO26–48), a GPIO Matrix with 175 peripheral input signals and 184 peripheral output signals, plus a separate direct IO-MUX route category. The current display target uses GPIO Matrix for SPI2 SCLK/MOSI/CS and ordinary GPIO outputs for DC/RESET. The resolver does not accept direct IO-MUX assignments unless the exact signal and GPIO route appears in the SoC profile.

Some pins also have conditional memory/power relationships. The ESP32-S3 TRM identifies GPIO33–37 and GPIO47–48 as potentially powered by VDD_SPI or VDD3P3_CPU, with VDD_SPI selection affected by GPIO45 strapping and eFuse/register configuration. The resolver reports this as a caution for add-on pins and board-integrated devices; it does not infer the actual domain on a module.

The YD-ESP32-23 onboard RGB LED uses GPIO48 in the upstream board description. Its profile preserves that source's not-yet-verified status and adds the SoC-level voltage-domain caution. Before changing the LED circuit or driving voltage assumptions, inspect the module/board schematic and establish the actual supply configuration.

Source-derived routing detail and references are kept in `docs/research/esp32s3-gpio-routing.md`; board evidence remains in `CONTEXTS/QUIRKS/yd-esp32-23.md`.


## 20. Profile revisions and compatibility locks

The profile schema version and profile content revision are different:
- `profile_schema` / `schema_version` describes the structure and interpretation rules of the file format.
- `profile_revision` describes a particular published revision of a SoC, board or add-on profile.
- `target.revision` describes the composed target itself.
- `soc_profile_revision`, `board_profile_revision` and each add-on's `profile_revision` are explicit compatibility locks.

The resolver must reject a target when a selected profile's actual `profile_revision` does not match the target's requested revision. Updating a profile's hardware facts or semantics requires incrementing that profile revision and updating composed targets that intentionally adopt it. Hashes identify exact file bytes; revision numbers communicate the intended profile version to engineers and tooling.

The resolved manifest and generated build configuration carry both revision locks and content hashes. The build identity includes the composed target revision in addition to source/profile hashes.

## 21. Optional driver inclusion is independent of fitted hardware

A target can compile a driver for an optional device even when the physical add-on is absent or disconnected. This allows one image to support expansion hardware that may be attached later or only present on some installations.

Keep the policy axes separate:
- `present`: expected physical population;
- `connected`: connected to the board in this target configuration;
- `driver.build`: compile the driver into the image;
- `driver.boot_enable`: initialize automatically during startup.

A missing optional device may still have its driver compiled. Startup initialization requires the expected device to be present and connected; otherwise the resolver rejects boot enablement. Any reserved GPIO mapping for an absent/disconnected add-on remains an explicit target reservation and must be reported as such. It is not evidence that the peripheral was detected.
