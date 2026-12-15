# JFET Analyzer — Ideas & Scope

## Before AI (เขียนเองก่อนใช้ AI)

* **ผู้ใช้:** เพื่อนนักศึกษาวิศวะไฟฟ้าที่เรียนวิชาอิเล็กทรอนิกส์ เอาไว้ใช้เช็กคำตอบตอนทำการบ้านกับทำแล็บวงจร JFET
* **ปัญหา:** คำนวณมือแล้วเสียเวลาแถมพลาดง่ายตอนแก้สมการกำลังสองของ Shockley เพราะต้องคัดคำตอบเอง แล้วบางทีก็ลืมเช็กว่าวงจรเข้าย่าน Pinch-off หรือยัง
* **Inputs:** รูปแบบวงจรไบอัส (Self-bias, Voltage-divider), ชนิด N/P-Channel, ค่าจาก Datasheet (IDSS, VP) และค่าตัวต้านทานกับแหล่งจ่ายไฟในวงจร
* **Outputs:** ค่าจุดทำงาน DC (VGSQ, IDQ, VDSQ), บอกย่านการทำงาน (Pinch-off / Ohmic / Cut-off) และค่า AC เบื้องต้น (gm, Av)
* **สิ่งที่ต้องระวังทาง Engineering:** ต้องเขียนเงื่อนไขเลือกรากสมการกำลังสองให้ถูกตามหลักฟิสิกส์ เช็กเงื่อนไข VDS ≥ VGS - VP เสมอไม่ให้คำนวณผิดย่าน และดักเครื่องหมายไม่ให้ขา Gate โดนไบอัสตรง

## Scope (ร่างขอบเขต)

**ชื่อ Project:** JFET Self-Bias Analyzer (N-channel)

**Problem Statement:**
นักศึกษาวิศวกรรมไฟฟ้าต้องคำนวณจุดทำงาน DC ของวงจร self-bias ด้วย N-channel JFET จากสมการ Shockley ซึ่งอยู่ในรูปสมการกำลังสองและต้องเลือกรากที่ถูกต้องตามหลักฟิสิกส์ ทำให้เสียเวลาและผิดพลาดง่ายเมื่อทำการบ้านหรือแล็บ โปรแกรมนี้จะรับค่า IDSS, VP, VDD, RD, RS แล้วคำนวณ VGSQ, IDQ, VDSQ พร้อมบอกย่านการทำงานและแสดงเส้น transfer characteristic เพื่อให้ตรวจคำตอบได้เร็วและมั่นใจขึ้น

**Minimum Features (ทำวันนี้):**
1. CLI รับค่า VDD, RD, RS, IDSS, VP สำหรับ N-channel self-bias
2. คำนวณ VGSQ, IDQ, VDSQ จาก KVL + Shockley
3. เลือกรากที่ถูกต้องด้วยเงื่อนไข VP ≤ VGSQ ≤ 0 และ 0 ≤ IDQ ≤ IDSS
4. ตรวจ model validity: VDS ≥ 0 และเทียบ VDS กับ VGS - VP เพื่อแยก Saturation / Ohmic
5. แสดงย่านการทำงาน (Saturation/Pinch-off, Ohmic, Invalid) และหมายเหตุว่า self-bias ไม่เกิด Cut-off
6. แสดงกราฟ transfer characteristic ID vs VGS พร้อมจุด Q ด้วย matplotlib
7. ตรวจ input และแสดงหน่วย (V, mA, kΩ) ให้ชัดเจน

**Dependency ที่อนุญาต:** matplotlib (ติดตั้งแล้ว เวอร์ชัน 3.10.9) สำหรับกราฟ transfer characteristic เท่านั้น

**Out-of-Scope (ไม่ทำวันนี้):**
- Voltage-divider bias และ P-channel JFET
- AC analysis (gm, Av), frequency response, small-signal model
- ngspice, web UI, database, GUI
- Temperature effects และ non-ideal JFET models
- อ่าน datasheet อัตโนมัติ (OCR/ไฟล์)

**เหตุผลที่เลือกขอบเขตนี้:**
- ตรงกับหัวข้อ Lab 5 (N-channel JFET transfer characteristic + self-bias)
- ทำเสร็จใน 3 ชั่วโมงและตรวจสอบด้วยมือได้
- ลด branching ของสมการและการเลือกราก เหลือ path เดียวที่ทดสอบได้
- ยังคงคุณค่าทางวิศวกรรม: Q-point, region check, และการเห็นภาพ transfer curve

