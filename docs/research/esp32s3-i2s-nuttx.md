# ESP32-S3 I²S reconnaissance

Status: research note. No I²S hardware has been wired or tested on the CGNIX YD-ESP32-23 board as part of this work.

## Why this matters to CGNIX

The ESP32-S3 exposes two I²S peripherals. NuttX's ESP32-S3 board documentation demonstrates several distinct ways to use them:

- a generic I²S audio driver with TX and RX;
- a codec-specific audio driver (the documented example uses the CS4344);
- a character-device interface for direct peripheral access;
- an RX-to-TX loopback application using both I²S peripherals.

This is useful beyond conventional audio playback. It gives CGNIX a concrete reference for a future streaming data path built around deterministic sample clocks, DMA-backed buffers and bounded producer/consumer queues. Any use for data modulation/demodulation, signal generation or capture would be a separate CGNIX application/protocol layer; the NuttX examples establish peripheral access and streaming patterns, not those higher-level protocols.

## NuttX examples and documented behavior

Primary sources:

- NuttX ESP32-S3 board documentation: https://nuttx.apache.org/docs/latest/platforms/xtensa/esp32s3/boards/esp32s3-devkit/index.html
- Current NuttX ESP32-S3 board documentation source: https://github.com/apache/nuttx/blob/master/Documentation/platforms/xtensa/esp32s3/boards/esp32s3-devkit/index.rst
- NuttX board bring-up source: https://apache.googlesource.com/nuttx/%2B/98f5d6adc55966a56609c9c7c9ee58d330acb0fe/boards/xtensa/esp32s3/esp32s3-devkit/src/esp32s3_bringup.c

### Generic audio / codec example

The documented `audio` configuration uses I²S0 with an external CS4344 DAC/codec. The example streams a PCM WAV file over HTTP and plays it through the codec. The documentation describes 16- or 24-bit samples at 16–48 kHz.

Its example DevKitC wiring is:
- GPIO5: MCLK
- GPIO16: BCLK/SCLK
- GPIO7: LRCK/WS
- GPIO6: serial data out from ESP32-S3 to codec SDIN

These are **NuttX ESP32-S3 DevKit example pins only**. They are not a pin assignment for the YD-ESP32-23 and must not be copied into its board definition without checking the actual board schematic, occupied pins and electrical design.

### Two-peripheral loopback

The documented `nxlooper` configuration uses I²S1 as an RX peripheral in slave mode and I²S0 as a TX peripheral in master mode. The example captures an I²S stream and forwards it to the transmitter. The documented default is two channels, 16 bits/sample and 48 kHz; it also demonstrates changing the sample rate.

This is a particularly useful reference for studying independent RX/TX operation, buffer handoff and stream continuity. It is not proof that every possible simultaneous TX/RX combination on one I²S peripheral is supported.

### Direct character-device access

The documented `i2schar` configuration exposes I²S0 and I²S1 through character devices and includes a test application. The example uses these DevKit pin assignments:

I²S0:
- GPIO0 MCLK
- GPIO4 BCLK
- GPIO5 WS
- GPIO18 DOUT
- GPIO19 DIN

I²S1:
- GPIO22 BCLK
- GPIO23 WS
- GPIO25 DOUT
- GPIO26 DIN

Again, these are reference-board examples, not CGNIX board wiring.

The NuttX documentation distinguishes the generic audio path from the raw character-device path: audio drivers can change sample width and rate dynamically, while the character-device configuration described there selects those parameters at build time. It also warns that some upper driver implementations may not support TX and RX configured simultaneously on the same peripheral.

## What to inspect in source before borrowing

1. I²S lower-half driver: clock configuration, DMA descriptors, buffer ownership, interrupt/task handoff, error and underrun/overrun handling.
2. Generic audio upper-half: stream format negotiation, sample-width conversion, buffering and runtime reconfiguration.
3. Character-device driver and `i2schar` test: minimal direct access and expected read/write semantics.
4. `nxlooper`: RX-to-TX pipeline, buffer lifecycle and latency behavior.
5. Board bring-up: how TX/RX capabilities and devices are registered and how Kconfig controls which paths are initialized.
6. ESP32-S3 TRM and ESP-IDF I²S driver documentation: validate hardware-specific behavior against the exact silicon and SDK used by CGNIX.

## CGNIX design implications

- Define a generic audio/streaming device API, with I²S as one backend rather than making the OS audio API synonymous with I²S.
- Separate sample-clock timing from wall-clock/RTC time.
- Keep capture and playback queues bounded; expose overruns, underruns, dropped frames and clock configuration as diagnostics.
- Use DMA-capable internal memory for descriptors and buffers where required by the ESP-IDF driver. PSRAM may hold larger staging or application buffers only where the driver and transfer path permit it.
- Make TX, RX, full-duplex, sample formats and supported rates explicit driver capabilities.
- Keep codec control (often I²C) separate from the I²S data transport.
- Make all pin routing board-profile data. Do not copy NuttX DevKitC pin maps into CGNIX.
- Build and measure each selected mode on the actual target before declaring it supported.

## Evidence boundary

The NuttX documentation proves that the documented ESP32-S3 NuttX configurations exist and describes their example setup. It does not prove that the same pin mapping, driver API, codec support or performance is available in CGNIX's ESP-IDF/FreeRTOS build. Those require separate implementation and target validation.
