"""IT234 Mini-Project: ระบบแจ้งซ่อมครุภัณฑ์ (Repair Request System) - Flask + SQLite"""
import os, sqlite3
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, g

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "repair_system.db")
app = Flask(__name__)
app.secret_key = "it234-mini-project"

SCHEMA = """
CREATE TABLE IF NOT EXISTS Departments (
    dept_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dept_name TEXT NOT NULL UNIQUE,
    building TEXT
);
CREATE TABLE IF NOT EXISTS Employees (
    emp_id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT,
    dept_id INTEGER NOT NULL REFERENCES Departments(dept_id)
);
CREATE TABLE IF NOT EXISTS Rooms (
    room_id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_name TEXT NOT NULL,
    floor INTEGER NOT NULL DEFAULT 1,
    dept_id INTEGER NOT NULL REFERENCES Departments(dept_id)
);
CREATE TABLE IF NOT EXISTS Assets (
    asset_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_name TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    serial_no TEXT UNIQUE,
    purchase_date DATE,
    room_id INTEGER NOT NULL REFERENCES Rooms(room_id)
);
CREATE TABLE IF NOT EXISTS Maintenance_Requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL REFERENCES Assets(asset_id),
    emp_id INTEGER NOT NULL REFERENCES Employees(emp_id),
    issue_description TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'ปานกลาง' CHECK (priority IN ('ต่ำ','ปานกลาง','สูง')),
    status TEXT NOT NULL DEFAULT 'รอดำเนินการ' CHECK (status IN ('รอดำเนินการ','กำลังซ่อม','เสร็จสิ้น')),
    request_date DATE NOT NULL,
    completed_date DATE,
    technician_note TEXT
);
"""

SEED = """
INSERT INTO Departments(dept_name,building) VALUES ('สำนักงานคณบดี','อาคาร A'),('ภาควิชาเทคโนโลยีสารสนเทศ','อาคาร B'),('ห้องสมุด','อาคาร C'),('ฝ่ายการเงิน','อาคาร A');
INSERT INTO Employees(first_name,last_name,email,phone,dept_id) VALUES
 ('สมชาย','ใจดี','somchai@example.com','081-111-1111',1),
 ('สมหญิง','รักเรียน','somying@example.com','082-222-2222',2),
 ('วิชัย','มั่นคง','wichai@example.com',NULL,2),
 ('ปราณี','สุขใจ','pranee@example.com','084-444-4444',3),
 ('อนุชา','ทองดี','anucha@example.com','085-555-5555',4);
INSERT INTO Rooms(room_name,floor,dept_id) VALUES ('ห้องคณบดี',3,1),('Lab คอมพิวเตอร์ 1',2,2),('Lab คอมพิวเตอร์ 2',2,2),('ห้องอ่านหนังสือ',1,3),('ห้องการเงิน',1,4);
INSERT INTO Assets(asset_name,asset_type,serial_no,purchase_date,room_id) VALUES
 ('คอมพิวเตอร์ตั้งโต๊ะ Dell #01','คอมพิวเตอร์','DL-0001','2023-05-10',2),
 ('คอมพิวเตอร์ตั้งโต๊ะ Dell #02','คอมพิวเตอร์','DL-0002','2023-05-10',2),
 ('โปรเจคเตอร์ Epson','โปรเจคเตอร์','EP-1001','2022-08-01',3),
 ('เครื่องปรับอากาศ Daikin','เครื่องปรับอากาศ','DK-2001','2021-03-15',4),
 ('เครื่องพิมพ์ HP LaserJet','เครื่องพิมพ์','HP-3001','2024-01-20',5),
 ('เครื่องปรับอากาศ Mitsubishi','เครื่องปรับอากาศ','MT-2002','2020-11-02',1);
INSERT INTO Maintenance_Requests(asset_id,emp_id,issue_description,priority,status,request_date,completed_date,technician_note) VALUES
 (1,2,'เปิดเครื่องไม่ติด','สูง','เสร็จสิ้น','2026-11-02','2026-11-04','เปลี่ยน Power Supply'),
 (1,3,'จอภาพมีเส้นพาดขวาง','ปานกลาง','กำลังซ่อม','2026-11-20',NULL,'รออะไหล่'),
 (3,2,'ภาพไม่ขึ้นจอ','สูง','รอดำเนินการ','2026-11-25',NULL,NULL),
 (4,4,'แอร์ไม่เย็น มีน้ำหยด','ปานกลาง','เสร็จสิ้น','2026-10-15','2026-10-17','เติมน้ำยาแอร์'),
 (5,5,'กระดาษติดบ่อย','ต่ำ','รอดำเนินการ','2026-11-28',NULL,NULL),
 (4,4,'แอร์มีเสียงดัง','ต่ำ','รอดำเนินการ','2026-12-01',NULL,NULL);
"""

