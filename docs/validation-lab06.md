# Validation — Lab 06 Interactive FET Bias & Q-Point Analysis

เอกสารนี้บันทึกหลักฐานการตรวจผลจริงของ Lab 06 ตาม spec §11.6 โดยค่าทุกตัวในตาราง
มาจากการรัน engine/หน้าเว็บจริง (ไม่ใช่การคัดลอก Expected ไปใส่) และตรวจย้อนหลังได้ด้วย
test suite + หน้า `/validation` ที่คำนวณสด

- **Commit ที่ตรวจ (โค้ด Lab 06):** `cc56c12cd9c83e244a7d737fe88a36a88db6793a` (`cc56c12`)
  (รวม final-review fixes; commit เอกสาร/หลักฐานนี้ต่อยอดจาก commit ข้างต้น)
- **Baseline Lab 5:** `5982d3330c9e2af663794a016a4a525685456684` (`5982d33`) — ไม่ถูกแก้

---

## 1. Environment และวิธีรัน

| รายการ | ค่า |
|---|---|
| OS | Windows (เครื่อง lab, win32) |
| Python | 3.10.11 |
| Flask | 3.1.3 |
| Jinja2 | 3.1.6 |
| matplotlib | 3.10.9 (backend `Agg`) |
| Browser (เก็บ screenshot) | Chromium ผ่าน OpenCode desktop browser tools |
| Flask server ที่ใช้เก็บหลักฐาน | `python app.py` → `http://127.0.0.1:5000` |
| วิธีรัน tests | `python -m unittest discover -s tests -v` |
| ผล tests รวม | `Ran 89 tests ... OK` (Lab 5 = 29, Lab 06 ใหม่ = 60) |
| Protected files Lab 5 | `git diff --name-only 5982d33 -- jfet_analyzer.py tests/test_jfet_analyzer.py docs/design.md docs/validation.md` → ว่าง |

ติดตั้งและรัน:

```powershell
python -m pip install -r requirements.txt
python app.py
# Analyzer:   http://127.0.0.1:5000/
# Validation: http://127.0.0.1:5000/validation
python -m unittest discover -s tests -v
python scripts/export_lab06_graphs.py   # สร้าง outputs/lab06_*.png จาก engine
```

requirement สำคัญ: `Flask>=3.0,<4` และ `matplotlib>=3.5,<4`; ไม่มี JavaScript framework,
ไม่มี CDN — หน้าเว็บใช้ HTML form + GET ล้วน ทำงาน offline ได้

---

## 2. Coverage — EE01–EE09 (9/9 PASS)

ตรวจด้วย `fet_presets.check_coverage()` เทียบกับ reference ใน spec §4 และตรวจหน้าเว็บจริง
`/?preset=EE01` … `/?preset=EE09` (ทุกหน้าตอบ HTTP 200 และแสดงค่าตรงกัน)

| Code | Device | Bias | Inputs (V, mA, kΩ, mA/V²) | IDQ (mA) | VGSQ (V) | VDSQ (V) | VG (V) | VS (V) | VD (V) | Status / Region | Reference (IDQ / VGSQ / VDSQ) | Result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EE01 | JFET | Fixed | VDD=15, RD=2, RG=1000, VG=−2, IDSS=8, VP=−4 | 2.0000 | −2.0000 | 11.0000 | −2.0000 | 0.0000 | 11.0000 | MODEL_VALID / Saturation | 2.0000 / −2.0000 / 11.0000 | **PASS** |
| EE02 | JFET | Self | VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4 | 2.0000 | −2.0000 | 9.0000 | 0.0000 | 2.0000 | 11.0000 | MODEL_VALID / Saturation | 2.0000 / −2.0000 / 9.0000 | **PASS** |
| EE03 | JFET | Divider | VDD=15, RD=1, RS=1, R1=400, R2=100, IDSS=8, VP=−4 | 4.1270 | −1.1270 | 6.7460 | 3.0000 | 4.1270 | 10.8730 | MODEL_VALID / Saturation | 4.127017 / −1.127017 / 6.745967 | **PASS** |
| EE04 | d-MOSFET | Fixed | VDD=15, RD=0.5, RG=1000, VG=1, IDSS=8, VP=−4 | 12.5000 | 1.0000 | 8.7500 | 1.0000 | 0.0000 | 8.7500 | MODEL_VALID / Saturation | 12.5000 / 1.0000 / 8.7500 | **PASS** |
| EE05 | d-MOSFET | Self | VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4 | 2.0000 | −2.0000 | 9.0000 | 0.0000 | 2.0000 | 11.0000 | MODEL_VALID / Saturation | 2.0000 / −2.0000 / 9.0000 | **PASS** |
| EE06 | d-MOSFET | Divider | VDD=15, RD=0.5, RS=0.2, R1=400, R2=100, IDSS=8, VP=−4 | 11.2660 | 0.7468 | 7.1138 | 3.0000 | 2.2532 | 9.3670 | MODEL_VALID / Saturation | 11.266028 / 0.746794 / 7.113780 | **PASS** |
| EE07 | e-MOSFET | Fixed | VDD=15, RD=2, RG=1000, VG=4, VT=2, K=1 | 4.0000 | 4.0000 | 7.0000 | 4.0000 | 0.0000 | 7.0000 | MODEL_VALID / Saturation | 4.0000 / 4.0000 / 7.0000 | **PASS** |
| EE08 | e-MOSFET | Divider | VDD=15, RD=2, RS=0.5, R1=200, R2=100, VT=2, K=0.5 | 2.0000 | 4.0000 | 10.0000 | 5.0000 | 1.0000 | 11.0000 | MODEL_VALID / Saturation | 2.0000 / 4.0000 / 10.0000 | **PASS** |
| EE09 | e-MOSFET | Feedback | VDD=12, RD=2, RG=1000, VT=2, K=1 | 4.0000 | 4.0000 | 4.0000 | 4.0000 | 0.0000 | 4.0000 | MODEL_VALID / Saturation | 4.0000 / 4.0000 / 4.0000 | **PASS** |

