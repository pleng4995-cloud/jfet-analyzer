# Design — Lab 06: Interactive FET Bias & Q-Point Analyzer (Web)

> สถานะ: **อนุมัติแล้ว 2026-12-22** (`Design reviewed and approved by me` — ดู §15)
> ต่อยอดจาก Lab 5 (`jfet_analyzer.py`, N-channel JFET self-bias CLI) โดยไม่แก้ไฟล์ Lab 5
> วันที่: 2026-12-22
> การตัดสินใจสถาปัตยกรรม: นักศึกษาให้ AI เลือก ("เลือกเลยครับ")
> → เลือก **Flask local + Python engine + matplotlib PNG**

---

## 1. Context & Intent

Lab 5 ทำ N-channel JFET self-bias เป็น CLI + กราฟได้แล้ว (29 tests ผ่าน) แต่ยังครอบคลุม
เพียงอุปกรณ์/วงจรเดียวและไม่มี Web UI

Lab 06 ต้องการระบบ Web ที่ใช้ศึกษา DC bias ของ FET สามตระกูล (JFET, d-MOSFET, e-MOSFET)
ผ่าน 9 คู่ device–bias (EE01–EE09) โดย:

- รับพารามิเตอร์จริงของผู้ใช้ แล้วคำนวณ `IDQ`, `VGSQ`, `VDSQ`, node voltages (`VG`, `VS`, `VD`)
  และสถานะการทำงานจากสมการจริงทุกครั้ง (ไม่ใช่ค่าที่บันทึกไว้)
- อธิบายว่าจุด Q เกิดจาก **จุดตัด** ของ Device Transfer กับ Bias Relation และวาง Q บน
  **DC Drain Load Line** ได้อย่างไร
- ไม่ยืนยันผลว่าเป็น operating point ที่ถูกต้องเมื่อแบบจำลองไม่ครอบคลุม (Cutoff, Input
  Invalid, Region ไม่ผ่าน, ไม่มี Physical Root)
- มีหลักฐาน validation ครบ 5 ด้าน: Coverage, Equation Consistency, Graphical Q-point,
  Sensitivity, Model Limits (ER-06)

**ผู้ใช้:** นักศึกษา EE ที่เรียน Engineering Electronics ใช้ตรวจการบ้าน/แล็บ และใช้อธิบาย
ในห้องสอบปากเปล่าได้
**ประโยชน์:** เห็นความสัมพันธ์ของสมการกับกราฟ ปรับค่าแล้วเห็น Q ขยับทันที และเห็นชัดว่า
เมื่อใดที่สมการ saturation ใช้ยืนยันคำตอบไม่ได้

---

## 2. Goals / Non-goals / Anti-goals

### 2.1 Goals (ในขอบเขต Lab 06)

1. รองรับ N-channel FET 3 ตระกูล: `jfet`, `dmos`, `emos`
2. รองรับ 4 รูปแบบไบอัส เฉพาะคู่ที่ใบงานกำหนด 9 เคส (EE01–EE09); คู่อื่นรายงานว่า
   ไม่รองรับพร้อมรายการคู่ที่รองรับ
3. คำนวณ Q-point + node voltages + operating status จาก input ปัจจุบันทุกครั้ง
   ด้วย closed-form quadratic (ไม่ใช้ bisection) และ stable root formula
4. เลือก physical root ตาม domain ของอุปกรณ์, `ID ≥ 0`, `VDS ≥ 0` และรายงานรากที่ถูก reject
   พร้อมเหตุผล
5. แสดงสมการที่ใช้จริงพร้อมการแทนค่า (device law → bias relation → quadratic → root
   selection → node voltages → region check)
6. แสดงกราฟ 2 ใบ: Transfer Characteristic × Bias Line และ DC Drain Load Line + Q
7. แสดง sensitivity study (เปลี่ยนพารามิเตอร์แล้ว Q เปลี่ยน) และลิงก์เพื่อใช้ค่านั้นจริง
8. มีหน้า `/validation` ที่คำนวณสดและแสดงหลักฐาน EE01–EE09, equation consistency,
   graphical Q-point, sensitivity และ model limits

### 2.2 Non-goals (Out-of-Scope)

- P-channel FET, AC/small-signal analysis (`gm`, `Av`), frequency response
- Temperature effects, non-ideal models, channel-length modulation, breakdown
- SPICE/ngspice integration, database, login, multi-user, deployment to cloud
- JavaScript framework, CDN, real-time slider (ไม่จำเป็น; ใช้ form + ปุ่มคำนวณ)
- แก้ไขหรือ refactor `jfet_analyzer.py` / `tests/test_jfet_analyzer.py` ของ Lab 5
- e-MOSFET Self-Bias (ใบงานระบุว่าไม่ typical และไม่อยู่ใน EE01–EE09)

### 2.3 Anti-goals (ห้ามเกิด)

- **ห้าม** แสดง `MODEL_VALID` เมื่อ region check ไม่ผ่าน หรือเมื่อ input invalid
- **ห้าม** แสดงค่า Q ชุดเดิมค้างไว้เมื่อผู้ใช้เปลี่ยน input หรือเมื่อผลใหม่ invalid
  (ทุก request ต้องคำนวณใหม่; template ห้าม hardcode ผล)
- **ห้าม** ใช้ Shockley กับ e-MOSFET หรือใช้ square-law กับ JFET/d-MOSFET
- **ห้าม** ยอมให้ JFET ทำงานที่ `VGS > 0` โดยไม่แจ้ง (gate junction forward bias)
- **ห้าม** ให้ `RG` มีผลต่อ DC โดยไม่บอก; ต้องอธิบายว่า `IG ≈ 0` จึงไม่มีแรงดันตกคร่อม
- **ห้าม** ผสมหน่วย (A/mA, Ω/kΩ) โดยไม่แปลง; ใช้ **V, mA, kΩ, mA/V²** ตลอดระบบ
- **ห้าม** แสดงกราฟที่ Q ไม่ตรงกับตัวเลขผลคำนวณ (กราฟต้องสร้างจาก result เดียวกัน)
- **ห้าม** ใช้ CDN/ฟอนต์ออนไลน์ เพื่อให้รัน offline ได้
- **ห้าม** แตะไฟล์ `design.md` ที่ root (ไฟล์ของผู้ใช้ที่ยัง untracked)

---

## 3. Decisions (สรุป)

| หัวข้อ | การตัดสินใจ |
|---|---|
| Web stack | Flask 3.1.3 (ติดตั้งแล้ว) + Jinja2 server-rendered HTML + CSS เอง |
| Graph | matplotlib 3.10.9, backend `Agg`, สร้าง PNG ต่อ request → base64 data URI |
| Physics | Python engine ใหม่ `fet_engine.py`; ไม่แตะ Lab 5 |
| Solver | closed-form quadratic + stable root formula + physical filter |
| Units | V, mA, kΩ, K ใน mA/V² |
| Interaction | HTML form (GET) + ปุ่ม "คำนวณ / อัปเดต Q-point"; preset EE01–EE09 |
| Evidence | หน้า `/validation` คำนวณสด + `docs/validation-lab06.md` + tests + screenshots |
| Scope guard | รองรับเฉพาะ 9 คู่ device–bias; คู่อื่นแจ้งชัดเจน |

เหตุผลที่เลือก Flask local: มีอยู่ในเครื่องแล้ว, คงสมการไว้ที่ Python ที่เดียว (test ได้),
ไม่ต้องพึ่ง Node/CDN, รัน offline ได้, และอาจารย์เปิดดูได้ด้วย `python app.py`

---
## 4. Coverage Matrix & Presets (EE01–EE09)

คู่ที่รองรับ (9 คู่):

