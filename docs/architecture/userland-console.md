# Userland, console, and startup architecture

Status: architecture baseline; implementation is incremental and not yet claimed complete.

This document defines the first userland layer to grow from the working ESP-IDF console and ST7789 smoke-test firmware. It does not replace the existing known-good hardware implementation.

## Goals

- Give CGNIX a useful command environment rather than leaving it as an ESP-IDF demonstration REPL.
- Use a BusyBox-like multicall toolbox model: one command runtime, a registry of small applets, shared parsing and common helpers.
- Keep command semantics independent of the physical console transport.
- Make display output optional and driver-independent.
- Provide a real startup/service lifecycle instead of accumulating initialization in `app_main()`.
- Keep memory use bounded and make optional features selectable per hardware profile.

## BusyBox as a model, not an assumed binary port

BusyBox is a Linux userland built around Linux system interfaces. CGNIX runs on ESP-IDF/FreeRTOS and does not provide the Linux syscall and process model that a direct BusyBox build expects.

The initial direction is therefore a **BusyBox-style CGNIX multicall toolbox**, with an applet registry and reusable support library. Applets should be small, independently selectable at build time, and share common implementations for argument parsing, output, errors, paths, device access and service queries.

Do not copy BusyBox code into CGNIX without checking the exact source file, license, dependencies and suitability. BusyBox is GPL-2.0-only; CGNIX's own code and any imported applet must retain clear licensing boundaries. Bash is a separate, later shell decision (GPL-3.0-or-later); do not assume it can be combined with BusyBox-derived code into one derivative work. A small recovery shell may be useful, but it is not a substitute for the intended Bash-capable userland.

## Layering

The intended path is:

1. **Applet layer** — commands such as `help`, `uname`, `free`, `ps`, `dmesg`, `ls`, `cat`, `grep`, `service`, `log`, and hardware tools.
2. **Shell / command interpreter** — parses command lines and invokes applets. Shell choice and feature set are separate from applet implementations.
3. **TTY and console manager** — owns input editing, line discipline, command history, output routing, terminal dimensions and bounded scrollback.
4. **Console transports and renderers** — USB Serial/JTAG initially; later UART, network sessions and a text renderer on any detected display.
5. **Core services and device interfaces** — applets use stable CGNIX APIs, not ESP-IDF driver handles or board-specific GPIO numbers.

ESP-IDF's console component can remain useful during development and as an initial USB command-line transport. It must not become the permanent definition of the CGNIX shell, TTY model or userland API.

## One console, multiple endpoints

Commands and services write to a common console/output API. The console manager fans output out to attached endpoints according to policy.

Initial endpoint:
- Native USB Serial/JTAG terminal.

Optional endpoint:
- LCD text terminal, attached only when a compatible display is detected and a text renderer is available.

Future endpoints:
- UART terminals, authenticated local network sessions, and other transports.

Input capability is independent of output capability. A display-only panel can show logs and status without being treated as a keyboard. A USB terminal remains usable when a display or wireless interface is absent.

The LCD terminal must not own system logging or shell state. It is a renderer/endpoint attached to the common console stream.

## Generic display capability

The console must not include or call the ST7789 driver directly. It consumes a generic display service.

A display driver registers capabilities and geometry (for example width, height, pixel format, rotation support, and supported drawing operations). The generic display service selects a compatible driver instance and exposes drawing operations to clients.

The existing ST7789 implementation is the first platform driver and must be preserved as the initial implementation. Its present wiring and panel configuration are board-specific facts, not global CGNIX assumptions.

Build-time driver selection and runtime device discovery are complementary:
- The build determines which driver implementations are present in the image.
- Board descriptions and safe bus/device discovery determine which devices may exist.
- A driver is initialized only when the hardware is declared or safely identified.
- Unknown devices must not be probed with arbitrary electrical transactions.
- No display is a normal supported configuration; the OS and USB console continue without one.

The same pattern should later apply to audio, storage, serial, network, buses, timers and RTCs.

## LCD terminal and bounded memory

The first LCD terminal is text-only. It should use a small fixed character grid derived from the detected display geometry and font metrics.

Requirements:
- bounded ring-buffer scrollback, with a build-time configurable line count;
- line wrapping and scrolling;
- cursor and prompt rendering;
- distinct visual treatment for errors and warnings without requiring color;
- redraw only changed cells/regions where practical;
- no full-screen history allocation;
- no assumption that all displays have the same resolution, orientation or pixel format.

The console history is authoritative; the LCD keeps only a bounded presentation window. A missing display, failed display initialization or renderer allocation failure must not prevent boot.

## Startup and service lifecycle

Introduce a CGNIX-owned startup manager (working name: `cgnix-init`). Do not put the entire future OS lifecycle in `app_main()`.

Startup should be staged and observable:

1. establish minimum logging and panic/recovery behavior;
2. initialize core memory and clock facilities;
3. initialize declared buses and perform safe device discovery;
4. register detected device capabilities and drivers;
5. initialize persistent configuration and validate its version/integrity;
6. initialize console manager and attach available endpoints;
7. start enabled services in dependency order;
8. start the command interpreter and present the interactive prompt.

Early boot output must be retained in a bounded early log and replayed to endpoints when they attach.

Service state must distinguish:
- hardware/software availability;
- configured enablement and boot policy;
- current runtime state;
- administrative hard-disable.

Hard-disable overrides boot enablement, manual starts, dependency requests, restart/recovery and supervisor actions. A hard-disabled service must not initialize or activate. The policy is persistent and only an authorized administrative change may clear it.

## Initial toolbox scope

Start with applets that can be implemented honestly against current CGNIX facilities:

- `help`, `uname`, `free` / `mem`, `ps`, `uptime`;
- `dmesg` or `log` once a bounded log service exists;
- `screen` only as a temporary compatibility command until the display service is generic;
- `reboot`.

Add filesystem, process-control, networking and hardware applets only when the corresponding CGNIX APIs exist. Do not expose Linux commands that appear to work but have no meaningful implementation behind them.

## Resource and validation rules

- Prefer fixed-size buffers and bounded queues for core console paths.
- Allocate DMA buffers from appropriate internal memory; do not assume PSRAM is DMA-capable for every peripheral.
- Keep display framebuffer/stripe buffers separate from text scrollback.
- Make applets and drivers individually selectable in build profiles.
- Report static and runtime memory costs for each subsystem.
- Test boot with display present, display absent, and display initialization failure.
- Test that USB console remains functional if optional endpoints fail.
- Record actual target build and hardware test results; architecture documentation is not evidence of implementation.

## Implementation sequence

1. Add a CGNIX applet registry and common command/output contract while retaining the current USB REPL as a temporary backend.
2. Add a bounded log and console output service.
3. Introduce the generic display interface and adapt the existing ST7789 driver without changing its known-good wiring/configuration.
4. Add the LCD text renderer and bounded scrollback.
5. Move startup orchestration into `cgnix-init`.
6. Add shell features and further applets against real CGNIX services.
7. Add service dependency/lifecycle management and optional network console transports.

Each step must build and be testable before the next step is layered on.