**Coverage: 9/9 PASS** (mismatch list ว่างทุกเคส; หน้าเว็บแสดงค่าตรงกับ engine/reference)

Root rejection ที่ตรวจในเคสข้างต้น:

- EE02: ราก `ID = 2.0, 8.0 mA` → reject `8.0 mA` เพราะ `VGS = −8.0 V < VP = −4.0 V`
- EE03: ราก `ID = 4.127, 11.873 mA` → reject `11.873 mA` เพราะ `VGS = −8.873 V < VP`
- EE06: ราก `ID = 11.266, 108.734 mA` → reject `108.734 mA` เพราะ `VGS = −18.747 V < VP`
- EE08: ราก `ID = 2.0, 18.0 mA` → reject `18.0 mA` เพราะ `VGS = −4.0 V < VT = 2.0 V`
- EE09: ราก `ID = 4.0, 6.25 mA` → reject `6.25 mA` เพราะ `VGS = −0.5 V < VT = 2.0 V`

---

## 3. Equation Consistency (9/9 PASS)

ตรวจสามสมการอิสระทุกเคส (เกณฑ์ |residual| < 1e-6):

1. `device_law(VGSQ) − IDQ` (mA)
2. `(a − b·IDQ) − VGSQ` (V) — bias line
3. `(VDD − IDQ·(RD + RS_eff)) − VDSQ` (V)

| Code | Device | Bias | Device-law ID (mA) | Residual ID (mA) | Residual bias (V) | Residual VDS (V) | Result |
|---|---|---|---|---|---|---|---|
| EE01 | JFET | Fixed | 2.000000 | 0.0 | 0.0 | 0.0 | **PASS** |
| EE02 | JFET | Self | 2.000000 | 0.0 | 0.0 | 0.0 | **PASS** |
| EE03 | JFET | Divider | 4.127017 | 8.88×10⁻¹⁶ | 0.0 | 8.88×10⁻¹⁶ | **PASS** |
| EE04 | d-MOSFET | Fixed | 12.500000 | 0.0 | 0.0 | 0.0 | **PASS** |
| EE05 | d-MOSFET | Self | 2.000000 | 0.0 | 0.0 | 0.0 | **PASS** |
| EE06 | d-MOSFET | Divider | 11.266028 | 7.11×10⁻¹⁵ | 0.0 | 8.88×10⁻¹⁶ | **PASS** |
| EE07 | e-MOSFET | Fixed | 4.000000 | 0.0 | 0.0 | 0.0 | **PASS** |
| EE08 | e-MOSFET | Divider | 2.000000 | 0.0 | 0.0 | 0.0 | **PASS** |
| EE09 | e-MOSFET | Feedback | 4.000000 | 0.0 | 0.0 | 0.0 | **PASS** |

**Equation Consistency: 9/9 PASS** (residual อยู่ในระดับ floating-point roundoff)

### 3.1 Worked Example — JFET EE02 (Self Bias)

Inputs: `VDD=15 V, RD=2 kΩ, RS=1 kΩ, RG=1000 kΩ, IDSS=8 mA, VP=−4 V`