| Code | Device | Bias | Preset parameters (V, mA, kΩ, mA/V²) | Reference result (คำนวณมือ/สคริปต์แล้ว) |
|---|---|---|---|---|
| EE01 | JFET | Fixed | VDD=15, RD=2, RS=0, IDSS=8, VP=−4, VG=−2, RG=1000 | IDQ=2.0000 mA, VGSQ=−2.0000 V, VDSQ=11.0000 V; VG=−2, VS=0, VD=11; Saturation |
| EE02 | JFET | Self | VDD=15, RD=2, RS=1, IDSS=8, VP=−4, RG=1000 | IDQ=2.0000 mA, VGSQ=−2.0000 V, VDSQ=9.0000 V; VG=0, VS=2, VD=11; Saturation |
| EE03 | JFET | Divider | VDD=15, RD=1, RS=1, IDSS=8, VP=−4, R1=400, R2=100 | VG=3.0000 V; IDQ=4.127017 mA, VGSQ=−1.127017 V, VDSQ=6.745967 V; VS=4.127017, VD=10.872983; Saturation |
| EE04 | d-MOSFET | Fixed | VDD=15, RD=0.5, RS=0, IDSS=8, VP=−4, VG=+1, RG=1000 | IDQ=12.5000 mA, VGSQ=1.0000 V, VDSQ=8.7500 V; VG=1, VS=0, VD=8.75; Saturation |
| EE05 | d-MOSFET | Self | VDD=15, RD=2, RS=1, IDSS=8, VP=−4, RG=1000 | IDQ=2.0000 mA, VGSQ=−2.0000 V, VDSQ=9.0000 V; VG=0, VS=2, VD=11; Saturation |
| EE06 | d-MOSFET | Divider | VDD=15, RD=0.5, RS=0.2, IDSS=8, VP=−4, R1=400, R2=100 | VG=3.0000 V; IDQ=11.266028 mA, VGSQ=0.746794 V, VDSQ=7.113780 V; VS=2.253206, VD=9.366986; Saturation |
| EE07 | e-MOSFET | Fixed | VDD=15, RD=2, RS=0, VT=2, K=1, VG=+4, RG=1000 | IDQ=4.0000 mA, VGSQ=4.0000 V, VDSQ=7.0000 V; VG=4, VS=0, VD=7; Saturation |
| EE08 | e-MOSFET | Divider | VDD=15, RD=2, RS=0.5, VT=2, K=0.5, R1=200, R2=100 | VG=5.0000 V; IDQ=2.0000 mA, VGSQ=4.0000 V, VDSQ=10.0000 V; VS=1, VD=11; Saturation |
| EE09 | e-MOSFET | Feedback | VDD=12, RD=2, RS=0, VT=2, K=1, RG=1000 | IDQ=4.0000 mA, VGSQ=4.0000 V, VDSQ=4.0000 V; VG=VD=4, VS=0; Saturation |

**หมายเหตุ EE01/EE05:** ใบงานอนุญาตให้เลือกค่าจากตัวอย่างในวิชาหรือใช้ค่าที่เหมาะสมจาก EE02/EE04
โดยอธิบายเหตุผล ค่าที่เสนอในตารางคือ EE01 = EE02 แต่ใช้ Fixed Bias (`VG=−2 V`, `RS=0`)
และ EE05 = EE02 แต่เปลี่ยนเป็น d-MOSFET (self-bias ค่าเดียวกัน) ซึ่งทำให้เห็นผลของชนิดอุปกรณ์
ชัดเจน; ถ้าต้องการใช้ค่าอื่นจากตัวอย่างในวิชา ให้แก้ preset + reference ก่อน implement

**Preset reference values** ถูกเก็บใน `fet_presets.py` และใช้ในหน้า `/validation`
เพื่อเทียบกับผลคำนวณสด (ไม่ใช้ hardcode PASS ใน template) ค่าอ้างอิงคำนวณจากสมการใน §5
ด้วยสคริปต์ชั่วคราวและตรวจซ้ำด้วย engine ตอน implement

**Model-limit demos** (คำนวณสดในหน้า `/validation`):

| Demo | Parameters | Expected status | เหตุผล |
|---|---|---|---|
| LIM-1 | EE07 แต่ `VG=1` (< VT=2) | `CUTOFF` | `VGS ≤ VT` → IDQ=0, VDSQ=VDD |
| LIM-2 | EE02 แต่ `VDD=6` | `WARNING_OHMIC` | Q จาก Shockley ให้ VDS=0 < VGS−VP=2 → saturation model ไม่ครอบคลุม |
| LIM-3 | EE01 แต่ `VG=+1` | `INVALID` | JFET N-channel รับ `VGS > 0` ไม่ได้ (gate forward bias) |
| LIM-4 | EE04 แต่ `VG=−5` (< VP=−4) | `CUTOFF` | d-MOSFET ถูก pinched off; IDQ=0 |
| LIM-5 | EE07 แต่ `RD=4` | `NO_PHYSICAL_ROOT` | รากให้ VDS=−1 V < 0 จึงไม่มี Q ในย่าน saturation ที่ยืนยันได้ |

---

## 5. Equations, Sign Conventions & Units

### 5.1 หน่วยและสัญลักษณ์

ใช้ **V, mA, kΩ** ตลอด (และ `K` เป็น mA/V²) ทำให้ `[mA]·[kΩ] = [V]` โดยไม่ต้องคูณ 1000

| สัญลักษณ์ | ความหมาย | หน่วย | เงื่อนไข |
|---|---|---|---|
| `VDD` | drain supply | V | > 0 |
| `RD` | drain resistor | kΩ | > 0 |
| `RS` | source resistor | kΩ | ≥ 0; Self ต้อง > 0 |
| `RG` | gate resistor (DC ไม่มีผลเพราะ IG≈0) | kΩ | > 0 |
| `R1`, `R2` | divider: R1 จาก VDD ไป gate, R2 จาก gate ลง ground | kΩ | > 0 |
| `VG` | gate bias voltage (Fixed) | V | −100…100 |
| `IDSS` | saturation current | mA | > 0 |
| `VP` = `VGS(off)` | pinch-off voltage (N-channel) | V | < 0 |
| `VT` | threshold voltage (e-MOSFET) | V | > 0 |
| `K` | square-law constant | mA/V² | > 0 |
| `VGS`, `VDS`, `ID` | operating variables | V, V, mA | ตาม domain |

### 5.2 Device equations

**JFET / d-MOSFET (Shockley):**

```text
ID = IDSS · (1 − VGS/VP)²        [mA],  IDSS > 0, VP < 0
```

- JFET: ใช้ในย่าน `VP ≤ VGS ≤ 0`; `VGS ≤ VP` → Cutoff; `VGS > 0` → **INVALID**
  (gate junction forward-biased, โมเดลไม่รองรับ)
- d-MOSFET: ใช้ได้เมื่อ `VGS ≥ VP` (รวม `VGS` บวก); `VGS ≤ VP` → Cutoff

**e-MOSFET (Threshold square-law):**

```text
ID = K · (VGS − VT)²             [mA],  K > 0, VT > 0
ใช้เมื่อ VGS > VT;  VGS ≤ VT → Cutoff (ID = 0)
```

ห้ามใช้ Shockley กับ e-MOSFET

### 5.3 Bias relations (N-channel, DC, IG≈0)

ให้ `a` และ `b` เป็นค่าคงที่ของเส้นไบอัสในรูป `VGS = a − b·ID`:

| Bias | `a` | `b` | ความหมายทางวงจร |
|---|---|---|---|
| Fixed | `VG` | `0` | source grounded (RS=0), `VGS = VG`; RG อยู่ระหว่าง gate supply กับ gate |
| Self | `0` | `RS` | gate ลง ground ผ่าน RG, `VG≈0`, `VGS = −ID·RS` |
| Divider | `VG = VDD·R2/(R1+R2)` | `RS` | `VGS = VG − ID·RS` |
| Feedback | `VDD` | `RD` (RS=0) | gate ต่อ drain ผ่าน RG; `IG≈0` → `VG=VD`; `VGS = VDD − ID·RD` |

