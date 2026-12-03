# Shared console, display backend and early initialization

**Implementation stage:** initial ESP32-S3 board implementation  
**Status:** source committed; target build and hardware validation still required

## Runtime model

CGNIX has one bounded console scrollback buffer. Command output written through `cgnix_console_write()` or `cgnix_console_printf()` is sent to stdout (the USB Serial/JTAG REPL's stdio path) and retained for display presentation. The configured display is an output endpoint, not a second command interpreter.

The current buffer is 40 rows by 40 columns. The ST7789 backend renders a compact 6x8 character cell, giving a 240x320 text surface. The initial font covers uppercase letters, digits and common punctuation; lowercase letters are rendered as uppercase and unsupported glyphs appear as question marks.

The USB Serial/JTAG REPL remains independently initialized after early platform initialization. Display initialization errors are non-fatal. The build option `CONFIG_CGNIX_DISPLAY_ENABLE` can disable display initialization entirely.

## Current board backend

The first registered-by-build board backend is the existing YD-ESP32-23 / GMT020-02-8P ST7789 connection. Pin assignments and electrical cautions remain governed by:

- `CONTEXTS/parts/yd-esp32-23.md`
- `CONTEXTS/parts/gmt020-02-display.md`
- `CONTEXTS/QUIRKS/yd-esp32-23.md`
- `CONTEXTS/QUIRKS/gmt020-02-display.md`

This is configured board-profile selection, not generic plug-and-play discovery. SPI panels do not provide a universal passive identification mechanism. Future display types need explicit board configuration or a supported detection mechanism before driver selection can be generalized.

## Early initialization

The `cgnix_init` component owns the early startup sequence:

1. Initialize the shared console scrollback.
2. Emit the initial boot message.
3. If configured, initialize the board-profile display backend.
4. Record whether the display was disabled, initialized or failed.
5. Continue startup regardless of optional display failure.

The USB Serial/JTAG REPL and command registry are initialized afterward by `main`. This is an early boot coordinator, not yet the full dependency-aware `cgnix-init` service manager.

## Initial commands

- `help`
- `uname`
- `version`
- `uptime`
- `mem`
- `ps`
- `screen status|black|on|off`
- `clear`
- `reboot`

These are initial diagnostic and console-control utilities, not a completed Unix userland.

## Important current limitations

- Only the known ST7789 board backend is implemented.
- No general hot-plug display discovery exists yet.
- Display text mirroring covers output routed through the CGNIX console API and ESP-IDF log messages routed through its log adapter. The REPL's locally echoed keystrokes and prompt are not yet intercepted into the display scrollback.
- The font is deliberately small and does not yet implement full ASCII, Unicode, cursor editing, terminal escape sequences, colors or multiple text modes.
- The console buffer is volatile RAM; it is not persistent log storage.
- The current module's backlight is hard-wired and cannot be switched off by firmware.
- A successful source update is not evidence of a successful build or hardware test.

## Next engineering steps

1. Build with ESP-IDF 6.1.1 and resolve any API/configuration issues.
2. Flash the current YD-ESP32-23 and verify text orientation, glyph rendering, line wrapping, scrolling and output ordering.
3. Add a single console-output integration point for ESP-IDF logs and REPL echo without creating a second command stream.
4. Separate display backend registration from the current board-specific driver.
5. Add persistent display enable/disable configuration and status reporting.
6. Grow the command set with useful hardware and system diagnostics.
7. Evolve the early boot coordinator into the dependency-aware service manager only after the basic startup lifecycle is stable.
