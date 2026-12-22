"""Flask UI for Lab 06 — Interactive FET Bias & Q-Point Analysis."""

from __future__ import annotations

import math
import platform as py_platform
import sys
from dataclasses import dataclass, replace
from importlib import metadata

from flask import Flask, render_template, request

import fet_engine as eng
import fet_plots
import fet_presets as fp


@dataclass(frozen=True)
class RequestState:
    result: eng.AnalyzeResult
    form_values: dict[str, str]
    active_preset: str | None
    device: str
    bias: str


FIELD_META = {
    "vdd": ("VDD", "V", "0 < VDD ≤ 100 V"),
    "rd": ("RD", "kΩ", "0 < RD ≤ 100000 kΩ"),
    "rs": ("RS", "kΩ", "Self > 0; Divider ≥ 0; Fixed/Feedback ใช้ 0"),
    "rg": ("RG", "kΩ", "ไม่บังคับ (default 1000 kΩ); IG ≈ 0 ไม่มีผล DC"),
    "r1": ("R1", "kΩ", "0 < R1 ≤ 100000 kΩ (จาก VDD ไป gate)"),
    "r2": ("R2", "kΩ", "0 < R2 ≤ 100000 kΩ (gate ลง ground)"),
    "vg": ("VG", "V", "−100 ≤ VG ≤ 100 V; JFET VG ≤ 0"),
    "idss": ("IDSS", "mA", "0 < IDSS ≤ 1000 mA"),
    "vp": ("VP", "V", "−100 ≤ VP < 0 V (pinch-off)"),
    "vt": ("VT", "V", "0 < VT ≤ 20 V (threshold)"),
    "k": ("K", "mA/V²", "0 < K ≤ 100 mA/V²"),
}


def _arg_present(args, key: str) -> bool:
    return key in args


def _raw(args, key: str) -> str | None:
    if key not in args:
        return None
    value = args.get(key)
    if value is None:
        return ""
    return str(value).strip()


def _relevant_keys(device: str, bias: str) -> list[str]:
    keys = ["vdd", "rd"]
    if bias in ("self", "divider"):
        keys.append("rs")
    if bias in ("fixed", "self", "feedback"):
        keys.append("rg")
    if bias == "divider":
        keys.extend(["r1", "r2"])
    if bias == "fixed":
        keys.append("vg")
    if device in ("jfet", "dmos"):
        keys.extend(["idss", "vp"])
    else:
        keys.extend(["vt", "k"])
    return keys


def _format_value(value: float) -> str:
    return format(float(value), "g")


def _form_values_from_input(inp: eng.CircuitInput, device: str, bias: str) -> dict[str, str]:
    return {
        key: _format_value(getattr(inp, eng.FIELD_ATTRS[key]))
        for key in _relevant_keys(device, bias)
    }


def _empty_form_values(device: str, bias: str) -> dict[str, str]:
    keys = _relevant_keys(device, bias)
    return {key: ("1000" if key == "rg" else "") for key in keys}


def _parse_number(raw: str, key: str, errors: list[str]) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        errors.append(f"{key.upper()} ต้องเป็นตัวเลข (ได้รับ {raw!r})")
        return None
    if not math.isfinite(value):
        errors.append(f"{key.upper()} ต้องเป็นจำนวนจริงจำกัด (ได้รับ {raw!r})")
        return None
    return value


def _make_form_fields(device: str, bias: str, form_values: dict[str, str]) -> list[dict[str, str]]:
    fields: list[dict[str, str]] = []
    for key in _relevant_keys(device, bias):
        label, unit, hint = FIELD_META[key]
        fields.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "hint": hint,
                "value": form_values.get(key, ""),
            }
        )
    return fields