**หมายเหตุ Feedback:** ใบงานกำหนด Source grounded (EE09) จึงบังคับ `RS=0`; สมการทั่วไป
`VGS = VDD − ID·(RD+RS)` จะลดรูปเป็น `VGS = VDD − ID·RD` และ `VG = VD`

**RG:** ไม่มีผลต่อ DC ในทุกวงจร เพราะ `IG ≈ 0` → แรงดันตกคร่อม `RG` = 0; แสดงใน schematic
และอธิบายใน UI

### 5.4 Node voltages & region checks

```text
VS = ID · RS_eff                 (RS_eff = RS สำหรับ Self/Divider, 0 สำหรับ Fixed/Feedback)
VD = VDD − ID · RD
VDS = VD − VS = VDD − ID · (RD + RS_eff)
VG = ค่าตาม bias (Fixed=VG, Self=0, Divider=VDD·R2/(R1+R2), Feedback=VD)
VGS = VG − VS
```

**Operating region:**

```text
JFET / d-MOSFET (Vth = VP):
  VGS ≤ VP                → Cutoff
  VDS ≥ VGS − VP          → Saturation
  0 ≤ VDS < VGS − VP      → Ohmic (saturation model ไม่ valid)

e-MOSFET (Vth = VT):
  VGS ≤ VT                → Cutoff
  VDS ≥ VGS − VT          → Saturation
  0 ≤ VDS < VGS − VT      → Ohmic (saturation model ไม่ valid)
```

ใช้ tolerance `1e-9` สำหรับการเทียบขอบ (`≥`); `VDS = VGS − Vth` ถือเป็น Saturation

### 5.5 ตัวอย่างการแทนค่า (EE02)

```text
Device: ID = 8(1 − VGS/(−4))²
Bias:   VGS = −ID·1
รวม:    ID = 8(1 + ID/4)²  →  0.5·ID² − 5·ID + 8 = 0
ราก:    ID = 2 mA และ 8 mA
ตรวจ:   ID=2 → VGS=−2 V อยู่ใน [−4, 0] ✓, VDS=15−2·(2+1)=9 V ≥ 2 V → Saturation
        ID=8 → VGS=−8 V < VP=−4 ✗ (spurious root) → reject
Q:      IDQ=2.0000 mA, VGSQ=−2.0000 V, VDSQ=9.0000 V, VG=0, VS=2, VD=11
```

---
## 6. Solver & Validation Algorithm

### 6.1 Input validation (ทำก่อนคำนวณทุกครั้ง)

`validate_inputs(CircuitInput) -> list[str]` ตรวจ:

| กลุ่ม | กติกา |
|---|---|
| ค่าตัวเลข | ต้องเป็น finite (ไม่ใช่ `nan`/`inf`); parse จาก query ไม่ได้ → error ที่ชื่อ field |
| VDD | `0 < VDD ≤ 100` V |
| RD | `0 < RD ≤ 100000` kΩ |
| RS | `0 ≤ RS ≤ 100000` kΩ; Self ต้อง `RS > 0`; Fixed/Feedback บังคับ `RS=0` (ไม่ใช้ค่า input) |
| RG | `0 < RG ≤ 100000` kΩ (default 1000); ไม่มีผล DC |
| R1, R2 | `0 < R1, R2 ≤ 100000` kΩ (Divider); `R1+R2 > 0` |
| VG | `−100 ≤ VG ≤ 100` V (Fixed) |
| IDSS | `0 < IDSS ≤ 1000` mA (JFET/d-MOSFET) |
| VP | `−100 ≤ VP < 0` V (JFET/d-MOSFET; ห้าม 0 หรือบวก) |
| VT | `0 < VT ≤ 20` V (e-MOSFET) |
| K | `0 < K ≤ 100` mA/V² (e-MOSFET) |
| คู่ device–bias | ต้องอยู่ใน 9 คู่ที่รองรับ; ไม่อยู่ → `INVALID` พร้อมรายการคู่ที่รองรับ |
| JFET Fixed | `VG > 0` → `INVALID` (gate forward bias) แม้ค่าตัวเลขจะอยู่ในช่วง |

ถ้ามี error ใด ๆ: `status = INVALID`, `errors` มีข้อความระบุ field + ค่า + เหตุผล,
**ไม่คำนวณ Q, ไม่สร้างกราฟ, ไม่มี sensitivity** และ template แสดง `—` แทนตัวเลข Q

### 6.2 Cutoff (ตรวจก่อนแก้ quadratic)

ให้ `a` = VGS ที่ ID=0 ตาม bias relation (Fixed=`VG`, Self=0, Divider=`VG_div`, Feedback=`VDD`)
และ threshold `Vth` = `VP` (JFET/d-MOSFET) หรือ `VT` (e-MOSFET)

```text
ถ้า a ≤ Vth  →  CUTOFF: IDQ=0, VGSQ=a, VS=0, VD=VDD, VDSQ=VDD
```

เหตุผล: สำหรับ `b ≥ 0`, `VGS = a − b·ID` จะลดลงเมื่อ ID เพิ่ม ดังนั้นถ้าเริ่มต้น (ID=0)
ยังไม่เกิน threshold ก็ไม่มีการนำกระแส; รวมกรณี `a = Vth` (ขอบ) เป็น Cutoff

### 6.3 Quadratic coefficients

**Shockley** (JFET/d-MOSFET): ให้ `u = 1 − a/VP`, `v = b/VP`

```text
ID = IDSS·(u + v·ID)²
A = IDSS·v²
B = 2·IDSS·u·v − 1
C = IDSS·u²
A·ID² + B·ID + C = 0
```

**e-MOSFET**: ให้ `w = a − VT`

```text
ID = K·(w − b·ID)²
A = K·b²
B = −2·K·w·b − 1
C = K·w²
```

**Fixed bias** (`b=0`): `A=0`, `B=−1`, `C` ตามสมการข้างต้น → คำตอบตรง `ID = C`
(ใช้ linear fallback; ไม่ divide ด้วย 0)

### 6.4 Stable root computation

```text
D = B² − 4AC
ถ้า D < −tol_D  → no real roots
ถ้า D < 0       → clamp D = 0 (rounding)
s = sqrt(D)
ถ้า |A| ≤ 1e-15:
    ถ้า |B| ≤ 1e-15 → no root; ไม่งั้น ID = −C/B
else:
    q = −0.5·(B + sign(B)·s)          # เลี่ยง catastrophic cancellation
    roots = [q/A, C/q] (ถ้า |q| > tol) ไม่งั้น double root = −B/(2A)
    dedupe รากที่ใกล้กัน (tolerance 1e-9 relative)
```

`tol_D = 1e-12 · (B² + |4AC| + 1)` เพื่อไม่ให้ rounding ทำให้ discriminant ติดลบผิด

> **หมายเหตุทางคณิตศาสตร์:** สำหรับพารามิเตอร์ที่ผ่าน validation และไม่อยู่ใน cutoff
> จะได้ `D = 1 − 4·IDSS·u·v > 0` (Shockley: `u>0`, `v=b/VP ≤ 0`) และ
> `D = 1 + 4Kwb > 0` (e-MOSFET: `w=a−VT>0`, `b≥0`) เสมอ; ดังนั้น `D<0` ในทางปฏิบัติ
> ไม่เกิด แต่ยังคง guard ไว้และ test helper แยกด้วยค่าสังเคราะห์

### 6.5 Physical root filter & selection

สำหรับรากแต่ละตัว (คำนวณ `VGS = a − b·ID`, `VDS = VDD − ID·(RD+RS_eff)`):