## AI Review (AI ตรวจ–นักศึกษาตัดสิน)

### 1. ตัด Scope ให้เหลือ N-channel self-bias DC
- **AI เสนอ:** Before AI ระบุ voltage-divider, P-channel และ AC (gm, Av) ไว้ด้วย ซึ่งเกินหัวข้อ Lab 5 และเวลา 3 ชั่วโมง แนะนำให้ตัดเหลือ N-channel self-bias DC + transfer curve อย่างเดียว
- **Decision:** ✅ ยอมรับ
- **เหตุผล:** หัวข้อแล็บคือ N-channel self-bias; การเพิ่ม bias แบบอื่นและ P-channel จะเพิ่ม branching/เทสต์เคสและเสี่ยงทำไม่ทัน ส่วน AC analysis ต้องใช้ small-signal model ซึ่งไม่จำเป็นสำหรับ PoC นี้

### 2. เพิ่ม Transfer Characteristic เป็น Output หลัก (ใช้ matplotlib)
- **AI เสนอ:** Before AI เน้น Q-point/region แต่ชื่อหัวข้อคือ "transfer characteristic" ยังไม่มีกราฟ ID vs VGS ควรเพิ่มกราฟ ID vs VGS พร้อม mark จุด Q
- **Decision:** ✅ ยอมรับ — ใช้ matplotlib จริง (ไม่ใช้ตารางข้อความแทน)
- **เหตุผล:** กราฟช่วยให้เห็นว่า Q-point อยู่ตรงไหนบนเส้นโค้งและใช้ตรวจรากที่เลือกด้วยตาได้; matplotlib มีติดตั้งในเครื่องแล้ว (3.10.9) จึงไม่เพิ่มภาระ setup และถือเป็น dependency ที่จำเป็นสำหรับ output หลักนี้

### 3. เพิ่ม Model-Validity และ Root-Selection Checks
- **AI เสนอ:** Before AI บอกให้เลือกรากและเช็ก VDS ≥ VGS - VP แต่ยังไม่ระบุเงื่อนไขครบ ควรตรวจ discriminant ≥ 0, VP ≤ VGS ≤ 0, 0 ≤ ID ≤ IDSS, VDS ≥ 0 และจัดการกรณีไม่มีรากที่ใช้ได้
- **Decision:** ✅ ยอมรับ
- **เหตุผล:** สมการ Shockley ใช้ได้เฉพาะย่าน saturation และรากกำลังสองอาจให้ VGS < VP ซึ่งเป็นคำตอบทางคณิตศาสตร์แต่ไม่มีความหมายทางฟิสิกส์ (spurious root) การกรองด้วยช่วง VP ≤ VGS ≤ 0 จึงจำเป็น; นอกจากนี้ self-bias ไม่สามารถเข้า cut-off เพราะ VGS = -ID·RS → 0 เมื่อ ID → 0 โปรแกรมจึงควรบอกว่าไม่เกิด cut-off มากกว่าฝืนรายงาน

### 4. กำหนดหน่วยและ Input Validation
- **AI เสนอ:** Inputs/Outputs ยังไม่ระบุหน่วยและ sign convention (VP ติดลบหรือใช้ |VP|, IDSS เป็น mA หรือ A, RS เป็น kΩ หรือ Ω) ควรกำหนดหน่วยมาตรฐาน (V, mA, kΩ) แสดงหน่วยใน input/output และ validate ค่า IDSS > 0, VP < 0, RS > 0, VDD > 0, RD ≥ 0
- **Decision:** ✅ ยอมรับ
- **เหตุผล:** หน่วยกำกวมเป็นสาเหตุผิดพลาดที่พบบ่อย; การใช้ convention เดียวตลอดโปรแกรมและแสดงหน่วยทุกครั้งลดความผิดพลาดได้

### 5. AI เสนอใช้ ngspice Cross-check
- **AI เสนอ:** ใช้ ngspice จำลองวงจรเพื่อ cross-check ผลคำนวณ
- **Decision:** ❌ ไม่ยอมรับ
- **เหตุผล:** เพิ่ม dependency และเวลา setup โดยไม่จำเป็นสำหรับ PoC; ตรวจด้วยมือและตัวอย่างที่รู้คำตอบ (เช่น IDSS = 8 mA, VP = -4 V, RS = 1 kΩ) ก็เพียงพอต่อการยืนยันสมการ
