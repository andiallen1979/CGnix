# Hardware description models — research notes for CGNIX

**Purpose:** extract useful architectural ideas from existing embedded and OS projects. This is design research, not a claim that CGNIX implements those systems or their formats.

## What matters across the sources

The recurring useful separation is:
- describe silicon capability separately from a physical board;
- describe devices and their required resources separately from driver implementation;
- bind add-on hardware to physical connectors/signals explicitly;
- validate descriptions before generating build configuration;
- expose generated hardware facts through a common interface to drivers and higher layers;
- keep board bring-up and low-level initialization separate from application/userland behavior.

CGNIX should preserve these properties while using its own profile format and API.

## Linux Device Tree

The Devicetree specification's device bindings describe what properties a device requires and use compatible identities to match a device node to its binding. Standard resource properties such as registers and interrupts are examples of information drivers need.

CGNIX should preserve two concepts:
1. A **device binding** describes a hardware kind and the information an implementation needs.
2. A **target instance** binds that device to actual resources on a particular board.

This is useful for GPIOs, buses, interrupts, clocks, resets, power domains and connector nets. Runtime discovery remains separate from target selection.

Sources:
- Devicetree Specification, Device Bindings: https://devicetree-specification.readthedocs.io/en/latest/chapter4-device-bindings.html
- Linux example binding schema: https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/example-schema.yaml

## Zephyr Devicetree and shields

Zephyr uses Devicetree to describe hardware available on boards and shields and their initial configuration. Its build process validates bindings and generates C headers consumed through a common API.

The shield concept is especially relevant: an add-on/daughterboard is described separately, then connected to a base board through physical connector and electrical-signal mappings.

CGNIX should adopt the meaning:
- base board describes connector pin mapping and available electrical interfaces;
- add-on describes connector requirements and device functions;
- composed target maps add-on signals to board nets and SoC resources;
- generator produces a stable hardware API/manifest.

We need not require Zephyr DTS syntax or tooling.

Sources:
- Zephyr Devicetree scope and purpose: https://docs.zephyrproject.org/latest/build/dts/intro-scope-purpose.html
- Zephyr shields: https://docs.zephyrproject.org/latest/hardware/porting/shields.html
- Zephyr bindings syntax: https://docs.zephyrproject.org/latest/build/dts/bindings-syntax.html

## Apache NuttX board and architecture split

NuttX distinguishes processor architecture files, chip/SoC-specific support and board-specific configuration. Board support adds board properties such as LEDs and external peripherals, while architecture/SoC support supplies chip-specific interrupt, GPIO and internal peripheral logic.

NuttX also keeps board bring-up and driver initialization out of application-callable logic. This supports a CGNIX boundary:
- SoC layer owns silicon-level peripheral access and restrictions;
- board layer owns fixed wiring and early board initialization;
- add-on/device layer describes external hardware;
- userland calls stable OS services and does not own board bring-up.

Sources:
- NuttX Boards Support: https://nuttx.apache.org/docs/latest/components/boards.html
- NuttX Architecture-Specific Code: https://nuttx.apache.org/docs/latest/os/arch/index.html
- NuttX Configuring: https://nuttx.apache.org/docs/latest/quickstart/configuring.html

## ESP-IDF configuration

ESP-IDF uses Kconfig options distributed across the framework and components. Selected values are consolidated into sdkconfig and made available to CMake and C code through generated configuration files. Component Kconfig declares subsystem options and dependencies.

CGNIX should use ESP-IDF configuration for actual framework/component selection, while the CGNIX hardware profile remains the higher-level source of hardware intent. The resolver should generate relevant configuration inputs and inspect resolved configuration for contradictions.

Sources:
- ESP-IDF v6.1.1 Project Configuration: https://docs.espressif.com/projects/esp-idf/en/v6.1.1/esp32s3/api-guides/kconfig/index.html
- ESP-IDF Build System: https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-guides/build-system.html
- ESP-IDF Component Configuration Guide: https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-guides/kconfig/component-configuration-guide.html

## CGNIX design decisions

Keep hierarchical composition, device bindings, connector-level mapping, generated runtime hardware representation, separate build/runtime state, and explicit evidence maturity.

Do not import blindly:
- Linux Device Tree does not promise Linux driver semantics in CGNIX.
- Zephyr DTS and NuttX board configuration should not be copied wholesale.
- ESP-IDF Kconfig does not prove that a physical board contains a device.
- Runtime detection must not silently select a board profile.
- Generic drivers must not contain board-specific GPIO assumptions.

The source projects establish that these separations and generated configuration patterns are practical. The three CGNIX layers, immutable truth sheet, expected-versus-found comparison and runtime inventory are CGNIX design decisions built from those ideas.


## Additional future-platform reference: Espressif Linux / ESP32-S31

The ESP32-S31 deserves its own research-only SoC profile because its dual HP cores, LP core, Sv32 MMU, separate SRAM domains and expanded peripheral set are materially different from the ESP32-S3. The vendor's current Linux support is a developer preview and must not be treated as production support or as a Linux port for ESP32-S3.

CGNIX records the platform as a future possibility while keeping it out of the supported build target list. See `targets/soc/esp32s31.json` and `docs/research/esp32s31-platform-profile.md`.