1. `ID > 1e-12` (ราก ID≈0 ที่ไม่ใช่ cutoff ถูก reject)
2. Domain ของอุปกรณ์:
   - JFET: `VP − tol ≤ VGS ≤ +tol`; ถ้า `VGS > +tol` → reject ด้วยเหตุผล
     "VGS > 0: JFET gate forward bias (โมเดลไม่รองรับ)"
   - d-MOSFET: `VGS ≥ VP − tol` (รับ VGS บวก)
   - e-MOSFET: `VGS ≥ VT − tol` (ต้องนำกระแส; VGS=VT ให้ ID=0)
3. `VDS ≥ −tol` (ถ้าติดลบเล็กน้อยจาก rounding → clamp เป็น 0); ถ้า `VDS < 0` →
   reject ด้วยเหตุผล "VDS < 0 V: ไม่ใช่ย่าน saturation ที่เป็นไปได้"
4. รากที่ผ่านทั้งหมด → **เลือก ID ต่ำสุด**; รากที่เหลือรายงานว่า reject ด้วยเหตุผล
   "มีหลายรากที่ผ่านเกณฑ์ — เลือกราก ID ต่ำสุด (tie-break)" (ปกติ 9 เคสมีรากที่ผ่าน
   เกณฑ์เดียว แต่โค้ดต้องรองรับกรณีนี้)
5. ถ้าไม่มีรากผ่าน:
   - ถ้าเป็น JFET และมีรากที่ถูก reject เพราะ `VGS > 0` และไม่มีรากอื่นผ่าน →
     `INVALID` (gate forward bias)
   - ไม่งั้น → `NO_PHYSICAL_ROOT` พร้อมรายการราก + เหตุผลทุกตัว

### 6.6 Status model

| Status | เงื่อนไข | แสดง Q? | ความหมาย |
|---|---|---|---|
| `MODEL_VALID` | มี physical root และ `VDS ≥ VGS − Vth − tol` | ใช่ | Q ใช้ยืนยันได้ภายใต้ ideal saturation model |
| `WARNING_OHMIC` | มี physical root, `VDS ≥ 0` แต่ `VDS < VGS − Vth` | ใช่ + warning | Q จากสมการ saturation แต่ region จริงเป็น Ohmic → **ไม่ยืนยัน** |
| `CUTOFF` | `VGS ≤ Vth` (IDQ=0) | ใช่ (IDQ=0) | อุปกรณ์ไม่นำกระแส; เป็นสถานะทางฟิสิกส์ ไม่ใช่ Q ที่นำกระแส |
| `INVALID` | input ผิด / คู่ device–bias ไม่รองรับ / JFET forward bias | ไม่ | ไม่สามารถให้คำตอบได้อย่างน่าเชื่อถือ |
| `NO_PHYSICAL_ROOT` | quadratic ไม่มีรากจริง หรือทุกรากถูกกรองออก | ไม่ | สมการกับวงจรไม่มีจุดตัดที่ใช้ได้ |

**ห้าม** ใช้ `MODEL_VALID` เมื่อ region ไม่ผ่าน; `WARNING_OHMIC` ต้องมีข้อความอธิบาย
และกราฟต้องแสดง warning ด้วย

### 6.7 Equations ที่ส่งให้ UI

engine สร้าง `list[EquationStep]` (title + lines) จาก input/ผลจริง:

1. Device law พร้อมค่า `IDSS/VP` หรือ `K/VT` และ domain
2. Bias relation พร้อมค่า `VG`, `RS`, `RD`, `R1/R2` และหมายเหตุ RG
3. Quadratic coefficients + discriminant + ราก (หรือ linear fallback)
4. Root selection: ราก/ค่า VGS/VDS/เหตุผล accept-reject
5. Node voltages + region check พร้อมตัวเลขและ PASS/FAIL (ถ้ามี Q)

ตัวเลขจัดรูปแบบ 4 ตำแหน่งทศนิยม (ค่าสัมประสิทธิ์อาจ 6 ตำแหน่ง) และ normalize `-0.0000`
เป็น `0.0000`; หลีกเลี่ยง string hardcode ใน template

---

## 7. Data Contract

### 7.1 `CircuitInput` (frozen dataclass)

```python
device: str          # "jfet" | "dmos" | "emos"
bias: str            # "fixed" | "self" | "divider" | "feedback"
vdd_v: float
rd_kohm: float
rs_kohm: float
rg_kohm: float
r1_kohm: float
r2_kohm: float
vg_v: float
idss_ma: float
vp_v: float
vt_v: float
k_ma_per_v2: float
```

### 7.2 `AnalyzeResult`

```python
inputs: CircuitInput | None
device: str
bias: str
status: str                  # MODEL_VALID | WARNING_OHMIC | CUTOFF | INVALID | NO_PHYSICAL_ROOT
region: str                  # Saturation | Ohmic | Cutoff | Invalid | No physical root
message: str                 # คำอธิบายสั้นสำหรับ banner
warnings: list[str]
errors: list[str]
idq_ma: float | None
vgsq_v: float | None
vdsq_v: float | None
vg_v: float | None
vs_v: float | None
vd_v: float | None
vth_v: float | None          # VP หรือ VT ที่ใช้
check_rhs_v: float | None    # VGS − Vth
check_pass: bool | None      # None = N/A (cutoff/invalid)
selected_root_ma: float | None
roots: list[RootCandidate]   # id_ma, vgs_v, vds_v, accepted, reason
quadratic: QuadraticInfo | None  # a, b, c, discriminant, is_linear, roots
vg_div_v: float | None
equations: list[EquationStep]
plot_ready: bool             # False เฉพาะ INVALID; True สำหรับ MODEL_VALID/WARNING_OHMIC/CUTOFF/NO_PHYSICAL_ROOT
```

### 7.3 `SensitivityRow`

```python
label: str            # เช่น "RS +20%"
param_key: str        # "rs" | "vg" | "vdd" | "r2" | "rd" | "vt" | "k"
old_value: float
new_value: float
unit: str
status: str
idq_ma: float | None
vgsq_v: float | None
vdsq_v: float | None
delta_idq_ma: float | None
delta_vdsq_v: float | None
query: str            # query string สำหรับลิงก์ "ใช้ค่านี้"
```

### 7.4 I/O Contract (ย่อ)

| Input | หน่วย | ช่วง | ผลเมื่อผิด |
|---|---|---|---|
| device, bias | — | 9 คู่ที่รองรับ | `INVALID` + รายการคู่ที่รองรับ |
| VDD | V | (0, 100] | error ระบุ field |
| RD | kΩ | (0, 1e5] | error |
| RS | kΩ | [0, 1e5]; Self > 0 | error |
| RG | kΩ | (0, 1e5] | error |
| R1,R2 | kΩ | (0, 1e5] | error |
| VG | V | [−100, 100] | error; JFET VG>0 → INVALID |
| IDSS | mA | (0, 1000] | error |
| VP | V | [−100, 0) | error |
| VT | V | (0, 20] | error |
| K | mA/V² | (0, 100] | error |

| Output | หน่วย | หมายเหตุ |
|---|---|---|
| IDQ | mA | `0 ≤ IDQ`; cutoff = 0 |
| VGSQ | V | ตาม bias relation; cutoff = a |
| VDSQ | V | `≥ 0` สำหรับ Q ที่ยืนยัน/เตือน; cutoff = VDD |
| VG, VS, VD | V | node voltages จากสมการวงจร |
| status / region | — | ตาม §6.6 |
| roots + reasons | mA / V | แสดงรากที่ reject ทุกตัว |
| graphs | PNG data URI | 2 ใบ; ไม่มีเมื่อ `plot_ready=False` |

### 7.5 Query parsing & combo selection (ไม่เดาค่าที่มีผลต่อ Q)

