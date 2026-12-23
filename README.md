# PDF LoveR

โปรแกรมโอเพนซอร์สสำหรับแก้ไข จัดการหน้า และแปลง PDF บน Windows เอกสารประมวลผลบนเครื่องและใช้งานได้ออฟไลน์

[ดาวน์โหลดสำหรับ Windows](https://github.com/Ntdpz/PDF_LoveR/releases/latest) · [แจ้งปัญหาหรือเสนอฟีเจอร์](https://github.com/Ntdpz/PDF_LoveR/issues) · [ร่วมพัฒนา](CONTRIBUTING.md)

![หน้าแรกของ PDF LoveR รุ่น 1.14.0](docs/images/watermark-1.14.0/home.png)

## ดาวน์โหลดและเริ่มใช้งาน

ชุดดาวน์โหลดสำหรับ Windows 10 และ 11 แบบ 64 บิต มี Python และส่วนประกอบที่จำเป็นรวมอยู่แล้ว เลือกไฟล์จากหน้า [GitHub Releases](https://github.com/Ntdpz/PDF_LoveR/releases/latest)

| ไฟล์ | วิธีเริ่มใช้งาน |
| --- | --- |
| Portable EXE | เปิดไฟล์โปรแกรมได้ทันที |
| Portable ZIP | แตกไฟล์ทั้งหมดแล้วเปิด EXE โดยเก็บโฟลเดอร์ `_internal` ไว้ข้างโปรแกรม |
| Setup EXE | เปิดตัวติดตั้งแล้วทำตามขั้นตอนเพื่อเพิ่มโปรแกรมใน Start Menu |

เปิดเครื่องมือจากหน้าแรก เพิ่ม PDF แล้วเลือกหน้าและตั้งค่าตามงานที่ต้องการ เมื่อพร้อมให้เลือกปลายทางและเริ่มบันทึก เครื่องมือแก้ไขและจัดการหน้าบันทึกผลลัพธ์เป็น PDF ใหม่เพื่อเก็บต้นฉบับไว้

## เครื่องมือที่พร้อมใช้

| เครื่องมือ | ทำอะไรได้ |
| --- | --- |
| [แก้ไข PDF](docs/EDITOR.md) | วาด ไฮไลต์ และเพิ่มข้อความไทยหรืออังกฤษ รูปภาพ และสี่เหลี่ยม |
| [รวม PDF](docs/MERGE.md) | รวมหลายไฟล์และลากจัดลำดับด้วยการ์ดภาพตัวอย่าง |
| [แยก PDF](docs/SPLIT.md) | แยกทีละหน้า ตามช่วงหน้า หรือทุก N หน้า |
| [แยกหน้าที่เลือก](docs/PAGE_TOOLS.md) | เลือกหน้าจากภาพตัวอย่างแล้วบันทึกเป็น PDF ใหม่ |
| [ลบหน้าที่เลือก](docs/PAGE_TOOLS.md) | เลือกหน้าที่ต้องการเอาออกแล้วบันทึกหน้าที่เหลือ |
| [หมุน PDF](docs/ROTATE.md) | หมุนทุกหน้าหรือเฉพาะหน้าที่เลือก พร้อมภาพตัวอย่างก่อนและหลัง |
| [จัดเรียงหน้า PDF](docs/ORDER.md) | ลากเรียงหน้า เพิ่มหน้าจาก PDF อื่น ลบหน้า และใช้ Undo/Redo |
| [ใส่หมายเลขหน้า](docs/PAGE_NUMBERS.md) | ใช้ตัวเลขไทยและกำหนดเลขเริ่มต้น รูปแบบ และตำแหน่ง |
| [ใส่ลายน้ำ](docs/WATERMARK.md) | ใช้ข้อความหรือภาพ PNG/JPG และปรับตำแหน่ง มุม และความทึบ |
| [แปลง PDF เป็นภาพ](docs/IMAGE.md) | แปลงหน้าที่เลือกเป็น PNG, JPG, WebP หรือ TIFF พร้อมตั้ง DPI ขนาดพิกเซล และเพดานไฟล์ต่อภาพ |

ปัจจุบันยังไม่รองรับ OCR หรือ PDF ที่ต้องใช้รหัสผ่านในการเปิด ชุดแจกสำหรับ macOS, Linux และ Windows 32 บิตยังไม่มี

## รันจากซอร์ส

ใช้ Git และ Python 3.13 พร้อม Tcl/Tk 8.6 บน Windows เปิด PowerShell แล้วรันคำสั่งต่อไปนี้

```powershell
git clone https://github.com/Ntdpz/PDF_LoveR.git
cd PDF_LoveR
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m pdf_lover
```

แอปใช้ CustomTkinter สำหรับหน้าต่างโปรแกรม, PyMuPDF สำหรับงาน PDF และ Pillow สำหรับงานภาพ คู่มือการตั้งค่าเครื่องมือทดสอบและการสร้าง EXE, ZIP และตัวติดตั้งอยู่ใน [Development](docs/DEVELOPMENT.md)

## ร่วมพัฒนา

- แจ้งบั๊กผ่าน [GitHub Issues](https://github.com/Ntdpz/PDF_LoveR/issues) โดยระบุเวอร์ชัน PDF LoveR, เวอร์ชัน Windows, ขั้นตอนทำซ้ำ และผลที่คาดหวัง หากต้องแนบ PDF ให้ใช้ไฟล์ตัวอย่างที่แชร์ได้
- เสนอฟีเจอร์ใน Issues โดยอธิบายงานที่ต้องการทำ และดู [รายการงานพัฒนาต่อ](TASKS.md) เพื่อหาเรื่องที่สนใจ
- ส่ง Pull Request พร้อมสรุปสิ่งที่เปลี่ยนและผลการทดสอบ อ่าน [Contributing](CONTRIBUTING.md) และ [Architecture](docs/ARCHITECTURE.md) สำหรับขั้นตอนแก้โค้ดและอัปเดตเอกสารประกอบ

เมื่อติดตั้ง Rust/Cargo และเปิด Python environment ของโปรเจกต์แล้ว ให้รันชุดตรวจซอร์สบน Windows คำสั่งแรกใช้ TkDnD และ Poppler บน PATH สำหรับการทดสอบ UI

```powershell
cargo run --quiet --locked --release
cargo run --quiet --locked --release -- --unit-only
cargo run --quiet --locked --release -- --ui editor
```

ผลแต่ละรอบอยู่ใน `build-verification/checks/` พร้อม `summary.json` และบันทึกการทดสอบ

ตอนแก้ทีละเครื่องมือ เปิดหน้าที่กำลังแก้และรันเฉพาะ unit tests ของเครื่องมือนั้นได้ เช่น รวม PDF

```powershell
python -m pdf_lover --tool merge
cargo run --quiet --locked --release -- --feature merge
cargo run --quiet --locked --release -- --feature merge --with-ui
```

## สัญญาอนุญาต

PDF LoveR เผยแพร่ภายใต้ [GNU AGPLv3](LICENSE) รายละเอียดของไลบรารีและส่วนประกอบที่รวมในชุดแจกอยู่ใน [Third-party notices](THIRD_PARTY_NOTICES.md)
