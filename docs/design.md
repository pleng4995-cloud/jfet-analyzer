# Design — JFET Self-Bias Analyzer (N-channel)

> เอกสารนี้เป็น Design ของ Lab 5 (N-channel JFET transfer characteristic + self-bias)
> Requirements ใน §4–§6 เขียนจากหมายเหตุ **Before AI** ของข้าพเจ้าใน `docs/ideas.md`
> แล้วให้ AI ตรวจความครบถ้วนตาม Checklist ของใบงาน; ข้อเสนอที่รับ/ไม่รับบันทึกไว้ใน
> `docs/ideas.md` §AI Review

---

## 1. Problem Statement

นักศึกษาวิศวกรรมไฟฟ้าต้องหาความสัมพันธ์ **ID–VGS** และจุดทำงาน **Q-point** ของวงจร
N-channel JFET self-bias จากสมการ Shockley ซึ่งเมื่อแทน `VGS = -ID·RS` จะกลายเป็น
สมการกำลังสองที่ต้องเลือกรากให้ถูกตามฟิสิกส์ (`VP ≤ VGS ≤ 0`) และต้องตรวจต่อว่า
Q-point อยู่ในย่าน Saturation จริงหรือไม่ การคำนวณมือจึงเสียเวลาและผิดพลาดง่าย
ทั้งการเลือกรากผิดและการลืมตรวจย่านการทำงาน

โปรแกรมนี้รับค่า `VDD, RD, RS, IDSS, VP` แล้วคืน `VGSQ, IDQ, VDSQ` พร้อมบอกย่าน
การทำงานและเหตุผลที่รากอีกตัวถูกคัดออก และวาด transfer characteristic ให้เห็น
Q-point บนเส้นโค้งจริง ผู้ใช้จึงตรวจคำตอบของการบ้าน/แล็บได้เร็วและตรวจสอบย้อนกลับได้

**ผู้ใช้:** นักศึกษา EE ที่เรียนอิเล็กทรอนิกส์ (ใช้เองเป็นเครื่องมือตรวจคำตอบ)
**ประโยชน์:** ลดเวลาคำนวณมือ, เห็นภาพความสัมพันธ์ ID–VGS, และไม่รายงานค่าที่หลุด
สมมติฐาน saturation ว่าเป็นผลสำเร็จ

---

## 2. Goals and Scope

### 2.1 In-scope (ทำใน Lab 5 นี้)

1. N-channel JFET, self-bias ด้วย `RS` ตัวเดียว, gate ต่อ ground (`IG ≈ 0`)
2. Transfer characteristic `ID = IDSS(1 - VGS/VP)²` ในช่วง `VP ≤ VGS ≤ 0`
3. Q-point จากสมการกำลังสอง + การกรองรากตามฟิสิกส์
4. ตรวจ operating region: Saturation (Pinch-off) / Ohmic / Invalid (VDS < 0) / Cut-off
5. รายงานผลแบบข้อความบน stdout พร้อมหน่วย
6. กราฟ ID–VGS + bias line + Q-point ด้วย matplotlib (ไฟล์ PNG)
7. Input validation และ exit code ที่แยกความสำเร็จ/ล้มเหลว

### 2.2 Out-of-Scope (ยังไม่ทำ)

- Voltage-divider bias, source bias แบบอื่น และ P-channel JFET
- AC analysis (gm, Av), frequency response, small-signal model
- ngspice/SPICE cross-check, web UI, database, GUI
- Temperature effects, non-ideal JFET model, channel-length modulation
- อ่าน datasheet อัตโนมัติ (OCR/ไฟล์)
- Unit test framework ภายนอก (ใช้ `unittest` จาก stdlib เท่านั้น)

### 2.3 Anti-goals (ห้ามเกิด)

- **ห้าม**คืนรากที่อยู่นอกช่วงฟิสิกส์ (`VGS < VP` หรือ `ID > IDSS`) โดยไม่แจ้ง
- **ห้าม**รายงาน Q-point โดยไม่ตรวจ region
- **ห้าม**แสดง "สำเร็จ" เมื่อ saturation model ใช้ไม่ได้ (ต้องมี WARNING)
- **ห้าม**ผสมหน่วย (A กับ mA, Ω กับ kΩ) โดยไม่แปลงและประกาศ
- **ห้าม**แตะหรือคัดลอก repo BJT เดิม

---

## 3. Constraints

