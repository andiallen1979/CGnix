# ESP32-S3 GPIO routing and power-domain notes

**Sources:** Espressif ESP32-S3 Series Datasheet v2.2 (2026-03-05) and ESP32-S3 Technical Reference Manual v1.8 (2026-03-04). This note records SoC-level behavior only. It does not replace the YD-ESP32-23 schematic or module pinout.

## GPIO population

The ESP32-S3 has 45 physical GPIOs:
- GPIO0–GPIO21
- GPIO26–GPIO48

GPIO22–GPIO25 are not part of the bonded GPIO range.

The datasheet identifies four strapping GPIOs: GPIO0, GPIO3, GPIO45 and GPIO46. The board and module still determine whether any physical connection loads these signals during reset.

Sources:
- ESP32-S3 Datasheet v2.2, pp. 4, 20–27: https://documentation.espressif.com/esp32_s3_datasheet_en.pdf
- ESP-IDF v6.1.1 GPIO guide: https://docs.espressif.com/projects/esp-idf/en/v6.1.1/esp32s3/api-reference/peripherals/gpio.html

## GPIO Matrix versus direct IO MUX

The SoC provides two related routing mechanisms.

### GPIO Matrix

The ESP32-S3 TRM describes:
- 175 peripheral input signals that can be sourced from GPIO inputs;
- 184 peripheral output signals that can be routed to GPIO outputs;
- a configurable matrix between compatible peripheral signals and GPIOs.

This is the flexible route used when a peripheral signal is assigned to a GPIO through the GPIO matrix. It does not make an electrically reserved, unbonded, memory-owned, voltage-incompatible or board-occupied pin available.

### Direct IO MUX

Some signals can bypass the GPIO matrix and connect directly through IO MUX. Espressif identifies direct routes for selected high-speed signals, including some UART, JTAG and SPI signals. Direct routing can be beneficial for signal performance, but it is pin-specific.

A GPIO number being valid does not prove it supports a requested direct peripheral route. The signal-to-pin mapping must come from the exact datasheet IO MUX tables or TRM before a direct route can be accepted.

Sources:
- ESP32-S3 TRM v1.8, Chapter 6, §§6.1–6.5, pp. 472–477: https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf
- ESP32-S3 TRM v1.8, §6.11, pp. 482 onward: same document
- ESP32-S3 Datasheet v2.2, §§2.3.1–2.3.5 and Table 2-9: same datasheet

## Memory-related pins and voltage domains

The ESP32-S3 datasheet notes that GPIOs are allocated to in-package flash/PSRAM:
- six GPIOs for either in-package flash or PSRAM;
- seven GPIOs when both flash and PSRAM are integrated in-package.

The TRM identifies GPIO33–GPIO37 and GPIO47–GPIO48 as pins that may be powered by either VDD_SPI or VDD3P3_CPU. VDD_SPI selection is influenced by strapping GPIO45 and may also be configured by eFuse/register settings.

Do not infer the actual supply domain solely from the SoC profile. The module package, board power configuration, strapping/eFuse values and schematic determine the actual case.

Sources:
- ESP32-S3 Datasheet v2.2, §1 and pin/power sections: https://documentation.espressif.com/esp32_s3_datasheet_en.pdf
- ESP32-S3 TRM v1.8, Chapter 6, §6.10, p. 482: https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf

## CGNIX validator policy

The initial SoC profile now records:
- the bonded GPIO ranges;
- strapping/default-function caution sets;
- memory-related pin caution sets;
- the GPIO Matrix's existence and input/output signal counts;
- VDD_SPI/CPU-domain-related GPIOs.

The composed target must state its routing choice for peripheral GPIO signals:
- `gpio-matrix` — accepted only when the SoC profile declares the matrix;
- `direct-io-mux` — accepted only when the exact selected SoC profile includes the direct signal-to-pin route;
- simple GPIO controls — explicitly described as `gpio-input`, `gpio-output` or `gpio-bidirectional`.

The direct IO MUX route table is not yet complete, so the resolver does not invent or assume direct routes. GPIO-matrix routing still needs peripheral-specific signal compatibility and board electrical checks before the validator can be considered complete.

For YD-ESP32-23, GPIO48 is part of the onboard RGB LED report. It is included in the conditional VDD_SPI/CPU-domain warning group. The warning preserves the question for board/module verification; it does not claim that GPIO48 is incorrectly powered or unusable on the actual YD unit.
