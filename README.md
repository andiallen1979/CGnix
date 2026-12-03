# CGNIX

CGNIX is a portable embedded test, diagnostic, and service environment. It provides a consistent command and service interface across supported hardware, with platform-specific implementations selected according to available capabilities.

The initial development target is the ESP32-S3 using ESP-IDF. ESP-IDF supplies the target toolchain, FreeRTOS integration, networking stack, and vendor hardware components; those upstream sources are dependencies, not vendored copies in this repository.

## Current state

This repository is being initialized from the documented ESP32-S3 console baseline. The prior known-good local firmware included a USB Serial/JTAG REPL, display initialization, and the commands `uname`, `mem`, `ps`, `screen`, and `reboot`.

**Important:** the exact local source files for that tested firmware have not yet been imported. The initial source tree will be a clearly identified reconstruction, not represented as the byte-for-byte tested baseline. The display driver and verified `ps` / `screen` implementations will be integrated when their original source is available.

## Build target

- Initial target: ESP32-S3
- SDK: ESP-IDF v6.1.1 (pinned by the bootstrap workflow)
- RTOS: FreeRTOS as supplied by ESP-IDF
- Console transport: USB Serial/JTAG
- Build system: ESP-IDF CMake + Ninja

## Initial build

The initial bootstrap/build scripts are being added. Until then, use an ESP-IDF v6.1.1 environment:

```sh
idf.py set-target esp32s3
idf.py build
```

On the maintainer's Gentoo system, the `idf` wrapper may be used in place of `idf.py`.

## Design rules

- Keep the command/runtime semantics consistent across transports.
- Keep hardware-specific code behind platform interfaces.
- Select features according to target capabilities and resource budgets.
- Do not start a service before its hard-disable policy has been loaded and enforced.
- Preserve upstream source provenance, version pins, patches, and license obligations.
- Keep the first known-good firmware baseline recoverable; do not silently replace it with unverified code.

## Repository status

This is the initial repository scaffold. Components are added incrementally and must be built and tested before being described as working.
