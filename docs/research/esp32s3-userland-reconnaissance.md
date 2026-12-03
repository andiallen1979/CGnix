# ESP32-S3 userland and capability reconnaissance

Status: source/documentation reconnaissance. No NuttX code has been imported and no new firmware has been built or flashed as part of this audit.

## CGNIX source baseline inspected

The supplied `CGNIX-working.tar.gz`, `CGNIX-working-freertos-console.tar.gz`, and `CGNIX-working-console-fix1.tar.gz` archives were inspected and compared.

The latter two contain the same basic ESP-IDF project and existing ST7789 component. The `console-fix1` snapshot changes console startup in `main/main.c`: it removes a separate `esp_console_init()` call and registers commands after creating the USB Serial/JTAG REPL. Preserve this working snapshot as the starting point unless a target build demonstrates a reason to change it.

Current supplied implementation:
- ESP-IDF / FreeRTOS application startup in `app_main()`.
- ESP-IDF USB Serial/JTAG REPL with prompt `cgnix> `.
- Commands: `help`, `uname`, `mem`, `ps`, `screen`, `reboot`.
- `mem` reports free heap, minimum free heap, internal 8-bit memory, DMA-capable memory and PSRAM.
- Existing ST7789 component initializes the YD-ESP32-23's GMT020-02 display on SPI2, 240x320 RGB565, 10 MHz, RGB order, inversion enabled and 40-line DMA stripes.
- The display API currently supports initialization, clear-to-black and panel output enable/disable. It does not yet expose pixel/region drawing, fonts, terminal cells or text rendering.
- Display initialization failure is logged and does not intentionally prevent the USB REPL from starting.
- No filesystem, generic device registry, generic display service, general-purpose shell, applet framework, service manager or LCD terminal is present in this supplied firmware.

The archive README records that the source has not been independently built in the assistant environment. Do not describe this audit as a successful build or flash.

## NuttX ESP32-S3 findings

Primary platform reference:
https://nuttx.apache.org/docs/latest/platforms/xtensa/esp32s3/boards/esp32s3-devkit/index.html

Relevant documented examples/capabilities include:
- `nsh`: a working NuttShell configuration on ESP32-S3.
- `romfs`: embeds a read-only ROMFS containing `/etc/init.d/rc.sysinit` and `/etc/init.d/rcS`, run in order before the shell prompt.
- `adc`: ADC character device and command example.
- `gpio`: GPIO character devices and read/write/interrupt examples.
- `i2c`: I²C bus scanning and slave-mode example.
- `i2schar`: I²S character-device testing for TX/RX.
- `audio` and `nxlooper`: audio streaming and I²S loopback examples.
- `rtc`: RTC alarm driver/application example.
- `wifi` / `sta_softap`: network configuration and diagnostic tools.
- `sdmmc_spi`: SD-card storage configuration.
- `kernel_n8r2`, `kernel_oct`, `knsh`: examples of different memory/build modes, including protected-mode process isolation on ESP32-S3.

NSH architecture reference:
https://nuttx.apache.org/docs/latest/applications/nsh/customizing.html

The NSH library supports initialization and optional startup scripts; the documented flow calls initialization, optionally starts remote console support, then starts a local console. ROMFS startup scripts separate early system setup from application/service startup. This is a useful design reference for CGNIX's future `cgnix-init` and command environment.

## What can be reused, adapted, or only referenced

### Strong reuse candidates after source-level review
- Portable command-line utilities or algorithms from NuttX apps that do not depend heavily on NuttX syscalls.
- Protocol parsers, codecs and data-format handling.
- Device-independent test logic.
- Small algorithms for peripheral diagnostics.

### Adaptation candidates
- NuttX driver logic for ESP32-S3 peripherals, after comparing with ESP-IDF's driver/HAL and the actual YD-ESP32-23 pin and board wiring.
- Command behavior and argument conventions for GPIO, I²C, ADC, I²S, RTC, storage and network diagnostics.
- Startup sequencing concepts from NSH/ROMFS scripts.
- Device registration and VFS abstractions, translated to CGNIX's chosen runtime rather than imported wholesale.

### Reference-only until a compatibility layer exists
- NSH itself and commands that depend on NuttX's VFS, device nodes, task model or system calls.
- NuttX kernel/process facilities, protected-mode configuration, `fork()`, and process address-space management.
- Board configurations and pin assignments for Espressif DevKit boards. They are not automatically correct for YD-ESP32-23.

NuttX is a separate OS with its own kernel and driver model. Its shell and most OS-integrated commands are not drop-in components for an ESP-IDF/FreeRTOS application. CGNIX can still reuse suitable code and learn from its integration patterns without adopting the NuttX kernel.

## Important memory/build caveat

The NuttX ESP32-S3 documentation describes multiple build modes. Its `kernel_oct` example uses an 8 MB PSRAM page pool and provides process address environments; `fork()` is only available in that kernel build mode. The example also describes a particular octal-flash/PSRAM module configuration. Do not assume those settings map directly to the YD-ESP32-23 N16R8 module. Verify flash bus mode, PSRAM mode, memory map, linker regions and board configuration before treating any NuttX memory figure or protection feature as transferable.

The NuttX documentation's ESP32-S3 LCD status does not provide the ST7789 terminal we need. CGNIX's existing ST7789 driver is therefore a useful asset to retain and extend.

## Practical path to a visible CGNIX proof of concept

The shortest route to a useful display-and-tools milestone is not to import NSH wholesale. It is to build a modest CGNIX userland on the existing FreeRTOS base:

1. Introduce a CGNIX command registry and output/input interface. Keep the USB Serial/JTAG REPL usable during the transition.
2. Add a bounded log/console ring buffer.
3. Extend the current display component behind a generic display API with region/pixel drawing and a small built-in bitmap font.
4. Add a text-terminal renderer that subscribes to console output, wraps lines and scrolls a bounded history on the ST7789.
5. Add a small initial applet set backed by real existing APIs: `help`, `uname`, `mem`, `ps`, `uptime`, `log`, `screen`, `reboot`.
6. Add filesystem and peripheral applets only as their corresponding CGNIX services/drivers become real.
7. Move ordered startup into `cgnix-init` after the console/logging and device abstractions exist.

This gives a visible POC: boot messages and command output appear on the LCD while the USB terminal remains interactive. It is deliberately smaller than a Linux shell, but it is a real embedded command environment rather than a mock command list.

## Next source-level NuttX audit

Before importing code, inspect the exact NuttX ESP32-S3 board configurations and the corresponding source for:
- NSH command registration and selected apps;
- ROMFS/NSH startup templates;
- ESP32-S3 I²S and audio character-device driver;
- I²C, SPI, GPIO, ADC and RTC drivers;
- PSRAM/memory configuration and protected-mode support;
- storage/VFS configuration.

For each candidate record exact source path, upstream revision, license/copyright, dependencies, hardware assumptions, estimated footprint and proposed CGNIX adaptation. Keep this inventory separate from claims of tested CGNIX functionality.