**การเลือก combo ใน UI (ไม่ใช้ JS):**
- Device tabs: 3 ลิงก์ (`JFET`, `d-MOSFET`, `e-MOSFET`) → ไป preset ตัวแทนของ device นั้น
  (`jfet→EE02`, `dmos→EE05`, `emos→EE07`)
- Bias tabs: แสดงเฉพาะ bias ที่รองรับกับ device ปัจจุบัน → ลิงก์ไป preset ของ combo นั้น
  (เช่น JFET: EE01/EE02/EE03; d-MOSFET: EE04/EE05/EE06; e-MOSFET: EE07/EE08/EE09)
- การเปลี่ยน combo จึงโหลดค่าตั้งต้นที่สมบูรณ์ของเคสนั้น (ไม่มี field ค้าง/ไม่มี combo
  ที่ไม่รองรับให้เลือก) จากนั้นผู้ใช้แก้ค่าใน form แล้วกด "คำนวณ / อัปเดต Q-point"
- ปุ่ม preset EE01–EE09 ให้ผลเหมือน bias tabs

**การ parse query ที่ `/`:**
1. ไม่มี query เลย → ใช้ preset EE02
2. มี `preset=EE01..EE09` → ใช้ค่าจาก preset เป็น base แล้วให้ query param อื่น
   (เช่น `rs=2`) override field นั้นได้ (ถ้า preset ไม่รู้จัก → `INVALID`)
3. ไม่งั้นต้องมี `device`, `bias` และ field ที่จำเป็นของ combo ครบ:
   - ทุก combo: `vdd`, `rd`
   - `jfet`/`dmos`: `idss`, `vp`; `emos`: `vt`, `k`
   - `fixed`: `vg`; `self`: `rs`; `divider`: `r1`, `r2`, `rs`; `feedback`: (ไม่มี RS/VG)
   - `rg` เป็น optional สำหรับ Fixed/Self/Feedback → default `1000 kΩ`
     (ไม่มีผล DC; ใช้ใน schematic เท่านั้น)
4. **field ที่จำเป็นแต่ขาด/ว่าง → `INVALID`** พร้อมระบุชื่อ field ที่ขาด
   ("ต้องระบุ VDD" ฯลฯ) — **ไม่เดาค่าที่มีผลต่อ Q**
5. field ที่ไม่เกี่ยวข้องกับ combo ถูก ignore (เช่น `idss` เมื่อ device=`emos`,
   `rs` เมื่อ bias=`fixed`/`feedback`, `vg` เมื่อ bias≠fixed)
6. ค่า non-numeric (เช่น `vdd=abc`) → `INVALID` error ที่ field นั้น (ไม่ raise)
7. `device`/`bias` อยู่นอก 9 คู่ที่รองรับ → `INVALID` + รายการ combo ที่รองรับ + ลิงก์ preset
8. sensitivity link สร้าง query ที่มี field ครบทุกตัวของ combo นั้น + ค่าที่เปลี่ยน

**เหตุผล:** ป้องกันการแสดง Q จากค่าที่ผู้ใช้ไม่ได้ตั้งใจ (default ที่ซ่อนอยู่) และทำให้
URL ที่แชร์กันให้ผลเหมือนกัน

---
## 8. Architecture

### 8.1 Module responsibilities (ไฟล์ใหม่ทั้งหมด)

```text
fet_engine.py     # dataclasses, validation, cutoff, quadratic, root filter, status,
                  # equation steps, sensitivity study (pure Python; ไม่ import Flask)
fet_presets.py    # EE01–EE09 presets + reference values + model-limit demos
fet_plots.py      # matplotlib Agg → PNG bytes (transfer×bias, drain load line)
app.py            # Flask routes, query parsing, template rendering
templates/
  base.html       # layout + nav
  index.html      # analyzer page
  validation.html # evidence page
  _result.html    # result partial (status, Q, equations, charts, sensitivity)
static/
  style.css       # CSS เองทั้งหมด (ไม่มี CDN)
tests/
  test_fet_engine.py
  test_fet_presets.py
  test_fet_plots.py
  test_fet_web.py
docs/
  validation-lab06.md
  superpowers/specs/2026-12-22-fet-bias-web-design.md  # เอกสารนี้
```

**ไม่แก้** `jfet_analyzer.py`, `tests/test_jfet_analyzer.py`, `docs/design.md`,
`docs/validation.md` (Lab 5) — regression baseline ต้องยังผ่าน 29 tests

### 8.2 Data flow

```mermaid
flowchart LR
    A[Browser form / preset query] --> B[app.py: parse query]
    B --> C[fet_engine.validate_inputs]
    C -->|errors| D[INVALID result]
    C -->|ok| E[fet_engine.analyze]
    E --> F[cutoff? / quadratic / root filter]
    F --> G[status + node voltages + equations]
    G --> H[fet_plots: transfer x bias]
    G --> I[fet_plots: drain load line]
    G --> J[fet_engine.sensitivity_study]
    H --> K[PNG data URI]
    I --> K
    K --> L[Jinja2 index.html]
    G --> L
    J --> L
    D --> L
    M[/validation] --> N[presets + live analyze + model-limit demos]
    N --> O[validation.html + charts + PASS/FAIL]
```

**หลักการ:** input → validate → device model + bias relation → root filter → status →
equations/graphs/sensitivity → HTML ทุกครั้ง; ไม่มี state เก็บผลข้าม request
(ยกเว้น preset constants) จึงไม่มี stale Q

### 8.3 Flask routes

| Route | Method | ทำอะไร |
|---|---|---|
| `/` | GET | analyzer: parse query/preset → analyze → render form + result + 2 charts + sensitivity |
| `/validation` | GET | coverage EE01–EE09, equation consistency, graphical evidence, sensitivity, model limits (คำนวณสด) |
| `/static/<path>` | GET | CSS (Flask static) |

- ใช้ GET ทั้งหมด → URL แชร์/บุ๊กมาร์กได้ และ preset เป็นลิงก์
- ไม่มี JavaScript framework; ไม่มี CDN; ใช้ HTML form + ปุ่ม submit
- ถ้า query ไม่มีอะไร → ใช้ preset EE02 เป็นค่าเริ่มต้น
- Query params: `preset=EE01..EE09` หรือ `device`, `bias`, `vdd`, `rd`, `rs`, `rg`,
  `r1`, `r2`, `vg`, `idss`, `vp`, `vt`, `k` (ตัวเลขล้วน; หน่วยตาม label)
- Parse ตาม §7.5: field ที่จำเป็นขาด/ผิดรูปแบบ → `INVALID` (ไม่เดาค่าที่มีผลต่อ Q);
  `rg` optional default 1000 kΩ; field ที่ไม่เกี่ยวข้องกับ combo ถูก ignore

### 8.4 UI layout (index)

1. **Header:** ชื่อ Lab 06 + nav `Analyzer` / `Validation`
2. **Preset chips:** EE01–EE09 (label device+bias) → `/?preset=EE03`
3. **Input card (ซ้าย):**
   - device tabs (3) + bias tabs (เฉพาะที่รองรับกับ device; เป็นลิงก์ไป preset ตาม §7.5)
   - fields ตาม combo: VDD, RD + (RS สำหรับ Self/Divider) + (RG สำหรับ Fixed/Self/Feedback)
     + (R1,R2 สำหรับ Divider) + (VG สำหรับ Fixed) + (IDSS,VP หรือ VT,K)
   - hidden `device`, `bias` ใน form; label มีหน่วยชัดเจน + hint ช่วงค่า + หมายเหตุ RG
   - ปุ่ม "คำนวณ / อัปเดต Q-point"
4. **Result card (ขวา):**
   - status banner (สีตาม status) + device/bias ที่ใช้จริง + region
   - Q table: IDQ, VGSQ, VDSQ, VG, VS, VD + check `VDS ≥ VGS − Vth` (PASS/FAIL/N/A)
   - warnings/errors
   - roots + เหตุผลที่ reject
   - equations (จาก engine) แบบ monospace
