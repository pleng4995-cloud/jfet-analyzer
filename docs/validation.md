# Validation — JFET Self-Bias Analyzer (N-channel)

การตรวจผล (Step 7) ทำโดยรันโปรแกรมจริงบนเครื่อง แล้วเทียบกับค่าที่คำนวณมือ
จากสมการใน `docs/design.md` §9 ไม่ได้ใช้กราฟแทนการคำนวณ

## Environment

| รายการ | ค่า |
|---|---|
| OS | Windows (เครื่อง lab) |
| Python | 3.10.11 |
| matplotlib | 3.10.9 |
| วิธีรัน test | `python -m unittest discover -s tests -v` |
| ผล test | `Ran 29 tests ... OK` |

## วิธีรัน

```powershell
python jfet_analyzer.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4 --plot outputs/transfer_curve_idss8.png
```

ค่า Transfer ที่ `VGS` ต่าง ๆ ตรวจผ่านฟังก์ชันเดียวกับที่โปรแกรมใช้สร้างกราฟ:

```powershell
python -c "from jfet_analyzer import transfer_curve; v,i=transfer_curve(-4.0,8.0,201); print(i[0], i[100], i[-1])"
# 0.0 2.0 8.0
```

---

## 1. Transfer Model (J1–J3)

| Case | Input / เงื่อนไข | Expected (คำนวณมือ) | Observed (โปรแกรม) | Result |
|---|---|---|---|---|
| **J1** | `IDSS=8 mA`, `VP=-4 V`, `VGS=0 V` | `ID = IDSS = 8.0000 mA` | `8.0000 mA` | **PASS** |
| **J2** | `IDSS=8 mA`, `VP=-4 V`, `VGS=VP=-4 V` | `ID = 8(1 - (-4)/(-4))² = 0 mA` (Cut-off) | `0.0000 mA` | **PASS** |
| **J3** | `IDSS=8 mA`, `VP=-4 V`, `VGS=-2 V` | `ID = 8(1 - (-2)/(-4))² = 2.0000 mA` | `2.0000 mA` | **PASS** |

### การแทนค่า J3 (Transfer)

```text
ID = IDSS * (1 - VGS/VP)^2
   = 8 mA * (1 - (-2 V)/(-4 V))^2
   = 8 mA * (1 - 0.5)^2
   = 8 mA * 0.25
   = 2.0000 mA
```

### หลักฐานว่ากราฟเปลี่ยนตาม IDSS

เปลี่ยนเฉพาะ `IDSS` จาก 8 mA เป็น 4 mA (ค่า VDD/RD/RS/VP เดิม):

| IDSS | Expected ที่ `VGS=-2 V` | Observed | Q-point ที่โปรแกรมรายงาน |
|---|---|---|---|
| 8 mA | `8(1-0.5)² = 2.0000 mA` | `2.0000 mA` | `IDQ=2.0000 mA`, `VGSQ=-2.0000 V`, `VDSQ=9.0000 V` |
| 4 mA | `4(1-0.5)² = 1.0000 mA` | `1.0000 mA` | `IDQ=1.5279 mA`, `VGSQ=-1.5279 V`, `VDSQ=10.4164 V` |

![Transfer curve IDSS=8 mA](../outputs/transfer_curve_idss8.png)

![Transfer curve IDSS=4 mA](../outputs/transfer_curve_idss4.png)

กราฟทั้งสองมีแกน `VGS (V)` และ `ID (mA)` ครบ; เมื่อ `IDSS` ลดลง เส้นโค้งและจุด Q
ขยับลงจริง

---

## 2. Self-Bias Q-Point ปกติ (J4)

**Input:** `VDD=15 V`, `RD=2 kΩ`, `RS=1 kΩ`, `IDSS=8 mA`, `VP=-4 V`

### คำนวณมือ

```text
a = RS/VP = 1/(-4) = -0.25

A = IDSS*a^2      = 8*(0.0625) = 0.5
B = 2*IDSS*a - 1  = 2*8*(-0.25) - 1 = -5
C = IDSS          = 8
D = B^2 - 4AC     = 25 - 4*0.5*8 = 9
sqrt(D) = 3

ID = (5 ± 3) / (2*0.5) = 2 mA หรือ 8 mA
```

ตรวจราก:

```text
ID = 2 mA → VGS = -2*1 = -2 V   → -4 ≤ -2 ≤ 0  ✓ และ ID ≤ IDSS ✓  → เลือกรากนี้
ID = 8 mA → VGS = -8*1 = -8 V   → -8 < VP = -4 ✗ (spurious root) → reject
```

Q-point:

```text
VGSQ = -IDQ*RS = -2*1 = -2.0000 V
VDSQ = VDD - IDQ*(RD+RS) = 15 - 2*(2+1) = 9.0000 V
VGS - VP = -2 - (-4) = 2.0000 V
VDS (9 V) ≥ 2 V → Saturation (Pinch-off)
```

