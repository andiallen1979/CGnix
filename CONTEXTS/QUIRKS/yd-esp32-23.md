# YD-ESP32-23 — board quirks and cautions

Applies to the board identified in `CONTEXTS/parts/yd-esp32-23.md`: PCB marking YD-ESP32-23, 2022-V1.3, V2356; ESP32-S3 N16R8 module marking as recorded there.

Source: supplied `YD-ESP32-23-main(5).zip`, upstream project README at https://github.com/rtek1000/YD-ESP32-23. The README describes a DevKitC1-style clone; confirm the physical revision before applying any item.

## 1. Two USB-C connectors are different interfaces

**Status:** Manufacturer/board-source documented; physical connectors visible in supplied photos.

- One connector is connected through a CH343P USB-to-serial bridge.
- The other connects to the ESP32-S3 native USB interface.
- They are not interchangeable at the protocol/controller level. Select the intended connector based on whether the workflow needs the USB-UART bridge or native USB/USB Serial-JTAG/OTG functionality.
- Record which physical connector is used for flashing, console, and host/device tests in test logs.

## 2. IN-OUT jumper affects USB VBUS and 5Vin power path

**Status:** Board-source documented; not yet independently measured on this physical unit.

The supplied upstream README states:
- With IN-OUT open, USB VBUS and 5Vin are separated by a diode.
- Closing IN-OUT bypasses one diode and allows USB VBUS power to reach 5Vin.
- If an external supply is also connected to 5Vin while the jumper is closed, USB may back-feed that external supply. The README describes a separate diode protecting USB VBUS from external-source back-feed, but do not rely on that statement as a substitute for schematic review and measurement.

**Handling:** Keep the jumper state documented. Before connecting USB and an external 5Vin supply together, inspect the exact board power schematic and measure the actual power path. Do not close the jumper casually.

## 3. USB-OTG jumper ties the two USB-C VBUS lines

**Status:** Board-source documented; not yet independently measured on this physical unit.

The supplied upstream README states that closing USB-OTG connects the USB VBUS lines from both USB-C connectors.

**Handling:** Treat the jumper as a power-topology change, not a software setting. Verify the intended USB host/device and power arrangement before closing it.

## 4. RGB LED requires addressable-LED signaling

**Status:** Reported/tested in the supplied upstream board project; not yet verified on this CGNIX firmware.

The upstream README reports that the onboard RGB LED did not work with ordinary digitalWrite() toggling and worked with the ESP32 addressable LED `neopixelWrite()` API. It also notes the Arduino definition `RGB_BUILTIN 48`.

**Handling:** Do not assume the RGB LED is a plain GPIO LED. Confirm the exact GPIO and use the ESP-IDF RMT/LED-strip or supported addressable-LED driver appropriate to the installed ESP-IDF release. Verify on this board before marking as tested.

**Additional SoC-level electrical caution:** ESP32-S3 TRM v1.8 Chapter 6, §6.10 identifies GPIO47 and GPIO48 among pins that may be powered by either VDD_SPI or VDD3P3_CPU. VDD_SPI selection is influenced by strapping GPIO45 and may also be affected by eFuse/register configuration. This does not establish which domain is selected on this YD-ESP32-23 unit. Confirm the exact module/board power configuration and LED input circuit before changing the GPIO48 drive mode, voltage assumptions or external loading.

Source: Espressif ESP32-S3 Technical Reference Manual v1.8, Chapter 6, §6.10, p.482: https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf. CGNIX SoC routing notes: `docs/research/esp32s3-gpio-routing.md`.


## 5. 5V pin may not be 5V on every board

**Status:** Third-party user report, explicitly unverified on our unit.

The supplied upstream README includes a warning that a user reported the board's 5V pin behaving as another 3V3 pin.

**Handling:** Do not power 5V peripherals from this pin until its voltage and board routing have been measured on the actual board. Record the measurement, input-power condition, and jumper states. Treat the pin as unverified rather than assuming its label guarantees 5V.

## 6. Upstream schematic omits jumper details

**Status:** Documented limitation of supplied source material.

The upstream README says the schematic image does not include the jumpers. Therefore the schematic alone may not explain the IN-OUT and USB-OTG power routing.

**Handling:** Use the upstream README's jumper description as a lead, but obtain/inspect the exact PCB revision's jumper circuitry or perform controlled continuity/voltage measurements before making power changes.

## 7. Jumper default state is not guaranteed by the source

**Status:** Upstream board-source note; physical state must be inspected.

The upstream README describes RGB, IN-OUT, and USB-OTG pads as open on its referenced board, while noting that some devices may require soldering a jumper for functionality.

**Handling:** Inspect and photograph the actual board's solder-bridge state. Do not assume factory default or copy another board's jumper configuration.
