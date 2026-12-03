# CGNIX research archive

This directory preserves upstream research that may become useful as CGNIX grows. Research notes are not implementation commitments and do not imply that a referenced OS, kernel or subsystem is a CGNIX dependency.

## Research records

- [ESP32-S3 I²S and NuttX examples](esp32s3-i2s-nuttx.md) — I²S TX/RX, codec, character-device and loopback examples.
- [Espressif Linux / ESP32-S31 source reconnaissance](espressif-linux-esp32s31.md) — downstream Linux kernel research, potential reusable engineering areas, platform boundaries and a process for evaluating source before adaptation.

## Preservation rules

1. Preserve upstream repository URLs, exact branch/tag/commit identifiers and the date checked whenever known.
2. Separate upstream-documented facts, observed source behavior, engineering interpretation and unverified hypotheses.
3. Record useful source paths and symbols when inspected; link to the original source rather than copying large upstream code blocks into CGNIX.
4. Before copying or adapting code, verify the repository license, file-level notices, dependencies, provenance and compatibility with CGNIX's licensing and distribution model.
5. Record adaptation and validation separately. A research note is not evidence that CGNIX implements or supports the feature.
6. Keep platform-specific assumptions explicit. Reference-board pin maps, kernel APIs and peripheral capabilities must not silently become CGNIX requirements.
7. Update notes as upstream branches change; preserve the old revision and the reason for any changed conclusion.

The purpose is to retain useful engineering knowledge so future CGNIX work can find and evaluate it without having to rediscover the research.