```text
1. Device Law
   JFET Shockley law: ID = IDSS * (1 - VGS/VP)^2
   IDSS = 8.0000 mA, VP = -4.0000 V
   Substitute: ID = 8.0000 * (1 - VGS / (-4.0000))^2 mA
   Domain: VP <= VGS <= 0 (VGS > 0 is INVALID)

2. Bias Relation
   Bias relation: VGS = a - b*ID, a = 0.0000 V, b = 1.0000 kOhm
   Self bias: VG = 0 V, VGS = -ID * RS
   RS = 1.0000 kOhm
   RG = 1000.0000 kOhm: IG ~ 0, no DC effect

3. Quadratic Equation
   A = 0.500000, B = -5.000000, C = 8.000000
   Coefficients: 0.5000*ID^2 + (-5.0000)*ID + (8.0000) = 0
   Discriminant: D = B^2 - 4*A*C = 9.000000
   Roots: ID = 2.000000 mA, ID = 8.000000 mA

4. Root Selection
   ID = 2.000000 mA -> VGS = -2.0000 V, VDS = 9.0000 V -> ACCEPT
   ID = 8.000000 mA -> VGS = -8.0000 V, VDS = -9.0000 V -> REJECT:
       VGS = -8.0000 V < VP = -4.0000 V (นอกย่าน JFET)
   Selected: IDQ = 2.0000 mA (lowest accepted ID)

5. Node Voltages and Region Check
   VG = 0.0000 V, VS = IDQ*RS_eff = 2.0000 V, VD = VDD - IDQ*RD = 11.0000 V
   VGSQ = -2.0000 V, VDSQ = 9.0000 V
   Check: VDS = 9.0000 V vs VGS - Vth = 2.0000 V -> PASS
   Region: Saturation
   Result: MODEL_VALID (ideal saturation model)
```

Residual: device law `2.0 − 2.0 = 0.0 mA`; bias `(0 − 1·2.0) − (−2.0) = 0.0 V`;
VDS `(15 − 2·(2+1)) − 9.0 = 0.0 V`

### 3.2 Worked Example — d-MOSFET EE06 (Voltage Divider Bias)

Inputs: `VDD=15 V, RD=0.5 kΩ, RS=0.2 kΩ, R1=400 kΩ, R2=100 kΩ, IDSS=8 mA, VP=−4 V`

```text
1. Device Law
   d-MOSFET Shockley law: ID = IDSS * (1 - VGS/VP)^2
   IDSS = 8.0000 mA, VP = -4.0000 V
   Substitute: ID = 8.0000 * (1 - VGS / (-4.0000))^2 mA
   Domain: VGS >= VP

2. Bias Relation
   Bias relation: VGS = a - b*ID, a = 3.0000 V, b = 0.2000 kOhm
   Divider bias: VG = VDD * R2 / (R1 + R2)
   VG = 15.0000 * 100.0000 / (400.0000 + 100.0000) = 3.0000 V
   VGS = VG - ID * RS, RS = 0.2000 kOhm
   Gate current IG ~ 0: no DC loading on divider

3. Quadratic Equation
   A = 0.020000, B = -2.400000, C = 24.500000
   Coefficients: 0.0200*ID^2 + (-2.4000)*ID + (24.5000) = 0
   Discriminant: D = B^2 - 4*A*C = 3.800000
   Roots: ID = 11.266028 mA, ID = 108.733972 mA

4. Root Selection
   ID = 11.266028 mA -> VGS = 0.7468 V, VDS = 7.1138 V -> ACCEPT
   ID = 108.733972 mA -> VGS = -18.7468 V, VDS = -61.1138 V -> REJECT:
       VGS = -18.7468 V < VP = -4.0000 V (นอกย่าน d-MOSFET)
   Selected: IDQ = 11.2660 mA (lowest accepted ID)

5. Node Voltages and Region Check
   VG = 3.0000 V, VS = IDQ*RS_eff = 2.2532 V, VD = VDD - IDQ*RD = 9.3670 V
   VGSQ = 0.7468 V, VDSQ = 7.1138 V
   Check: VDS = 7.1138 V vs VGS - Vth = 4.7468 V -> PASS
   Region: Saturation
   Result: MODEL_VALID (ideal saturation model)
```

Residual: device law `7.11×10⁻¹⁵ mA`; bias `0.0 V`; VDS `8.88×10⁻¹⁶ V`

### 3.3 Worked Example — e-MOSFET EE08 (Voltage Divider Bias)

Inputs: `VDD=15 V, RD=2 kΩ, RS=0.5 kΩ, R1=200 kΩ, R2=100 kΩ, VT=2 V, K=0.5 mA/V²`

```text
1. Device Law
   e-MOSFET square law: ID = K * (VGS - VT)^2
   K = 0.5000 mA/V^2, VT = 2.0000 V
   Substitute: ID = 0.5000 * (VGS - (2.0000))^2 mA
   Domain: VGS > VT (VGS <= VT is Cutoff)

2. Bias Relation
   Bias relation: VGS = a - b*ID, a = 5.0000 V, b = 0.5000 kOhm
   Divider bias: VG = VDD * R2 / (R1 + R2)
   VG = 15.0000 * 100.0000 / (200.0000 + 100.0000) = 5.0000 V
   VGS = VG - ID * RS, RS = 0.5000 kOhm
   Gate current IG ~ 0: no DC loading on divider

3. Quadratic Equation
   A = 0.125000, B = -2.500000, C = 4.500000
   Coefficients: 0.1250*ID^2 + (-2.5000)*ID + (4.5000) = 0
   Discriminant: D = B^2 - 4*A*C = 4.000000
   Roots: ID = 2.000000 mA, ID = 18.000000 mA

4. Root Selection
   ID = 2.000000 mA -> VGS = 4.0000 V, VDS = 10.0000 V -> ACCEPT
   ID = 18.000000 mA -> VGS = -4.0000 V, VDS = -30.0000 V -> REJECT:
       VGS = -4.0000 V < VT = 2.0000 V (ไม่นำกระแส e-MOSFET)
   Selected: IDQ = 2.0000 mA (lowest accepted ID)

5. Node Voltages and Region Check
   VG = 5.0000 V, VS = IDQ*RS_eff = 1.0000 V, VD = VDD - IDQ*RD = 11.0000 V
   VGSQ = 4.0000 V, VDSQ = 10.0000 V
   Check: VDS = 10.0000 V vs VGS - Vth = 2.0000 V -> PASS
   Region: Saturation
   Result: MODEL_VALID (ideal saturation model)
```

