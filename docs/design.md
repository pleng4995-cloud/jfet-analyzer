# Design — JFET Self-Bias Analyzer (N-channel)

## 1. Intent

สร้าง CLI Python ขนาดเล็กสำหรับนักศึกษา EE ใช้ตรวจจุดทำงาน DC ของวงจร **N-channel JFET self-bias** และดู **transfer characteristic (ID vs VGS)** พร้อมจุด Q เพื่อลดเวลาและความผิดพลาดจากการแก้สมการ Shockley ด้วยมือ

## 2. Goals / Non-goals / Anti-goals

### Goals
- รับค่า `VDD`, `RD`, `RS`, `IDSS`, `VP` แล้วคำนวณ `VGSQ`, `IDQ`, `VDSQ`
- เลือกรากสมการกำลังสองที่ถูกต้องตามฟิสิกส์ (ไม่ใช่แค่รากที่คำนวณได้)
- ตรวจ model validity และรายงานย่านการทำงาน (Saturation/Pinch-off, Ohmic, Invalid)
- แสดงกราฟ transfer characteristic พร้อม bias line และจุด Q ด้วย matplotlib
- แสดงหน่วย (V, mA, kΩ) อย่างชัดเจนใน input/output

### Non-goals (Out-of-Scope)
- Voltage-divider bias และ P-channel JFET
- AC analysis (gm, Av), frequency response, small-signal model
- ngspice, web UI, database, GUI
- Temperature effects และ non-ideal JFET models
- อ่าน datasheet อัตโนมัติ (OCR/ไฟล์)

### Anti-goals
- **ห้าม**คืนรากที่อยู่ในช่วงคณิตศาสตร์แต่หลุดช่วงฟิสิกส์ (เช่น `VGS < VP`) โดยไม่แจ้ง
- **ห้าม**รายงาน Q-point โดยไม่ตรวจ region
- **ห้าม**ซ่อนสมมติฐานหน่วยหรือสมมติฐาน saturation
- **ห้าม**แตะหรือคัดลอก repo BJT เดิม

## 3. Constraints

- Python 3.10.11, matplotlib 3.10.9, numpy 2.2.6 (transitive dependency ของ matplotlib)
- ไม่ติดตั้ง pytest — ใช้ `unittest` จาก stdlib
- เป็น CLI/notebook PoC ไฟล์เดียว + test file
- หน่วยภายใน: **V, mA, kΩ** (ตรงกับ datasheet)
- เวลาทำ Lab 5: 3 ชั่วโมง

## 4. Approaches Considered

| Approach | ข้อดี | ข้อเสีย | สรุป |
|---|---|---|---|
| **A. Single-file CLI + matplotlib** | เรียบง่าย, test ได้, ตรง lab, dependency น้อย | UI เป็น text | **เลือก** |
| B. Jupyter notebook | เห็นผลทีละ cell, เหมาะสำรวจ | test/automate ยากกว่า, ไม่เป็น CLI | ไม่เลือก |
| C. Modular package + web UI | ขยายต่อง่าย | เกิน scope, ใช้เวลา setup | ไม่เลือก |
| D. ngspice cross-check | แม่นเชิง simulation | dependency/setup เพิ่ม, เกิน PoC | ไม่เลือก |

**เหตุผลที่เลือก A:** งานนี้มี path การคำนวณเดียว (self-bias N-channel) และ output หลักคือตารางผล + กราฟหนึ่งเส้น; CLI ไฟล์เดียวทำให้รันซ้ำและเขียน test ได้ตรงไปตรงมา ที่เหลือ (B–D) เพิ่มความซับซ้อนโดยไม่เพิ่มคุณค่าต่อ Lab 5

## 5. Data Flow

```mermaid
flowchart LR
    A[CLI args] --> B[validate_inputs]
    B --> C[solve_qpoint]
    C --> D[classify_region]
    C --> E[transfer_curve]
    D --> F[format_report]
    E --> G[plot_transfer]
    F --> H[stdout]
    G --> I[transfer_curve.png]
```

