# YD-ESP32-23 — ESP32-S3 development board

## Identification from the supplied hardware

- PCB silkscreen visible in the supplied photographs: `YD-ESP32-23`, `2022-V1.3`, `V2356`.
- Module shield marking in the photographs: `ESP32-S3-N16R8` (the exact lettering should be checked against a sharp close-up if later revisions differ).
- The supplied board-source README identifies the board as **YD-ESP32-S3 N16R8**.
- Board-source repository: https://github.com/rtek1000/YD-ESP32-23
- Board source archive supplied to this project: `YD-ESP32-23-main(5).zip`.
- Schematic supplied inside that archive: `YD-ESP32-S3-SCH-V1.4.pdf`.

## Board features stated by the supplied board-source README

- ESP32-S3.
- N16R8 variant designation.
- Two USB-C connectors: one connected through a CH343P USB-to-serial bridge; the other connects to the ESP32-S3 native USB interface.
- The source README describes RGB, IN-OUT, and USB-OTG solder jumpers as normally open on the referenced board version. Verify the actual board before changing them.
- The source README warns that at least one user reported the board's 5V pin behaving as another 3V3 pin. Treat this as a warning to verify the actual board electrically; do not assume the pin is 5 V.

## Project's current firmware configuration

The working CGNIX firmware archive records:
- ESP-IDF v6.1.1.
- Target: `esp32s3`.
- Flash: 16 MB, DIO, 80 MHz.
- PSRAM: Octal, 40 MHz.
- Native USB Serial/JTAG console.
- The board is operated as a local development/service device, not an internet-facing user service.

These are project configuration facts, not a substitute for checking the exact board revision's schematic and chip markings.

## GPIO allocation currently used by the tested display

| Signal | ESP32-S3 GPIO | Evidence |
|---|---:|---|
| LCD CS | 10 | Working project source |
| LCD DC | 9 | Working project source |
| LCD MOSI / SDA | 11 | Working project source |
| LCD SCLK / SCL | 12 | Working project source |
| LCD RESET | 14 | Working project source |
| LCD backlight | Hard-wired on this module/assembly | Working project README and observation |

Do not reuse these GPIOs without first checking the schematic and the display driver.

## Source material still to keep with this fact sheet

- Original board schematic: `YD-ESP32-S3-SCH-V1.4.pdf` from the supplied YD board source archive.
- Board source README and pinout images: https://github.com/rtek1000/YD-ESP32-23

The schematic PDF was inspected from the supplied archive while preparing this fact sheet. Add the original PDF to the repository's context source-document area when binary source-document import is available; do not replace it with this summary.