# ---------- config ของแต่ละตาราง (ใช้ร่วมกันใน CRUD หน้าเดียว) ----------
# field: (column, label, type, required, fk_query)
TABLES = {
    "departments": dict(table="Departments", pk="dept_id", title="แผนก", fields=[
        ("dept_name", "ชื่อแผนก", "text", True, None),
        ("building", "อาคาร", "text", False, None)]),
    "employees": dict(table="Employees", pk="emp_id", title="พนักงาน", fields=[
        ("first_name", "ชื่อ", "text", True, None),
        ("last_name", "นามสกุล", "text", True, None),
        ("email", "อีเมล", "email", True, None),
        ("phone", "เบอร์โทร", "text", False, None),
        ("dept_id", "แผนก", "select", True, "SELECT dept_id, dept_name FROM Departments ORDER BY dept_name")]),
    "rooms": dict(table="Rooms", pk="room_id", title="ห้อง", fields=[
        ("room_name", "ชื่อห้อง", "text", True, None),
        ("floor", "ชั้น", "number", True, None),
        ("dept_id", "แผนกที่ดูแล", "select", True, "SELECT dept_id, dept_name FROM Departments ORDER BY dept_name")]),
    "assets": dict(table="Assets", pk="asset_id", title="ครุภัณฑ์", fields=[
        ("asset_name", "ชื่อครุภัณฑ์", "text", True, None),
        ("asset_type", "ประเภท", "text", True, None),
        ("serial_no", "Serial No.", "text", False, None),
        ("purchase_date", "วันที่ซื้อ", "date", False, None),
        ("room_id", "ห้องที่ตั้ง", "select", True, "SELECT room_id, room_name FROM Rooms ORDER BY room_name")]),
    "requests": dict(table="Maintenance_Requests", pk="request_id", title="รายการแจ้งซ่อม", fields=[
        ("asset_id", "ครุภัณฑ์", "select", True, "SELECT asset_id, asset_name FROM Assets ORDER BY asset_name"),
        ("emp_id", "ผู้แจ้ง", "select", True, "SELECT emp_id, first_name||' '||last_name FROM Employees ORDER BY first_name"),
        ("issue_description", "อาการเสีย", "textarea", True, None),
        ("priority", "ความเร่งด่วน", "choice:ต่ำ,ปานกลาง,สูง", True, None),
        ("status", "สถานะ", "choice:รอดำเนินการ,กำลังซ่อม,เสร็จสิ้น", True, None),
        ("request_date", "วันที่แจ้ง", "date", True, None),
        ("completed_date", "วันที่ซ่อมเสร็จ", "date", False, None),
        ("technician_note", "บันทึกช่าง", "textarea", False, None)]),
}

# SQL JOIN สำหรับหน้ารายการ (แสดงชื่อแทนรหัส FK)
LIST_SQL = {
    "departments": "SELECT dept_id AS id, dept_name AS 'ชื่อแผนก', building AS 'อาคาร' FROM Departments",
    "employees": """SELECT e.emp_id AS id, e.first_name||' '||e.last_name AS 'ชื่อ-นามสกุล', e.email AS 'อีเมล',
        e.phone AS 'เบอร์โทร', d.dept_name AS 'แผนก'
        FROM Employees e JOIN Departments d ON e.dept_id=d.dept_id""",
    "rooms": """SELECT r.room_id AS id, r.room_name AS 'ห้อง', r.floor AS 'ชั้น', d.dept_name AS 'แผนก'
        FROM Rooms r JOIN Departments d ON r.dept_id=d.dept_id""",
    "assets": """SELECT a.asset_id AS id, a.asset_name AS 'ครุภัณฑ์', a.asset_type AS 'ประเภท', a.serial_no AS 'Serial',
        a.purchase_date AS 'วันที่ซื้อ', r.room_name AS 'ห้อง'
        FROM Assets a JOIN Rooms r ON a.room_id=r.room_id""",
    "requests": """SELECT m.request_id AS id, a.asset_name AS 'ครุภัณฑ์', e.first_name||' '||e.last_name AS 'ผู้แจ้ง',
        m.issue_description AS 'อาการเสีย', m.priority AS 'ความเร่งด่วน', m.status AS 'สถานะ', m.request_date AS 'วันที่แจ้ง'
        FROM Maintenance_Requests m
        JOIN Assets a ON m.asset_id=a.asset_id JOIN Employees e ON m.emp_id=e.emp_id""",
}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    new = not os.path.exists(DB)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    if new:
        con.executescript(SEED)
    con.commit()
    con.close()


init_db()