- Python 3.10.11 (Windows), matplotlib 3.10.9, numpy 2.2.6 (transitive)
- ไม่ติดตั้ง pytest — ใช้ `unittest` จาก standard library
- โครงสร้าง: ไฟล์โปรแกรมเดียว `jfet_analyzer.py` + `tests/test_jfet_analyzer.py`
- หน่วยภายในระบบเดียว: **V, mA, kΩ**
- เวลาทำ Lab 5: 3 ชั่วโมง

---

## 4. Functional Requirements

| ID | Requirement | Input | Output |
|---|---|---|---|
| **FR-01** | รับพารามิเตอร์ JFET และสร้างชุดข้อมูล transfer curve ในช่วง `VP ≤ VGS ≤ 0` (default 201 จุด, รับ `n ≥ 2`) | `IDSS` [mA], `VP` [V], `n` (default 201) | `vgs[i]` [V], `id[i]` [mA] จำนวน `n` จุด |
| **FR-02** | คำนวณ `ID` ที่ `VGS` หนึ่งค่าตาม Shockley ภายในช่วงทำงาน | `IDSS` [mA], `VP` [V], `VGS` [V] | `ID` [mA] หนึ่งค่า |
| **FR-03** | รับค่าพารามิเตอร์วงจรและแก้ระบบ self-bias + Shockley เพื่อหา Q-point | `VDD` [V], `RD` [kΩ], `RS` [kΩ], `IDSS` [mA], `VP` [V] | `IDQ` [mA], `VGSQ` [V], `VDSQ` [V] |
| **FR-04** | กรองรากสมการกำลังสองตามฟิสิกส์และรายงานรากที่ถูก reject พร้อมเหตุผล | รากทั้งสอง, `RS`, `VP`, `IDSS` | รากที่เลือก + รายการรากที่ถูก reject + เหตุผล |
| **FR-05** | ตรวจ operating region และ model validity จากเงื่อนไข `VDS ≥ VGS - VP` | `VDS`, `VGS`, `VP` | ชื่อ region + WARNING เมื่อ Ohmic / VDS < 0 |
| **FR-06** | วาดกราฟ `ID` vs `VGS` พร้อม bias line และ Q-point; แกนต้องมีหน่วย | `vgs[]`, `id[]`, Q-point, `RS`, path | ไฟล์ PNG (หรือแสดงหน้าต่างเมื่อ `--show`) |
| **FR-07** | ตรวจ input และปฏิเสธค่าที่ไม่ถูกต้องก่อนคำนวณ | ค่าดิบจาก CLI | ข้อความ error + exit code 1 (หรือ 2 จาก argparse) |
| **FR-08** | พิมพ์รายงานผลพร้อมหน่วยและค่าที่ใช้ตรวจ (VDS เทียบ VGS - VP) | `JFETInputs`, `QPoint` | ข้อความรายงานบน stdout |

---

## 5. Non-functional Requirements

| ID | Requirement | วิธีตรวจ |
|---|---|---|
| **NFR-01** | ใช้หน่วยชุดเดียวตลอดระบบ (V, mA, kΩ) และแสดงหน่วยทุกค่าที่ผู้ใช้เห็น; ชื่อตัวแปรลงท้าย `_v`, `_ma`, `_kohm` | อ่าน output + grep ชื่อตัวแปร; ไม่มีการแปลงหน่วยซ่อนอยู่ |
| **NFR-02** | ไม่รายงานผลสำเร็จเมื่อแบบจำลองไม่ครอบคลุม: input ผิด → exit 1/2; Ohmic หรือ VDS < 0 → WARNING + `Check ... FAIL` ชัดเจน | Acceptance AC-05, AC-06, AC-08, AC-09 |
| **NFR-03** | ใช้เฉพาะ Python stdlib + matplotlib; ไม่เพิ่ม pandas/scipy/flask/pytest | `pip list` และ import ทั้งไฟล์ |
| **NFR-04** | รันซ้ำได้บนเครื่องที่ไม่มีจอ (headless) — save PNG ด้วย backend `Agg` | Test `test_plot_file_is_created` |
| **NFR-05** | ผลทุกค่าตรวจสอบด้วยมือได้จากสมการใน §9 และมี test อัตโนมัติครอบคลุม | `python -m unittest discover -s tests -v` |
| **NFR-06** | รันจบภายในเวลาไม่กี่วินาที (ไม่รวมการติดตั้ง matplotlib) และโค้ดโปรแกรมหลักอยู่ในไฟล์เดียว | จับเวลารัน CLI; ดูจำนวนไฟล์ |

