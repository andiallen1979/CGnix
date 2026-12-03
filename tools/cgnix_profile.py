#!/usr/bin/env python3
"""Resolve and validate CGNIX SoC, board and add-on hardware profiles.

This stdlib-only tool resolves composed hardware profiles and generates the
ESP-IDF build inputs consumed by the profile-driven build path. It does not
compile firmware or claim that hardware has been detected.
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
    target_revision = target.get("revision")
    if not isinstance(target_revision, int) or isinstance(target_revision, bool) or target_revision < 1:
        raise ProfileError("target.revision must be a positive integer")

    soc_path = _safe_target_path(TARGETS_DIR, target.get("soc_profile"), "target.soc_profile")
    board_path = _safe_target_path(TARGETS_DIR, target.get("board_profile"), "target.board_profile")
    soc, soc_hash = _read_json(soc_path)
    board, board_hash = _read_json(board_path)
    _require_profile(soc, "soc", soc_path)
    _require_profile(board, "board", board_path)
    for key, profile in (("soc_profile_revision", soc), ("board_profile_revision", board)):
        expected_revision = target.get(key)
        actual_revision = profile.get("profile_revision")
        if not isinstance(expected_revision, int) or isinstance(expected_revision, bool) or expected_revision < 1:
            raise ProfileError(f"target.{key} must be a positive integer")
        if actual_revision != expected_revision:
            raise ProfileError(
                f"target.{key}={expected_revision} does not match selected {profile.get('profile_type')} "
                f"profile revision {actual_revision!r}"
            )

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
        expected_addon_revision = entry.get("profile_revision")
        actual_addon_revision = addon.get("profile_revision")
        if (
            not isinstance(expected_addon_revision, int)
            or isinstance(expected_addon_revision, bool)
            or expected_addon_revision < 1
        ):
            raise ProfileError(f"{label}.profile_revision must be a positive integer")
        if actual_addon_revision != expected_addon_revision:
            raise ProfileError(
                f"{label}.profile_revision={expected_addon_revision} does not match selected "
                f"add-on profile revision {actual_addon_revision!r}"
            )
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
    if not isinstance(soc_constraints, dict):
        errors.append("SoC constraints must be an object")
        soc_constraints = {}
    gpio_constraints = soc_constraints.get("gpio", {})
    if not isinstance(gpio_constraints, dict):
        errors.append("SoC constraints.gpio must be an object")
        gpio_constraints = {}
    bonded_ranges_raw = gpio_constraints.get("bonded_gpio_ranges", [])
    bonded_ranges: list[list[int]] = []
    if not isinstance(bonded_ranges_raw, list):
        errors.append("SoC bonded_gpio_ranges must be an array")
    else:
        for index, pin_range in enumerate(bonded_ranges_raw):
            if (
                not isinstance(pin_range, list) or len(pin_range) != 2
                or any(not isinstance(value, int) or isinstance(value, bool) for value in pin_range)
                or pin_range[0] < 0 or pin_range[1] < pin_range[0]
            ):
                errors.append(f"SoC bonded_gpio_ranges[{index}] must be [minimum_gpio, maximum_gpio]")
                continue
            bonded_ranges.append(pin_range)

    def read_pin_set(key: str) -> set[int]:
        values = gpio_constraints.get(key, [])
        if not isinstance(values, list):
            errors.append(f"SoC constraints.gpio.{key} must be an array")
            return set()
        result: set[int] = set()
        for value in values:
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                errors.append(f"SoC constraints.gpio.{key} contains invalid GPIO value {value!r}")
            else:
                result.add(value)
        return result

    strap_pins = read_pin_set("strap_pins")
    usb_pins = read_pin_set("usb_serial_jtag_default_pins")
    jtag_pins = read_pin_set("jtag_default_pins")
    uart0_pins = read_pin_set("uart0_default_pins")

    build_config = target.get("build", {})
    if not isinstance(build_config, dict):
        errors.append("target.build must be an object")
        build_config = {}
    features = build_config.get("features", {})
    if not isinstance(features, dict):
        errors.append("target.build.features must be an object")
        features = {}
    for feature_name, feature_value in features.items():
        if not isinstance(feature_value, bool):
            errors.append(f"target.build.features.{feature_name} must be true or false")

    console = target.get("console", {})
    if not isinstance(console, dict):
        errors.append("target.console must be an object")
        console = {}
    memory = target.get("memory", {})
    if not isinstance(memory, dict):
        errors.append("target.memory must be an object")
        memory = {}
    power = target.get("power", {})
    if not isinstance(power, dict):
        errors.append("target.power must be an object")
        power = {}
    power_rails = power.get("rails", {})
    if not isinstance(power_rails, dict):
        errors.append("target.power.rails must be an object")
        power_rails = {}

    # Bus controllers are declared once per composed target. Individual
    # add-on signals bind to these instances; they do not define bus clocks.
    bus_profiles_raw = target.get("buses", {})
    if not isinstance(bus_profiles_raw, dict):
        errors.append("target.buses must be an object")
        bus_profiles_raw = {}
    bus_profiles: dict[str, dict[str, Any]] = {}
    soc_peripherals = soc.get("peripherals", {})
    if not isinstance(soc_peripherals, dict):
        errors.append("SoC peripherals must be an object")
        soc_peripherals = {}
    allowed_bus_types = {"spi", "i2c", "uart", "i2s", "twai", "sdmmc", "usb", "ethernet"}
    active_controllers: dict[str, str] = {}
    for bus_id, bus_cfg in bus_profiles_raw.items():
        if not isinstance(bus_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*", bus_id):
            errors.append(f"invalid target bus id: {bus_id!r}")
            continue
        if not isinstance(bus_cfg, dict):
            errors.append(f"target.buses.{bus_id} must be an object")
            continue
        bus_type = bus_cfg.get("type")
        controller = bus_cfg.get("controller")
        enabled = bus_cfg.get("enabled", True)
        if bus_type not in allowed_bus_types:
            errors.append(f"target.buses.{bus_id}.type is unsupported: {bus_type!r}")
            continue
        if not isinstance(controller, str) or not controller:
            errors.append(f"target.buses.{bus_id}.controller must name a SoC peripheral instance")
            continue
        if not isinstance(enabled, bool):
            errors.append(f"target.buses.{bus_id}.enabled must be true or false")
            enabled = False
        soc_bus = soc_peripherals.get(bus_type, {})
        if not isinstance(soc_bus, dict):
            soc_bus = {}
        instances = soc_bus.get("instances", [])
        if not isinstance(instances, list) or any(not isinstance(value, str) for value in instances):
            errors.append(f"SoC peripherals.{bus_type}.instances must be an array of controller names")
            instances = []
        if instances and controller.upper() not in [value.upper() for value in instances]:
            errors.append(
                f"target.buses.{bus_id}: controller {controller!r} is not available "
                f"in SoC peripheral class {bus_type!r}"
            )
        elif not instances:
            warnings.append(
                f"target.buses.{bus_id}: SoC profile does not enumerate {bus_type} controller instances"
            )
        if enabled:
            controller_key = controller.upper()
            previous_bus = active_controllers.get(controller_key)
            if previous_bus is not None:
                errors.append(
                    f"SoC controller {controller} is enabled by both target buses "
                    f"{previous_bus!r} and {bus_id!r}; declare one bus instance and share it"
                )
            else:
                active_controllers[controller_key] = bus_id
        if bus_type in {"spi", "i2c", "i2s"}:
            frequency = bus_cfg.get("clock_hz")
            if not isinstance(frequency, int) or isinstance(frequency, bool) or frequency <= 0:
                errors.append(f"target.buses.{bus_id}.clock_hz must be a positive integer")
        if bus_type == "spi":
            mode = bus_cfg.get("mode")
            if not isinstance(mode, int) or isinstance(mode, bool) or mode not in (0, 1, 2, 3):
                errors.append(f"target.buses.{bus_id}.mode must be an integer from 0 through 3")
        if bus_type == "uart":
            baud = bus_cfg.get("baud_rate")
            if not isinstance(baud, int) or isinstance(baud, bool) or baud <= 0:
                errors.append(f"target.buses.{bus_id}.baud_rate must be a positive integer")
        bus_profiles[bus_id] = {
            **bus_cfg,
            "id": bus_id,
            "type": bus_type,
            "controller": controller,
            "enabled": enabled,
        }

    # Board reservations are declared facts. A reservation can be consumed by
    # the corresponding add-on signal, but not by an unrelated assignment.
    board_reservations: dict[int, list[str]] = {}
    pins_obj = board.get("pins", {})
    reservations_list = pins_obj.get("reservations", []) if isinstance(pins_obj, dict) else []
    if not isinstance(reservations_list, list):
        errors.append("board.pins.reservations must be an array")
        reservations_list = []
    for index, item in enumerate(reservations_list):
        if not isinstance(item, dict):
            errors.append(f"board.pins.reservations[{index}] must be an object")
            continue
        gpio = item.get("gpio")
        signal = item.get("signal")
        if not isinstance(gpio, int) or isinstance(gpio, bool):
            errors.append(f"board.pins.reservations[{index}].gpio must be an integer")
            continue
        if not _in_ranges(gpio, bonded_ranges):
            errors.append(f"board reservation {signal!r} uses non-bonded GPIO{gpio}")
        if not isinstance(signal, str) or not signal:
            errors.append(f"board.pins.reservations[{index}].signal must be a non-empty string")
            continue
        board_reservations.setdefault(gpio, []).append(signal)
    for gpio, owners in board_reservations.items():
        if len(owners) > 1:
            errors.append(f"board profile reserves GPIO{gpio} more than once: {', '.join(owners)}")
    board_devices = pins_obj.get("board_devices", []) if isinstance(pins_obj, dict) else []
    if not isinstance(board_devices, list):
        errors.append("board.pins.board_devices must be an array")
        board_devices = []

    assignments: dict[int, list[dict[str, Any]]] = {}
    resolved_devices = []
    used_buses: set[str] = set()

    for item in resolved_addons:
        addon = item["profile"]
        entry = item["entry"]
        instance = item["instance"]
        connections = item["connections"]
        device = addon.get("device", {})
        if not isinstance(device, dict):
            errors.append(f"add-on profile {addon.get('id')} device must be an object")
            device = {}
        requirements = addon.get("requirements", {})
        if not isinstance(requirements, dict):
            errors.append(f"add-on profile {addon.get('id')} requirements must be an object")
            requirements = {}
        signals = requirements.get("signals", [])
        if not isinstance(signals, list):
            errors.append(f"add-on profile {addon.get('id')} requirements.signals must be an array")
            signals = []
        interfaces = device.get("interfaces", [])
        selected_interface = device.get("selected_interface")
        if interfaces and selected_interface not in interfaces:
            errors.append(
                f"add-on {item['instance']}: selected interface {selected_interface!r} "
                f"is not among declared interfaces {interfaces}"
            )
        required_names = {
            signal.get("name") for signal in signals
            if isinstance(signal, dict) and signal.get("required", True)
        }
        present = entry.get("present", True)
        connected = entry.get("connected", bool(connections))
        if not isinstance(present, bool):
            errors.append(f"add-on {instance}.present must be true or false")
            present = False
        if not isinstance(connected, bool):
            errors.append(f"add-on {instance}.connected must be true or false")
            connected = False
        driver_cfg = entry.get("driver", {})
        if not isinstance(driver_cfg, dict):
            errors.append(f"add-on {instance}.driver must be an object")
            driver_cfg = {}
        driver_build = driver_cfg.get("build", False)
        boot_enable = driver_cfg.get("boot_enable", False)
        if not isinstance(driver_build, bool):
            errors.append(f"add-on {instance}.driver.build must be true or false")
            driver_build = False
        if not isinstance(boot_enable, bool):
            errors.append(f"add-on {instance}.driver.boot_enable must be true or false")
            boot_enable = False
        # Driver inclusion is a build capability choice and may be true even
        # when optional hardware is not fitted/connected on this target.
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
        for signal_name, connection in connections.items():
            if signal_name not in signal_specs:
                errors.append(f"add-on {instance}: connection maps undeclared signal {signal_name!r}")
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
                warnings.append(
                    f"add-on {instance}.{signal_name}: GPIO route is reserved/configured for an optional "
                    "device that is currently declared absent or disconnected"
                )
            bus_name = connection.get("bus")
            role = str(spec_signal.get("role", ""))
            expected_bus_type = None
            if role.startswith("spi-") or role == "chip-select":
                expected_bus_type = "spi"
            elif role.startswith("i2c-"):
                expected_bus_type = "i2c"
            elif role.startswith("i2s-"):
                expected_bus_type = "i2s"
            if expected_bus_type and bus_name is None:
                errors.append(
                    f"add-on {instance}.{signal_name}: signal role {role!r} "
                    f"must reference a configured {expected_bus_type} bus"
                )
            if bus_name is not None:
                if not isinstance(bus_name, str) or bus_name not in bus_profiles:
                    errors.append(
                        f"add-on {instance}.{signal_name}: referenced bus {bus_name!r} "
                        "is not declared in target.buses"
                    )
                else:
                    bus_cfg = bus_profiles[bus_name]
                    used_buses.add(bus_name)
                    if not bus_cfg["enabled"]:
                        errors.append(
                            f"add-on {instance}.{signal_name}: references disabled bus {bus_name!r}"
                        )
                    if expected_bus_type and bus_cfg["type"] != expected_bus_type:
                        errors.append(
                            f"add-on {instance}.{signal_name}: signal role {role!r} "
                            f"requires {expected_bus_type} bus, not {bus_cfg['type']!r}"
                        )

            routing = connection.get("routing")
            gpio_function = connection.get("function")
            if expected_bus_type:
                gpio_profile = soc.get("gpio", {})
                matrix = gpio_profile.get("matrix", {}) if isinstance(gpio_profile, dict) else {}
                if routing == "gpio-matrix":
                    if not isinstance(matrix, dict) or matrix.get("supported") is not True:
                        errors.append(
                            f"add-on {instance}.{signal_name}: selected gpio-matrix route "
                            "is not declared as supported by the SoC profile"
                        )
                elif routing == "direct-io-mux":
                    direct_routes = gpio_profile.get("io_mux", {}).get("direct_signal_routes", [])
                    route_key = f"{bus_name}:{signal_name}"
                    allowed_routes = {
                        f"{item.get('bus')}:{item.get('signal')}"
                        for item in direct_routes if isinstance(item, dict)
                    }
                    if route_key not in allowed_routes:
                        errors.append(
                            f"add-on {instance}.{signal_name}: direct IO-MUX route {route_key!r} "
                            "is not documented in the selected SoC profile"
                        )
                else:
                    errors.append(
                        f"add-on {instance}.{signal_name}: bus signal requires explicit "
                        "routing='gpio-matrix' or a documented direct-io-mux route"
                    )
            elif gpio_function not in ("gpio-input", "gpio-output", "gpio-bidirectional"):
                errors.append(
                    f"add-on {instance}.{signal_name}: non-bus GPIO signal requires an explicit "
                    "function of gpio-input, gpio-output or gpio-bidirectional"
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
            signal_role = str(spec_signal.get("role", ""))
            assignments.setdefault(gpio, []).append({
                "owner": f"{instance}.{signal_name}",
                "signal_alias": signal_alias,
                "bus": str(connection.get("bus", "")),
                "bus_type": (
                    bus_profiles[connection["bus"]]["type"]
                    if isinstance(connection.get("bus"), str) and connection["bus"] in bus_profiles
                    else ""
                ),
                "shareable": signal_role in {
                    "spi-clock", "spi-data", "i2c-clock", "i2c-data"
                },
            })
            if gpio in strap_pins:
                warnings.append(
                    f"add-on {instance}.{signal_name} uses strapping GPIO{gpio}; "
                    "verify reset-time external levels against the exact board schematic"
                )
            if gpio in usb_pins and console.get("transport") == "usb_serial_jtag":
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

            vdd_spi_pins = set(gpio_constraints.get("vdd_spi_domain_related_pins", []))
            if gpio in vdd_spi_pins:
                warnings.append(
                    f"add-on {instance}.{signal_name} uses GPIO{gpio} in the conditional VDD_SPI/CPU "
                    "power-domain group; verify GPIO45 strap/eFuse configuration and board voltage levels"
                )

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
            "module": {
                "manufacturer": addon.get("manufacturer"),
                "model": addon.get("model"),
                "revision": addon.get("revision", addon.get("pcb_revision")),
                "module_marking": addon.get("module_marking"),
            },
            "device": device,
            "requirements": requirements,
            "display_configuration": device.get("display", {}),
            "driver_profile": addon_driver,
            "source_documents": addon.get("source_documents", []),
            "quirks": addon.get("quirks", []),
            "evidence": addon.get("evidence", []),
            "physical_presence": present,
            "connected_or_wired": connected,
            "driver_build_requested": driver_build,
            "boot_enable_requested": boot_enable,
            "found_state": "not-probed",
            "comparison_result": "not-probed",
            "runtime_state": "not-started",
            "connections": connections,
            "evidence_status": addon.get("status"),
            "driver_implementation": addon_driver.get("implementation") if isinstance(addon_driver, dict) else None,
        })

    for gpio, owners in sorted(assignments.items()):
        if len(owners) > 1:
            # Shared SPI clock/data lines are legal only when the same bus and
            # same logical signal are explicitly identified by the connection.
            bus_keys = {
                (owner["bus"], owner["bus_type"], owner["signal_alias"].split(".")[-1])
                for owner in owners
            }
            may_share = (
                all(owner.get("shareable", False) for owner in owners)
                and "" not in {owner["bus"] for owner in owners}
                and len(bus_keys) == 1
            )
            if not may_share:
                errors.append(
                    f"GPIO{gpio} has conflicting assignments: " + ", ".join(owner["owner"] for owner in owners)
                )

    # Board-integrated devices are expected inventory entries too. Their
    # evidence maturity is retained and no runtime presence is asserted here.
    resolved_board_devices = []
    board_device_gpios: dict[int, str] = {}
    for index, device in enumerate(board_devices):
        if not isinstance(device, dict):
            errors.append(f"board.pins.board_devices[{index}] must be an object")
            continue
        gpio = device.get("gpio")
        device_id = str(device.get("id", f"board-device-{index}"))
        if gpio is not None:
            if not isinstance(gpio, int) or isinstance(gpio, bool):
                errors.append(f"board device {device_id} GPIO must be an integer")
                continue
            if not _in_ranges(gpio, bonded_ranges):
                errors.append(f"board device {device_id} uses non-bonded GPIO{gpio}")
            previous = board_device_gpios.get(gpio)
            if previous:
                errors.append(f"board devices {previous} and {device_id} both claim GPIO{gpio}")
            board_device_gpios[gpio] = device_id
        if gpio in set(gpio_constraints.get("vdd_spi_domain_related_pins", [])):
            warnings.append(
                f"board device {device_id} uses GPIO{gpio} in the conditional VDD_SPI/CPU power-domain "
                "group; verify GPIO45 strap/eFuse configuration and board voltage levels"
            )
        if gpio in strap_pins:
            warnings.append(
                f"board device {device_id} uses strapping GPIO{gpio}; verify reset-time external levels"
            )
        for owner in assignments.get(gpio, []):
                errors.append(
                    f"GPIO{gpio} is assigned to board device {device_id} "
                    f"and add-on signal {owner['owner']}"
                )
        resolved_board_devices.append({
            "instance": device_id,
            "device_type": device.get("type"),
            "gpio": gpio,
            "expected_from_board_profile": True,
            "evidence_status": device.get("evidence_status", "unspecified"),
            "voltage_domain": device.get("voltage_domain"),
            "voltage_domain_evidence": device.get("voltage_domain_evidence"),
            "found_state": "not-probed",
            "comparison_result": "not-probed",
            "runtime_state": "not-started",
            "quirks_reference": device.get("quirks_reference"),
        })

    for bus_id, bus_cfg in bus_profiles.items():
        if bus_cfg["enabled"] and bus_id not in used_buses:
            warnings.append(f"target bus {bus_id!r} is enabled but no add-on signal references it")

    flash = memory.get("flash")
    if not isinstance(flash, dict):
        errors.append("target.memory.flash is required")
    else:
        if not isinstance(flash.get("size_mb"), int) or isinstance(flash.get("size_mb"), bool) or flash["size_mb"] <= 0:
            errors.append("target.memory.flash.size_mb must be a positive integer")
        if flash.get("mode") not in ("dio", "qio", "dout", "qout"):
            errors.append("target.memory.flash.mode must be dio, qio, dout or qout")
        if not isinstance(flash.get("frequency_mhz"), int) or isinstance(flash.get("frequency_mhz"), bool) or flash["frequency_mhz"] <= 0:
            errors.append("target.memory.flash.frequency_mhz must be a positive integer")
    psram = memory.get("psram")
    if not isinstance(psram, dict):
        errors.append("target.memory.psram object is required; set present=false when absent")
        psram = {}
    psram_present = psram.get("present")
    psram_build_enable = psram.get("build_enable")
    if not isinstance(psram_present, bool):
        errors.append("target.memory.psram.present must describe physical presence as true or false")
        psram_present = False
    if not isinstance(psram_build_enable, bool):
        errors.append("target.memory.psram.build_enable must explicitly select PSRAM support in this image")
        psram_build_enable = False
    if psram_build_enable and not psram_present:
        errors.append("target.memory.psram.build_enable cannot be true when physical PSRAM is absent")
    if psram_present:
        if not isinstance(psram.get("size_mb"), int) or isinstance(psram.get("size_mb"), bool) or psram["size_mb"] <= 0:
            errors.append("target.memory.psram.size_mb must be a positive integer when PSRAM is physically present")
        if not isinstance(psram.get("type"), str) or not psram.get("type"):
            errors.append("target.memory.psram.type must describe the physical memory interface")
    if psram_build_enable:
        if psram.get("mode") not in ("quad", "oct"):
            errors.append("target.memory.psram.mode must be quad or oct when PSRAM support is enabled")
        if not isinstance(psram.get("frequency_mhz"), int) or isinstance(psram.get("frequency_mhz"), bool) or psram["frequency_mhz"] <= 0:
            errors.append("target.memory.psram.frequency_mhz must be a positive integer when PSRAM support is enabled")

    # Cross-check selected memory facts against the physical module population
    # recorded by the board profile. Build mode/frequency remain target choices.
    board_memory = board.get("memory_population", {})
    if not isinstance(board_memory, dict):
        errors.append("board.memory_population must be an object")
        board_memory = {}
    physical_flash = board_memory.get("flash", {})
    if isinstance(physical_flash, dict) and physical_flash.get("present") is True:
        expected_flash_size = physical_flash.get("size_mb")
        if isinstance(expected_flash_size, int) and isinstance(flash, dict):
            if flash.get("size_mb") != expected_flash_size:
                errors.append(
                    f"target flash size {flash.get('size_mb')} MiB does not match board module "
                    f"population {expected_flash_size} MiB"
                )
    physical_psram = board_memory.get("psram", {})
    if isinstance(physical_psram, dict) and isinstance(physical_psram.get("present"), bool):
        if psram_present != physical_psram["present"]:
            errors.append(
                "target.memory.psram.present does not match the physical PSRAM presence "
                "recorded by the selected board profile"
            )
        expected_psram_size = physical_psram.get("size_mb")
        if psram_present and isinstance(expected_psram_size, int) and psram.get("size_mb") != expected_psram_size:
            errors.append(
                f"target PSRAM size {psram.get('size_mb')} MiB does not match board module "
                f"population {expected_psram_size} MiB"
            )
        expected_psram_type = physical_psram.get("type")
        if psram_present and expected_psram_type and psram.get("type") != expected_psram_type:
            errors.append(
                f"target PSRAM type {psram.get('type')!r} does not match board module "
                f"population {expected_psram_type!r}"
            )
    if not isinstance(console.get("enabled"), bool):
        errors.append("target.console.enabled must be explicitly true or false")
    for rail_id, rail in power_rails.items():
        if not isinstance(rail, dict):
            errors.append(f"target.power.rails.{rail_id} must be an object")
        elif "voltage_v" in rail and not isinstance(rail["voltage_v"], (int, float)):
            errors.append(f"target.power.rails.{rail_id}.voltage_v must be numeric")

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
    memory_pins = set(gpio_constraints.get("spi0_flash_psram_caution_pins", []))
    psram = memory.get("psram", {}) if isinstance(memory, dict) else {}
    if psram_present and (
        str(psram.get("type", "")).lower() == "octal"
        or str(psram.get("mode", "")).lower() == "oct"
    ):
        memory_pins.update(gpio_constraints.get("octal_flash_psram_caution_pins", []))
    for gpio in sorted(memory_pins.intersection(assignments)):
        warnings.append(
            f"GPIO{gpio} is associated with ESP32-S3 SPI0/1 flash/PSRAM routing; "
            "verify exact module memory pin mapping before use"
        )

    usb_connectors = []
    usb_profile = board.get("usb", {})
    for connector in usb_profile.get("connectors", []) if isinstance(usb_profile, dict) else []:
        if isinstance(connector, dict):
            usb_connectors.append({
                "id": connector.get("id"),
                "connector": connector.get("connector"),
                "controller": connector.get("controller"),
                "roles": connector.get("role", []),
                "expected_from_board_profile": True,
                "found_state": "not-probed",
                "comparison_result": "not-probed",
                "runtime_state": "not-started",
                "evidence": connector.get("evidence"),
            })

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
            "revision": target_revision,
            "name": target.get("name", target_id),
            "status": target.get("status", "unspecified"),
        },
        "source_spec": {
            "path": str(spec_path.relative_to(TARGETS_DIR)),
            "sha256": target_hash,
        },
        "profiles": {
            "soc": {"id": soc.get("id"), "revision": soc.get("profile_revision"), "path": str(soc_path.relative_to(TARGETS_DIR)), "sha256": soc_hash},
            "board": {"id": board.get("id"), "revision": board.get("profile_revision"), "path": str(board_path.relative_to(TARGETS_DIR)), "sha256": board_hash},
            "addons": [
                {"instance": item["instance"], "id": item["profile"].get("id"),
                 "revision": item["profile"].get("profile_revision"),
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
                "gpio": soc.get("gpio", {}),
                "constraints": soc.get("constraints", {}),
                "peripherals": soc.get("peripherals", {}),
                "memory_capabilities": soc.get("memory", {}),
                "evidence": soc.get("evidence", []),
            },
            "board": {
                "manufacturer": board.get("manufacturer"),
                "model": board.get("model"),
                "revision": board.get("pcb_revision"),
                "module_marking": board.get("module_marking"),
                "memory_population": board_memory,
                "usb": board.get("usb", {}),
                "power": board.get("power", {}),
                "board_devices": resolved_board_devices,
                "connectors": board.get("connectors", {}),
                "jumpers": board.get("jumpers", {}),
                "quirks": board.get("quirks", []),
                "evidence": board.get("evidence", []),
                "source_documents": board.get("source_documents", []),
            },
            "memory": memory,
            "console": console,
            "power_rails": power_rails,
            "target_evidence": target.get("evidence", []),
            "pin_assignments": [
                {"gpio": gpio, "owners": sorted(owners, key=lambda x: x["owner"])}
                for gpio, owners in sorted(assignments.items())
            ],
            "pin_reservations": [
                {"gpio": gpio, "reserved_for": sorted(owners)}
                for gpio, owners in sorted(board_reservations.items())
            ],
            "conditional_pin_cautions": {
                "spi0_flash_psram": gpio_constraints.get("spi0_flash_psram_caution_pins", []),
                "octal_flash_psram": (
                    gpio_constraints.get("octal_flash_psram_caution_pins", [])
                    if psram.get("present") and str(psram.get("mode", "")).lower() == "oct" else []
                ),
                "strapping": sorted(strap_pins),
                "usb_serial_jtag_default": sorted(usb_pins),
                "jtag_default": sorted(jtag_pins),
                "uart0_default": sorted(uart0_pins),
            },
            "devices": resolved_devices,
            "board_integrated_devices": resolved_board_devices,
            "usb_connectors": usb_connectors,
            "buses": [
                dict(bus_cfg)
                for _, bus_cfg in sorted(bus_profiles.items())
            ],
            "build_features": features,
        },
        "validation": {
            "errors": [],
            "warnings": sorted(set(warnings)),
            "profile_hashes": profile_hashes,
        },
    }



def _build_inputs(manifest: dict[str, Any]) -> dict[str, Any]:
    """Translate a validated composed profile into ESP-IDF build inputs."""
    hw = manifest["hardware"]
    target = manifest["target"]
    memory = hw["memory"]
    console = hw["console"]
    features = hw["build_features"]
    display_devices = [
        device for device in hw["devices"]
        if device["device"].get("class") == "display" and device["driver_build_requested"]
    ]
    if len(display_devices) > 1:
        raise ProfileError("the current display build backend supports exactly one display instance")
    display = None
    if display_devices:
        device = display_devices[0]
        display_cfg = device.get("display_configuration")
        if not isinstance(display_cfg, dict):
            raise ProfileError(
                f"display add-on {device['instance']} must declare device.display build settings"
            )
        bus_name = next(
            (connection.get("bus") for name, connection in device["connections"].items()
             if name == "sclk" and isinstance(connection, dict)), None
        )
        bus = next((item for item in hw["buses"] if item["id"] == bus_name), None)
        if not bus or bus["type"] != "spi":
            raise ProfileError(f"display add-on {device['instance']} requires a configured SPI bus")
        display = {
            "instance": device["instance"],
            "controller": device["device"].get("controller"),
            "interface": device["device"].get("selected_interface"),
            "width": display_cfg.get("width"),
            "height": display_cfg.get("height"),
            "rotation": display_cfg.get("rotation", 0),
            "pixel_format": display_cfg.get("pixel_format"),
            "color_inversion": display_cfg.get("color_inversion"),
            "rgb_order": display_cfg.get("rgb_order"),
            "dma_stripe_lines": display_cfg.get("dma_stripe_lines"),
            "spi_clock_hz": bus.get("clock_hz"),
            "spi_mode": bus.get("mode"),
            "pins": {
                name: device["connections"][name]["gpio"]
                for name in ("sclk", "mosi", "cs", "dc", "reset")
                if isinstance(device["connections"].get(name), dict)
                and isinstance(device["connections"][name].get("gpio"), int)
            },
        }
        required = ("width", "height", "pixel_format", "color_inversion",
                    "rgb_order", "dma_stripe_lines", "spi_clock_hz", "spi_mode")
        missing = [key for key in required if display.get(key) is None]
        if missing:
            raise ProfileError(
                f"display add-on {device['instance']} has incomplete build settings: {', '.join(missing)}"
            )
        if display["controller"] != "st7789" or display["interface"] != "spi-4wire":
            raise ProfileError("the current display build backend supports ST7789 over 4-wire SPI only")
        if display["pixel_format"] != "rgb565" or display["rotation"] != 0:
            raise ProfileError("the current display build backend supports RGB565 at rotation 0 only")
        if display["rgb_order"] not in ("rgb", "bgr"):
            raise ProfileError("display rgb_order must be 'rgb' or 'bgr'")
        if not isinstance(display["color_inversion"], bool):
            raise ProfileError("display color_inversion must be true or false")
        if not isinstance(display["dma_stripe_lines"], int) or display["dma_stripe_lines"] <= 0:
            raise ProfileError("display dma_stripe_lines must be a positive integer")
        if set(display["pins"]) != {"sclk", "mosi", "cs", "dc", "reset"}:
            raise ProfileError("display build requires GPIO mappings for sclk, mosi, cs, dc and reset")

    flash = memory["flash"]
    psram = memory["psram"]
    sdkconfig = [
        f'CONFIG_IDF_TARGET="{hw["soc"]["idf_target"]}"',
        f'CONFIG_ESPTOOLPY_FLASHSIZE_{flash["size_mb"]}MB=y',
        f'CONFIG_ESPTOOLPY_FLASHMODE_{flash["mode"].upper()}=y',
        f'CONFIG_ESPTOOLPY_FLASHFREQ_{int(flash["frequency_mhz"])}M=y',
    ]
    if psram.get("build_enable"):
        sdkconfig += [
            "CONFIG_SPIRAM=y",
            f'CONFIG_SPIRAM_MODE_{psram["mode"].upper()}=y',
            "CONFIG_SPIRAM_TYPE_AUTO=y",
            f'CONFIG_SPIRAM_SPEED_{int(psram["frequency_mhz"])}M=y',
        ]
    elif psram.get("present"):
        sdkconfig.append("# PSRAM is physically present but support is disabled in this image.")
    else:
        sdkconfig.append("# PSRAM is not physically present on this target.")
    if console.get("enabled") and console.get("transport") == "usb_serial_jtag":
        sdkconfig.append("CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y")
    elif console.get("enabled"):
        raise ProfileError(f"unsupported console transport for current build: {console.get('transport')!r}")
    sdkconfig += [
        f'CONFIG_CGNIX_DISPLAY_BUILD={"y" if display else "n"}',
        f'CONFIG_CGNIX_DISPLAY_ENABLE={"y" if display and any(d["boot_enable_requested"] for d in display_devices) else "n"}',
    ]

    header = [
        "#pragma once",
        "/* Generated from the composed CGNIX hardware profiles; do not edit. */",
        f'/* Target profile SHA256: {manifest["source_spec"]["sha256"]} */',
        f'#define CGNIX_BOARD_ID "{target["id"]}"',
        f'#define CGNIX_SOC_ID "{hw["soc"]["part"]}"',
    ]
    if display:
        pins = display["pins"]
        for key, macro in (("sclk", "SCLK"), ("mosi", "MOSI"), ("cs", "CS"),
                           ("dc", "DC"), ("reset", "RST")):
            header.append(f"#define CGNIX_PIN_LCD_{macro} {pins[key]}")
        for key, macro in (("width", "WIDTH"), ("height", "HEIGHT"),
                           ("spi_clock_hz", "CLOCK_HZ"),
                           ("dma_stripe_lines", "DMA_STRIPE_LINES"),
                           ("spi_mode", "SPI_MODE")):
            header.append(f"#define CGNIX_LCD_{macro} {int(display[key])}")
        header.append(f'#define CGNIX_LCD_COLOR_INVERSION {1 if display["color_inversion"] else 0}')
        header.append(f'#define CGNIX_LCD_RGB_ORDER_BGR {1 if display["rgb_order"] == "bgr" else 0}')

    return {
        "target_id": target["id"],
        "idf_target": hw["soc"]["idf_target"],
        "sdkconfig_defaults": "\n".join(sdkconfig) + "\n",
        "board_header": "\n".join(header) + "\n",
        "display": display,
        "manifest_sha256": hashlib.sha256(
            json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
    }


def configure_profile_set(manifest: dict[str, Any], outdir: Path, resolution_outdir: Path | None = None) -> dict[str, Any]:
    """Generate profile-derived ESP-IDF configuration without compiling firmware."""
    build = _build_inputs(manifest)
    hw = manifest["hardware"]
    memory = hw["memory"]
    outdir.mkdir(parents=True, exist_ok=True)
    # Never allow a previous target's attested profile to leak into a new
    # configuration pass. The matching sdkconfig must be reconfigured and
    # attested again before the new header is generated.
    stale_truth_header = outdir / "cgnix_hardware_truth.h"
    if stale_truth_header.exists():
        stale_truth_header.unlink()
    sdk_name = f'sdkconfig.{build["target_id"]}.{manifest["source_spec"]["sha256"][:16]}'
    (outdir / "sdkconfig.defaults.generated").write_text(
        build["sdkconfig_defaults"], encoding="utf-8"
    )
    (outdir / "sdkconfig.filename").write_text(sdk_name + "\n", encoding="utf-8")
    (outdir / "idf-target.txt").write_text(build["idf_target"] + "\n", encoding="utf-8")
    (outdir / "cgnix_board_config.h").write_text(build["board_header"], encoding="utf-8")
    build_record = {
        "build_configuration_schema": 1,
        "status": "generated-build-inputs-not-compiled",
        "target_id": build["target_id"],
        "target_revision": manifest["target"]["revision"],
        "idf_target": build["idf_target"],
        "source_spec": manifest["source_spec"],
        "profiles": manifest["profiles"],
        "profile_revision_lock": {
            "soc": manifest["profiles"]["soc"]["revision"],
            "board": manifest["profiles"]["board"]["revision"],
            "addons": [
                {"instance": item["instance"], "revision": item["revision"]}
                for item in manifest["profiles"]["addons"]
            ],
        },
        "manifest_sha256": build["manifest_sha256"],
        "display": build["display"],
        "memory_population": hw["board"].get("memory_population", {}),
        "memory_build_selection": {
            "psram_physical_present": memory["psram"].get("present"),
            "psram_build_enable": memory["psram"].get("build_enable"),
        },
        "sdkconfig_defaults": "sdkconfig.defaults.generated",
        "board_header": "cgnix_board_config.h",
        "sdkconfig_state": sdk_name,
        "warnings": manifest["validation"]["warnings"],
    }
    (outdir / "cgnix-build-configuration.json").write_text(
        json.dumps(build_record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_outputs(manifest, resolution_outdir or (ROOT / "build" / "profile-resolution"))
    return build_record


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
    lines += ["", "Board-integrated devices (expected from profile; not runtime-probed):"]
    for device in hw["board_integrated_devices"]:
        lines.append(
            f"  {device['instance']}: GPIO{device['gpio'] if device['gpio'] is not None else 'n/a'} "
            f"evidence={device['evidence_status']} found={device['found_state']}"
        )
    lines += ["", "USB connectors (expected from profile; not runtime-probed):"]
    for connector in hw["usb_connectors"]:
        lines.append(f"  {connector['id']}: {connector['connector']} / {connector['controller']}")
    lines += ["", "Configured buses:"]
    for bus in hw["buses"]:
        settings = []
        if "clock_hz" in bus:
            settings.append(f"clock={bus['clock_hz']}Hz")
        if "mode" in bus:
            settings.append(f"mode={bus['mode']}")
        lines.append(
            f"  {bus['id']}: type={bus['type']} controller={bus['controller']} "
            f"enabled={str(bus['enabled']).lower()} " + " ".join(settings)
        )
    lines += ["", "Pin assignments:"]
    for pin in hw["pin_assignments"]:
        lines.append(f"  GPIO{pin['gpio']}: " + ", ".join(owner["owner"] for owner in pin["owners"]))
    lines += ["", "Pin reservations:"]
    for pin in hw["pin_reservations"]:
        lines.append(f"  GPIO{pin['gpio']}: " + ", ".join(pin["reserved_for"]))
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
    for name in ("validate", "resolve", "configure"):
        command = sub.add_parser(name)
        command.add_argument("--spec", type=Path, required=True)
        if name in ("resolve", "configure"):
            command.add_argument("--outdir", type=Path, default=ROOT / "build" / ("generated" if name == "configure" else "profile-resolution"))
    args = parser.parse_args(argv)
    manifest = resolve_profile_set(args.spec)
    if args.command == "validate":
        print(f"Valid composed CGNIX target: {manifest['target']['id']}")
        print(f"SoC: {manifest['profiles']['soc']['id']}; board: {manifest['profiles']['board']['id']}")
        print(f"Add-ons: {len(manifest['profiles']['addons'])}")
        for warning in manifest["validation"]["warnings"]:
            print(f"WARNING: {warning}")
    elif args.command == "resolve":
        write_outputs(manifest, args.outdir)
        print(render_report(manifest), end="")
        print(f"Generated hardware truth files: {args.outdir}")
    else:
        build = configure_profile_set(manifest, args.outdir)
        print(f"Configured composed target: {build['target_id']}")
        print(f"ESP-IDF target: {build['idf_target']}")
        print(f"Display driver: {'included' if build['display'] else 'not included'}")
        print(f"Generated build inputs: {args.outdir}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ProfileError, OSError, TypeError, KeyError) as exc:
        print(f"cgnix-profile: error: {exc}", file=sys.stderr)
        raise SystemExit(2)
