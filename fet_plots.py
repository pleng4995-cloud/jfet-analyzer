"""Matplotlib PNG charts for Lab 06 FET bias analysis (Agg backend)."""

from __future__ import annotations

import base64
import io
import threading

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from fet_engine import (  # noqa: E402
    AnalyzeResult,
    STATUS_NO_PHYSICAL_ROOT,
    STATUS_WARNING_OHMIC,
    bias_constants,
    device_law_ma,
    effective_rs_kohm,
    fmt_num,
)

_PLOT_LOCK = threading.Lock()


def _device_label(result: AnalyzeResult) -> str:
    inp = result.inputs
    if inp is None:
        return "FET"
    return {"jfet": "JFET", "dmos": "d-MOSFET", "emos": "e-MOSFET"}.get(
        inp.device, "FET"
    )


def _bias_label(result: AnalyzeResult) -> str:
    inp = result.inputs
    if inp is None:
        return "Bias"
    return {
        "fixed": "Fixed Bias",
        "self": "Self Bias",
        "divider": "Divider Bias",
        "feedback": "Feedback Bias",
    }.get(inp.bias, "Bias")


def _sample_curve(result: AnalyzeResult, x_min: float, x_max: float) -> tuple[list[float], list[float]]:
    inp = result.inputs
    assert inp is not None
    xs = [x_min + (x_max - x_min) * i / 240.0 for i in range(241)]
    ys = [device_law_ma(inp, x) for x in xs]
    return xs, ys


def _draw_transfer(ax, result: AnalyzeResult) -> None:
    inp = result.inputs
    assert inp is not None
    a, b = bias_constants(inp)
    vth = result.vth_v if result.vth_v is not None else (
        inp.vp_v if inp.device in ("jfet", "dmos") else inp.vt_v
    )
    vgsq = result.vgsq_v
    idq = result.idq_ma

    if inp.device == "jfet":
        x_min = min(inp.vp_v, a, vgsq if vgsq is not None else inp.vp_v) - 0.2
        x_max = 0.25
        if result.status == STATUS_NO_PHYSICAL_ROOT and result.roots:
            x_min = min(x_min, min(r.vgs_v for r in result.roots) - 0.5)
            x_max = max(x_max, max(r.vgs_v for r in result.roots) + 0.5)
    elif inp.device == "dmos":
        x_min = min(inp.vp_v, a, vgsq if vgsq is not None else inp.vp_v) - 0.2
        x_max = max(
            0.5,
            a + 0.5,
            (vgsq + 0.5) if vgsq is not None else 0.0,
        )
        if result.status == STATUS_NO_PHYSICAL_ROOT and result.roots:
            x_min = min(x_min, min(r.vgs_v for r in result.roots) - 0.5)
            x_max = max(x_max, max(r.vgs_v for r in result.roots) + 0.5)
    else:
        x_min = min(inp.vt_v, vgsq if vgsq is not None else inp.vt_v)
        x_max = max(
            inp.vt_v + 1.5,
            (vgsq + 1.0) if vgsq is not None else (inp.vt_v + 1.5),
        )
        if result.status == STATUS_NO_PHYSICAL_ROOT and result.roots:
            x_min = min(x_min, min(r.vgs_v for r in result.roots) - 0.5)
            x_max = max(x_max, max(r.vgs_v for r in result.roots) + 0.5)
    if x_max - x_min < 0.25:
        x_max = x_min + 0.25

    xs, ys = _sample_curve(result, x_min, x_max)
    max_y = max([max(ys, default=0.0), idq if idq is not None else 0.0, 0.1])
    if inp.device in ("jfet", "dmos"):
        max_y = max(max_y, inp.idss_ma)
    y_max = max_y * 1.15

    if inp.device in ("jfet", "dmos"):
        curve_label = "Device: IDSS(1 - VGS/VP)^2"
    else:
        curve_label = "Device: K(VGS - VT)^2"

    ax.plot(xs, ys, color="#1f77b4", linewidth=2.0, label=curve_label)

    if abs(b) <= 1e-15:
        ax.axvline(a, color="#d62728", linestyle="-", linewidth=1.6, label="Bias line")
    else:
        bias_x = [a - b * y_max, a]
        bias_y = [y_max, 0.0]
        ax.plot(bias_x, bias_y, color="#d62728", linewidth=1.6, label="Bias line")

    ax.axvline(
        vth,
        color="#7f7f7f",
        linestyle="--",
        linewidth=1.0,
        label="VGS = VP" if inp.device in ("jfet", "dmos") else "VGS = VT",
    )

    if idq is not None and vgsq is not None:
        ax.scatter(
            [vgsq],
            [idq],
            color="#ff7f0e",
            edgecolor="black",
            s=55,
            zorder=5,
            label="Q-point",
        )
        ax.annotate(
            f"Q ({fmt_num(vgsq)}, {fmt_num(idq)})",
            xy=(vgsq, idq),
            xytext=(8, 10),
            textcoords="offset points",
            fontsize=8,
            color="#333333",
        )

    if result.status == STATUS_NO_PHYSICAL_ROOT:
        if result.roots:
            for idx, root in enumerate(result.roots):
                ax.scatter(
                    [root.vgs_v],
                    [root.id_ma],
                    marker="x",
                    color="#9467bd",
                    s=55,
                    zorder=5,
                    label="Rejected root" if idx == 0 else None,
                )
                ax.annotate(
                    f"rejected ID={fmt_num(root.id_ma, 2)} mA",
                    xy=(root.vgs_v, root.id_ma),
                    xytext=(6, 6),
                    textcoords="offset points",
                    fontsize=7,
                    color="#555555",
                )
        ax.text(
            0.02,
            0.93,
            "No physical Q-point",
            transform=ax.transAxes,
            fontsize=10,
            fontweight="bold",
            color="#8b0000",
        )
    elif result.status == STATUS_WARNING_OHMIC:
        ax.text(
            0.02,
            0.90,
            "WARNING: Ohmic region - saturation model not valid",
            transform=ax.transAxes,
            fontsize=8.5,
            color="#b22222",
        )

    ax.set_xlim(x_min, x_max)
    ax.set_ylim(0.0, y_max)
    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.set_title(
        f"Transfer Characteristic x Bias Line - "
        f"{_device_label(result)} {_bias_label(result)}"
    )
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=7)


