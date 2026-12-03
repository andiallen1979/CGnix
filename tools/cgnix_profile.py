#!/usr/bin/env python3
"""Resolve and validate CGNIX SoC, board and add-on hardware profiles.

This tool is stdlib-only. It creates a deterministic resolved hardware manifest;
it does not switch the production build system to the new profile model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TARGETS_DIR = ROOT / "targets"
GENERATOR_VERSION = "0.1.0"
SUPPORTED_BUILD_IDF_TARGETS = {"esp32s3"}


class ProfileError(ValueError):
    pass


def _read_json(path: Path) -> tuple[dict[str, Any], str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ProfileError(f"cannot read profile {path}: {exc}") from exc
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ProfileError(f"{path}: top-level JSON value must be an object")
    return value, hashlib.sha256(raw).hexdigest()


def _safe_target_path(base: Path, reference: str, description: str) -> Path:
    if not isinstance(reference, str) or not reference:
        raise ProfileError(f"{description}: profile path must be a non-empty string")
    candidate = (base / reference).resolve()
    root = TARGETS_DIR.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ProfileError(f"{description}: path escapes targets/: {reference}") from exc
    if not candidate.is_file():
        raise ProfileError(f"{description}: profile file does not exist: {candidate.relative_to(root)}")
    return candidate


def _require_profile(profile: dict[str, Any], expected_type: str, path: Path) -> None:
    if profile.get("profile_schema") != 1:
        raise ProfileError(f"{path}: expected profile_schema=1")
    if profile.get("profile_type") != expected_type:
        raise ProfileError(f"{path}: expected profile_type={expected_type!r}")
    profile_id = profile.get("id")
    if not isinstance(profile_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", profile_id):
        raise ProfileError(f"{path}: invalid or missing profile id")
    if not isinstance(profile.get("status"), str) or not profile["status"]:
        raise ProfileError(f"{path}: missing profile status")


def _in_ranges(value: int, ranges: list[list[int]]) -> bool:
    return any(isinstance(r, list) and len(r) == 2 and r[0] <= value <= r[1] for r in ranges)


def _flatten_gpio(connection: dict[str, Any]) -> int | None:
    value = connection.get("gpio")
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def resolve_profile_set(spec_path: Path) -> dict[str, Any]:
    spec_path = spec_path.resolve()
    try:
        spec_path.relative_to(TARGETS_DIR.resolve())
    except ValueError as exc:
        raise ProfileError(f"composed target must be stored below {TARGETS_DIR}") from exc

    target_spec, target_hash = _read_json(spec_path)
    if target_spec.get("schema_version") != 2 or target_spec.get("profile_model") != "cgnix-hardware-profiles-v1":
        raise ProfileError(
            f"{spec_path}: expected schema_version=2 and profile_model='cgnix-hardware-profiles-v1'; "
            "the legacy inline target remains separate"
        )
    target = target_spec.get("target")
    if not isinstance(target, dict):
        raise ProfileError("composed target is missing target object")
    target_id = target.get("id")
    if not isinstance(target_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", target_id):
        raise ProfileError("target.id must contain lowercase letters, digits, '_' or '-'")

    soc_path = _safe_target_path(TARGETS_DIR, target.get("soc_profile"), "target.soc_profile")
    board_path = _safe_target_path(TARGETS_DIR, target.get("board_profile"), "target.board_profile")
    soc, soc_hash = _read_json(soc_path)
    board, board_hash = _read_json(board_path)
    _require_profile(soc, "soc", soc_path)
    _require_profile(board, "board", board_path)

    board_soc_path = _safe_target_path(board_path.parent, board.get("soc_profile"), "board.soc_profile")
    if board_soc_path != soc_path:
        raise ProfileError(
            f"board profile references SoC {board_soc_path.relative_to(TARGETS_DIR)}, "
            f"but composed target selects {soc_path.relative_to(TARGETS_DIR)}"
        )

    addons_raw = target.get("addons", [])
    if not isinstance(addons_raw, list):
        raise ProfileError("target.addons must be an array")
    resolved_addons = []
    addon_hashes: dict[str, str] = {}
    seen_instances: set[str] = set()
    for index, entry in enumerate(addons_raw):
        label = f"target.addons[{index}]"
        if not isinstance(entry, dict):
            raise ProfileError(f"{label} must be an object")
        instance = entry.get("instance")
        if not isinstance(instance, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", instance):
            raise ProfileError(f"{label}.instance is invalid")
        if instance in seen_instances:
            raise ProfileError(f"duplicate add-on instance id: {instance}")
        seen_instances.add(instance)
        addon_path = _safe_target_path(TARGETS_DIR, entry.get("profile"), f"{label}.profile")
        addon, addon_hash = _read_json(addon_path)
        _require_profile(addon, "addon", addon_path)
        connections = entry.get("connections", {})
        if not isinstance(connections, dict):
            raise ProfileError(f"{label}.connections must be an object")
        resolved_addons.append({
            "entry": entry,
            "profile": addon,
            "path": addon_path,
            "sha256": addon_hash,
            "instance": instance,
            "connections": connections,
        })
        addon_hashes[instance] = addon_hash

    errors: list[str] = []
    warnings: list[str] = []

    soc_constraints = soc.get("constraints", {})
    gpio_constraints = soc_constraints.get("gpio", {})
    bonded_ranges = gpio_constraints.get("bonded_gpio_ranges", [])
    strap_pins = set(gpio_constraints.get("strap_pins", []))
    usb_pins = set(gpio_constraints.get("usb_serial_jtag_default_pins", []))
    jtag_pins = set(gpio_constraints.get("jtag_default_pins", []))
    uart0_pins = set(gpio_constraints.get("uart0_default_pins", []))

    # Board reservations are declared facts. A reservation can be consumed by
    # the corresponding add-on signal, but not by an unrelated assignment.
    board_reservations: dict[int, list[str]] = {}
    pins_obj = board.get("pins", {})
    for item in pins_obj.get("reservations", []) if isinstance(pins_obj, dict) else []:
        if not isinstance(item, dict):
            continue
        gpio = item.get("gpio")
        if isinstance(gpio, int) and not isinstance(gpio, bool):
            board_reservations.setdefault(gpio, []).append(str(item.get("signal", "unspecified")))
    board_devices = pins_obj.get("board_devices", []) if isinstance(pins_obj, dict) else []

    assignments: dict[int, list[dict[str, str]]] = {}
    resolved_devices = []
    features = target.get("build", {}).get("features", {})
    if not isinstance(features, dict):
        errors.append("target.build.features must be an object")

    for item in resolved_addons:
        addon = item["profile"]
        entry = item["entry"]
        instance = item["instance"]
        connections = item["connections"]
        device = addon.get("device", {})
        requirements = addon.get("requirements", {})
        signals = requirements.get("signals", []) if isinstance(requirements, dict) else []
        required_names = {
            signal.get("name") for signal in signals
            if isinstance(signal, dict) and signal.get("required", True)
        }
        present = bool(entry.get("present", True))
        connected = bool(entry.get("connected", bool(connections)))
        driver_cfg = entry.get("driver", {})
        if not isinstance(driver_cfg, dict):
            errors.append(f"add-on {instance}.driver must be an object")
            driver_cfg = {}
        driver_build = bool(driver_cfg.get("build", False))
        boot_enable = bool(driver_cfg.get("boot_enable", False))
        if driver_build and not present:
            errors.append(f"add-on {instance}: driver cannot be built for a device declared physically absent")
        if boot_enable and not driver_build:
            errors.append(f"add-on {instance}: boot_enable requires driver.build=true")
        if boot_enable and not connected:
            errors.append(f"add-on {instance}: boot_enable requires connected=true")
        if connected and not present:
            errors.append(f"add-on {instance}: connected=true conflicts with present=false")
        for name in sorted(n for n in required_names if isinstance(n, str)):
            if present and connected and name not in connections:
                errors.append(f"add-on {instance}: required signal {name!r} has no target connection")

        addon_class = str(device.get("class", "device"))
        signal_specs = {
            signal.get("name"): signal for signal in signals
            if isinstance(signal, dict) and isinstance(signal.get("name"), str)
        }
        power_rails = target.get("power", {}).get("rails", {})
        for signal_name, connection in connections.items():
            if not isinstance(connection, dict):
                errors.append(f"add-on {instance} signal {signal_name}: connection must be an object")
                continue
            spec_signal = signal_specs.get(signal_name, {})
            rail_name = connection.get("rail")
            if rail_name is not None:
                rail = power_rails.get(rail_name) if isinstance(power_rails, dict) else None
                if rail is None:
                    errors.append(f"add-on {instance}.{signal_name}: target power rail {rail_name!r} is not declared")
                else:
                    limits = spec_signal.get("voltage_v")
                    if limits and isinstance(rail, dict) and isinstance(rail.get("voltage_v"), (int, float)):
                        voltage = float(rail["voltage_v"])
                        if not float(limits[0]) <= voltage <= float(limits[1]):
                            errors.append(
                                f"add-on {instance}.{signal_name}: rail {rail_name} is {voltage:g} V, "
                                f"outside module range {limits[0]}..{limits[1]} V"
                            )
            gpio = _flatten_gpio(connection)
            if "gpio" in connection and gpio is None:
                errors.append(f"add-on {instance}.{signal_name}: GPIO assignment must be an integer")
                continue
            if gpio is None:
                continue
            if not present or not connected:
                errors.append(f"add-on {instance}.{signal_name}: GPIO mapping exists while add-on is not present/connected")
                continue
            bus_name = connection.get("bus")
            if bus_name:
                bus_type = re.match(r"[a-zA-Z]+", str(bus_name))
                instances = soc.get("peripherals", {}).get(bus_type.group(0).lower(), {}).get("instances", []) if bus_type else []
                if instances and str(bus_name).upper() not in [str(x).upper() for x in instances]:
                    errors.append(
                        f"add-on {instance}.{signal_name}: bus {bus_name!r} is not listed in "
                        f"SoC peripheral profile as an available instance"
                    )
            if not _in_ranges(gpio, bonded_ranges):
                errors.append(
                    f"add-on {instance} signal {signal_name} uses GPIO{gpio}, which is not in the "
                    "SoC profile's bonded GPIO ranges"
                )
                continue
            signal_alias = f"{addon_class}.{signal_name}"
            reservations = board_reservations.get(gpio, [])
            if reservations and signal_alias not in reservations:
                errors.append(
                    f"GPIO{gpio} is reserved by board profile for {', '.join(reservations)}; "
                    f"add-on {instance}.{signal_name} cannot claim it"
                )
            assignments.setdefault(gpio, []).append({
                "owner": f"{instance}.{signal_name}",
                "signal_alias": signal_alias,
                "bus": str(connection.get("bus", "")),
            })
            if gpio in strap_pins:
                warnings.append(
                    f"add-on {instance}.{signal_name} uses strapping GPIO{gpio}; "
                    "verify reset-time external levels against the exact board schematic"
                )
            if gpio in usb_pins and target.get("console", {}).get("transport") == "usb_serial_jtag":
                errors.append(
                    f"add-on {instance}.{signal_name} claims GPIO{gpio}, required by the selected "
                    "USB Serial/JTAG console"
                )
            elif gpio in usb_pins:
                warnings.append(f"add-on {instance}.{signal_name} uses USB Serial/JTAG default GPIO{gpio}")
            if gpio in jtag_pins:
                warnings.append(f"add-on {instance}.{signal_name} uses default JTAG GPIO{gpio}")
            if gpio in uart0_pins:
                warnings.append(f"add-on {instance}.{signal_name} uses default UART0 GPIO{gpio}")

        if addon_class == "display" and driver_build != bool(features.get("display", False)):
            errors.append(
                f"add-on {instance}: driver.build must match target.build.features.display "
                "until feature aggregation is generalized"
            )
        addon_driver = addon.get("driver", {})
        availability = addon_driver.get("availability") if isinstance(addon_driver, dict) else None
        if driver_build and availability not in ("implemented", "baseline-implementation"):
            errors.append(
                f"add-on {instance}: profile does not declare an implemented driver "
                "(driver.availability must be 'implemented' or 'baseline-implementation')"
            )
        resolved_devices.append({
            "instance": instance,
            "profile_id": addon.get("id"),
            "profile_type": "addon",
            "device": device,
            "physical_presence": present,
            "connected_or_wired": connected,
            "driver_build_requested": driver_build,
            "boot_enable_requested": boot_enable,
            "runtime_state": "not-available-before-boot",
            "connections": connections,
            "evidence_status": addon.get("status"),
            "driver_implementation": addon_driver.get("implementation") if isinstance(addon_driver, dict) else None,
        })

    for gpio, owners in sorted(assignments.items()):
        if len(owners) > 1:
            # Shared SPI clock/data lines are legal only when the same bus and
            # same logical signal are explicitly identified by the connection.
            bus_keys = {(owner["bus"], owner["signal_alias"].split(".")[-1]) for owner in owners}
            if "" in {key[0] for key in bus_keys} or len(bus_keys) != 1:
                errors.append(
                    f"GPIO{gpio} has conflicting assignments: " + ", ".join(owner["owner"] for owner in owners)
                )

    # Check board-resident devices against all add-on GPIO claims.
    for device in board_devices:
        if not isinstance(device, dict):
            continue
        gpio = device.get("gpio")
        if not isinstance(gpio, int):
            continue
        if not _in_ranges(gpio, bonded_ranges):
            errors.append(f"board device {device.get('id', 'unknown')} uses non-bonded GPIO{gpio}")
        for owner in assignments.get(gpio, []):
            errors.append(
                f"GPIO{gpio} is assigned to board device {device.get('id', 'unknown')} "
                f"and add-on signal {owner['owner']}"
            )

    memory = target.get("memory")
    console = target.get("console")
    rails = target.get("power", {}).get("rails", {})
    if not isinstance(rails, dict):
        errors.append("target.power.rails must be an object")
    if not isinstance(memory, dict) or not isinstance(memory.get("flash"), dict):
        errors.append("target.memory.flash is required")
    if not isinstance(memory, dict) or not isinstance(memory.get("psram"), dict):
        errors.append("target.memory.psram object is required; set present=false when absent")
    if not isinstance(console, dict) or not isinstance(console.get("enabled"), bool):
        errors.append("target.console.enabled must be explicitly true or false")

    idf_target = soc.get("idf_target")
    if idf_target not in SUPPORTED_BUILD_IDF_TARGETS:
        warnings.append(
            f"SoC profile {soc.get('id')} has no currently supported CGNIX build target; "
            "this profile can be researched/resolved but cannot be passed to the current ESP-IDF builder"
        )

    if errors:
        raise ProfileError("profile validation failed:\n  - " + "\n  - ".join(errors))

    # Conditional memory-pin cautions. The ESP32-S3 docs identify GPIO26-32
    # with SPI0/1 memory use and GPIO33-37 with octal memory wiring. We do not
    # hard-block these without a module-specific pin map, but disclose them.
    memory_pins = set(range(26, 33))
    psram = memory.get("psram", {}) if isinstance(memory, dict) else {}
    if isinstance(psram, dict) and psram.get("present") and str(psram.get("mode", "")).lower() == "oct":
        memory_pins.update(range(33, 38))
    for gpio in sorted(memory_pins.intersection(assignments)):
        warnings.append(
            f"GPIO{gpio} is associated with ESP32-S3 SPI0/1 flash/PSRAM routing; "
            "verify exact module memory pin mapping before use"
        )

    profile_hashes = {
        "soc": soc_hash,
        "board": board_hash,
        "addons": addon_hashes,
    }
    return {
        "manifest_schema": 1,
        "manifest_status": "pre-build-profile-resolution-only",
        "generator_version": GENERATOR_VERSION,
        "target": {
            "id": target_id,
            "name": target.get("name", target_id),
            "status": target.get("status", "unspecified"),
        },
        "source_spec": {
            "path": str(spec_path.relative_to(TARGETS_DIR)),
            "sha256": target_hash,
        },
        "profiles": {
            "soc": {"id": soc.get("id"), "path": str(soc_path.relative_to(TARGETS_DIR)), "sha256": soc_hash},
            "board": {"id": board.get("id"), "path": str(board_path.relative_to(TARGETS_DIR)), "sha256": board_hash},
            "addons": [
                {"instance": item["instance"], "id": item["profile"].get("id"),
                 "path": str(item["path"].relative_to(TARGETS_DIR)), "sha256": item["sha256"]}
                for item in resolved_addons
            ],
        },
        "hardware": {
            "soc": {
                "vendor": soc.get("vendor"),
                "part": soc.get("part"),
                "architecture": soc.get("architecture"),
                "idf_target": idf_target,
                "capability_groups": soc.get("capability_groups", []),
            },
            "board": {
                "manufacturer": board.get("manufacturer"),
                "model": board.get("model"),
                "revision": board.get("pcb_revision"),
                "module_marking": board.get("module_marking"),
                "usb": board.get("usb", {}),
                "power": board.get("power", {}),
                "board_devices": board_devices,
            },
            "memory": memory,
            "console": console,
            "pin_assignments": [
                {"gpio": gpio, "owners": sorted(owners, key=lambda x: x["owner"])}
                for gpio, owners in sorted(assignments.items())
            ],
            "devices": resolved_devices,
            "build_features": features,
        },
        "validation": {
            "errors": [],
            "warnings": sorted(set(warnings)),
            "profile_hashes": profile_hashes,
        },
    }


def render_report(manifest: dict[str, Any]) -> str:
    target = manifest["target"]
    hw = manifest["hardware"]
    lines = [
        f"CGNIX hardware profile resolution: {target['name']}",
        f"Target ID: {target['id']}",
        f"Target spec SHA256: {manifest['source_spec']['sha256']}",
        f"SoC: {hw['soc'].get('vendor')} {hw['soc'].get('part')} ({hw['soc'].get('architecture')})",
        f"Board: {hw['board'].get('manufacturer')} {hw['board'].get('model')} {hw['board'].get('revision')}",
        f"IDF target: {hw['soc'].get('idf_target') or 'not available'}",
        "",
        "Profiles:",
        f"  SoC: {manifest['profiles']['soc']['path']} [{manifest['profiles']['soc']['sha256']}]",
        f"  Board: {manifest['profiles']['board']['path']} [{manifest['profiles']['board']['sha256']}]",
    ]
    for addon in manifest["profiles"]["addons"]:
        lines.append(f"  Add-on {addon['instance']}: {addon['path']} [{addon['sha256']}]")
    lines += ["", "Expected devices:"]
    for device in hw["devices"]:
        lines.append(
            f"  {device['instance']}: {device['profile_id']} expected="
            f"{'present' if device['physical_presence'] else 'absent'} "
            f"connected={'yes' if device['connected_or_wired'] else 'no'} "
            f"driver_build_requested={'yes' if device['driver_build_requested'] else 'no'} "
            f"boot_enable_requested={'yes' if device['boot_enable_requested'] else 'no'}"
        )
    lines += ["", "Pin assignments:"]
    for pin in hw["pin_assignments"]:
        lines.append(f"  GPIO{pin['gpio']}: " + ", ".join(owner["owner"] for owner in pin["owners"]))
    lines += ["", "Warnings:"]
    warnings = manifest["validation"]["warnings"]
    lines.extend([f"  - {warning}" for warning in warnings] if warnings else ["  none"])
    lines += [
        "",
        "Manifest status: pre-build profile resolution only; not the final firmware build truth sheet.",
        "Runtime discovery: not performed by the profile resolver.",
        "Electrical verification: not implied by successful profile resolution.",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(manifest: dict[str, Any], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "cgnix-hardware-truth.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (outdir / "cgnix-hardware-truth.txt").write_text(render_report(manifest), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "resolve"):
        command = sub.add_parser(name)
        command.add_argument("--spec", type=Path, required=True)
        if name == "resolve":
            command.add_argument("--outdir", type=Path, default=ROOT / "build" / "profile-resolution")
    args = parser.parse_args(argv)
    manifest = resolve_profile_set(args.spec)
    if args.command == "validate":
        print(f"Valid composed CGNIX target: {manifest['target']['id']}")
        print(f"SoC: {manifest['profiles']['soc']['id']}; board: {manifest['profiles']['board']['id']}")
        print(f"Add-ons: {len(manifest['profiles']['addons'])}")
        for warning in manifest["validation"]["warnings"]:
            print(f"WARNING: {warning}")
    else:
        write_outputs(manifest, args.outdir)
        print(render_report(manifest), end="")
        print(f"Generated hardware truth files: {args.outdir}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ProfileError, OSError, TypeError, KeyError) as exc:
        print(f"cgnix-profile: error: {exc}", file=sys.stderr)
        raise SystemExit(2)
