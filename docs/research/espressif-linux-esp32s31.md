# Espressif Linux / ESP32-S31 source reconnaissance

**Record type:** upstream source research / future reuse candidate  
**Status:** preserved for future investigation; no code imported into CGNIX  
**Research snapshot:** 2026-12-03  
**Upstream repository:** https://github.com/espressif/linux  
**Observed default branch:** `integration/v6.18-esp32s31`

## Why this repository is in the CGNIX research archive

This repository is not being proposed as the kernel for the current CGNIX ESP32-S3 implementation. It is worth preserving because it is an upstream engineering source that may contain useful peripheral drivers, initialization routines, register handling, DMA patterns, interrupt handling, bus implementations, platform abstractions and examples.

A source tree can be valuable even when its kernel, build system or target platform is not suitable for direct adoption. CGNIX should be able to return to this research when a feature is needed rather than rediscovering the upstream work.

## What was established in the initial review

The repository is an Espressif downstream Linux kernel tree targeting ESP32-S31. Its current default branch is `integration/v6.18-esp32s31`.

The repository's Espressif documentation identifies that branch as a **developer preview** with limited chip support (ESP32-S31), irregular updates, possible breaking changes, no API/ABI guarantees and best-effort maintenance. It is presented for evaluation, prototyping and feedback, not as a production or long-term-support kernel.

Primary upstream references:

- Repository: https://github.com/espressif/linux
- Branch: https://github.com/espressif/linux/tree/integration/v6.18-esp32s31
- Espressif documentation directory: https://github.com/espressif/linux/tree/integration/v6.18-esp32s31/Documentation/espressif
- ESP32-S31 documentation entry point: https://github.com/espressif/linux/blob/integration/v6.18-esp32s31/Documentation/espressif/README.md

**Revision discipline:** the branch name above is the observed branch at the time of this snapshot, not an immutable source identifier. Before using any code, record the exact commit SHA and inspect the current file at that revision. This initial reconnaissance did not establish a pinned commit SHA for the source tree.

## Platform boundary

The reviewed kernel branch targets ESP32-S31, not the ESP32-S3 currently used by the first CGNIX hardware milestone. The two targets must not be treated as interchangeable.

The S31 platform is materially different and offers a future path for a Linux-capable CGNIX target. The initial research identified the following platform characteristics from Espressif material:

- dual high-performance 32-bit RISC-V cores, up to 320 MHz;
- a separate low-power RISC-V core;
- 512 KB on-chip SRAM and external PSRAM support;
- an MMU with Sv32 support;
- machine, supervisor and user privilege modes;
- Gigabit Ethernet MAC and USB 2.0 High-Speed OTG;
- Wi-Fi 6, BLE 5.4, Bluetooth Classic and IEEE 802.15.4 connectivity;
- I²S and additional audio/image-oriented peripheral capability.

These are S31 platform facts and must not be projected onto the ESP32-S3. Confirm exact specifications against the applicable datasheet, TRM and current ESP-IDF/Linux documentation before hardware design or implementation.

## Potentially reusable engineering

The following are **areas to inspect**, not claims that specific files or routines have already been audited or ported.

| Area | Potential value to CGNIX | Adaptation questions |
|---|---|---|
| GPIO and pin control | Pin configuration, muxing, interrupt setup, edge handling | Which register sequences are chip-specific? What belongs in board profiles? |
| I²C | Controller setup, transfers, timeout and bus-recovery behavior | Can the transaction logic be separated from Linux I²C framework calls? |
| SPI | Controller configuration, chip-select timing, transfer sequencing | Which parts are controller-specific versus generic bus policy? |
| UART | FIFO/DMA operation, flow control, buffering and error handling | Can the logic map to ESP-IDF UART drivers or a CGNIX transport backend? |
| I²S/audio | Clocking, DMA descriptors, sample movement and stream buffering | What is codec-specific, SoC-specific or generic stream handling? |
| USB | Host/device controller setup, endpoint handling and role management | Which pieces depend on Linux USB core and which reflect hardware behavior? |
| Ethernet/networking | MAC initialization, PHY interaction and link handling | Which PHY/MAC combinations are supported and what is reusable outside Linux? |
| DMA and interrupts | Descriptor lifecycle, interrupt sequencing and data movement | What are the alignment, memory-region and cache-coherency requirements? |
| Storage interfaces | SD/MMC or other block-device controller handling | Which layers are controller drivers versus Linux block/filesystem infrastructure? |
| Device description | Hardware description and configuration patterns | Can the concepts inform CGNIX board profiles without importing Linux device-tree assumptions? |
| Power and clock management | Peripheral clocks, reset sequencing and low-power transitions | What are the silicon-specific dependencies and safe sequencing constraints? |