Residual: device law `0.0 mA`; bias `0.0 V`; VDS `0.0 V`

---

## 4. Graphical Q-point Evidence

กราฟทั้ง 6 ใบด้านล่างสร้างจาก `fet_plots` (matplotlib `Agg`) ด้วยผล `analyze()` จริง
และ export เป็นไฟล์ด้วย `python scripts/export_lab06_graphs.py`; หน้าเว็บฝังกราฟชุดเดียวกัน
เป็น PNG data URI จากผล request ปัจจุบัน

### EE02 — JFET Self Bias (Q = (−2.0000 V, 2.0000 mA), VDSQ = 9.0000 V)

![EE02 transfer characteristic and bias line](../outputs/lab06_ee02_transfer.png)

- **Transfer × Bias line:** เส้น Shockley `ID = 8(1 − VGS/(−4))²` ตัดกับเส้น bias
  `VGS = −ID·RS = −ID` ที่ `(VGS, ID) = (−2.0000 V, 2.0000 mA)` ตรงกับ IDQ/VGSQ ในตาราง
- **Load line:** `VDS = VDD − ID(RD+RS) = 15 − 3·ID`; intercepts `(VDS=15 V, ID=0)` และ
  `(VDS=0, ID=5 mA)`; จุด Q อยู่ที่ `(VDSQ=9.0000 V, IDQ=2.0000 mA)` บนเส้นตรง (9 + 3·2 = 15)

![EE02 DC drain load line](../outputs/lab06_ee02_loadline.png)

### EE06 — d-MOSFET Voltage Divider Bias (Q = (0.7468 V, 11.2660 mA), VDSQ = 7.1138 V)

![EE06 transfer characteristic and bias line](../outputs/lab06_ee06_transfer.png)

- **Transfer × Bias line:** `ID = 8(1 − VGS/(−4))²` ตัดเส้น `VGS = 3 − 0.2·ID`
  ที่ `VGSQ = 0.7468 V, IDQ = 11.2660 mA` (รากที่สอง `108.734 mA` ถูก reject และไม่ปรากฏเป็น Q)
- **Load line:** `VDS = 15 − 0.7·ID`; intercepts `(15 V, 0)` และ `(0, 21.4286 mA)`;
  จุด Q `(VDSQ = 7.1138 V, IDQ = 11.2660 mA)` ตรวจได้ `7.1138 + 0.7·11.2660 = 15.0000 V`

![EE06 DC drain load line](../outputs/lab06_ee06_loadline.png)

### EE09 — e-MOSFET Drain Feedback Bias (Q = (4.0000 V, 4.0000 mA), VDSQ = 4.0000 V)

![EE09 transfer characteristic and bias line](../outputs/lab06_ee09_transfer.png)

- **Transfer × Bias line:** `ID = 1·(VGS − 2)²` ตัดเส้น feedback `VGS = 12 − 2·ID`
  ที่ `(VGS, ID) = (4.0000 V, 4.0000 mA)`; ราก `ID = 6.25 mA` (`VGS = −0.5 V < VT`) ถูก reject
- **Load line:** `VDS = 12 − 2·ID`; intercepts `(12 V, 0)` และ `(0, 6 mA)`;
  จุด Q `(4.0000 V, 4.0000 mA)` อยู่กลางเส้น (4 + 2·4 = 12) และ `VG = VD = 4.0000 V`

![EE09 DC drain load line](../outputs/lab06_ee09_loadline.png)

**Graphical check: PASS** — พิกัด Q บนกราฟทั้ง 6 ใบตรงกับ IDQ/VGSQ/VDSQ ในตาราง coverage

---

## 5. Sensitivity Study — Live Perturbations

ทุกแถวคำนวณด้วย `sensitivity_study()` จาก engine เดียวกัน (perturb หนึ่งพารามิเตอร์แล้ว
`analyze()` ใหม่); ลิงก์ query ที่ให้ไปตรวจซ้ำใน Analyzer ได้ผล IDQ เดียวกัน (test
`test_sensitivity_query_roundtrip` ตรวจไว้ ≥ 4 แถว)

### EE02 — RS ±20% (base IDQ = 2.0000 mA, VGSQ = −2.0000 V, VDSQ = 9.0000 V)