def resolve_request(args) -> RequestState:
    """Resolve GET query args into a fresh analysis result and form state."""
    if len(args) == 0:
        preset = fp.PRESETS["EE02"]
        inp = preset.inputs
        return RequestState(
            result=eng.analyze(inp),
            form_values=_form_values_from_input(inp, preset.device, preset.bias),
            active_preset=preset.code,
            device=preset.device,
            bias=preset.bias,
        )

    if _arg_present(args, "preset"):
        raw_preset = _raw(args, "preset") or ""
        preset = fp.get_preset(raw_preset)
        if preset is None:
            error = f"ไม่รู้จัก preset {raw_preset!r} (รองรับ EE01–EE09)"
            result = eng.invalid_result("jfet", "self", [error])
            return RequestState(
                result=result,
                form_values=_empty_form_values("jfet", "self"),
                active_preset=None,
                device="jfet",
                bias="self",
            )

        device, bias = preset.device, preset.bias
        keys = _relevant_keys(device, bias)
        base_values = _form_values_from_input(preset.inputs, device, bias)
        values = dict(base_values)
        errors: list[str] = []
        updates: dict[str, float] = {}
        for key in keys:
            if key not in args:
                continue
            raw = _raw(args, key) or ""
            if raw == "":
                if key == "rg":
                    continue
                errors.append(f"ต้องระบุ {key.upper()}")
                values[key] = ""
                continue
            parsed = _parse_number(raw, key, errors)
            values[key] = raw
            if parsed is not None:
                updates[eng.FIELD_ATTRS[key]] = parsed

        if errors:
            result = eng.invalid_result(device, bias, errors)
            return RequestState(
                result=result,
                form_values=values,
                active_preset=preset.code,
                device=device,
                bias=bias,
            )

        inp = replace(preset.inputs, **updates)
        return RequestState(
            result=eng.analyze(inp),
            form_values=values,
            active_preset=preset.code,
            device=device,
            bias=bias,
        )

    raw_device = _raw(args, "device")
    raw_bias = _raw(args, "bias")
    errors: list[str] = []
    if not raw_device:
        errors.append("ต้องระบุ device")
    if not raw_bias:
        errors.append("ต้องระบุ bias")
    if errors:
        result = eng.invalid_result("jfet", "self", errors)
        return RequestState(
            result=result,
            form_values=_empty_form_values("jfet", "self"),
            active_preset=None,
            device="jfet",
            bias="self",
        )

    device = raw_device.lower()
    bias = raw_bias.lower()
    if (device, bias) not in eng.SUPPORTED_COMBOS:
        supported = ", ".join(f"{d}/{b}" for d, b in eng.SUPPORTED_COMBOS)
        error = f"ไม่รองรับ device/bias: {device}/{bias} (รองรับเฉพาะ: {supported})"
        render_device = device if device in eng.DEVICE_LABELS else "jfet"
        render_bias = bias if bias in eng.BIAS_LABELS else "self"
        result = eng.invalid_result(render_device, render_bias, [error])
        values = _collect_values_without_parsing(render_device, render_bias, args)
        return RequestState(
            result=result,
            form_values=values,
            active_preset=None,
            device=render_device,
            bias=render_bias,
        )

    keys = _relevant_keys(device, bias)
    values: dict[str, str] = {}
    errors = []
    parsed_values: dict[str, float] = {}
    for key in keys:
        if key == "rg":
            raw = _raw(args, key)
            if raw is None or raw == "":
                parsed_values[key] = 1000.0
                values[key] = "1000"
                continue
            parsed = _parse_number(raw, key, errors)
            values[key] = raw
            if parsed is not None:
                parsed_values[key] = parsed
            continue

        raw = _raw(args, key)
        if raw is None or raw == "":
            errors.append(f"ต้องระบุ {key.upper()}")
            values[key] = ""
            continue
        parsed = _parse_number(raw, key, errors)
        values[key] = raw
        if parsed is not None:
            parsed_values[key] = parsed

    if errors:
        result = eng.invalid_result(device, bias, errors)
        return RequestState(
            result=result,
            form_values=values,
            active_preset=None,
            device=device,
            bias=bias,
        )

    inp = eng.CircuitInput(
        device=device,
        bias=bias,
        **{eng.FIELD_ATTRS[key]: parsed_values[key] for key in keys if key in parsed_values},
    )
    return RequestState(
        result=eng.analyze(inp),
        form_values=values,
        active_preset=None,
        device=device,
        bias=bias,
    )


def _collect_values_without_parsing(device: str, bias: str, args) -> dict[str, str]:
    values: dict[str, str] = {}
    for key in _relevant_keys(device, bias):
        raw = _raw(args, key)
        if raw is None or (raw == "" and key == "rg"):
            values[key] = "1000" if key == "rg" else ""
        else:
            values[key] = raw
    return values


def _tabs_context(device: str, bias: str) -> tuple[list[dict], list[dict]]:
    device_tabs = [
        {
            "key": d,
            "label": eng.DEVICE_LABELS[d],
            "code": fp.DEVICE_DEFAULT_PRESET[d],
            "active": d == device,
        }
        for d in ("jfet", "dmos", "emos")
    ]
    bias_tabs = [
        {
            "key": b,
            "label": eng.BIAS_LABELS[b],
            "code": fp.COMBO_PRESET_CODES[(device, b)],
            "active": b == bias,
        }
        for b in eng.BIAS_SUPPORTED.get(device, ())
    ]
    return device_tabs, bias_tabs