The highest-value material may be the low-level hardware handling and the lessons embedded in the driver code, not the Linux-facing APIs around it.

## Other related Espressif source worth preserving

### meta-espressif

Repository: https://github.com/espressif/meta-espressif

This Yocto/OpenEmbedded layer is a related reference for constructing a small Linux image for Espressif targets. The initial review of its documentation described an ESP32-S31-oriented configuration using RV32 / ILP32 soft-float userspace, musl, an execute-in-place kernel, a read-only cramfs root filesystem in NOR flash, U-Boot/OpenSBI support and an `esp-tiny`-derived image.

This is useful as a reference for image composition, boot flow, minimal userspace and read-only root design. It is not a CGNIX build dependency or a commitment to use Yocto.

### esp-hosted

Repository: https://github.com/espressif/esp-hosted

This project is relevant to Linux-host/ESP co-processor arrangements and host connectivity over supported transports. The initial research noted ESP32-S3 use as a connectivity co-processor with SPI-based transport, with additional transport options on newer targets. Recheck the current supported host/target/transport matrix before relying on a particular combination.

This may be useful if CGNIX later needs to study a split architecture in which one processor provides connectivity or peripheral services to another system.

## How CGNIX should evaluate a candidate routine

For each candidate file or subsystem:

1. **Pin provenance.** Record repository URL, branch, exact commit SHA, file path, symbol/function and retrieval date.
2. **Read the license.** Check repository-level license, file SPDX identifier, copyright headers, imported headers and any generated/vendor code notices. Do not assume a repository-wide license automatically covers every file.
3. **Map dependencies.** Identify Linux kernel APIs, Kconfig symbols, device-tree bindings, architecture assumptions, register definitions, DMA APIs, locking primitives and helper libraries.
4. **Separate the layers.** Distinguish hardware register sequences and algorithms from Linux subsystem integration, policy and userspace interfaces.
5. **Check target compatibility.** Compare the source's SoC, peripheral instance, register map, clocks, pin mux, memory layout and silicon revision with the intended CGNIX target.
6. **Choose a reuse class.**
   - *Direct reuse:* license and dependencies permit it and the implementation fits the target.
   - *Adapt:* useful logic exists, but APIs, synchronization, memory or hardware assumptions need replacement.
   - *Reference only:* useful design or sequencing information, but code is unsuitable to copy.
   - *Do not use:* incompatible, unsafe, unlicensed or superseded.
7. **Preserve attribution and changes.** Keep upstream origin clear, retain required notices, and document local modifications.
8. **Validate on hardware.** Add tests for success, failure, timeout, concurrency, resource exhaustion and relevant electrical/peripheral edge cases. Record the exact board and firmware/SDK version tested.

Do not copy a whole Linux driver into the ESP-IDF firmware merely because it controls a similarly named peripheral. Linux drivers commonly depend on kernel frameworks and concurrency/lifetime rules that do not exist in FreeRTOS or a future CGNIX runtime.

## Relationship to CGNIX architecture

This research supports CGNIX's platform-independent architecture direction:

- keep the command/runtime/service semantics stable across hardware classes;
- implement hardware access behind platform and device interfaces;
- select capabilities according to the actual board and processor;
- keep Linux-specific implementations separate from ESP-IDF/FreeRTOS implementations;
- let the same capability be provided by different backends on different targets where practical.

It does **not** require CGNIX to become Linux-based, to use the S31, or to adopt the Espressif Linux kernel APIs.

## Open research tasks

- [ ] Pin and record the exact Espressif Linux commit SHA for a future source audit.
- [ ] Inspect the repository's license and file-level notices before selecting any code.
- [ ] Inventory driver directories and identify S31-specific peripheral drivers.
- [ ] Select one concrete candidate (for example I²S, SPI, I²C, UART, USB or DMA) and trace its call/dependency chain.
- [ ] Compare the candidate against the corresponding ESP-IDF implementation and ESP32-S3/S31 technical reference material.
- [ ] Add a separate source-level note for each audited subsystem, including exact paths, symbols, dependencies and reuse decision.
- [ ] Record any actual adaptation in CGNIX with upstream provenance and target test results.

## Evidence and limitations

This document preserves the findings from an initial repository/documentation review and identifies areas for future source mining. It is not a complete source audit. No individual Linux driver implementation has yet been approved for reuse, copied into CGNIX, adapted, compiled or tested on hardware. The S31 hardware feature list and the related meta-espressif/esp-hosted descriptions should be revalidated against their current upstream revisions before design decisions.