5. **Graphs:** 2 การ์ด (Transfer×Bias, Drain Load Line) + caption อธิบายจุดตัด/Q;
   ถ้า `plot_ready=False` (INVALID) แสดงข้อความ "ไม่สร้างกราฟเพราะ input/เงื่อนไขไม่ผ่าน";
   ถ้า `NO_PHYSICAL_ROOT` แสดงกราฟเส้นโค้ง/ไบอัสพร้อมรากที่ถูก reject (ไม่มี Q marker)
6. **Sensitivity:** ตาราง ΔIDQ/ΔVDSQ + status + ลิงก์ "ใช้ค่านี้" (เปิดผลใหม่ด้วยค่านั้น)

**ห้าม** แสดง Q ชุดเก่าเมื่อ input เปลี่ยน: ทุกอย่าง render จาก `AnalyzeResult` ของ request
นั้น; ถ้า status INVALID/NO_PHYSICAL_ROOT ให้แสดง `—` และเหตุผล (กราฟของ
NO_PHYSICAL_ROOT แสดงเฉพาะเส้นกับรากที่ reject ไม่มี Q marker)

### 8.5 UI layout (validation)

1. **Coverage:** ตาราง EE01–EE09 (device, bias, parameters, computed Q/region/status,
   reference values, PASS/FAIL, ลิงก์เปิดใน Analyzer) — PASS จากการเทียบค่าจริงกับ reference
2. **Equation Consistency:** ตาราง 9 เคส แสดง `ID_device(VGSQ)` เทียบ `IDQ`, residual,
   `VGS` จาก bias relation เทียบ `VGSQ`, `VDS` จาก node voltages เทียบ `VDSQ`, PASS/FAIL;
   พร้อม 3 ตัวอย่างแทนค่า (JFET/d-MOSFET/e-MOSFET) จาก `result.equations`
3. **Graphical Q-point:** ฝังกราฟของ 3 ตัวแทน (เช่น EE01, EE06, EE09) + caption ว่า Q อยู่บน
   จุดตัดและบน load line; ลิงก์ไปกราฟเต็มใน Analyzer
4. **Sensitivity:** ตารางตัวอย่าง EE02 (RS ±20%), EE07 (VG ±1 V), EE08 (VT ±10%)
   พร้อม ΔIDQ และคำอธิบายทิศทางที่สังเกตได้
5. **Model Limits:** ตาราง LIM-1…LIM-5 (status, region, message, เหตุผลที่ไม่ยืนยันผล)
6. **Reproduce:** คำสั่งรัน + test command + environment

### 8.6 Schematic

- แสดง schematic แบบ HTML/CSS/SVG อย่างง่ายในหน้า index (ไม่ใช้รูปจากภายนอก)
- ใช้สัญลักษณ์ต่างกัน: JFET (gate bar + channel), MOSFET (gate oxide + channel)
  และ label ขา G/D/S ให้ตรง
- แสดงเฉพาะอุปกรณ์ที่อยู่ในวงจร: RD, RS (ถ้าใช้), RG (ถ้าใช้), R1/R2 (Divider),
  VDD, VG (Fixed), และ Q-point node markers
- Feedback: ลาก RG จาก Drain ไป Gate; Source grounded (RS=0)
- มี caption อธิบาย RG ว่า `IG≈0` จึงไม่มีผล DC
- ถ้าเวลาไม่พอ: ใช้ตาราง "วงจรที่ใช้" + สมการ + label node แทน schematic เต็ม
  (แต่ต้องไม่แสดงการต่อสายที่ขัดกับสมการ)

---

## 9. Graph Specification

สร้างด้วย matplotlib backend `Agg`, ฟอนต์ default (อังกฤษ/ตัวเลขเท่านั้น เพราะฟอนต์
DejaVu ไม่มี Thai; Thai อยู่ใน HTML), บันทึกเป็น PNG bytes → base64 data URI
ใช้ `threading.Lock` ครอบการสร้าง/บันทึก figure และ `plt.close(fig)` ทุกครั้ง

### 9.1 Graph A — Transfer Characteristic × Bias Line

- แกน X: `VGS (V)`; แกน Y: `ID (mA)`
- เส้น device:
  - JFET: sample `VGS` จาก `VP` ถึง 0 (241 จุด) ด้วย Shockley
  - d-MOSFET: sample จาก `VP` ถึง `x_hi` (รวม VGS บวกถ้าเส้นไบอัสตัด)
  - e-MOSFET: sample จาก `VT` ถึง `x_hi` ด้วย `K(VGS−VT)²`
- เส้น bias:
  - `b > 0`: `ID = (a − VGS)/b` เฉพาะช่วงที่ `ID ≥ 0` (VGS ≤ a)
  - `b = 0` (Fixed): เส้นตั้ง `VGS = VG`
- Q marker ที่ `(VGSQ, IDQ)` + annotation ค่า; ถ้า status CUTOFF วางที่ `(VGSQ, 0)`
- เส้น dashed ที่ `VGS = VP` (JFET/d-MOSFET) หรือ `VGS = VT` (e-MOSFET) พร้อม label
- ช่วงแกน:
  - JFET: `[min(VP, a, VGSQ), 0]` (ขยายซ้ายถ้า cutoff ที่ VG < VP)
  - d-MOSFET: `[VP, max(0, a + 0.5, VGSQ + 0.5)]`
  - e-MOSFET: `[min(VT, VGSQ if cutoff), max(VT + 1.5, VGSQ + 1.0)]`
  - y: `[0, 1.15·max(IDSS หรือค่าสูงสุดของ curve ในช่วง, IDQ)]`
- legend: device law, bias line, Q-point, threshold line
- title: `Transfer Characteristic x Bias Line — {DEVICE} {BIAS}` (อังกฤษ)
- ถ้า `WARNING_OHMIC`: เพิ่มข้อความเตือนบนกราฟ (สีส้ม/แดง) ว่า region ไม่ผ่าน
- ถ้า `NO_PHYSICAL_ROOT`: วาด curve + bias line ตามปกติ, วาดรากที่ reject ทุกตัวเป็น
  marker กากบาท (สีเทา/แดง) พร้อม label เหตุผลโดยย่อ และข้อความ "No physical Q-point";
  **ไม่มี Q marker** (แกน x ต้องครอบคลุม VGS ของรากที่ reject ถ้าอยู่ในขอบเขตที่สมเหตุผล)

### 9.2 Graph B — DC Drain Load Line + Q

- แกน X: `VDS (V)`; แกน Y: `ID (mA)`
- load line: `ID = (VDD − VDS)/(RD + RS_eff)` จาก `(VDD, 0)` ถึง `(0, VDD/(RD+RS_eff))`
- Q marker `(VDSQ, IDQ)` + annotation; dashed guide ไปแกน
- title: `DC Drain Load Line — {DEVICE} {BIAS}`
- caption ใน HTML: "กราฟนี้ตรวจความสัมพันธ์ VDS–ID ไม่ใช่การนำ Shockley ไปตัดกับ load line
  บนแกนเดียวกัน"
- ถ้า `WARNING_OHMIC`: แสดง warning บนกราฟ; ถ้า CUTOFF: Q อยู่ที่ `(VDD, 0)`
- ถ้า `NO_PHYSICAL_ROOT`: วาดเฉพาะ load line + ข้อความ "No physical Q-point" (ไม่มี Q marker)
- ไม่สร้างกราฟเมื่อ `plot_ready=False` (INVALID / ไม่มีพารามิเตอร์พอ)

---

## 10. Sensitivity Study Specification

`fet_engine.sensitivity_study(result) -> list[SensitivityRow]` คำนวณจาก input ปัจจุบัน
(เฉพาะเมื่อ base result มี Q หรือ cutoff; ถ้า INVALID/NO_PHYSICAL_ROOT → ตารางว่าง):