| Expected | Observed | Result |
|---|---|---|
| `IDQ=2.0000 mA` | `IDQ = 2.0000 mA` | **PASS** |
| `VGSQ=-2.0000 V` | `VGSQ = -2.0000 V` | **PASS** |
| `VDSQ=9.0000 V` | `VDSQ = 9.0000 V` | **PASS** |
| `Region=Saturation (Pinch-off)` | `Region: Saturation (Pinch-off)` | **PASS** |
| ราก 8 mA ถูก reject | `Rejected root: ID = 8.0000 mA (VGS = -8.0000 V outside [VP, 0])` | **PASS** |

**Observed output (คัดจาก stdout จริง):**

```text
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
```

---

## 3. Self-Bias กรณี Model ไม่ครอบคลุม (J5)

**Input:** เปลี่ยนเฉพาะ `VDD=6 V` (ค่าอื่นเหมือน J4)

### คำนวณมือ

```text
IDQ ยังเป็น 2 mA จากสมการเดียวกับ J4
VDSQ = 6 - 2*(2+1) = 0.0000 V
VGS - VP = 2.0000 V
VDS (0 V) ≥ 2 V ? ไม่จริง → Ohmic
```

→ สมการ Shockley (saturation) ใช้ไม่ได้กับ Q-point นี้ โปรแกรมต้องเตือน ไม่ใช่แสดงว่าสำเร็จ

| Expected | Observed | Result |
|---|---|---|
| `VDSQ=0.0000 V` | `VDSQ = 0.0000 V` | **PASS** |
| `Region=Ohmic` | `Region: Ohmic` | **PASS** |
| มี WARNING ว่า model ไม่ valid | `WARNING: Ohmic region - the saturation model is not valid for this Q-point.` | **PASS** |
| ไม่รายงานว่า OK | `Check: ... -> FAIL` | **PASS** |

**Observed output (คัดจาก stdout จริง):**

```text
Q-point:
  VGSQ = -2.0000 V
  IDQ  = 2.0000 mA
  VDSQ = 0.0000 V
  Region: Ohmic
  Check: VDS (0.0000 V) >= VGS - VP (2.0000 V) -> FAIL
WARNING: Ohmic region - the saturation model is not valid for this Q-point.
```

![Q-point ที่ VDD=6 V อยู่ในย่าน Ohmic](../outputs/ohmic_warning_vdd6.png)

---

## 4. Input Validation / Model Limit (J6)

| เงื่อนไข | Expected | Observed | Exit code | Result |
|---|---|---|---|---|
| `VP = +4 V` | เตือนแล้วใช้ `-4 V` | `UserWarning: VP must be negative for an N-channel JFET; using -VP` แล้วคำนวณ `VP=-4 V` | `0` | **PASS** |
| `VP = 0 V` | ปฏิเสธ | `Error: VP must be non-zero` | `1` | **PASS** |
| `IDSS = 0 mA` | ปฏิเสธ | `Error: IDSS must be > 0` | `1` | **PASS** |
| `--vdd abc` | argparse error | `argument --vdd: invalid float value: 'abc'` (ไม่มี traceback) | `2` | **PASS** |
| `--plot no_such_dir/plot.png` | I/O error | `Error: [Errno 2] No such file or directory: 'no_such_dir/plot.png'` | `1` | **PASS** |
| `VGS > 0 V` | อยู่นอก model | โปรแกรมไม่รับ `VGS` เป็น input; `transfer_curve` สร้างเฉพาะ `VP..0` จึงไม่มีทางคืนค่าในย่านนี้ | — | **PASS (by design)** |

> หมายเหตุ: `VGS > 0` ไม่ใช่ argument ของ CLI รุ่นนี้ (Transfer model ถูกใช้ผ่าน
> `transfer_curve` และกราฟ) การป้องกันจึงอยู่ที่ช่วงข้อมูลที่สร้าง `VP..0` ตาม Design §7.2

---

## 5. สรุปผล

| กลุ่ม | จำนวน case | PASS | FAIL |
|---|---|---|---|
| Transfer model (J1–J3 + เปลี่ยน IDSS) | 4 | 4 | 0 |
| Self-bias ปกติ (J4) | 1 | 1 | 0 |
| Self-bias warning (J5) | 1 | 1 | 0 |
| Input validation / model limit (J6) | 6 | 6 | 0 |
| **รวม** | **12** | **12** | **0** |

## 6. ข้อจำกัดที่บันทึกไว้

- แบบจำลองเป็น DC แบบอุดมคติ (Shockley, ไม่มี temperature/AC effect); ผลที่ได้
  ใช้เพื่อการสอน ไม่ใช่การรับรองอุปกรณ์จริง
- ถ้า Q-point อยู่ในย่าน Ohmic โปรแกรมยังพิมพ์ตัวเลขที่แก้ได้จากสมการ saturation
  แต่กำกับด้วย WARNING และ `Check ... FAIL` — ผู้อ่านต้องไม่ใช้ค่านั้นเป็นคำตอบสุดท้าย
- `VDS = 0 V` (J5) เป็นขอบเขตพอดีระหว่าง Ohmic กับ Saturation; โปรแกรมจัดเป็น Ohmic
  ตามเงื่อนไข `VDS >= VGS - VP` และเตือนแล้ว