| Label | New value | Status | IDQ (mA) | VGSQ (V) | VDSQ (V) | ΔIDQ (mA) | ΔVDSQ (V) | ทิศทาง | Query (ยืนยัน) | ผลยืนยัน |
|---|---|---|---|---|---|---|---|---|---|---|
| RS −20% | 0.8 kΩ | MODEL_VALID | 2.3120 | −1.8496 | 8.5263 | +0.3120 | −0.4737 | IDQ เพิ่มขึ้น | `device=jfet&bias=self&vdd=15&rd=2&idss=8&vp=-4&rs=0.8&rg=1000` | [เปิดใน Analyzer](http://127.0.0.1:5000/?device=jfet&bias=self&vdd=15&rd=2&idss=8&vp=-4&rs=0.8&rg=1000) |
| RS +20% | 1.2 kΩ | MODEL_VALID | 1.7668 | −2.1202 | 9.3461 | −0.2332 | +0.3461 | IDQ ลดลง | `device=jfet&bias=self&vdd=15&rd=2&idss=8&vp=-4&rs=1.2&rg=1000` | [เปิดใน Analyzer](http://127.0.0.1:5000/?device=jfet&bias=self&vdd=15&rd=2&idss=8&vp=-4&rs=1.2&rg=1000) |

เหตุผลเชิงวิศวกรรม: Self bias ได้ `VGS = −ID·RS`; RS ลด → แรงดัน drop ที่ source น้อยลง
→ VGS เป็นลบน้อยลง → กระแสตาม Shockley เพิ่มขึ้น (IDQ ↑, VDSQ ↓); RS เพิ่มกลับกัน
(VDD ±10% ใน EE02 ไม่เปลี่ยน IDQ เพราะสมการ self-bias ไม่มี VDD — ดูได้จาก ΔIDQ = 0.0000
ทั้งสองแถวในหน้า `/validation`)

### EE07 — VG ±1 V (base IDQ = 4.0000 mA, VGSQ = 4.0000 V, VDSQ = 7.0000 V)

| Label | New value | Status | IDQ (mA) | VGSQ (V) | VDSQ (V) | ΔIDQ (mA) | ΔVDSQ (V) | ทิศทาง | Query (ยืนยัน) | ผลยืนยัน |
|---|---|---|---|---|---|---|---|---|---|---|
| VG −1 V | 3.0 V | MODEL_VALID | 1.0000 | 3.0000 | 13.0000 | −3.0000 | +6.0000 | IDQ ลดลง | `device=emos&bias=fixed&vdd=15&rd=2&vt=2&k=1&vg=3&rg=1000` | [เปิดใน Analyzer](http://127.0.0.1:5000/?device=emos&bias=fixed&vdd=15&rd=2&vt=2&k=1&vg=3&rg=1000) |
| VG +1 V | 5.0 V | NO_PHYSICAL_ROOT | — | — | — | — | — | — | `device=emos&bias=fixed&vdd=15&rd=2&vt=2&k=1&vg=5&rg=1000` | [เปิดใน Analyzer](http://127.0.0.1:5000/?device=emos&bias=fixed&vdd=15&rd=2&vt=2&k=1&vg=5&rg=1000) |

เหตุผลเชิงวิศวกรรม: Fixed bias `VGS = VG`; ลด VG 1 V → overdrive `(VGS − VT)` ลดจาก 2 V
เป็น 1 V → `ID = K·(VGS−VT)²` ลดจาก 4 mA เป็น 1 mA (ΔIDQ = −3 mA) และ VDS เพิ่มเป็น 13 V;
เพิ่ม VG เป็น 5 V → สมการให้ `ID = 9 mA` แต่ `VDS = 15 − 9·2 = −3 V < 0` จึงไม่มี Q-point
ทางกายภาพ (NO_PHYSICAL_ROOT, ΔIDQ = —)

### EE08 — VT ±10% (base IDQ = 2.0000 mA, VGSQ = 4.0000 V, VDSQ = 10.0000 V)

| Label | New value | Status | IDQ (mA) | VGSQ (V) | VDSQ (V) | ΔIDQ (mA) | ΔVDSQ (V) | ทิศทาง | Query (ยืนยัน) | ผลยืนยัน |
|---|---|---|---|---|---|---|---|---|---|---|
| VT −10% | 1.8 V | MODEL_VALID | 2.2024 | 3.8988 | 9.4939 | +0.2024 | −0.5061 | IDQ เพิ่มขึ้น | `device=emos&bias=divider&vdd=15&rd=2&vt=1.8&k=0.5&r1=200&r2=100&rs=0.5` | [เปิดใน Analyzer](http://127.0.0.1:5000/?device=emos&bias=divider&vdd=15&rd=2&vt=1.8&k=0.5&r1=200&r2=100&rs=0.5) |
| VT +10% | 2.2 V | MODEL_VALID | 1.8026 | 4.0987 | 10.4936 | −0.1974 | +0.4936 | IDQ ลดลง | `device=emos&bias=divider&vdd=15&rd=2&vt=2.2&k=0.5&r1=200&r2=100&rs=0.5` | [เปิดใน Analyzer](http://127.0.0.1:5000/?device=emos&bias=divider&vdd=15&rd=2&vt=2.2&k=0.5&r1=200&r2=100&rs=0.5) |

เหตุผลเชิงวิศวกรรม: Divider ตรึง `VG = 5 V`; VT ลด → overdrive `(VGS − VT)` เพิ่มขึ้น
→ IDQ เพิ่มขึ้น (และแรงดันตกคร่อม RS เพิ่มขึ้น ทำให้ VGS ลดลงเล็กน้อยจาก 4.0000 เป็น 3.8988 V);
VT เพิ่มกลับกัน (IDQ ลดลง, VGS เพิ่มขึ้นเป็น 4.0987 V) — ทิศทางสอดคล้องสมการ
`ID = K(VGS − VT)²` และ `VGS = 5 − 0.5·ID`

---

## 6. Model Limits — LIM-1…LIM-5 (5/5 PASS)

ตรวจด้วย `fet_presets.check_model_limits()` และหน้า `/validation`; ทุกแถวมีลิงก์
"เปิดใน Analyzer" ที่ใช้ query จาก `eng.to_query(demo.inputs)`

| Limit | การเปลี่ยน input | Expected | Observed (status / region) | Q (IDQ, VGSQ, VDSQ) | ข้อความ / error / warning | เหตุผลเชิงวิศวกรรม | Result |
|---|---|---|---|---|---|---|---|
| LIM-1 | EE07 (e-MOSFET fixed) → `VG=1` (< VT=2) | CUTOFF / Cutoff | CUTOFF / Cutoff | 0.0000 mA, 1.0000 V, 15.0000 V | `Cutoff: VGS = 1.0000 V <= Vth = 2.0000 V; IDQ = 0 mA` | VGS ≤ VT: enhancement MOSFET ดับสนิท; เป็น cutoff ทางกายภาพ ไม่ใช่ MODEL_VALID; กราฟแสดง cutoff point ที่ `(VGSQ, 0)` และ `(VDD, 0)` ตาม spec §9.1/§9.2 แต่ไม่มี conducting Q-point ที่ยืนยันได้ | **PASS** |
| LIM-2 | EE02 (JFET self) → `VDD=6` | WARNING_OHMIC / Ohmic | WARNING_OHMIC / Ohmic | 2.0000 mA, −2.0000 V, 0.0000 V | Warning: `VDS < VGS - Vth: saturation model is not valid in the Ohmic region; do not treat this Q-point as confirmed`; `Check: VDS = 0.0000 V vs VGS - Vth = 2.0000 V -> FAIL` | Q อยู่ที่ VDS = 0 V < VGS − VP = 2 V: สมการ saturation ไม่ครอบคลุมย่าน Ohmic จึงเตือนและไม่ยืนยันผล | **PASS** |
| LIM-3 | EE01 (JFET fixed) → `VG=+1` | INVALID / Invalid | INVALID / Invalid | — ไม่มี Q | Error: `JFET Fixed: VG > 0 ทำให้ gate junction forward bias (ไม่รองรับ; ได้รับ VG=1.0)`; plot_ready = False | VGS > 0 ทำให้ gate junction ของ JFET forward-biased อยู่นอก domain ของ Shockley model จึงไม่คำนวณ Q/ไม่สร้างกราฟ | **PASS** |
| LIM-4 | EE04 (d-MOSFET fixed) → `VG=−5` (< VP=−4) | CUTOFF / Cutoff | CUTOFF / Cutoff | 0.0000 mA, −5.0000 V, 15.0000 V | `Cutoff: VGS = -5.0000 V <= Vth = -4.0000 V; IDQ = 0 mA` | VGS ≤ VP: depletion MOSFET ถูก pinched off ทั้งช่อง; IDQ=0, VDSQ=VDD | **PASS** |
| LIM-5 | EE07 (e-MOSFET fixed) → `RD=4` | NO_PHYSICAL_ROOT / No physical root | NO_PHYSICAL_ROOT / No physical root | — ไม่มี Q | `NO_PHYSICAL_ROOT: ไม่มีรากที่ผ่านเงื่อนไขทางกายภาพ (no valid intersection between device and bias equations)`; root `ID = 4.0000 mA` → `VDS = −1.0000 V < 0` ถูก reject; plot_ready = True | สมการให้ ID = 4 mA แต่ VDS = 15 − 4·4 = −1 V < 0 ไม่ใช่ย่าน saturation ที่เป็นไปได้; แสดงกราฟ curve/bias + rejected root โดยไม่มี Q marker | **PASS** |

**Model Limits: 5/5 PASS**

### ข้อจำกัดที่บันทึกไว้ (spec §11.1)

- **JFET/d-MOSFET divider bias ไม่สามารถเกิด CUTOFF ได้เมื่อ `VDD, R1, R2 > 0`**
  เพราะ `VG = VDD·R2/(R1+R2) > 0` ขณะที่ `VP < 0` ดังนั้น `VG > VP` เสมอ (ไม่จัดเป็น
  cutoff ตามเงื่อนไข `a ≤ Vth`) — จึงไม่มี test ที่เป็นไปไม่ได้สำหรับเคสนี้; ส่วน e-MOSFET
  divider cutoff เป็นไปได้และทดสอบแล้วที่ `/?preset=EE08&r1=400&r2=10`
  (`VG = 15·10/410 ≈ 0.366 V ≤ VT = 2 V` → CUTOFF, `test_emos_divider_cutoff`)
- **INVALID / NO_PHYSICAL_ROOT ไม่มี Q-point ให้ยืนยัน** (แสดง `— ไม่มี Q-point ที่ยืนยันได้`);
  **WARNING_OHMIC** แสดง Q และกราฟได้แต่ติด warning + `Check ... FAIL` ไม่ถือว่ายืนยันแล้ว;
  **CUTOFF** เป็นสถานะทางกายภาพที่ IDQ = 0 และไม่รายงานเป็น MODEL_VALID

---

## 7. หลักฐานการใช้ Web UI จริง

รัน Flask จริงด้วย `python app.py` ที่ `http://127.0.0.1:5000` และเก็บหลักฐานจาก browser
จริง (Chromium ผ่าน OpenCode desktop) ด้วย full-page screenshot; URL ทั้งหมดตอบ
**HTTP 200** (ตรวจทั้ง `Invoke-WebRequest` และ server log):

| URL ที่ใช้จริง | HTTP status | ไฟล์ screenshot | สิ่งที่เห็น |
|---|---|---|---|
| `http://127.0.0.1:5000/` | 200 | `evidence/lab06_index_ee02.png` | EE02 default: schematic (RD/RS/RG), Q (2.0000 / −2.0000 / 9.0000), กราฟ 2 ใบพร้อม caption, sensitivity (ΔIDQ/ΔVDSQ) |
| `http://127.0.0.1:5000/?preset=EE03` | 200 | `evidence/lab06_index_ee03_divider.png` | JFET divider: IDQ 4.1270, root 11.8730 ถูก reject พร้อมเหตุผล |
| `http://127.0.0.1:5000/?preset=EE02&vdd=6` | 200 | `evidence/lab06_index_ohmic_warning.png` | WARNING_OHMIC, Region Ohmic, Check FAIL, warning box, กราฟยังแสดง Q พร้อมข้อความเตือน |
| `http://127.0.0.1:5000/?preset=EE01&vg=1` | 200 | `evidence/lab06_index_invalid.png` | INVALID, error message, ไม่มี Q และไม่สร้างกราฟ |
| `http://127.0.0.1:5000/?preset=EE07&rd=4` | 200 | `evidence/lab06_index_no_root.png` | NO_PHYSICAL_ROOT, rejected root VDS=−1 V, ไม่มี Q, กราฟยังมี curve/rejected root |
| `http://127.0.0.1:5000/validation` | 200 | `evidence/lab06_validation.png` (full page), `evidence/lab06_validation_top.png` (top viewport) | Coverage 9/9, Consistency 9/9, Model Limits 5/5, worked examples, 6 กราฟ, sensitivity, LIM tables |

Screenshot จริง (full page จาก browser; viewport ของ Review pane เป็นแบบแคบ ทำให้ภาพยาว —
layout เป็น responsive จริง):

![Index EE02 default](evidence/lab06_index_ee02.png)

![Index EE03 divider](evidence/lab06_index_ee03_divider.png)

![Index EE02 VDD=6 Ohmic warning](evidence/lab06_index_ohmic_warning.png)

![Index EE01 VG=1 INVALID](evidence/lab06_index_invalid.png)

![Index EE07 RD=4 NO_PHYSICAL_ROOT](evidence/lab06_index_no_root.png)

![Validation page — top viewport](evidence/lab06_validation_top.png)

Validation full page: [`evidence/lab06_validation.png`](evidence/lab06_validation.png)
(331 × 16874 px — มีตาราง coverage, consistency, worked examples, กราฟทั้ง 6, sensitivity,
model limits, environment และ Reproduce ครบในหน้าเดียว)

ข้อสังเกตจากการใช้จริง:

- หน้า `/` และ `/validation` ใช้ HTML/CSS ภายใน repo (`static/style.css`) ไม่มี external
  resource; browser console ไม่มี error (ตรวจแล้วในหน้า `/validation`)
- หน้า `/` แสดง inline SVG schematic ตาม combo (JFET gate bar+channel หรือ MOSFET gate oxide+channel;
  แสดงเฉพาะ RD/RS/RG/R1/R2/VG/VDD ที่ใช้จริง; Feedback ลาก RG จาก Drain ไป Gate; source grounded;
  มี node marker/ค่า VG/VD/VS และ caption `IG ≈ 0`); หน้า `/validation` แสดง environment
  (Python/Flask/Jinja2/matplotlib + Agg) ในหัวข้อ Reproduce
- กราฟทั้งสองเป็น PNG data URI ที่สร้างสดจากผล `analyze()` ของ request นั้น ๆ; หน้า invalid
  ไม่มี `<img src="data:image/png...">` เลย (placeholder แจ้งว่าไม่สร้างกราฟ)
- Preset chips EE01–EE09 และแท็บ device/bias เป็นลิงก์ GET ล้วน; ลิงก์ "ใช้ค่านี้" ของ
  sensitivity และ "เปิดใน Analyzer" ของ LIM ใช้ query string ที่ analyze กลับได้ค่าเดียวกัน
  (ตรวจด้วย `test_sensitivity_query_roundtrip` และ query ของ LIM ทั้ง 5)
- เปลี่ยน input แล้ว Q เปลี่ยนทันทีโดยไม่มี state/cache: `/?preset=EE02&rs=2` ให้ IDQ
  ต่างจาก EE02 เดิม (`test_er01_rs_change_changes_q`), และ request ที่ invalid ไม่มีค่า Q
  ค้างจาก request ก่อนหน้า (`test_no_stale_q_after_invalid`)
- Flask server ถูกปิดหลังเก็บหลักฐานครบ; log การรันจริงยืนยัน GET ทั้ง 6 URL เป็น 200

---

## 8. สรุป PASS/FAIL และข้อจำกัดของ Ideal Model

| หัวข้อ | ผล |
|---|---|
| Coverage EE01–EE09 | **9/9 PASS** |
| Equation Consistency (9 เคส) | **9/9 PASS** |
| Graphical Q-point (EE02, EE06, EE09 × 2 กราฟ) | **PASS** (พิกัด Q ตรงตาราง) |
| Sensitivity (EE02 RS, EE07 VG, EE08 VT) | **PASS** (ทิศทางสอดคล้องสมการ + query roundtrip) |
| Model Limits LIM-1…LIM-5 | **5/5 PASS** |
| Web UI tests (`tests/test_fet_web.py`) | **21/21 OK** (19 index + 2 validation) |
| Plot tests (`tests/test_fet_plots.py`) | **9/9 OK** (รวม chart semantics: cutoff marker, Ohmic warning, rejected root/no-Q, JFET domain ≤ 0 V) |
| Regression รวม | **`Ran 89 tests ... OK`** (Lab 5: 29 + Lab 06: 60) |
| Lab 5 protected files | ไม่ถูกแก้ (diff ว่างจาก `5982d33`) |

### ข้อจำกัดของแบบจำลอง (Ideal DC Saturation Model)

- เป็น **DC แบบอุดมคติ** เพื่อการสอน: ไม่มี channel-length modulation (`λ`), Early effect,
  temperature coefficient, leakage, gate resistor tolerance, device variation,
  parasitic capacitance/inductance, noise, breakdown
- รองรับเฉพาะ **N-channel** JFET / d-MOSFET / e-MOSFET และเฉพาะ 9 คู่ device–bias ที่กำหนด
  (คู่อื่นตอบ `INVALID` พร้อมรายการที่รองรับ); ไม่มี P-channel, AC/transient analysis,
  หรือ SPICE model
- สมการ saturation ใช้ได้เมื่อ `VDS ≥ VGS − Vth`; ถ้า Q อยู่ในย่าน Ohmic โปรแกรมรายงาน
  `WARNING_OHMIC` พร้อม warning และ `Check ... FAIL` — **ไม่ยืนยันผล** และไม่คำนวณ Q ใหม่
  ด้วยสมการ Ohmic (ไม่ใช่แบบจำลอง tride/linear region)
- `INVALID` (input ผิด/นอกช่วง, combo ไม่รองรับ, JFET forward gate) และ
  `NO_PHYSICAL_ROOT` (ไม่มีรากที่ผ่านเงื่อนไข เช่น VDS < 0) **ไม่มี Q-point**;
  `CUTOFF` (VGS ≤ Vth) เป็นสถานะทางกายภาพที่ `IDQ = 0`, `VDSQ = VDD`
- Sensitivity เป็นการ perturb ทีละพารามิเตอร์ตาม spec §10 (±% หรือ ±1 V) ไม่ใช่ Monte Carlo
  หรือ worst-case หลายตัวแปรพร้อมกัน; `RG` ไม่มีผล DC (IG ≈ 0) จึงไม่ถูก perturb
- JFET/d-MOSFET divider bias ไม่เกิด cutoff ภายใต้ `VDD, R1, R2 > 0` (ข้อจำกัดทางคณิตศาสตร์
  ของ bias line ไม่ใช่ bug)
- `K` มีหน่วย mA/V² และใช้หน่วย V, mA, kΩ ตลอดทั้งระบบ; ตัวเลขแสดง 4 ตำแหน่งทศนิยม
  (normalize `-0.0000` → `0.0000`) โดย residual ตรวจที่ระดับ 1e-6