แบบข้อความ:

```
CLI args
  │
  ▼
validate_inputs() ──► JFETInputs (V, mA, kΩ)
  │
  ▼
solve_qpoint() ──► QPoint(vgsq, idq, vdsq, region, roots)
  │        │
  │        └── classify_region()
  ▼
transfer_curve() ──► (vgs_list, id_list)
  │
  ▼
plot_transfer() ──► transfer_curve.png
  │
  ▼
format_report() ──► stdout
```

## 6. Module Boundaries

ไฟล์: `jfet_analyzer.py`

| Function / Class | Input | Output | Responsibility |
|---|---|---|---|
| `JFETInputs` (dataclass) | `vdd_v`, `rd_kohm`, `rs_kohm`, `idss_ma`, `vp_v` | — | เก็บค่าที่ normalize แล้ว พร้อมหน่วยในชื่อ |
| `QPoint` (dataclass) | — | `vgsq_v`, `idq_ma`, `vdsq_v`, `region`, `roots_ma`, `selected_root_ma` | ผลลัพธ์ทั้งหมดของ Q-point |
| `validate_inputs(...)` | ค่าดิบจาก CLI | `JFETInputs` | ตรวจช่วงค่า, แปลง `VP` บวกเป็นลบพร้อม warning |
| `solve_qpoint(inputs)` | `JFETInputs` | `QPoint` | สร้างสมการกำลังสอง, แก้, กรองราก, คำนวณ VDS, เรียก `classify_region` |
| `classify_region(vds_v, vgs_v, vp_v)` | แรงดัน | `str` | คืน `Saturation (Pinch-off)`, `Ohmic`, `Cut-off`, หรือ `Invalid` |
| `transfer_curve(vp_v, idss_ma, n=201)` | พารามิเตอร์ JFET | `(list[float], list[float])` | สร้างจุด `VGS` จาก `VP` ถึง `0` และ `ID` ตาม Shockley |
| `plot_transfer(vgs, id_curve, qpoint, rs_kohm, path, show)` | ข้อมูลกราฟ | `None` | วาด transfer curve + bias line + Q-point, save/show |
| `format_report(inputs, qpoint)` | ผลลัพธ์ | `str` | จัดข้อความรายงานพร้อมหน่วย |
| `main(argv=None)` | CLI args | `int` | Orchestration + exit code |

**หลักการ:** ทุกฟังก์ชันคำนวณเป็น pure function ยกเว้น `plot_transfer` และ `main`; ชื่อตัวแปรลงท้ายด้วยหน่วย (`_v`, `_ma`, `_kohm`) เพื่อกัน unit bug

## 7. Equations and Units

### 7.1 Self-bias

- Gate ต่อลง ground ผ่าน RG (กระแส gate ≈ 0)
- Source อยู่ที่ `ID * RS`
- ดังนั้น:

```
VGS = -ID * RS          [V] = [mA] * [kΩ]
```

### 7.2 Shockley (saturation region)

```
ID = IDSS * (1 - VGS / VP)^2        [mA]
```

ใช้ได้เมื่อ `VP ≤ VGS ≤ 0` (N-channel, `VP < 0`)

### 7.3 Quadratic in ID

แทน `VGS = -ID * RS`:

```
ID = IDSS * (1 + ID * RS / VP)^2
```

ให้ `a = RS / VP` [1/mA], จะได้:

```
IDSS*a^2 * ID^2 + (2*IDSS*a - 1) * ID + IDSS = 0
```

Coefficients:

```
A = IDSS * a^2
B = 2 * IDSS * a - 1
C = IDSS
D = B^2 - 4*A*C
ID = (-B ± sqrt(D)) / (2*A)
```

### 7.4 Root Selection

รับเฉพาะรากที่:

```
ID > 0
VGS = -ID * RS
VP ≤ VGS ≤ 0
ID ≤ IDSS
```

รากที่ให้ `VGS < VP` เป็น **spurious root** (คำตอบทางคณิตศาสตร์แต่ไม่ใช่ย่านทำงานจริง) ต้อง reject และรายงานให้เห็น

### 7.5 Drain-Source Voltage

```
VDS = VDD - ID * (RD + RS)       [V]
```

### 7.6 Region Classification

```
if VDS < 0:                 region = "Invalid (VDS < 0)"
elif VGS <= VP:             region = "Cut-off"
elif VDS >= VGS - VP:       region = "Saturation (Pinch-off)"
else:                       region = "Ohmic"
```

**หมายเหตุสำคัญ:** ใน self-bias ปกติจะไม่เกิด Cut-off เพราะ `VGS = -ID*RS → 0` เมื่อ `ID → 0` แต่ Cut-off ต้อง `VGS ≤ VP < 0`; โปรแกรมยังคงเช็กไว้เป็น guard และถ้าพบจะรายงานตามจริง

**Model validity:** ถ้าผลออกเป็น Ohmic แสดงว่า Q-point ที่คำนวณจากสมการ saturation ไม่ใช่จุดทำงานจริงในย่าน ohmic — โปรแกรมต้องเตือนว่า "saturation model not valid" ไม่ใช่รายงานเงียบ ๆ

## 8. CLI Contract

```text
python jfet_analyzer.py --vdd 20 --rd 2 --rs 1 --idss 8 --vp -4
```

| Argument | หน่วย | เงื่อนไข | Default |
|---|---|---|---|
| `--vdd` | V | `> 0` | required |
| `--rd` | kΩ | `>= 0` | required |
| `--rs` | kΩ | `> 0` | required |
| `--idss` | mA | `> 0` | required |
| `--vp` | V | `< 0` (ถ้าใส่บวกจะแปลงเป็นลบพร้อม warning) | required |
| `--plot` | path | — | `transfer_curve.png` |
| `--show` | flag | — | ปิด; ถ้าเปิดจะแสดงหน้าต่างกราฟหลัง save |

Exit codes:
- `0` สำเร็จ
- `1` input ไม่ถูกต้อง หรือแก้สมการไม่ได้
- `2` argparse usage error

ตัวอย่าง output:

```text
JFET Self-Bias Analyzer (N-channel)
Inputs: VDD=20 V, RD=2 kΩ, RS=1 kΩ, IDSS=8 mA, VP=-4 V

Quadratic: 0.5000*ID^2 - 5.0000*ID + 8.0000 = 0
Roots: ID = 2.0000 mA, 8.0000 mA
Selected: IDQ = 2.0000 mA (VGSQ = -2.0000 V)
Rejected root: ID = 8.0000 mA (VGS = -8.0000 V < VP = -4 V)

Q-point:
  VGSQ = -2.0000 V
  IDQ  =  2.0000 mA
  VDSQ = 14.0000 V
  Region: Saturation (Pinch-off)
  Check: VDS (14.0000 V) >= VGS - VP (2.0000 V) -> OK

Transfer curve saved: transfer_curve.png
```

## 9. Error Handling / Edge Cases

| Case | Behavior |
|---|---|
| `IDSS <= 0` | error: `IDSS must be > 0` |
| `VP >= 0` | ถ้า `> 0` แปลงเป็น `-VP` + warning; ถ้า `= 0` error |
| `RS <= 0` | error: `RS must be > 0` |
| `VDD <= 0` | error: `VDD must be > 0` |
| `RD < 0` | error: `RD must be >= 0` |
| `D < 0` | error: `No real solution` (ปกติไม่เกิดกับ input ที่ถูกต้อง) |
| ไม่มีรากที่ผ่าน filter | error: `No physical Q-point under saturation model` |
| `VDS < 0` | รายงาน `Invalid (VDS < 0)` + เตือนให้ตรวจ `VDD`, `RD`, `RS` |
| ผลออก Ohmic | รายงาน Q-point + เตือนว่า saturation model ไม่ valid |
| `matplotlib` import ไม่ได้ | error พร้อมบอกให้ติดตั้ง `matplotlib` |