---

## 6. Acceptance Criteria

ทุกข้ออ้างอิงถึง test หรือหลักฐานที่ตรวจได้จริงใน `tests/test_jfet_analyzer.py`
และ `docs/validation.md`

| ID | Input / เงื่อนไข | Expected Behavior | หลักฐาน |
|---|---|---|---|
| **AC-01** | `IDSS=8 mA, VP=-4 V, VGS=0` | `ID = 8.0000 mA` (= IDSS) | `test_endpoints` |
| **AC-02** | `IDSS=8 mA, VP=-4 V, VGS=VP=-4 V` | `ID = 0 mA` (Cut-off) | `test_endpoints`, validation J2 |
| **AC-03** | `IDSS=8 mA, VP=-4 V, VGS=-2 V` | `ID = IDSS(1-(-2)/(-4))² = 2.0000 mA` | `test_midpoint`, validation J3 |
| **AC-04** | `VDD=20, RD=2, RS=1, IDSS=8, VP=-4` | `IDQ=2.0000 mA`, `VGSQ=-2.0000 V`, `VDSQ=14.0000 V`, `Saturation (Pinch-off)`; ราก `8 mA` ถูก reject | `test_hand_example`, `test_spurious_root_is_rejected` |
| **AC-05** | เปลี่ยน `VDD=7` (ค่าอื่นเหมือน AC-04) | `VDSQ=1.0000 V`, `Region: Ohmic` + `WARNING: ... saturation model is not valid` | `test_ohmic_region`, `test_ohmic_report_warns_about_model` |
| **AC-06** | เปลี่ยน `VDD=5` (ค่าอื่นเหมือน AC-04) | `VDSQ=-1.0000 V`, `Region: Invalid (VDS < 0)` + WARNING | `test_invalid_vds` |
| **AC-07** | `VDD=8` (ขอบ Saturation) | `VDSQ=2.0000 V`, `VDS >= VGS - VP` (2 ≥ 2) → `Saturation` | `test_boundary_is_saturation` |
| **AC-08** | `IDSS=0` หรือ `RS=0` หรือ `VDD=0` หรือ `RD=-1` หรือ `VP=0` | exit code `1`, ข้อความ `Error: ...`, ไม่มี traceback | `test_*_must_be_*`, `test_vp_zero_is_rejected` |
| **AC-09** | `--vdd abc` (ค่าที่แปลงเป็น float ไม่ได้) | exit code `2`, argparse แจ้ง `invalid float value`, ไม่มี traceback | `test_non_numeric_argument_exits_2` |
| **AC-10** | `VP=+4` (ใส่ค่าบวก) | `UserWarning: VP must be negative ... using -VP` แล้วคำนวณด้วย `-4` | `test_positive_vp_is_normalized_with_warning` |
| **AC-11** | `--plot` ชี้ไปยัง directory ที่ไม่มีอยู่ | `plot_transfer` raise `OSError`; `main` จับแล้วพิมพ์ `Error: ...`, exit `1` | `test_unwritable_path_raises_oserror` + รัน CLI มือ (validation J6) |
| **AC-12** | รัน CLI ตัวอย่างจริง (headless) | exit `0`, stdout มี `VGSQ/IDQ/VDSQ`, ไฟล์ PNG ถูกสร้างและมีขนาด > 0 | `test_cli_smoke`, `test_plot_file_is_created` |

---

## 7. Input / Output Contract

### 7.1 ระบบหน่วย

เลือก **V, mA, kΩ** ทั้งระบบ เพราะตรงกับ datasheet ของ JFET และทำให้
`VGS = -ID·RS` มีหน่วยเป็น `[mA]·[kΩ] = [V]` โดยไม่ต้องคูณ 1000

> หมายเหตุการแสดงผล: เอกสารนี้เขียน `kΩ` แต่ CLI พิมพ์ `kOhm` เพราะ Windows
> console (charmap) ไม่สามารถเข้ารหัส `Ω` ได้ และจะทำให้โปรแกรมหยุดกลางทาง

### 7.2 Input Contract