def _draw_loadline(ax, result: AnalyzeResult) -> None:
    inp = result.inputs
    assert inp is not None
    vdd = inp.vdd_v
    rs_eff = effective_rs_kohm(inp)
    denom = inp.rd_kohm + rs_eff
    i_max = vdd / denom if denom > 0.0 else vdd
    idq = result.idq_ma
    vdsq = result.vdsq_v

    y_max = max(i_max, idq if idq is not None else 0.0, 0.1) * 1.15
    ax.plot(
        [vdd, 0.0],
        [0.0, i_max],
        color="#1f77b4",
        linewidth=2.0,
        label="Load line",
    )

    if idq is not None and vdsq is not None:
        ax.vlines(vdsq, 0.0, idq, color="#888888", linestyle="--", linewidth=0.9)
        ax.hlines(idq, 0.0, vdsq, color="#888888", linestyle="--", linewidth=0.9)
        ax.scatter(
            [vdsq],
            [idq],
            color="#ff7f0e",
            edgecolor="black",
            s=55,
            zorder=5,
            label="Q-point",
        )
        ax.annotate(
            f"Q ({fmt_num(vdsq)}, {fmt_num(idq)})",
            xy=(vdsq, idq),
            xytext=(8, 10),
            textcoords="offset points",
            fontsize=8,
            color="#333333",
        )

    if result.status == STATUS_NO_PHYSICAL_ROOT:
        ax.text(
            0.02,
            0.93,
            "No physical Q-point",
            transform=ax.transAxes,
            fontsize=10,
            fontweight="bold",
            color="#8b0000",
        )
    elif result.status == STATUS_WARNING_OHMIC:
        ax.text(
            0.02,
            0.90,
            "WARNING: Ohmic region - saturation model not valid",
            transform=ax.transAxes,
            fontsize=8.5,
            color="#b22222",
        )

    ax.set_xlim(0.0, vdd * 1.05)
    ax.set_ylim(0.0, y_max)
    ax.set_xlabel("VDS (V)")
    ax.set_ylabel("ID (mA)")
    ax.set_title(
        f"DC Drain Load Line - {_device_label(result)} {_bias_label(result)}"
    )
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=7)


def _render_png(result: AnalyzeResult, draw_fn) -> bytes:
    if not result.plot_ready or result.inputs is None:
        raise ValueError("chart is not available for this result")
    with _PLOT_LOCK:
        fig, ax = plt.subplots(figsize=(8.0, 4.6))
        try:
            draw_fn(ax, result)
            buf = io.BytesIO()
            fig.savefig(
                buf,
                format="png",
                bbox_inches="tight",
                dpi=110,
                facecolor="white",
            )
            return buf.getvalue()
        finally:
            plt.close(fig)


def transfer_chart_png(result: AnalyzeResult) -> bytes:
    """Render Graph A (Transfer Characteristic x Bias Line) as PNG bytes."""
    return _render_png(result, _draw_transfer)


def loadline_chart_png(result: AnalyzeResult) -> bytes:
    """Render Graph B (DC Drain Load Line) as PNG bytes."""
    return _render_png(result, _draw_loadline)


def png_data_uri(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def render_charts(result: AnalyzeResult) -> tuple[str | None, str | None]:
    """Return two PNG data URIs, or (None, None) when plot_ready is false."""
    if not result.plot_ready:
        return (None, None)
    return (
        png_data_uri(transfer_chart_png(result)),
        png_data_uri(loadline_chart_png(result)),
    )
