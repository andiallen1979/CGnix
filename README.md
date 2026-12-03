# CGNIX — ESP32-S3 development firmware

This is the first CGNIX runtime milestone: ESP-IDF / FreeRTOS startup, a USB Serial/JTAG command console, and the existing ST7789 display initialized to black instead of running the TFT color-cycle test.

## Existing display wiring (preserved)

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

The ST7789 settings retained from the working smoke test are SPI2, 10 MHz, RGB565, RGB element order, color inversion enabled, 240x320 geometry, and 40-line DMA stripes. The display is cleared to black during startup. Since BL is hard-wired, firmware can blank the pixels but cannot physically switch off the backlight.

## Console

The command REPL uses the ESP32-S3 USB Serial/JTAG peripheral. The configured prompt is `cgnix> `.

Initial commands:

- `help` — list commands
- `uname` — show CGNIX/platform information
- `mem` — report heap, internal RAM, DMA RAM and PSRAM
- `ps` — report FreeRTOS task count and current task
- `screen [black|on|off]` — clear the screen or enable/disable panel output
- `reboot` — restart the board

`screen off` disables panel output; it cannot turn off the hard-wired backlight. `screen black` restores the black idle screen.

## Build

Use the ESP-IDF environment and the `idf` wrapper if that is your local workflow:

```sh
idf set-target esp32s3
idf reconfigure
idf build
```

Flash and monitor using the serial device exposed by the board, for example:

```sh
idf -p /dev/ttyACM0 flash monitor
```

The project uses standard ESP-IDF CMake components and does not depend on Gentoo-specific tooling. The generated local `sdkconfig` is intentionally ignored by Git; `sdkconfig.defaults` records the target, flash and PSRAM defaults.

## Scope and validation

The source preserves the supplied project configuration and existing tested display pin assignments. The supplied archive includes generated build output, but the repository import itself has not yet been independently rebuilt in this environment. Compile validation should be performed with ESP-IDF 6.1.1 before changing the known-good baseline.