| Input | สัญลักษณ์ | หน่วย | ช่วงที่รับ | พฤติกรรมเมื่อผิด |
|---|---|---|---|---|
| Drain supply | `VDD` | V | `> 0`, finite | `Error: VDD must be > 0`, exit 1 |
| Drain resistor | `RD` | kΩ | `>= 0`, finite | `Error: RD must be >= 0`, exit 1 |
| Source resistor | `RS` | kΩ | `> 0`, finite | `Error: RS must be > 0`, exit 1 |
| Saturation current | `IDSS` | mA | `> 0`, finite | `Error: IDSS must be > 0`, exit 1 |
| Pinch-off voltage | `VP` | V | `< 0`, finite | `VP > 0` → เตือนแล้วใช้ `-VP`; `VP = 0` → error, exit 1 |
| Gate-source voltage (ใช้ใน transfer model) | `VGS` | V | `VP ≤ VGS ≤ 0` | ไม่อยู่ในช่วง = Cut-off หรือ invalid ตามบริบท; ไม่รับ `VGS > 0` เข้า model |
| จำนวนจุดกราฟ | `n` | จุด | `>= 2` (default 201) | `ValueError: n must be >= 2` |

`VGS` ไม่ใช่ argument ของ CLI แต่เป็นตัวแปรที่โมเดลใช้สร้าง curve และใช้ตรวจ acceptance
(ตรวจผ่าน `transfer_curve`/test) — โปรแกรมไม่รับ `VGS` เดี่ยว ๆ จากผู้ใช้ในรุ่นนี้

### 7.3 Output Contract

| Output | หน่วย | ช่วง/รูปแบบ | หมายเหตุ |
|---|---|---|---|
| `IDQ` | mA | `0 < IDQ ≤ IDSS` | รากที่ผ่านตัวกรองเท่านั้น |
| `VGSQ` | V | `VP ≤ VGSQ ≤ 0` | คำนวณจาก `-IDQ·RS` |
| `VDSQ` | V | จำนวนจริง (อาจติดลบ) | ติดลบ → รายงาน `Invalid (VDS < 0)` ไม่ถือว่าสำเร็จ |
| `region` | — | `Saturation (Pinch-off)` / `Ohmic` / `Invalid (VDS < 0)` / `Cut-off` | ต้องมีทุกครั้ง |
| `roots_ma` | mA | รากทั้งสองของสมการ | ใช้ตรวจว่าเลือกถูกราก |
| `rejected root + reason` | — | ข้อความ | ต้องแสดงเมื่อมีรากถูกคัดออก |
| Transfer curve | V, mA | `(vgs, id)` อย่างน้อย 201 จุด | ใช้ทั้งกราฟและตรวจ acceptance |
| Plot | PNG | ไฟล์ที่ `--plot` (default `transfer_curve.png`) | แกนมี `VGS (V)`, `ID (mA)` |
| Exit code | — | `0` สำเร็จ, `1` input/model error, `2` argparse error | ใช้ในสคริปต์/ตรวจอัตโนมัติ |

### 7.4 เมื่อไม่สามารถให้คำตอบได้อย่างน่าเชื่อถือ

โปรแกรมต้อง **ไม่** แสดงค่าที่ดูเหมือนสำเร็จในกรณีต่อไปนี้:

| กรณี | สิ่งที่โปรแกรมทำ |
|---|---|
| Input ผิดช่วง/ไม่ finite | หยุดก่อนคำนวณ, `Error: ...` ทาง stderr, exit 1 |
| `VP = 0` | หยุด, `Error: VP must be non-zero`, exit 1 |
| discriminant < 0 | `Error: No real solution ...`, exit 1 (ในทางปฏิบัติไม่เกิดกับ input ที่ถูกต้อง) |
| ไม่มีรากที่ผ่าน `VP ≤ VGS ≤ 0` และ `0 < ID ≤ IDSS` | `Error: No physical Q-point under the saturation model`, exit 1 |
| `VDS < 0` | รายงาน Q-point ตามที่คำนวณได้ + `WARNING: VDS < 0 ...` (ไม่ใช่คำตอบที่ยืนยันได้) |
| Q-point อยู่ย่าน Ohmic | รายงานค่า + `WARNING: ... saturation model is not valid` (แบบจำลองไม่ครอบคลุม) |

---

## 8. Architecture / Data Flow

### 8.1 Diagram

![Data flow ของ JFET Analyzer](architecture.png)

> แหล่ง Diagram แบบแก้ไขได้ (Mermaid) อยู่ถัดไป; ภาพด้านบนเป็น rendering ของ flow เดียวกัน
> โดย diagram-design skill ไม่พร้อมใช้ในเครื่องนี้ จึงวาดด้วย matplotlib

