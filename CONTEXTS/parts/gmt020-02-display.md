# GMT020-02-8P — 2.0-inch TFT LCD module

## Physical identification

- PCB marking visible in the supplied photographs: `2.0 TFTSPI`, `GMT020-02-8P`, `VER:1.21`.
- The manufacturer datasheet identifies model `GMT020-02`, product name `2.0 TFT LCD Module`, Version V1, dated 2024-01-29.
- Manufacturer: ShenZhen GoldenMorning Electronic Co.,Ltd.
- Controller stated in datasheet: ST7789 (COG).
- Supplied manufacturer document: `GMT020-02(1).pdf` (15 pages, final specification).

## Manufacturer specifications (datasheet)

- Display mode: normally black, transmissive.
- Resolution: 240 RGB (H) × 320 (V) pixels.
- Active area: 30.60 mm × 40.80 mm.
- Module outline: 34.60 mm × 47.80 mm × 2.03 mm.
- Pixel pitch: 0.1275 mm × 0.1275 mm.
- Colors: 262K.
- Viewing direction: all.
- Driver IC: ST7789.
- Supported interface types in the general specification: SPI4W or 8-bit parallel.
- Analog supply VCC: 2.6 V minimum, 2.8 V typical, 3.3 V maximum.
- Logic supply IOVCC: 1.65 V minimum, 1.8/2.8 V typical, 3.3 V maximum.
- Input current: 20 mA typical.
- Backlight forward voltage: 3.0 V minimum, 3.2 V typical, 3.4 V maximum.
- Backlight forward current: 60 mA typical.
- Operating temperature: -20 °C to +70 °C.
- Storage temperature: -30 °C to +80 °C.
- Humidity rating: 90% RH maximum at 60 °C.

## Eight-pin breakout observed in the supplied photographs

Silkscreen order on the module header:
1. BL
2. CS
3. DC
4. RST
5. SDA
6. SCL
7. VCC
8. GND

The manufacturer datasheet's 22-pin panel definition describes the underlying signals. The breakout's eight-pin labels are the relevant connection points for this project.

## SPI interface interpretation

The datasheet's 4-line serial interface pin description states:
- WR functions as the data/command selection input in 4-line serial mode.
- RS is the register-select signal; RS=1 selects display data and RS=0 selects command data.
- CS is active low.
- SDA is serial data input/output.
- The timing section labels the serial clock as SCL.
- The datasheet's interface selection table lists `IM2 IM1 IM0 = 1 1 0` for 4-line 8-bit serial interface.

For this 8-pin SPI breakout, `SCL` is the SPI clock signal, not an I²C clock. Do not treat this display as an I²C peripheral.

## Current project wiring and driver settings

The working CGNIX source currently uses:

| Module pin | ESP32-S3 GPIO / connection |
|---|---|
| CS | GPIO10 |
| DC | GPIO9 |
| SDA / MOSI | GPIO11 |
| SCL / SCLK | GPIO12 |
| RST | GPIO14 |
| BL | Hard-wired backlight connection; not GPIO-controlled |
| VCC | 3.3 V |
| GND | Ground |

Current driver settings in `components/cgnix_display/cgnix_display.c`:
- SPI2 host.
- 10 MHz pixel clock.
- 8-bit command and parameter widths.
- SPI mode 0.
- RGB element order.
- 16 bits per pixel (RGB565).
- Color inversion enabled.
- 240 × 320 geometry.
- 40-line DMA stripes.

The tested behavior is to initialize the display and clear the visible pixels to black. Firmware can blank panel pixels or switch panel output off, but cannot physically switch off the hard-wired backlight.

## Electrical and handling cautions

- Datasheet page 6 states the backlight LED may be powered separately or share a supply with VCC.
- Do not infer that the eight-pin breakout includes current limiting or a backlight driver from the panel datasheet alone. The physical module schematic/component population must establish that.
- Respect the VCC/IOVCC limits above. The absolute maximum ratings on page 5 are not operating voltages.
- The datasheet cautions that the polarizer is fragile and that the CMOS LSI is susceptible to electrostatic damage.

## Datasheet navigation

- Page 3: general specifications, dimensions, resolution, controller and interface.
- Page 4: mechanical drawing and original 22-pin panel pin table.
- Page 5: maximum ratings, electrical characteristics, backlight characteristics.
- Page 6: pin descriptions and serial interface mode selection.
- Page 7: SPI4-line and 8-bit parallel schematic diagrams.
- Pages 8–10: interface timing.
- Pages 11–13: optical characteristics.
- Page 14: reliability conditions.
- Page 15: storage and handling precautions.

Source: manufacturer final specification, `GMT020-02(1).pdf`, Version V1, 2024-01-29. This fact sheet is a navigational extraction, not a replacement for the original datasheet.