## 10. Plot Specification

- แกน X: `VGS (V)` ช่วง `[VP, 0]`
- แกน Y: `ID (mA)` ช่วง `[0, max(IDSS, -VP/RS) * 1.1]`
- เส้นที่ 1: transfer characteristic `ID = IDSS*(1 - VGS/VP)^2`
- เส้นที่ 2: bias line `ID = -VGS/RS`
- จุด Q: marker `o` พร้อม annotation `(VGSQ, IDQ)`
- title: `N-channel JFET Self-Bias — Transfer Characteristic`
- grid, legend, save ที่ `transfer_curve.png` (หรือ `--plot PATH`)
- เมื่อไม่ใช้ `--show` ให้ใช้ matplotlib backend `Agg` เพื่อให้ save ไฟล์ได้ใน environment ที่ไม่มีจอ

## 11. Test Plan (unittest)

ไฟล์: `tests/test_jfet_analyzer.py`

| # | Test | Input | Expected |
|---|---|---|---|
| 1 | Transfer endpoints | `VP=-4, IDSS=8` | `ID(VP)=0`, `ID(0)=8` |
| 2 | Hand-computed Q-point | `VDD=20, RD=2, RS=1, IDSS=8, VP=-4` | `VGSQ=-2`, `IDQ=2`, `VDSQ=14`, `Saturation` |
| 3 | Spurious root rejected | same as #2 | roots มี `2` และ `8`; selected = `2`; root `8` ถูก reject |
| 4 | Ohmic region | `VDD=7` (อื่นเหมือน #2) | `VDSQ=1`, `Ohmic` + warning |
| 5 | Invalid VDS | `VDD=5` | `VDSQ=-1`, `Invalid (VDS < 0)` |
| 6 | Boundary saturation | `VDD=8` | `VDSQ=2`, `Saturation` |
| 7 | Input validation | `IDSS=0`, `RS=0`, `VDD=0`, `RD=-1` | raise `ValueError` |
| 8 | VP positive normalized | `VP=4` | normalize เป็น `-4` + warning |
| 9 | CLI smoke test | subprocess รัน example | exit `0`, output มี `VGSQ`, `IDQ`, `VDSQ` |
| 10 | Plot file created | `--plot tmp.png` | ไฟล์ `tmp.png` ถูกสร้าง |

## 12. Implementation Order (Transfer → Self-Bias)

1. `transfer_curve()` + test #1
2. `solve_qpoint()` + tests #2, #3
3. `classify_region()` + tests #4, #5, #6
4. `validate_inputs()` + tests #7, #8
5. `format_report()` + CLI + test #9
6. `plot_transfer()` + test #10
7. End-to-end manual run + ตรวจกราฟด้วยตา

## 13. What's Left to the Builder

- รูปแบบข้อความรายงาน (ความละเอียดทศนิยม, การเว้นบรรทัด)
- ความสวยงามของกราฟ (สี, marker, annotation)
- จะแยก `jfet_analyzer.py` เป็น module เพิ่มหรือไม่ (design นี้เลือกไฟล์เดียว)
- จะเพิ่ม `README` วิธีรันหรือไม่ (ยังไม่อยู่ใน scope ของ design นี้)

## 14. Approval

Design นี้ต้องได้รับการตรวจและอนุมัติจากนักศึกษาก่อนเริ่มเขียนโค้ด (Step 4) — โดยเฉพาะ:
- สมการและเงื่อนไข root selection
- นิยาม region และการเตือนเมื่อ Ohmic
- หน่วย V/mA/kΩ
- CLI arguments และ output format