```mermaid
flowchart LR
    A[CLI args<br/>--vdd --rd --rs --idss --vp] --> B[validate_inputs]
    B -->|JFETInputs V mA kOhm| C[transfer_curve]
    B -->|JFETInputs| D["solve_qpoint + classify_region"]
    C -->|vgs[], id[]| F[plot_transfer]
    D -->|QPoint| F
    D -->|QPoint| G[format_report]
    G --> H[stdout]
    F --> I[PNG file]
    B -->|ValueError| J[stderr + exit 1]
    D -->|ValueError| J
```

แบบข้อความ (ลำดับที่ `main` เรียกจริง):

```text
main(argv)
  │
  ├─ validate_inputs(vdd, rd, rs, idss, vp) ──► JFETInputs   [ValueError → stderr, exit 1]
  │
  ├─ solve_qpoint(JFETInputs) ──► QPoint
  │     └─ classify_region(VDS, VGS, VP) ──► region string
  │
  ├─ format_report(JFETInputs, QPoint) ──► stdout
  │
  ├─ transfer_curve(VP, IDSS) ──► (vgs[], id[])
  │
  └─ plot_transfer(vgs, id, QPoint, RS, path) ──► PNG
```

### 8.2 Module Responsibilities (ตรงกับโค้ดจริง)

| Module / Function | รับอะไร | ทำอะไร | ส่งอะไรไปไหน |
|---|---|---|---|
| `JFETInputs` | 5 ค่าที่ normalize แล้ว | เก็บ input พร้อมหน่วยในชื่อ field | ส่งต่อให้ `solve_qpoint` |
| `QPoint` | — | เก็บผล Q-point + ราก + region | ส่งต่อให้ `format_report`, `plot_transfer` |
| `validate_inputs(vdd_v, rd_kohm, rs_kohm, idss_ma, vp_v)` | ค่าดิบจาก CLI | ตรวจ finite/ช่วง, แปลง `VP` บวกเป็นลบ + warning | คืน `JFETInputs`; ผิด → `ValueError` |
| `transfer_curve(vp_v, idss_ma, n=201)` | `VP`, `IDSS`, จำนวนจุด | สร้าง `VGS` จาก `VP` ถึง `0` และ `ID` ตาม Shockley | คืน `(vgs[], id[])` ให้ `plot_transfer` |
| `solve_qpoint(inputs)` | `JFETInputs` | สร้าง quadratic, แก้, กรองราก, คำนวณ `VDS` | คืน `QPoint`; ไม่มีราก → `ValueError` |
| `classify_region(vds_v, vgs_v, vp_v)` | แรงดัน 3 ค่า | เทียบ `VDS` กับ `VGS - VP` และ `VGS` กับ `VP` | คืนชื่อ region ให้ `solve_qpoint` |
| `plot_transfer(vgs, id_curve, qpoint, rs_kohm, path, show)` | ข้อมูล curve + Q-point | วาด curve, bias line, จุด Q, แกนมีหน่วย | เขียน PNG (หรือแสดงหน้าต่าง) |
| `format_report(inputs, qpoint)` | `JFETInputs`, `QPoint` | จัดข้อความรายงาน + warning + ค่า check | คืน `str` ให้ `main` พิมพ์ |
| `main(argv)` | CLI args | orchestration + exit code | พิมพ์ผล, คืน `0/1` |

**หลักการออกแบบ:** แยก *validation* (ตรวจและแปลงหน่วย) ออกจาก *model* (สมการ)
และ *solver* (เลือกราก) และ *output* (report/plot) ทำให้แต่ละส่วน test แยกได้
และทำให้ "ค่าไม่น่าเชื่อถือ" ไม่ปนกับ "ค่าที่ถูกต้อง" — ตรงกับ Anti-goals

---

## 9. Equations and Units

### 9.1 Self-bias

Gate ต่อลง ground ผ่าน `RG` (กระแส gate ≈ 0) และ source อยู่ที่ `ID·RS` ดังนั้น

```text
VGS = -ID * RS          [V] = [mA] * [kΩ]
```

### 9.2 Shockley (saturation region)

```text
ID = IDSS * (1 - VGS / VP)^2        [mA]
```

ใช้ได้เมื่อ `VP ≤ VGS ≤ 0` (N-channel, `VP < 0`)

### 9.3 Quadratic in ID