@app.route("/")
def dashboard():
    db = get_db()
    counts = {k: db.execute(f"SELECT COUNT(*) FROM {v['table']}").fetchone()[0] for k, v in TABLES.items()}
    by_status = db.execute("SELECT status, COUNT(*) AS n FROM Maintenance_Requests GROUP BY status").fetchall()
    # JOIN 4 ตาราง: จำนวนแจ้งซ่อมแยกตามแผนกของผู้แจ้ง
    by_dept = db.execute("""
        SELECT d.dept_name, COUNT(m.request_id) AS n
        FROM Departments d
        LEFT JOIN Employees e ON e.dept_id = d.dept_id
        LEFT JOIN Maintenance_Requests m ON m.emp_id = e.emp_id
        GROUP BY d.dept_id ORDER BY n DESC""").fetchall()
    # JOIN 3 ตาราง: ครุภัณฑ์ที่ซ่อมบ่อยที่สุด
    top_assets = db.execute("""
        SELECT a.asset_name, r.room_name, COUNT(m.request_id) AS n
        FROM Maintenance_Requests m
        JOIN Assets a ON m.asset_id = a.asset_id
        JOIN Rooms r ON a.room_id = r.room_id
        GROUP BY a.asset_id ORDER BY n DESC LIMIT 5""").fetchall()
    recent = db.execute(LIST_SQL["requests"] + " ORDER BY m.request_date DESC, m.request_id DESC LIMIT 5").fetchall()
    return render_template("dashboard.html", counts=counts, by_status=by_status, by_dept=by_dept,
                           top_assets=top_assets, recent=recent, tables=TABLES)


@app.route("/<name>")
def list_page(name):
    if name not in TABLES:
        return redirect(url_for("dashboard"))
    cfg = TABLES[name]
    q = request.args.get("q", "").strip()
    sql = LIST_SQL[name]
    params = []
    rows = get_db().execute(sql + f" ORDER BY id DESC").fetchall()
    if q:
        rows = [r for r in rows if any(q.lower() in str(v).lower() for v in tuple(r)[1:])]
    return render_template("list.html", name=name, cfg=cfg, rows=rows, q=q, tables=TABLES)


def form_context(name, row=None):
    db = get_db()
    options = {}
    for col, _, typ, _, fk in TABLES[name]["fields"]:
        if fk:
            options[col] = db.execute(fk).fetchall()
    return dict(name=name, cfg=TABLES[name], row=row, options=options, tables=TABLES, today=date.today().isoformat())


@app.route("/<name>/add", methods=["GET", "POST"])
def add(name):
    if name not in TABLES:
        return redirect(url_for("dashboard"))
    cfg = TABLES[name]
    if request.method == "POST":
        cols = [f[0] for f in cfg["fields"]]
        vals = [request.form.get(c, "").strip() or None for c in cols]
        try:
            get_db().execute(f"INSERT INTO {cfg['table']} ({','.join(cols)}) VALUES ({','.join('?'*len(cols))})", vals)
            get_db().commit()
            flash("เพิ่มข้อมูลเรียบร้อยแล้ว", "ok")
            return redirect(url_for("list_page", name=name))
        except sqlite3.IntegrityError as e:
            flash(f"บันทึกไม่ได้: ข้อมูลไม่ถูกต้องหรือซ้ำ ({e})", "err")
    return render_template("form.html", **form_context(name))


@app.route("/<name>/edit/<int:id>", methods=["GET", "POST"])
def edit(name, id):
    if name not in TABLES:
        return redirect(url_for("dashboard"))
    cfg = TABLES[name]
    db = get_db()
    row = db.execute(f"SELECT * FROM {cfg['table']} WHERE {cfg['pk']}=?", (id,)).fetchone()
    if row is None:
        flash("ไม่พบข้อมูล", "err")
        return redirect(url_for("list_page", name=name))
    if request.method == "POST":
        cols = [f[0] for f in cfg["fields"]]
        vals = [request.form.get(c, "").strip() or None for c in cols]
        try:
            db.execute(f"UPDATE {cfg['table']} SET {','.join(c+'=?' for c in cols)} WHERE {cfg['pk']}=?", vals + [id])
            db.commit()
            flash("แก้ไขข้อมูลเรียบร้อยแล้ว", "ok")
            return redirect(url_for("list_page", name=name))
        except sqlite3.IntegrityError as e:
            flash(f"บันทึกไม่ได้: ข้อมูลไม่ถูกต้องหรือซ้ำ ({e})", "err")
    return render_template("form.html", **form_context(name, row))


@app.route("/<name>/delete/<int:id>", methods=["POST"])
def delete(name, id):
    if name in TABLES:
        cfg = TABLES[name]
        try:
            get_db().execute(f"DELETE FROM {cfg['table']} WHERE {cfg['pk']}=?", (id,))
            get_db().commit()
            flash("ลบข้อมูลเรียบร้อยแล้ว", "ok")
        except sqlite3.IntegrityError:
            flash("ลบไม่ได้ เพราะมีข้อมูลในตารางอื่นอ้างอิงอยู่ (Foreign Key)", "err")
    return redirect(url_for("list_page", name=name))


if __name__ == "__main__":
    app.run(debug=True)
