# GMT020-02-8P — display quirks and cautions

Applies to the module identified in `CONTEXTS/parts/gmt020-02-display.md`: PCB marking GMT020-02-8P, VER:1.21; manufacturer datasheet GMT020-02, V1, 2024-01-29.

## 1. The breakout's SCL pin is SPI clock, not I²C

**Status:** Datasheet documented.

The module supports a 4-line serial SPI interface. The breakout labels the serial clock pin SCL, which can be mistaken for an I²C clock.

**Handling:** Treat SDA as SPI MOSI/data and SCL as SPI SCLK/clock for this module. Do not attach it to an I²C bus based only on the SDA/SCL labels.

## 2. Backlight is hard-wired in the current assembly

**Status:** Observed in the supplied module and recorded in the working project source/README.

The current display assembly has its backlight connection hard-wired rather than controlled by an ESP32 GPIO. Clearing the display to black does not turn off the physical backlight.

**Impact:** A black screen is not equivalent to backlight power-off. Firmware brightness control or true backlight shutdown cannot be assumed available through the current wiring.

**Handling:** Preserve this limitation in UI/power-management design. If backlight control is later required, inspect the module circuit and design a suitable external driver/control connection; do not drive the LED directly from an ESP32 GPIO.

## 3. Eight-pin breakout labels are not the panel's 22-pin numbering

**Status:** Datasheet and physical-photo documented.

The manufacturer datasheet describes the bare panel's 22-pin interface; the physical breakout exposes an 8-pin header labeled BL, CS, DC, RST, SDA, SCL, VCC, GND.

**Handling:** Use the breakout labels and its actual wiring for CGNIX. Do not map the panel's 22-pin numbers directly onto the eight-pin header.

## 4. Supply rails have distinct operating limits

**Status:** Manufacturer datasheet documented, GMT020-02 V1, page 5.

- Logic supply IOVCC: 1.65–3.3 V operating range.
- Analog supply VCC: 2.6–3.3 V operating range.
- Backlight LED forward voltage: 3.0–3.4 V, 3.2 V typical.
- Backlight forward current: 60 mA typical.

**Handling:** These are panel/module specifications, not proof of the breakout's regulator or current-limiting circuit. Verify the populated breakout circuit before changing supply or backlight wiring.

## 5. ST7789 interface mode must match the module straps

**Status:** Manufacturer datasheet documented, page 6.

The datasheet's interface-selection table specifies IM2/IM1/IM0 = 1/1/0 for 4-line 8-bit serial interface. The current project uses SPI.

**Handling:** If replacing the module or changing interface mode, verify the module's actual strap implementation. Do not assume all visually similar ST7789 modules use the same interface configuration.
