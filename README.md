# JFET Analyzer — Lab 5 (CLI) และ Lab 06 (Interactive FET Bias & Q-Point Web App)

repository นี้ประกอบด้วยสองส่วนที่ทำงานแยกกันได้:

- **Lab 5 — JFET Self-Bias Analyzer (CLI):** เครื่องมือ command-line สำหรับคำนวณ
  transfer characteristic และ Q-point ของ N-channel JFET self-bias พร้อมกราฟ matplotlib
  (รายละเอียดทั้งหมดด้านล่าง — ยังคงเดิมและผ่าน 29 tests)
- **Lab 06 — Interactive FET Bias & Q-Point Analysis (Web):** Flask web app รองรับ
  JFET, d-MOSFET, e-MOSFET กับ 9 เคส EE01–EE09, แสดง Q-point, node voltages, สมการแทนค่า,
  root rejection, กราฟ 2 ใบจากผลจริง, sensitivity study, model limits และหน้า `/validation`
  ที่คำนวณสดทุกครั้ง (รายละเอียดในหัวข้อ [Lab 06](#lab-06--interactive-fet-bias--q-point-analysis))

---

# Lab 5 — JFET Self-Bias Analyzer (N-channel)

เครื่องมือ CLI ขนาดเล็กสำหรับ Lab 5 ใช้คำนวณ **transfer characteristic** `ID–VGS`
และ **Q-point** ของวงจร N-channel JFET self-bias พร้อมตรวจย่านการทำงานและวาดกราฟ
ด้วย matplotlib

- รับ `VDD, RD, RS, IDSS, VP` (V, kΩ, mA, V)
- แก้สมการ Shockley + `VGS = -ID·RS` และเลือกรากที่ถูกต้องตามฟิสิกส์
- รายงาน `VGSQ, IDQ, VDSQ` และ region (`Saturation` / `Ohmic` / `Invalid` / `Cut-off`)
- เตือนเมื่อ Q-point อยู่นอกขอบเขตที่สมการ saturation ใช้ได้
- วาดกราฟ `ID (mA)` vs `VGS (V)` พร้อม bias line และจุด Q

## Requirements

- Python 3.10 ขึ้นไป
- matplotlib (ติดตั้งผ่าน `requirements.txt`)
- Flask (สำหรับ Lab 06 web app; Lab 5 CLI ใช้แค่ matplotlib)

```powershell
python -m pip install -r requirements.txt
```

## Quick Start (Lab 5 CLI)

```powershell
python jfet_analyzer.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4
```

ตัวอย่าง output:

```text
JFET Self-Bias Analyzer (N-channel)
Inputs: VDD=15 V, RD=2 kOhm, RS=1 kOhm, IDSS=8 mA, VP=-4 V

Quadratic: 0.5000*ID^2 - 5.0000*ID + 8.0000 = 0
Roots: ID = 2.0000 mA, ID = 8.0000 mA
Rejected root: ID = 8.0000 mA (VGS = -8.0000 V outside [VP, 0])
Selected: IDQ = 2.0000 mA (VGSQ = -2.0000 V)

Q-point:
  VGSQ = -2.0000 V
  IDQ  = 2.0000 mA
  VDSQ = 9.0000 V
  Region: Saturation (Pinch-off)
  Check: VDS (9.0000 V) >= VGS - VP (2.0000 V) -> OK

Transfer curve saved: transfer_curve.png
```

กราฟจะถูกบันทึกเป็น `transfer_curve.png` ในโฟลเดอร์ที่รันคำสั่ง
ถ้าต้องการเก็บรวมไว้ใน `outputs/` หรือเปิดหน้าต่างกราฟ:

```powershell
python jfet_analyzer.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4 --plot outputs/transfer_curve_idss8.png
python jfet_analyzer.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4 --show
```

## ตัวอย่างกรณีที่มี Warning

ลด `VDD` ลงเหลือ 6 V (ค่าเดิมอื่น ๆ) จะได้ Q-point ที่อยู่ในย่าน Ohmic:

```powershell
python jfet_analyzer.py --vdd 6 --rd 2 --rs 1 --idss 8 --vp -4 --plot outputs/ohmic_warning_vdd6.png
```

```text
  VDSQ = 0.0000 V
  Region: Ohmic
  Check: VDS (0.0000 V) >= VGS - VP (2.0000 V) -> FAIL
WARNING: Ohmic region - the saturation model is not valid for this Q-point.
```

โปรแกรมยังคำนวณ Q-point ได้ (exit code 0) แต่แสดง `Check ... FAIL` และ WARNING ว่า
สมการ Shockley ที่ใช้เป็นแบบ saturation ไม่ครอบคลุม Q-point นี้ ผู้อ่านต้องไม่ใช้ค่านี้
เป็นคำตอบที่ยืนยันแล้ว

## CLI Options

| Option | หน่วย | เงื่อนไข | Default |
|---|---|---|---|
| `--vdd` | V | `> 0` | required |
| `--rd` | kΩ | `>= 0` | required |
| `--rs` | kΩ | `> 0` | required |
| `--idss` | mA | `> 0` | required |
| `--vp` | V | `< 0`; ถ้าใส่ค่าบวกจะเตือนและใช้ `-VP` | required |
| `--plot` | path | โฟลเดอร์ปลายทางต้องมีอยู่ | `transfer_curve.png` |
| `--show` | — | เปิดหน้าต่างกราฟหลังบันทึก | ปิด |

Exit codes: `0` สำเร็จ, `1` input/model/ไฟล์ผิด, `2` argparse error

## Units and Assumptions

- หน่วยเดียวตลอดระบบ: **V, mA, kΩ** (ไม่มีการผสมหน่วย)
- N-channel JFET, self-bias, gate ต่อ ground, `IG ≈ 0`
- ใช้สมการ Shockley ในย่าน saturation: `ID = IDSS(1 - VGS/VP)²`, `VP ≤ VGS ≤ 0`
- ไม่รวม AC analysis, P-channel, voltage-divider bias หรือ SPICE
- CLI พิมพ์ `kOhm` แทน `kΩ` เพื่อให้ทำงานได้บน Windows console (charmap)

## Tests

```powershell
python -m unittest discover -s tests -v
```

Lab 5 tests: `Ran 29 tests ... OK` — ครอบคลุม transfer curve, Q-point, root filtering,
region check, input validation, การบันทึกกราฟ และ CLI (ยังผ่านครบ 29 รายการในชุดรวม
ของ repo ซึ่งปัจจุบันมี **89 tests ... OK**)

## Project Structure

```text
jfet-analyzer/
├── jfet_analyzer.py              # Lab 5: โปรแกรมหลัก (CLI + model + report + plot)
├── fet_engine.py                 # Lab 06: pure-Python DC bias engine + sensitivity
├── fet_presets.py                # Lab 06: presets EE01–EE09 + validation checks
├── fet_plots.py                  # Lab 06: matplotlib Agg charts → PNG/data URI
├── app.py                        # Lab 06: Flask app + query parser + /validation
├── templates/                    # Lab 06: base.html, index.html, _result.html, _schematic.html, validation.html
├── static/style.css              # Lab 06: local CSS (ไม่มี CDN/framework)
├── scripts/
│   └── export_lab06_graphs.py    # export กราฟจริง outputs/lab06_*.png
├── tests/
│   ├── test_jfet_analyzer.py     # Lab 5: unittest (29 tests)
│   ├── test_fet_engine.py        # Lab 06: engine (24 tests)
│   ├── test_fet_presets.py       # Lab 06: presets/validation (6 tests)
│   ├── test_fet_plots.py         # Lab 06: charts (9 tests)
│   └── test_fet_web.py           # Lab 06: Flask UI (21 tests)
├── docs/
│   ├── ideas.md                  # Before AI + AI review (Lab 5)
│   ├── design.md                 # Lab 5: requirements, I/O contract, data flow, approval
│   ├── architecture.png          # Lab 5: data flow diagram
│   ├── validation.md             # Lab 5: 12 cases: expected vs observed
│   ├── validation-lab06.md       # Lab 06: coverage/consistency/graphs/sensitivity/limits/UI evidence
│   ├── evidence/                 # Lab 06: real browser screenshots
│   └── superpowers/
│       ├── specs/2026-12-22-fet-bias-web-design.md   # Lab 06 design spec (approved)
│       └── plans/2026-12-22-fet-bias-web.md          # Lab 06 implementation plan (8 tasks)
├── outputs/                      # ตัวอย่างกราฟที่รันจริง (Lab 5 + lab06_*.png)
├── requirements.txt              # Flask + matplotlib
└── README.md
```

## Documentation

- [`docs/ideas.md`](docs/ideas.md) — ไอเดียก่อนใช้ AI, scope, และข้อเสนอของ AI ที่รับ/ไม่รับ
- [`docs/design.md`](docs/design.md) — requirements (FR/NFR), acceptance criteria,
  input/output contract, architecture diagram, equations, approval
- [`docs/validation.md`](docs/validation.md) — ตารางตรวจผล J1–J6 พร้อมการคำนวณมือ
- [`docs/superpowers/plans/2026-12-15-jfet-self-bias-analyzer.md`](docs/superpowers/plans/2026-12-15-jfet-self-bias-analyzer.md)
  — implementation plan ที่ใช้สร้างโปรแกรม
- [`docs/validation-lab06.md`](docs/validation-lab06.md) — หลักฐาน Lab 06 (coverage, consistency,
  graphical Q-point, sensitivity, model limits, screenshots)
- [`docs/superpowers/specs/2026-12-22-fet-bias-web-design.md`](docs/superpowers/specs/2026-12-22-fet-bias-web-design.md)
  — Lab 06 design spec
- [`docs/superpowers/plans/2026-12-22-fet-bias-web.md`](docs/superpowers/plans/2026-12-22-fet-bias-web.md)
  — Lab 06 implementation plan

## Evidence (Lab 5)

กราฟที่สร้างจากโปรแกรมจริง (ไม่ใช่ภาพวาดประกอบ):

![Transfer characteristic, IDSS = 8 mA](outputs/transfer_curve_idss8.png)

![Transfer characteristic, IDSS = 4 mA](outputs/transfer_curve_idss4.png)

## Limitations (Lab 5)

แบบจำลองเป็น DC แบบอุดมคติเพื่อการสอน ไม่ได้ยืนยันประสิทธิภาพของอุปกรณ์จริง
ในทุกย่านการทำงาน; เมื่อ Q-point อยู่นอกย่าน saturation โปรแกรมจะเตือนและไม่ถือว่า
ผลนั้นใช้ได้

---

# Lab 06 — Interactive FET Bias & Q-Point Analysis

Web app แบบ local/offline (Flask + HTML form GET + matplotlib PNG data URI) สำหรับวิเคราะห์
DC bias และ Q-point ของ FET 3 ตระกูล: **JFET**, **d-MOSFET**, **e-MOSFET** ครอบคลุม
9 คู่ device–bias (EE01–EE09) เท่านั้น; คู่อื่นตอบ `INVALID` พร้อมรายการคู่ที่รองรับ

## Features

- **9 presets (EE01–EE09)** + custom GET query (`device, bias, vdd, rd, rs, rg, r1, r2, vg, idss, vp, vt, k`)
  พร้อม override บน preset ได้; `rg` optional (default `1000 kΩ`, ไม่มีผล DC), field ที่ไม่เกี่ยวถูก ignore
- **คำนวณสดทุก request (ER-01):** parse → validate → device law + bias relation → quadratic →
  root filter → status → equations/graphs/sensitivity; ไม่มี cache/state จึงไม่มี stale Q-point
- **แสดงผลครบ:** `IDQ, VGSQ, VDSQ, VG, VS, VD`, device/bias, status + region + message,
  warnings/errors, quadratic coefficients, **roots ทุกตัวพร้อม accept/reject reason**,
  **สมการแทนค่าจริง 5 ขั้น**, region check (`PASS`/`FAIL`/`N/A`)
- **Schematic inline SVG ตาม combo:** JFET (gate bar+channel) / MOSFET (gate oxide+channel),
  แสดงเฉพาะ RD/RS/RG/R1/R2/VG/VDD ที่ใช้, Feedback ลาก RG Drain→Gate, node marker/ค่าแรงดัน
  และ caption `IG ≈ 0`
- **5 statuses ชัดเจน (ER-02):** `MODEL_VALID` (Saturation), `WARNING_OHMIC` (Ohmic — warning
  ไม่ยืนยันผล), `CUTOFF` (IDQ=0), `INVALID` (input/combo/domain ผิด — ไม่มี Q/กราฟ),
  `NO_PHYSICAL_ROOT` (ไม่มีรากทางกายภาพ — ไม่มี Q แต่ยังมีกราฟ curve/bias + rejected root)
- **กราฟ 2 ใบจากผลจริง (ER-04):** Transfer Characteristic × Bias Line และ DC Drain Load Line
  + จุด Q (และ warning/no-Q marker ตามสถานะ) พร้อม caption อธิบายจุดตัด/Q — matplotlib
  backend `Agg`, thread lock, ปิด figure ทุกครั้ง; JFET curve จบที่ `VGS = 0`
- **Sensitivity Study:** perturb ทีละพารามิเตอร์ (VDD ±10%; Self/Divider RS ±20%;
  Fixed VG ±1 V; Divider R2 ±10%; Feedback RD ±20%; e-MOSFET VT ±10%, K ±10%)
  แสดง **ΔIDQ / ΔVDSQ** + status + ทิศทาง และลิงก์ query ที่ analyze กลับได้ค่าเดียวกัน
- **หน้า `/validation` (คำนวณสด):** Coverage EE01–EE09, Equation Consistency residuals,
  worked examples 3 ตระกูล (EE02/EE06/EE08), 6 กราฟหลักฐานพร้อม caption, sensitivity
  (ΔIDQ/ΔVDSQ), Model Limits LIM-1…LIM-5, environment + Reproduce commands
- **ไม่มี JavaScript framework / CDN** — CSS ภายใน `static/style.css`; ทำงาน offline ได้

## Requirements & Run

- Python 3.10 ขึ้นไป
- `Flask>=3.0,<4`, `matplotlib>=3.5,<4` (ตาม `requirements.txt`)

```powershell
python -m pip install -r requirements.txt
python app.py
```

เปิดใช้งาน:

- Analyzer: `http://127.0.0.1:5000/` (ไม่มี query → preset EE02)
- Validation: `http://127.0.0.1:5000/validation`
- ตัวอย่าง query: `/?preset=EE03`, `/?preset=EE02&rs=2`, `/?preset=EE07&rd=4`,
  `/?device=emos&bias=divider&vdd=15&rd=2&rs=0.5&r1=200&r2=100&vt=2&k=0.5`

## Units, Equations & Assumptions

- หน่วยเดียวตลอดระบบ: **V, mA, kΩ** และ `K` เป็น **mA/V²** (`[mA]·[kΩ] = [V]` ไม่ต้องคูณ 1000)
- โหนดแรงดันอ้าง ground; `IG ≈ 0` (RG ไม่มีผล DC; divider ไม่มี DC loading)
- **JFET / d-MOSFET (Shockley):** `ID = IDSS·(1 − VGS/VP)²`, `IDSS > 0`, `VP < 0`
  - JFET domain `VP ≤ VGS ≤ 0`; `VGS ≤ VP` → Cutoff; `VGS > 0` → INVALID (gate forward bias)
  - d-MOSFET domain `VGS ≥ VP` (รวม VGS บวก)
- **e-MOSFET (square law):** `ID = K·(VGS − VT)²`, `VT > 0`, `K > 0`; `VGS ≤ VT` → Cutoff
- **Bias relations:** Fixed `VGS = VG`; Self `VGS = −ID·RS`; Divider
  `VG = VDD·R2/(R1+R2)`, `VGS = VG − ID·RS`; Feedback `VG = VD`, `VGS = VDD − ID·RD`
- **Region check:** Saturation เมื่อ `VDS ≥ VGS − Vth` (`Vth = VP` หรือ `VT`); ถ้าไม่ผ่าน
  → `WARNING_OHMIC` (ไม่ยืนยันผล); `VDS < 0` หลังคัดราก → `NO_PHYSICAL_ROOT`
- ราก quadratic แก้ด้วย stable formula เลือกรากที่ผ่านเงื่อนไข ID ต่ำสุด; รากอื่นแสดงเหตุผล reject

## Presets EE01–EE09

ค่าอ้างอิงที่ตรวจแล้วตรงกับ engine 9/9 (รายละเอียดหลักฐานใน [`docs/validation-lab06.md`](docs/validation-lab06.md)):

| Code | Device | Bias | Inputs (V, mA, kΩ, mA/V²) | Q-point (IDQ mA / VGSQ V / VDSQ V) | Status / Region |
|---|---|---|---|---|---|
| EE01 | JFET | Fixed | VDD=15, RD=2, RG=1000, VG=−2, IDSS=8, VP=−4 | 2.0000 / −2.0000 / 11.0000 | MODEL_VALID / Saturation |
| EE02 | JFET | Self | VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4 | 2.0000 / −2.0000 / 9.0000 | MODEL_VALID / Saturation |
| EE03 | JFET | Divider | VDD=15, RD=1, RS=1, R1=400, R2=100, IDSS=8, VP=−4 | 4.1270 / −1.1270 / 6.7460 | MODEL_VALID / Saturation |
| EE04 | d-MOSFET | Fixed | VDD=15, RD=0.5, RG=1000, VG=1, IDSS=8, VP=−4 | 12.5000 / 1.0000 / 8.7500 | MODEL_VALID / Saturation |
| EE05 | d-MOSFET | Self | VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4 | 2.0000 / −2.0000 / 9.0000 | MODEL_VALID / Saturation |
| EE06 | d-MOSFET | Divider | VDD=15, RD=0.5, RS=0.2, R1=400, R2=100, IDSS=8, VP=−4 | 11.2660 / 0.7468 / 7.1138 | MODEL_VALID / Saturation |
| EE07 | e-MOSFET | Fixed | VDD=15, RD=2, RG=1000, VG=4, VT=2, K=1 | 4.0000 / 4.0000 / 7.0000 | MODEL_VALID / Saturation |
| EE08 | e-MOSFET | Divider | VDD=15, RD=2, RS=0.5, R1=200, R2=100, VT=2, K=0.5 | 2.0000 / 4.0000 / 10.0000 | MODEL_VALID / Saturation |
| EE09 | e-MOSFET | Feedback | VDD=12, RD=2, RG=1000, VT=2, K=1 | 4.0000 / 4.0000 / 4.0000 | MODEL_VALID / Saturation |

Model-limit demos ที่แสดงในหน้า `/validation`:

| Limit | Demo | Expected status |
|---|---|---|
| LIM-1 | EE07 + `VG=1` (< VT=2) | CUTOFF |
| LIM-2 | EE02 + `VDD=6` | WARNING_OHMIC |
| LIM-3 | EE01 + `VG=+1` | INVALID |
| LIM-4 | EE04 + `VG=−5` (< VP=−4) | CUTOFF |
| LIM-5 | EE07 + `RD=4` | NO_PHYSICAL_ROOT |

## Tests (Lab 5 + Lab 06)

```powershell
python -m unittest discover -s tests -v
```

ผลปัจจุบัน: **`Ran 89 tests ... OK`** — Lab 5 29 tests + Lab 06 ใหม่ 60 tests
(engine 24, presets/validation 6, plots 9, web UI 21) ใช้ `unittest` เท่านั้น

## Validation Evidence (Lab 06)

- [`docs/validation-lab06.md`](docs/validation-lab06.md) — Coverage EE01–EE09 (9/9 PASS),
  Equation Consistency (9/9 PASS), worked examples 3 ตระกูล, graphs 6 ใบ, sensitivity,
  Model Limits LIM-1…LIM-5 (5/5 PASS), UI evidence + limitations
- หน้า `http://127.0.0.1:5000/validation` — คำนวณสดทุกครั้ง (ไม่ใช่ค่าคงที่)
- กราฟจริงจาก engine (`python scripts/export_lab06_graphs.py`):

| Case | Transfer × Bias | DC Drain Load Line |
|---|---|---|
| EE02 | ![EE02 transfer](outputs/lab06_ee02_transfer.png) | ![EE02 load line](outputs/lab06_ee02_loadline.png) |
| EE06 | ![EE06 transfer](outputs/lab06_ee06_transfer.png) | ![EE06 load line](outputs/lab06_ee06_loadline.png) |
| EE09 | ![EE09 transfer](outputs/lab06_ee09_transfer.png) | ![EE09 load line](outputs/lab06_ee09_loadline.png) |

- Screenshots จาก Flask server จริง (Chromium عبر OpenCode browser):
  [`docs/evidence/lab06_index_ee02.png`](docs/evidence/lab06_index_ee02.png),
  [`lab06_index_ee03_divider.png`](docs/evidence/lab06_index_ee03_divider.png),
  [`lab06_index_ohmic_warning.png`](docs/evidence/lab06_index_ohmic_warning.png),
  [`lab06_index_invalid.png`](docs/evidence/lab06_index_invalid.png),
  [`lab06_index_no_root.png`](docs/evidence/lab06_index_no_root.png),
  [`lab06_validation.png`](docs/evidence/lab06_validation.png) (full page),
  [`lab06_validation_top.png`](docs/evidence/lab06_validation_top.png) (top viewport)

## Limitations (Lab 06 Ideal Model)

- เป็น **DC ideal saturation model** เพื่อการสอน: ไม่มี channel-length modulation,
  temperature effect, leakage, parasitic capacitance/inductance, noise, breakdown,
  P-channel, AC/transient หรือ SPICE
- รองรับเฉพาะ 9 คู่ device–bias ที่ระบุ; คู่อื่น `INVALID`
- Ohmic result เป็น `WARNING_OHMIC` + warning + `Check FAIL` — ไม่ยืนยัน Q-point และไม่คำนวณ
  ด้วยสมการ Ohmic; `INVALID`/`NO_PHYSICAL_ROOT` ไม่มี Q; `CUTOFF` เป็นสถานะที่ IDQ=0
- Sensitivity เป็น single-parameter perturbation ตาม spec §10 (ไม่ใช่ Monte Carlo/worst-case);
  `RG` ไม่มีผล DC จึงไม่ถูก perturb
- JFET/d-MOSFET divider bias ไม่สามารถเกิด cutoff ได้เมื่อ `VDD, R1, R2 > 0` เพราะ `VG > 0 > VP`
  เสมอ (e-MOSFET divider cutoff เป็นไปได้และมี test แล้ว)
- ตัวเลขแสดง 4 ตำแหน่งทศนิยม (normalize `-0.0000` → `0.0000`); residual ตรวจที่ 1e-6

## Verification Snapshot (Lab 06)

- **Repo:** `https://github.com/pleng4995-cloud/jfet-analyzer.git`
- **Commit ที่ตรวจ (โค้ด Lab 06 ก่อน commit เอกสาร/หลักฐานนี้):**
  `cc56c12cd9c83e244a7d737fe88a36a88db6793a` (`cc56c12`)
- **Commit ตั้งต้น Lab 5 (baseline ที่ไม่ถูกแก้):**
  `5982d3330c9e2af663794a016a4a525685456684` (`5982d33`)
- **Regression:** `Ran 89 tests ... OK` (Lab 5 29 tests ผ่านครบ; protected files
  `jfet_analyzer.py`, `tests/test_jfet_analyzer.py`, `docs/design.md`, `docs/validation.md`
  ไม่มีการเปลี่ยนแปลง)
- **Environment ที่รัน:** Windows, Python 3.10.11, Flask 3.1.3, Jinja2 3.1.6, matplotlib 3.10.9