def _param_summary(inp: eng.CircuitInput) -> str:
    parts = [
        f"VDD={eng.fmt_num(inp.vdd_v)} V",
        f"RD={eng.fmt_num(inp.rd_kohm)} kΩ",
    ]
    if inp.bias == "fixed":
        parts.append(f"VG={eng.fmt_num(inp.vg_v)} V")
    elif inp.bias == "self":
        parts.append(f"RS={eng.fmt_num(inp.rs_kohm)} kΩ")
    elif inp.bias == "divider":
        parts.extend(
            [
                f"R1={eng.fmt_num(inp.r1_kohm)} kΩ",
                f"R2={eng.fmt_num(inp.r2_kohm)} kΩ",
                f"RS={eng.fmt_num(inp.rs_kohm)} kΩ",
            ]
        )
    elif inp.bias == "feedback":
        parts.append("VG=VD")
    if inp.device in ("jfet", "dmos"):
        parts.append(f"IDSS={eng.fmt_num(inp.idss_ma)} mA")
        parts.append(f"VP={eng.fmt_num(inp.vp_v)} V")
    else:
        parts.append(f"VT={eng.fmt_num(inp.vt_v)} V")
        parts.append(f"K={eng.fmt_num(inp.k_ma_per_v2)} mA/V²")
    return ", ".join(parts)


def _package_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not installed"


def _environment_info() -> dict[str, str]:
    return {
        "python": f"Python {sys.version.split()[0]}",
        "flask": _package_version("Flask"),
        "jinja2": _package_version("Jinja2"),
        "matplotlib": _package_version("matplotlib"),
        "backend": "Agg",
        "platform": f"{py_platform.system()} {py_platform.release()}".strip(),
    }


def build_validation_context() -> dict:
    """Build live validation evidence for the /validation page."""
    checks = fp.check_coverage()
    coverage_by_code = {check.preset.code: check for check in checks}
    consistency = fp.check_consistency()
    limits = fp.check_model_limits()
    worked_examples = [
        {
            "preset": coverage_by_code[code].preset,
            "result": coverage_by_code[code].result,
            "passed": coverage_by_code[code].passed,
            "mismatches": coverage_by_code[code].mismatches,
        }
        for code in ("EE02", "EE06", "EE08")
    ]

    graph_cards: list[dict] = []
    for code in ("EE02", "EE06", "EE09"):
        check = coverage_by_code[code]
        transfer_uri, loadline_uri = fet_plots.render_charts(check.result)
        graph_cards.append(
            {
                "code": code,
                "preset": check.preset,
                "result": check.result,
                "transfer_uri": transfer_uri,
                "loadline_uri": loadline_uri,
            }
        )

    sensitivity_sets: list[dict] = []
    for code, param_key in fp.SENSITIVITY_EVIDENCE:
        check = coverage_by_code[code]
        rows = [
            row
            for row in eng.sensitivity_study(check.result)
            if row.param_key == param_key
        ]
        sensitivity_sets.append(
            {
                "code": code,
                "param_key": param_key,
                "preset": check.preset,
                "result": check.result,
                "rows": rows,
            }
        )

    return {
        "coverage": coverage_by_code,
        "coverage_rows": checks,
        "consistency": consistency,
        "limits": limits,
        "worked_examples": worked_examples,
        "graph_cards": graph_cards,
        "sensitivity_sets": sensitivity_sets,
        "coverage_passed": sum(1 for check in checks if check.passed),
        "consistency_passed": sum(1 for row in consistency if row.passed),
        "limits_passed": sum(1 for item in limits if item.passed),
        "param_summary": _param_summary,
        "environment": _environment_info(),
    }


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index():
        state = resolve_request(request.args)
        transfer_uri, loadline_uri = fet_plots.render_charts(state.result)
        sensitivity = eng.sensitivity_study(state.result)
        device_tabs, bias_tabs = _tabs_context(state.device, state.bias)
        presets = [fp.PRESETS[code] for code in fp.PRESET_CODES]
        form_fields = _make_form_fields(state.device, state.bias, state.form_values)
        return render_template(
            "index.html",
            result=state.result,
            form_values=state.form_values,
            form_fields=form_fields,
            active_preset=state.active_preset,
            device=state.device,
            bias=state.bias,
            device_tabs=device_tabs,
            bias_tabs=bias_tabs,
            presets=presets,
            transfer_uri=transfer_uri,
            loadline_uri=loadline_uri,
            sensitivity=sensitivity,
            fmt_num=eng.fmt_num,
            device_labels=eng.DEVICE_LABELS,
            bias_labels=eng.BIAS_LABELS,
            to_query=eng.to_query,
        )

    @app.get("/validation")
    def validation():
        context = build_validation_context()
        return render_template(
            "validation.html",
            **context,
            fmt_num=eng.fmt_num,
            device_labels=eng.DEVICE_LABELS,
            bias_labels=eng.BIAS_LABELS,
            to_query=eng.to_query,
        )

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