| Bias | การเปลี่ยนแปลง |
|---|---|
| ทุกแบบ | `VDD ±10%` |
| Self, Divider | `RS ±20%` (ถ้า RS > 0) |
| Fixed | `VG ±1 V` |
| Divider | `R2 ±10%` (ทำให้ VG เปลี่ยน) |
| Feedback | `RD ±20%` |
| e-MOSFET (ทุก bias) | `VT ±10%`, `K ±10%` |

แต่ละแถว: ค่าใหม่, status, IDQ, VGSQ, VDSQ, ΔIDQ, ΔVDSQ และ query string สำหรับลิงก์
"ใช้ค่านี้" (เปิดหน้า Analyzer ด้วยค่านั้นจริง → กราฟเปลี่ยน)

การตีความ (แสดงเป็นข้อความจากผลจริง): เช่น "RS เพิ่ม → |VGS| เพิ่ม → IDQ ลด" หรือ
"VG เพิ่ม → IDQ เพิ่ม" โดยคำนวณทิศทางจากค่า ΔIDQ จริง ไม่ hardcode

---
## 11. Test & Validation Plan

### 11.1 Engine tests (`tests/test_fet_engine.py`)

- **Preset/reference:** 9 เคส EE01–EE09 → IDQ/VGSQ/VDSQ/VG/VS/VD/region/status ตรง reference
  (tolerance 1e-5 หรือ 1e-4 สำหรับค่าที่ปัด)
- **Equation consistency:** ทุกเคสที่นำกระแส → `device_law(VGSQ) ≈ IDQ`;
  `VGSQ = a − b·IDQ`; `VDSQ = VDD − IDQ·(RD+RS_eff)`; node voltages ตรง
- **Root rejection:** EE02 (roots 2, 8; reject 8 เพราะ VGS=−8 < VP),
  EE03 (roots 4.127, 11.873; reject 11.873), EE08 (roots 2, 18; reject 18),
  EE09 (roots 4, 6.25; reject 6.25) — ตรวจ `roots[].reason`
- **Cutoff:** EE07 VG=1 → IDQ=0, VGSQ=1, VDSQ=15, CUTOFF;
  d-MOSFET fixed VG=−5 → CUTOFF; JFET fixed VG=−5 → CUTOFF;
  e-MOSFET divider (EE08 ปรับ R1=400, R2=10 → VG≈0.366 V ≤ VT=2) → CUTOFF
  - หมายเหตุ: JFET/dMOS divider cutoff เป็นไปไม่ได้ภายใต้ `VDD,R1,R2 > 0` เพราะ
    `VG > 0 > VP`; บันทึกข้อจำกัดนี้ใน docs (ไม่เขียน test ที่เป็นไปไม่ได้)
- **Invalid:** VP=0, VP>0, IDSS=0, VT=0, K=0, VDD=0, RD=0, RS=0 (Self),
  R1=0, R2=0, non-finite, unsupported combo (emos+self), JFET fixed VG=+1
- **Ohmic warning:** EE02 VDD=6 → WARNING_OHMIC, IDQ=2, VDSQ=0, check fail;
  e-MOSFET EE07 RD=3.5 → WARNING_OHMIC (VDS=1 < 2)
- **No physical root:** EE07 RD=4 → VDS=−1 ถูกกรอง → NO_PHYSICAL_ROOT
- **Boundary:** EE07 RD=3.25 → VDS=2 = VGS−VT → MODEL_VALID (Saturation)
  - หมายเหตุ: สำหรับ parameter ที่ผ่าน validation และไม่อยู่ใน cutoff พบว่า
    discriminant > 0 เสมอ (`D = 1 − 4·IDSS·u·v` สำหรับ Shockley, `D = 1 + 4Kwb`
    สำหรับ e-MOSFET) ดังนั้น `NO_PHYSICAL_ROOT` ในทางปฏิบัติมาจาก physical filter
    (เช่น VDS<0); helper `quadratic_roots()` ยังต้องมี guard `D<0` และ test helper
    แยกด้วย synthetic coefficients
- **Sensitivity:** RS ±20% ใน EE02 → IDQ ลด/เพิ่มตามทิศทาง; VG ±1 V ใน EE07;
  VT ±10% ใน EE08; ทุก row มี query string ที่ analyze กลับได้ค่าเดียวกัน
- **Query parser / partial input:** `device=emos&bias=divider` ไม่มี field ครบ →
  INVALID ระบุ field ที่ขาด (ไม่เดาค่า); field ที่ไม่เกี่ยวข้องถูก ignore;
  `rg` optional default 1000

### 11.2 Preset tests (`tests/test_fet_presets.py`)

- มีครบ 9 codes, device/bias ตรงใบงาน, parameters ตรงตาราง §4
- reference values มีครบทุก field และไม่ซ้ำผิด
- model-limit demos 5 รายการมีพารามิเตอร์/expected status ครบ

### 11.3 Plot tests (`tests/test_fet_plots.py`)

- valid case → PNG bytes ขึ้นต้น `\x89PNG`, ขนาด > 0 (ทั้ง 2 กราฟ)
- cutoff/ohmic → ยังสร้างกราฟได้และมี Q
- `NO_PHYSICAL_ROOT` → `plot_ready=True`, สร้างกราฟได้ (curve + bias/rejected roots,
  ไม่มี Q marker)
- INVALID → `plot_ready=False`; plot functions raise `ValueError` ถ้าถูกเรียก
- เรียกซ้ำหลายครั้งไม่ leak figure (จำนวน figure กลับมาเท่าเดิม)

### 11.4 Web tests (`tests/test_fet_web.py`)

- `GET /` → 200, มี form, preset EE01–EE09, Q ของ EE02 (`2.0000`), status MODEL_VALID
- `GET /?preset=EE01..EE09` → 200 และค่าที่แสดงตรง engine/reference (อย่างน้อย IDQ/VGSQ/VDSQ)
- **ER-01:** เปลี่ยน `rs` ของ EE02 (1→2) → ค่า Q เปลี่ยนตาม engine และต่างจากเดิม;
  เปลี่ยน `vdd`/`vg`/device parameter แล้วผลเปลี่ยนจริง
- **ER-02:** `/?preset=EE07&vg=1` → CUTOFF, IDQ=0; `/?preset=EE02&vdd=6` →
  WARNING_OHMIC + warning; `/?preset=EE01&vg=1` → INVALID และไม่มี Q;
  `/?preset=EE07&rd=4` → NO_PHYSICAL_ROOT
- input ผิด: `vdd=abc`, `vp=1`, `idss=0` → 200 (หน้า error) ไม่ 500, แสดง error,
  ไม่แสดง `MODEL_VALID`
- partial query: `/?device=emos&bias=divider` (ไม่มี field) → INVALID ระบุ field ที่ขาด
  และไม่คำนวณ Q; `/?preset=EE02&rs=2` (preset + override) → ใช้ค่าที่ override
- unsupported combo: `device=emos&bias=self` → INVALID + ข้อความ + รายการ combo ที่รองรับ
- e-MOSFET divider cutoff: `/?preset=EE08&r1=400&r2=10` → CUTOFF
- graph: valid page มี `data:image/png;base64,` 2 จุด; invalid page ไม่มีกราฟ Q
- `GET /validation` → 200, มี EE01–EE09 ครบ, ทุกแถว coverage PASS,
  มี equation consistency, sensitivity, model limits LIM-1…LIM-5
- ไม่มี stale Q: request A (EE02) แล้ว request B (invalid) → B ไม่มีค่า Q ของ A

### 11.5 Regression

```powershell
python -m unittest discover -s tests -v
```

ต้องได้ทั้ง 29 tests ของ Lab 5 + tests ใหม่ทั้งหมด OK (ห้ามแก้ test เดิม)

