#!/usr/bin/env python3
"""Validate a CGNIX target JSON and generate ESP-IDF/board build inputs."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "generated"

def fail(message):
    raise ValueError(message)

def load_spec(path):
    raw = path.read_bytes()
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail(f"{path}: invalid JSON: {exc}")
    if spec.get("schema_version") != 1:
        fail("unsupported or missing schema_version (expected 1)")
    for key in ("target", "memory", "console", "display", "build"):
        if key not in spec:
            fail(f"missing required top-level section: {key}")
    target = spec["target"]
    for key in ("id", "name", "soc"):
        if key not in target:
            fail(f"target is missing {key}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", target["id"]):
        fail("target.id must contain lowercase letters, digits, '_' or '-'")
    if target["soc"].get("idf_target") not in ("esp32s3",):
        fail("revision 1 currently supports only ESP-IDF target esp32s3")
    return spec, hashlib.sha256(raw).hexdigest()

def validate(spec):
    errors = []
    warnings = []
    display = spec["display"]
    features = spec["build"].get("features", {})
    if bool(features.get("display", False)) != bool(display.get("build", False)):
        errors.append("build.features.display must match display.build")
    if display.get("build", False):
        if not display.get("present", False):
            errors.append("display.build is true but display.present is false")
        if display.get("interface") != "spi" or display.get("controller") != "st7789":
            errors.append("revision 1 generator currently supports only the ST7789 SPI display backend")
        for field in ("width", "height", "clock_hz", "pins"):
            if field not in display:
                errors.append(f"display is missing {field}")
        pins = display.get("pins", {})
        for name in ("sclk", "mosi", "cs", "dc", "reset"):
            if name not in pins:
                errors.append(f"display.pins is missing {name}")
        used = {}
        for name, value in pins.items():
            if not isinstance(value, int) or not 0 <= value <= 48:
                errors.append(f"display pin {name} has invalid GPIO value {value!r}")
            elif value in used:
                errors.append(f"display GPIO{value} assigned to both {used[value]} and {name}")
            else:
                used[value] = name
    if not display.get("present", False) and display.get("boot_enable", False):
        errors.append("display.boot_enable cannot be true when display is absent")
    if display.get("boot_enable", False) and not display.get("build", False):
        errors.append("display.boot_enable cannot be true when display driver is excluded from build")
    flash = spec["memory"].get("flash", {})
    if flash.get("size_mb") not in (2, 4, 8, 16, 32, 64):
        errors.append("memory.flash.size_mb must be one of 2, 4, 8, 16, 32 or 64")
    if flash.get("mode") not in ("dio", "qio", "dout", "qout"):
        errors.append("memory.flash.mode must be dio, qio, dout or qout")
    psram = spec["memory"].get("psram", {})
    if psram.get("present", False):
        if psram.get("mode") not in ("quad", "oct"):
            errors.append("PSRAM mode must be quad or oct")
        if not psram.get("frequency_mhz"):
            errors.append("PSRAM frequency_mhz is required when PSRAM is present")
    if not spec["console"].get("enabled", False):
        warnings.append("No console transport is enabled; recovery/admin access must be provided another way.")
    if errors:
        fail("target validation failed:\n  - " + "\n  - ".join(errors))
    return warnings

def sdkconfig(spec):
    lines = []
    soc = spec["target"]["soc"]["idf_target"]
    lines.append(f'CONFIG_IDF_TARGET="{soc}"')
    flash = spec["memory"]["flash"]
    lines.append(f'CONFIG_ESPTOOLPY_FLASHSIZE_{flash["size_mb"]}MB=y')
    lines.append(f'CONFIG_ESPTOOLPY_FLASHMODE_{flash["mode"].upper()}=y')
    lines.append(f'CONFIG_ESPTOOLPY_FLASHFREQ_{int(flash.get("frequency_mhz", 80))}M=y')
    psram = spec["memory"].get("psram", {})
    if psram.get("present", False):
        lines += ["CONFIG_SPIRAM=y", f'CONFIG_SPIRAM_MODE_{psram["mode"].upper()}=y',
                  "CONFIG_SPIRAM_TYPE_AUTO=y",
                  f'CONFIG_SPIRAM_SPEED_{int(psram["frequency_mhz"])}M=y']
    else:
        lines.append("# PSRAM is absent on this target.")
    if spec["console"].get("enabled", False) and spec["console"].get("transport") == "usb_serial_jtag":
        lines.append("CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y")
    lines.append(f'CONFIG_CGNIX_DISPLAY_BUILD={"y" if spec["display"].get("build", False) else "n"}')
    lines.append(f'CONFIG_CGNIX_DISPLAY_ENABLE={"y" if spec["display"].get("build", False) and spec["display"].get("boot_enable", False) else "n"}')
    return "\n".join(lines) + "\n"

def c_header(spec, digest):
    target = spec["target"]
    display = spec["display"]
    pins = display.get("pins", {})
    enabled = display.get("build", False)
    values = {
        "CGNIX_BOARD_ID": target["id"],
        "CGNIX_SOC_ID": target["soc"]["part"],
    }
    out = ["#pragma once", "/* Generated by tools/cgnix-target.py; do not edit. */",
           f'/* Target specification SHA256: {digest} */',
           f'#define CGNIX_BOARD_ID "{values["CGNIX_BOARD_ID"]}"',
           f'#define CGNIX_SOC_ID "{values["CGNIX_SOC_ID"]}"',
           f'#define CGNIX_TARGET_DISPLAY_PRESENT {1 if display.get("present", False) else 0}',
           f'#define CGNIX_TARGET_DISPLAY_BUILD {1 if enabled else 0}',
           f'#define CGNIX_TARGET_DISPLAY_BOOT_ENABLE {1 if display.get("boot_enable", False) else 0}']
    for name, key in (("SCLK","sclk"),("MOSI","mosi"),("CS","cs"),("DC","dc"),("RST","reset")):
        if key in pins:
            out.append(f'#define CGNIX_PIN_LCD_{name} {pins[key]}')
    for macro, key in (("WIDTH","width"),("HEIGHT","height"),("CLOCK_HZ","clock_hz"),("DMA_STRIPE_LINES","dma_stripe_lines")):
        if key in display:
            out.append(f'#define CGNIX_LCD_{macro} {int(display[key])}')
    return "\n".join(out) + "\n"

def configure(spec_path):
    spec, digest = load_spec(spec_path)
    warnings = validate(spec)
    OUT.mkdir(parents=True, exist_ok=True)
    # A legacy inline target has no v2 composed-profile attestation. Remove
    # any previously generated embedded truth header before selecting it.
    stale_truth_header = OUT / "cgnix_hardware_truth.h"
    if stale_truth_header.exists():
        stale_truth_header.unlink()
    (OUT / "sdkconfig.defaults.generated").write_text(sdkconfig(spec), encoding="utf-8")
    (OUT / "sdkconfig.filename").write_text(f'sdkconfig.{spec["target"]["id"]}.{digest[:16]}\n', encoding="utf-8")
    (OUT / "idf-target.txt").write_text(spec["target"]["soc"]["idf_target"] + "\n", encoding="utf-8")
    (OUT / "cgnix_board_config.h").write_text(c_header(spec, digest), encoding="utf-8")
    capabilities = {
        "target_id": spec["target"]["id"],
        "spec_sha256": digest,
        "soc": spec["target"]["soc"],
        "display": spec["display"],
        "features": spec["build"].get("features", {}),
        "peripherals": spec.get("peripherals", {})
    }
    (OUT / "cgnix_capabilities.json").write_text(json.dumps(capabilities, indent=2) + "\n", encoding="utf-8")
    report = [f'CGNIX target: {spec["target"]["name"]}', f'Target ID: {spec["target"]["id"]}',
              f'SoC: {spec["target"]["soc"]["part"]}', f'Spec SHA256: {digest}',
              f'Display: {"built" if spec["display"].get("build") else "not built"}',
              f'Display boot: {"enabled" if spec["display"].get("boot_enable") else "disabled"}']
    report += [f"WARNING: {w}" for w in warnings]
    (OUT / "target-report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    (OUT / "target-spec.sha256").write_text(digest + "  " + str(spec_path) + "\n", encoding="utf-8")
    print("\n".join(report))
    print(f"Generated configuration: {OUT}")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("validate", "configure"):
        cmd = sub.add_parser(action)
        cmd.add_argument("--spec", required=True, type=Path)
    args = parser.parse_args()
    spec, _ = load_spec(args.spec)
    warnings = validate(spec)
    if args.action == "validate":
        print(f'Valid target specification: {spec["target"]["id"]}')
        for warning in warnings:
            print(f"WARNING: {warning}")
    else:
        configure(args.spec)

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"cgnix-target: error: {exc}", file=sys.stderr)
        sys.exit(2)
