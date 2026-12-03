#!/usr/bin/env python3
"""Attest a resolved CGNIX profile against ESP-IDF's resolved sdkconfig.

This tool does not run ESP-IDF. It checks the resulting configuration file and
creates the manifest/header that a later firmware build can embed.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


class TruthError(ValueError):
    pass


def parse_sdkconfig(path: Path) -> tuple[dict[str, str], str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise TruthError(f"cannot read sdkconfig {path}: {exc}") from exc
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# CONFIG_") and line.endswith(" is not set"):
            name = line[2:].split(" is not set", 1)[0]
            values[name] = "n"
        elif line.startswith("CONFIG_") and "=" in line:
            name, value = line.split("=", 1)
            values[name] = value.strip()
    return values, hashlib.sha256(raw).hexdigest()


def _expect(values: dict[str, str], name: str, expected: str, errors: list[str], checks: list[dict[str, str]]) -> None:
    actual = values.get(name, "<missing>")
    match = actual == expected
    checks.append({"config": name, "expected": expected, "actual": actual, "result": "match" if match else "mismatch"})
    if not match:
        errors.append(f"{name}: expected {expected}, sdkconfig has {actual}")


def attest(
    resolved: dict[str, Any],
    sdkconfig_path: Path,
    idf_version: str | None = None,
    source_revision: str | None = None,
) -> dict[str, Any]:
    values, sdkconfig_hash = parse_sdkconfig(sdkconfig_path)
    manifest = copy.deepcopy(resolved)
    if manifest.get("manifest_status") != "pre-build-profile-resolution-only":
        raise TruthError("resolved input is not a CGNIX pre-build profile-resolution manifest")
    if manifest.get("validation", {}).get("errors"):
        raise TruthError("resolved input contains profile validation errors")
    if not manifest.get("source_spec", {}).get("sha256"):
        raise TruthError("resolved input has no composed target specification hash")
    errors: list[str] = []
    checks: list[dict[str, str]] = []
    warnings: list[str] = []

    hw = manifest.get("hardware", {})
    soc = hw.get("soc", {})
    memory = hw.get("memory", {})
    console = hw.get("console", {})
    target_id = manifest.get("target", {}).get("id", "unknown")
    idf_target = soc.get("idf_target")
    if not isinstance(idf_target, str) or not idf_target:
        errors.append("selected SoC profile has no build-system target; this profile cannot be attested for ESP-IDF")
    else:
        _expect(values, "CONFIG_IDF_TARGET", json.dumps(idf_target), errors, checks)

    flash = memory.get("flash", {})
    if not isinstance(flash, dict):
        errors.append("resolved manifest has no flash configuration")
        flash = {}
    flash_size = flash.get("size_mb")
    flash_mode = flash.get("mode")
    flash_frequency = flash.get("frequency_mhz")
    if isinstance(flash_size, int) and flash_size > 0:
        _expect(values, f"CONFIG_ESPTOOLPY_FLASHSIZE_{flash_size}MB", "y", errors, checks)
    else:
        errors.append("resolved flash size is invalid")
    if isinstance(flash_mode, str) and flash_mode.lower() in ("dio", "qio", "dout", "qout"):
        _expect(values, f"CONFIG_ESPTOOLPY_FLASHMODE_{flash_mode.upper()}", "y", errors, checks)
    else:
        errors.append("resolved flash mode is invalid")
    if isinstance(flash_frequency, int) and flash_frequency > 0:
        _expect(values, f"CONFIG_ESPTOOLPY_FLASHFREQ_{flash_frequency}M", "y", errors, checks)
    else:
        errors.append("resolved flash frequency is invalid")

    psram = memory.get("psram", {})
    if not isinstance(psram, dict):
        errors.append("resolved PSRAM configuration is missing")
        psram = {}
    psram_present = psram.get("present")
    psram_build_enable = psram.get("build_enable")
    if not isinstance(psram_present, bool) or not isinstance(psram_build_enable, bool):
        errors.append("resolved PSRAM physical presence/build_enable fields must be explicit booleans")
    else:
        _expect(values, "CONFIG_SPIRAM", "y" if psram_build_enable else "n", errors, checks)
        if psram_build_enable:
            mode = psram.get("mode")
            if mode not in ("quad", "oct"):
                errors.append("PSRAM is selected for the image but its mode is invalid")
            else:
                _expect(values, f"CONFIG_SPIRAM_MODE_{mode.upper()}", "y", errors, checks)
            frequency = psram.get("frequency_mhz")
            if isinstance(frequency, int) and frequency > 0:
                _expect(values, f"CONFIG_SPIRAM_SPEED_{frequency}M", "y", errors, checks)
            else:
                errors.append("PSRAM is selected for the image but frequency_mhz is invalid")
            _expect(values, "CONFIG_SPIRAM_TYPE_AUTO", "y", errors, checks)

    console_enabled = console.get("enabled") if isinstance(console, dict) else None
    console_transport = console.get("transport") if isinstance(console, dict) else None
    if console_enabled and console_transport == "usb_serial_jtag":
        _expect(values, "CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG", "y", errors, checks)
    elif console_enabled:
        warnings.append(f"console transport {console_transport!r} has no sdkconfig attestation mapping yet")

    devices = hw.get("devices", [])
    display_devices = [
        item for item in devices
        if isinstance(item, dict) and item.get("device", {}).get("class") == "display"
    ]
    display_build_expected = any(item.get("driver_build_requested") is True for item in display_devices)
    display_boot_expected = any(item.get("boot_enable_requested") is True for item in display_devices)
    _expect(values, "CONFIG_CGNIX_DISPLAY_BUILD", "y" if display_build_expected else "n", errors, checks)
    _expect(values, "CONFIG_CGNIX_DISPLAY_ENABLE", "y" if display_boot_expected else "n", errors, checks)

    build_identity = {
        "target_id": target_id,
        "target_revision": manifest.get("target", {}).get("revision"),
        "source_spec_sha256": manifest.get("source_spec", {}).get("sha256"),
        "profile_hashes": manifest.get("validation", {}).get("profile_hashes"),
        "resolver_version": manifest.get("generator_version"),
        "sdkconfig_sha256": sdkconfig_hash,
        "idf_target": idf_target,
        "idf_version": idf_version,
        "source_revision": source_revision,
    }
    build_identity_sha256 = hashlib.sha256(
        json.dumps(build_identity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    manifest["manifest_status"] = "sdkconfig-attested-pre-build"
    manifest["build_attestation"] = {
        "build_identity_sha256": build_identity_sha256,
        "source_revision": source_revision,
        "status": "failed" if errors else "configuration-matched",
        "idf_version": idf_version,
        "idf_target": idf_target,
        "sdkconfig_filename": sdkconfig_path.name,
        "sdkconfig_sha256": sdkconfig_hash,
        "settings_checked": checks,
        "errors": errors,
        "warnings": warnings,
        "driver_link_status": "not-proven-by-sdkconfig",
    }
    manifest["truth_sheet_hash_scope"] = (
        "SHA256 of canonical UTF-8 JSON with sorted keys and compact separators, "
        "computed before adding truth_sheet_sha256 and build_attestation.truth_sheet_sha256"
    )
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    manifest["truth_sheet_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    manifest["build_attestation"]["truth_sheet_sha256"] = manifest["truth_sheet_sha256"]
    if errors:
        raise TruthError("sdkconfig does not match the selected hardware profile:\n  - " + "\n  - ".join(errors))
    return manifest


def render_report(manifest: dict[str, Any]) -> str:
    target = manifest["target"]
    attestation = manifest["build_attestation"]
    lines = [
        f"CGNIX hardware truth sheet: {target.get('name', target.get('id'))}",
        f"Target ID: {target.get('id')}",
        f"Target revision: {target.get('revision')}",
        f"Manifest status: {manifest.get('manifest_status')}",
        f"Truth sheet SHA256: {manifest.get('truth_sheet_sha256')}",
        f"Build identity SHA256: {attestation.get('build_identity_sha256')}",
        f"Source revision: {attestation.get('source_revision') or 'not supplied'}",
        f"ESP-IDF target: {attestation.get('idf_target')}",
        f"ESP-IDF version: {attestation.get('idf_version') or 'not supplied'}",
        f"sdkconfig SHA256: {attestation.get('sdkconfig_sha256')}",
        "",
        "Resolved SDK configuration:",
    ]
    for check in attestation.get("settings_checked", []):
        lines.append(
            f"  {check['config']}: expected={check['expected']} actual={check['actual']} result={check['result']}"
        )
    lines += [
        "",
        "Build result: not part of this configuration attestation.",
        "Firmware artifact hash: intentionally not embedded (would be self-referential).",
        "Driver link state: not proven by sdkconfig alone.",
        "Runtime discovery: not performed; devices remain not-probed until firmware startup.",
    ]
    for warning in attestation.get("warnings", []):
        lines.append(f"WARNING: {warning}")
    return "\n".join(lines) + "\n"


def write_header(manifest: dict[str, Any], path: Path) -> None:
    json_text = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    chunks = [json_text[index:index + 1000] for index in range(0, len(json_text), 1000)]
    c_string = "\n".join(f"    {json.dumps(chunk)}" for chunk in chunks)
    target_id = manifest.get("target", {}).get("id", "unknown")
    header = (
        "#pragma once\n"
        "/* Generated by tools/cgnix_build_truth.py; do not edit. */\n"
        "#include <stddef.h>\n"
        f'#define CGNIX_HARDWARE_TRUTH_TARGET_ID {json.dumps(target_id)}\n'
        f'#define CGNIX_HARDWARE_TRUTH_SHA256 {json.dumps(manifest["truth_sheet_sha256"])}\n'
        f'#define CGNIX_HARDWARE_TRUTH_BUILD_ID {json.dumps(manifest["build_attestation"]["build_identity_sha256"])}\n'
        "static const char cgnix_hardware_truth_json[] =\n"
        f"{c_string};\n"
        "static const size_t cgnix_hardware_truth_json_length = sizeof(cgnix_hardware_truth_json) - 1;\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resolved", type=Path, required=True, help="pre-build profile-resolution JSON")
    parser.add_argument("--sdkconfig", type=Path, required=True, help="ESP-IDF resolved sdkconfig")
    parser.add_argument("--outdir", type=Path, default=Path("build/generated"))
    parser.add_argument("--idf-version", help="ESP-IDF version selected by the build wrapper")
    parser.add_argument("--source-revision", help="CGNIX source revision (normally git HEAD)")
    args = parser.parse_args(argv)
    try:
        resolved = json.loads(args.resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TruthError(f"cannot read resolved profile manifest: {exc}") from exc
    manifest = attest(resolved, args.sdkconfig, args.idf_version, args.source_revision)
    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / "cgnix-hardware-truth.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.outdir / "cgnix-hardware-truth.txt").write_text(render_report(manifest), encoding="utf-8")
    write_header(manifest, args.outdir / "cgnix_hardware_truth.h")
    print(render_report(manifest), end="")
    print(f"Generated attested manifest, report and C header under {args.outdir}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (TruthError, OSError, TypeError, KeyError) as exc:
        print(f"cgnix-build-truth: error: {exc}", file=sys.stderr)
        raise SystemExit(2)