### 11.6 หลักฐาน (`docs/validation-lab06.md`)

1. Environment + วิธีรัน (`python app.py`, เปิด `http://127.0.0.1:5000`)
2. Coverage EE01–EE09: input, observed (จากหน้าเว็บจริง/engine), reference, PASS
3. Equation Consistency: 3 ตัวอย่าง (JFET EE02, d-MOSFET EE06, e-MOSFET EE08)
   พร้อมแทนค่าและ residual
4. Graphical Q-point: รูปกราฟจริง (save จากหน้าเว็บ/plot function) + อธิบายจุดตัดและ
   load line; ตรวจพิกัด Q ตรงกับตัวเลข
5. Sensitivity: ตารางและทิศทาง (EE02 RS, EE07 VG, EE08 VT)
6. Model Limits: LIM-1…LIM-5 + เหตุผลเชิงวิศวกรรม
7. หลักฐานการใช้ Web UI: screenshot หน้า index/validation (ถ้าเครื่องมือ browser พร้อม)
   หรือ HTTP output + URL ที่ใช้จริง; ระบุ commit SHA
8. สรุป PASS/FAIL และข้อจำกัดของ ideal model

### 11.7 README update

เพิ่มส่วน **Lab 06** (ไม่ลบ Lab 5): วิธีติดตั้ง/รัน Flask, URL, presets, features,
tests, validation evidence links, units/assumptions, ข้อจำกัด และ commit SHA

---

## 12. Requirements Mapping (ER-01…ER-06)

| Requirement | วิธีตอบในระบบ | หลักฐาน |
|---|---|---|
| ER-01 ค่าต้องสัมพันธ์กับ input ปัจจุบัน | ทุก request analyze ใหม่จาก query; ไม่มี cache/state; sensitivity ใช้ engine เดียวกัน | web test เปลี่ยน RS/VDD/VG/VT; หน้า validation |
| ER-02 ไม่ยืนยันผลเมื่อโมเดลไม่ครอบคลุม | status model §6.6; INVALID/NO_PHYSICAL_ROOT ไม่มี Q; Ohmic มี warning; cutoff แยกสถานะ | tests + LIM-1…5 + UI banner |
| ER-03 หน่วย/นิยามแรงดันชัด, ค่า/กราฟ/สถานะชุดเดียวกัน | units ใน label/ตาราง; result เดียวใช้ทั้ง Q/กราฟ/สมการ; node voltages อ้าง ground | UI + tests + docs |
| ER-04 Q บนกราฟจากผลจริง + ข้อจำกัด region | graph สร้างจาก result; warning บนกราฟ; load line แยกแกน | plot tests + screenshots |
| ER-05 UI ช่วยเลือก/ปรับ/เห็น Q/อธิบายได้ | preset chips, form, Q table, equations, 2 กราฟ, sensitivity | หน้า index + validation |
| ER-06 เหตุผลเชิงวิศวกรรม ไม่ใช่ PASS ลอย ๆ | แสดงสมการแทนค่า + root selection + region check + sensitivity direction | validation page + docs |

---

## 13. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| matplotlib ไม่ thread-safe ใน Flask | global `Lock` + สร้าง/close figure ต่อ request + Agg |
| ตัวเลข/ปัดเศษทำให้ reference ไม่ตรง | tolerance ใน test; format 4 ตำแหน่ง; normalize -0 |
| root filter ผิด (รับราก spurious) | filter ตาม §6.5 + tests ทุกเคส + แสดง reason |
| e-MOSFET ถูกใช้ Shockley | engine แยก branch ตาม device + test device law |
| stale Q เมื่อ input เปลี่ยน | ไม่เก็บ state; template ใช้ result ปัจจุบัน; test request A→B |
| หน้าเว็บพังเมื่อ input ไม่ใช่ตัวเลข | parse แบบ defensive → INVALID; test `vdd=abc` |
| ฟอนต์ไทยใน matplotlib เป็นกล่อง | กราฟใช้ภาษาอังกฤษ/ตัวเลข; Thai อยู่ใน HTML |
| งานเกินเวลา / scope creep | จำกัด 9 คู่, GET form, ไม่มี JS framework/DB |
| Lab 5 เสียหาย | ไม่แตะไฟล์ Lab 5; รัน regression 29 tests ทุกครั้ง |
| Windows console encoding | หลีกเลี่ยง print Thai ใน test/engine; HTML UTF-8 |

---

## 14. Open Questions (ให้ผู้ใช้อนุมัติ/ตอบ)

ประเด็นจาก builder check ถูกปิดในเอกสารแล้ว: query parsing/partial input (§7.5 — ไม่เดาค่าที่มีผล
ต่อ Q), `NO_PHYSICAL_ROOT` แสดงกราฟ curve/bias + rejected roots โดยไม่มี Q marker (§9),
cutoff test ของ divider แก้เป็น e-MOSFET divider และบันทึกว่า JFET/dMOS divider cutoff
เป็นไปไม่ได้ (§11.1)

คำถามที่เหลือ (มีข้อเสนอแนะ; ถ้าไม่ตอบจะใช้ข้อเสนอแนะ):
1. **Preset EE01/EE05:** ใช้ค่าที่เสนอใน §4 (EE01 `VG=−2 V, RS=0`; EE05 self-bias ค่าเดียวกับ
   EE02) หรือต้องการค่าอื่นจากตัวอย่างในวิชา? — *แนะนำใช้ค่าที่เสนอ*
2. **Schematic:** ทำ SVG/HTML อย่างง่ายในหน้า index (Recommended) หรือใช้ตารางวงจร+สมการแทน?
3. **Sensitivity:** ชุดการเปลี่ยนแปลงใน §10 เพียงพอหรือต้องการเพิ่ม (เช่น RD ±20% ทุก bias,
   R1 ±10%)? — *แนะนำชุดตาม §10*
4. **ภาษา UI:** ไทยเป็นหลัก + ศัพท์อังกฤษ (Recommended) หรืออังกฤษทั้งหมด?
5. **Validation evidence:** screenshot จาก browser (ถ้าเครื่องมือพร้อม) + ตาราง computed
   เพียงพอหรือต้องการไฟล์ CSV/JSON export เพิ่ม? — *แนะนำ screenshot + ตาราง computed*

**Stack:** ยืนยัน Flask local + Python engine + matplotlib PNG ตามที่ตกลง ("เลือกเลยครับ")

---

## 15. Approval

> **สถานะ: อนุมัติแล้ว** — นักศึกษาตอบ "อนุมัติ" เมื่อ 2026-12-22 โดยใช้ข้อเสนอแนะ
> ทั้งหมดใน §14 (EE01/EE05 ตาม §4, schematic SVG ง่าย, sensitivity ตาม §10,
> ภาษาไทย+ศัพท์อังกฤษ, evidence = screenshot + ตาราง computed)

**Design reviewed and approved by me:** นักศึกษาเจ้าของ repo (อนุมัติผ่านแชตกับ AI)

**เหตุผล:**
1. ครอบคลุม EE01–EE09 ครบทั้ง 3 ตระกูล FET และ 4 วิธีไบอัสตามใบงาน Lab 06
2. แยก engine ออกจาก Web ทำให้สมการ/test ตรวจย้อนหลังได้ และไม่ทำ Lab 5 เสียหาย
3. มี status model ที่ไม่ยืนยันผลเมื่อโมเดลไม่ครอบคลุม (ER-02) และกราฟมาจากผลคำนวณจริง
4. โครงสร้างไม่ซับซ้อน รัน offline ได้ด้วย Flask + matplotlib ที่มีอยู่แล้ว

**วันที่:** 2026-12-22

ขั้นต่อไป: invoke `writing-plans` → เขียนแผนงานย่อย → implement ตาม TDD
→ รัน tests → เก็บหลักฐาน → อัปเดต README/validation → commit/push