แทน `VGS = -ID·RS`:

```text
ID = IDSS * (1 + ID * RS / VP)^2
```

ให้ `a = RS / VP` [1/mA]:

```text
A = IDSS * a^2
B = 2 * IDSS * a - 1
C = IDSS
D = B^2 - 4*A*C
ID = (-B ± sqrt(D)) / (2*A)
```

### 9.4 Root Selection (physical root)

รับเฉพาะรากที่

```text
ID > 0
VGS = -ID * RS
VP ≤ VGS ≤ 0
ID ≤ IDSS
```

รากที่ให้ `VGS < VP` เป็น **spurious root** (คำตอบทางคณิตศาสตร์แต่ไม่ใช่ย่านทำงานจริง)
ต้อง reject และรายงานให้เห็น เช่นตัวอย่าง `IDSS=8, VP=-4, RS=1` ได้ราก `2 mA` และ
`8 mA`; ราก `8 mA` ให้ `VGS=-8 V < VP` จึงต้องถูกคัดออก

### 9.5 Drain-Source Voltage

```text
VDS = VDD - ID * (RD + RS)       [V]
```

### 9.6 Region Classification

```text
if VDS < 0:                 region = "Invalid (VDS < 0)"
elif VGS <= VP:             region = "Cut-off"
elif VDS >= VGS - VP:       region = "Saturation (Pinch-off)"
else:                       region = "Ohmic"
```

**หมายเหตุ:** ใน self-bias ปกติไม่เกิด Cut-off เพราะ `VGS = -ID·RS → 0` เมื่อ `ID → 0`
แต่ Cut-off ต้อง `VGS ≤ VP < 0`; โปรแกรมยังเช็กไว้เป็น guard และรายงานตามจริง

**Model validity:** ถ้าผลออกเป็น Ohmic แสดงว่า Q-point จากสมการ saturation ไม่ใช่
จุดทำงานจริงในย่าน ohmic — ต้องเตือน "saturation model not valid" ไม่ใช่รายงานเงียบ ๆ

---

## 10. CLI Contract

```text
python jfet_analyzer.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4
```

| Argument | หน่วย | เงื่อนไข | Default |
|---|---|---|---|
| `--vdd` | V | `> 0` | required |
| `--rd` | kΩ | `>= 0` | required |
| `--rs` | kΩ | `> 0` | required |
| `--idss` | mA | `> 0` | required |
| `--vp` | V | `< 0` (ถ้าใส่บวกจะแปลงเป็นลบ + warning) | required |
| `--plot` | path | directory ต้องมีอยู่ | `transfer_curve.png` |
| `--show` | flag | — | ปิด (save only) |

Exit codes: `0` สำเร็จ, `1` input/model/ไฟล์ผิด, `2` argparse usage error

ตัวอย่าง output (รันจริง):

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

