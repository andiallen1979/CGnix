# ESP32-S31 — future CGNIX platform research profile

**Status:** research only. This is not a supported CGNIX build target and does not authorize changing the current ESP32-S3 firmware target.

## Why retain this profile

The ESP32-S31 is a substantially different class of target from the current ESP32-S3. It is relevant to CGNIX's longer-term portability because it combines a high-performance application subsystem, a low-power subsystem, an MMU and a much broader peripheral set. It should be represented now so the architecture does not accidentally assume that every target is a single-core, no-MMU microcontroller.

## Manufacturer-published characteristics

The preliminary ESP32-S31 datasheet describes:
- two 32-bit RISC-V high-performance cores up to 320 MHz;
- a separate 32-bit RISC-V low-power core up to 40 MHz;
- Sv32 address translation;
- 512 KB high-performance SRAM and 32 KB low-power SRAM;
- in-package 8-bit DDR PSRAM interface;
- 60 programmable GPIOs;
- integrated Wi-Fi 6, Bluetooth 5.4 LE, Bluetooth Classic and IEEE 802.15.4;
- USB 2.0 High-Speed OTG, USB Serial/JTAG, Gigabit Ethernet MAC and rich multimedia/peripheral support.

The current datasheet is pre-release v0.6. Values and features must be checked against the production datasheet and exact module/board documentation before they are used as build constraints.

Sources:
- ESP32-S31 preliminary datasheet: https://documentation.espressif.com/esp32-s31_datasheet_en.pdf
- Espressif product page: https://www.espressif.com/en/products/socs/esp32-s31
- Espressif documentation portal: https://esp32-s31.espressif.com/en/docs

## Linux support boundary

Espressif publishes a downstream Linux kernel repository for ESP32-S31. The branch examined during CGNIX research was `integration/v6.18-esp32s31`. Its documentation identifies the port as a developer preview with limited chip scope, irregular updates, breaking changes, no API/ABI guarantees and no production/long-term-support promise.

This is useful evidence that Espressif is developing a Linux-capable software stack for this SoC. It is not evidence that Linux is production-ready on every ESP32-S31 board, nor that the ESP32-S3 can run this kernel.

Sources:
- Espressif Linux: https://github.com/espressif/linux
- Espressif Linux documentation in that repository: `Documentation/espressif/README.md`
- Espressif meta layer: https://github.com/espressif/meta-espressif

## CGNIX architectural implications

The SoC profile must preserve distinctions that do not exist in the current S3 target:
- HP and LP execution domains and their scheduling/ownership rules;
- MMU and virtual-address capability;
- separate SRAM domains and memory-access constraints;
- PSRAM and flash topology;
- high-speed USB and Gigabit Ethernet MAC, including external PHY/board requirements;
- larger GPIO and peripheral inventory;
- image/audio acceleration and 2D DMA;
- multi-protocol radio support.

CGNIX should not assume that an MMU means the board has enough RAM for a desktop-style environment. It also should not assume the Linux port's userland, drivers or ABI are available in a non-Linux CGNIX runtime. The SoC's capabilities can support multiple OS execution profiles over time.

## Status boundary

- Profile data: preliminary and research-only.
- Board target: none selected.
- CGNIX toolchain target: not established.
- CGNIX drivers: not established.
- Build/boot test: not performed.

The ESP32-S31 profile must remain excluded from the current generator's supported target list until a complete toolchain, board profile, memory/pin constraints and tested platform implementation exist.