Transfer curve saved: outputs/transfer_curve_idss8.png
```

---

## 11. Error Handling / Edge Cases

| Case | Behavior |
|---|---|
| `IDSS <= 0` | `Error: IDSS must be > 0`, exit 1 |
| `VP > 0` | เตือน `VP must be negative ... using -VP` แล้วใช้ `-VP` |
| `VP = 0` | `Error: VP must be non-zero`, exit 1 |
| `RS <= 0` | `Error: RS must be > 0`, exit 1 |
| `VDD <= 0` | `Error: VDD must be > 0`, exit 1 |
| `RD < 0` | `Error: RD must be >= 0`, exit 1 |
| ค่า `nan`/`inf` | `Error: <NAME> must be a finite number`, exit 1 |
| `D < 0` | `Error: No real solution ...`, exit 1 |
| ไม่มีรากที่ผ่าน filter | `Error: No physical Q-point under the saturation model`, exit 1 |
| `VDS < 0` | รายงาน Q-point + `WARNING: VDS < 0 - check VDD, RD, and RS.` |
| ผลออก Ohmic | รายงาน Q-point + `WARNING: Ohmic region - the saturation model is not valid ...` |
| `--plot` directory ไม่มี | `Error: [Errno 2] ...`, exit 1 |
| ไม่มี matplotlib | `Error: matplotlib is required for plotting ...`, exit 1 |

---

## 12. Plot Specification

- แกน X: `VGS (V)` ช่วง `[VP, 0]`
- แกน Y: `ID (mA)` เริ่มจาก 0 (autoscale ด้านบน)
- เส้นที่ 1: transfer characteristic `ID = IDSS(1 - VGS/VP)²`
- เส้นที่ 2: bias line `ID = -VGS/RS`
- จุด Q: marker `o` พร้อม annotation `(VGSQ, IDQ)`
- title: `N-channel JFET Self-Bias - Transfer Characteristic`
- grid + legend ครบ; save ที่ `--plot` (default `transfer_curve.png`)
- เมื่อไม่ใช้ `--show` ใช้ backend `Agg` เพื่อให้ save ได้บนเครื่องไม่มีจอ

---

## 13. Test Plan (unittest)

ไฟล์: `tests/test_jfet_analyzer.py` — รันด้วย `python -m unittest discover -s tests -v`

| # | Test | Input | Expected |
|---|---|---|---|
| 1 | Transfer endpoints | `VP=-4, IDSS=8` | `ID(VP)=0`, `ID(0)=8` |
| 2 | Transfer midpoint | `VGS=-2` | `ID=2` |
| 3 | Monotonic | `n=101` | `ID` ไม่ลดลง |
| 4 | Hand Q-point | `VDD=20, RD=2, RS=1, IDSS=8, VP=-4` | `VGSQ=-2`, `IDQ=2`, `VDSQ=14`, Saturation |
| 5 | Spurious root | same as #4 | roots 2 และ 8; selected 2 |
| 6 | Ohmic | `VDD=7` | `VDSQ=1`, `Ohmic` + warning |
| 7 | Invalid VDS | `VDD=5` | `VDSQ=-1`, `Invalid (VDS < 0)` |
| 8 | Boundary | `VDD=8` | `VDSQ=2`, Saturation |
| 9 | Extreme valid | `RS=100, IDSS=0.1, VP=-10` | Q-point อยู่ในช่วงฟิสิกส์ |
| 10 | Small RS stability | `RS=1e-6, 1e-7` | `IDQ≈IDSS`, ไม่ raise |
| 11 | Underflow | `RS=1e-300` | ไม่ divide by zero |
| 12 | Input validation | `IDSS=0, RS=0, VDD=0, RD=-1, VP=0` | `ValueError` |
| 13 | Non-finite | `nan/inf` | `ValueError` |
| 14 | VP positive | `VP=4` | normalize เป็น `-4` + warning |
| 15 | Plot file | `--plot tmp.png` | ไฟล์ถูกสร้าง > 0 byte |
| 16 | Unwritable path | directory ไม่มี | `OSError` |
| 17 | Report | example + Ohmic | มีค่า/หน่วย + warning |
| 18 | CLI smoke | subprocess example | exit 0, มี `VGSQ/IDQ/VDSQ` |
| 19 | CLI bad float | `--vdd abc` | exit 2, ไม่มี traceback |

ตารางนี้สรุปเป็นกลุ่ม; จำนวน test method จริงคือ 29 — ผลจริง: `Ran 29 tests ... OK`

---

## 14. Implementation Order

1. `transfer_curve()` + tests endpoints/midpoint
2. `validate_inputs()` + validation tests
3. `solve_qpoint()` + `classify_region()` + Q-point tests
4. `plot_transfer()` + plot tests
5. `format_report()` + `main()` + CLI tests
6. End-to-end run + ตรวจกราฟด้วยตา + บันทึก `docs/validation.md`

---

## 15. Design Approval

**Design reviewed and approved by me.**

ข้าพเจ้า (นักศึกษา) ได้ตรวจ Requirements (§4–§6), Input/Output Contract (§7),
Data Flow Diagram (§8), สมการ (§9) และ Acceptance Criteria ก่อนเริ่มเขียนโค้ด
และอนุมัติให้ AI สร้างโปรแกรมตาม Design นี้ โดยมีเหตุผลสั้น ๆ ว่า:

1. ขอบเขต N-channel self-bias DC ตรงกับหัวข้อ Lab 5 และทำเสร็จภายในเวลาที่กำหนด
2. ทุกค่าที่โปรแกรมคืนสามารถตรวจมือได้จากสมการใน §9 (มีตัวอย่างใน `docs/validation.md`)
3. การแยก Validation / Transfer Model / Self-Bias Solver / Report–Plot ทำให้เห็นว่า
   ค่าไหนมาจากฟังก์ชันใด และแยก "ผลที่ใช้ได้" ออกจาก "ผลที่ต้องเตือน" ได้ชัดเจน

วันที่อนุมัติ: 2026-12-15
