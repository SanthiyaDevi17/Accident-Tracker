from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector
from mysql.connector import Error
from datetime import datetime

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

DB_CONFIG = {
    DB_CONFIG = {
    "host": "localhost",
    "port": 3307,
    "user": "root",
    "password": "",
    "database": "accident_tracker"
}
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

@app.route("/")
def dashboard():
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) total FROM accidents")
    total = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(*) total FROM accidents WHERE severity='Fatal'")
    fatal = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(*) total FROM accidents WHERE severity='Serious'")
    serious = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(*) total FROM accidents WHERE status='Under Investigation'")
    ongoing = cur.fetchone()["total"]
    cur.execute("""
        SELECT a.accident_id, a.location, a.city, a.date, a.severity, a.status
        FROM accidents a ORDER BY a.created_at DESC LIMIT 5
    """)
    recent = cur.fetchall()
    cur.close()
    db.close()
    return render_template("dashboard.html", total=total, fatal=fatal,
                           serious=serious, ongoing=ongoing, recent=recent)

@app.route("/report", methods=["GET", "POST"])
def report():
    if request.method == "POST":
        form = request.form
        db = get_db()
        cur = db.cursor()
        cur.execute("""
            INSERT INTO accidents
            (location, city, date, time, severity, description,
             weather_condition, road_condition, reported_by, reporter_phone)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            form["location"].strip(), form["city"].strip(), form["date"],
            form["time"], form["severity"], form.get("description", "").strip(),
            form.get("weather_condition", ""), form.get("road_condition", ""),
            form.get("reported_by", "").strip(), form.get("reporter_phone", "").strip()
        ))
        accident_id = cur.lastrowid
        db.commit()
        cur.close()
        db.close()
        flash(f"Accident report #{accident_id} was saved.", "success")
        return redirect(url_for("details", accident_id=accident_id))
    return render_template("report.html", today=datetime.today().date().isoformat())

@app.route("/accidents")
def accidents():
    severity = request.args.get("severity", "")
    status = request.args.get("status", "")
    city = request.args.get("city", "").strip()
    search = request.args.get("search", "").strip()

    query = """SELECT accident_id, location, city, date, time, severity, status
               FROM accidents WHERE 1=1"""
    params = []
    if severity:
        query += " AND severity=%s"; params.append(severity)
    if status:
        query += " AND status=%s"; params.append(status)
    if city:
        query += " AND city LIKE %s"; params.append(f"%{city}%")
    if search:
        query += " AND (location LIKE %s OR description LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%"])
    query += " ORDER BY date DESC, time DESC"

    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute(query, params)
    rows = cur.fetchall()
    cur.close()
    db.close()
    return render_template("accidents.html", accidents=rows, severity=severity,
                           status=status, city=city, search=search)

@app.route("/accident/<int:accident_id>")
def details(accident_id):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM accidents WHERE accident_id=%s", (accident_id,))
    accident = cur.fetchone()
    if not accident:
        cur.close(); db.close()
        flash("Accident record not found.", "error")
        return redirect(url_for("accidents"))
    cur.execute("SELECT * FROM vehicles WHERE accident_id=%s", (accident_id,))
    vehicles = cur.fetchall()
    cur.execute("SELECT * FROM victims WHERE accident_id=%s", (accident_id,))
    victims = cur.fetchall()
    cur.close()
    db.close()
    return render_template("details.html", accident=accident,
                           vehicles=vehicles, victims=victims)

@app.route("/accident/<int:accident_id>/status", methods=["POST"])
def update_status(accident_id):
    status = request.form.get("status")
    if status not in ("Reported", "Under Investigation", "Closed"):
        flash("Invalid status.", "error")
        return redirect(url_for("details", accident_id=accident_id))
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE accidents SET status=%s WHERE accident_id=%s", (status, accident_id))
    db.commit()
    cur.close(); db.close()
    flash("Accident status updated.", "success")
    return redirect(url_for("details", accident_id=accident_id))

@app.route("/accident/<int:accident_id>/delete", methods=["POST"])
def delete_accident(accident_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("DELETE FROM accidents WHERE accident_id=%s", (accident_id,))
    db.commit()
    cur.close(); db.close()
    flash("Accident record deleted.", "success")
    return redirect(url_for("accidents"))

@app.route("/analytics")
def analytics():
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT severity, COUNT(*) count FROM accidents GROUP BY severity")
    severity_data = cur.fetchall()
    cur.execute("SELECT city, COUNT(*) count FROM accidents GROUP BY city ORDER BY count DESC LIMIT 8")
    city_data = cur.fetchall()
    cur.execute("SELECT status, COUNT(*) count FROM accidents GROUP BY status")
    status_data = cur.fetchall()
    cur.close()
    db.close()
    return render_template("analytics.html", severity_data=severity_data,
                           city_data=city_data, status_data=status_data)

@app.errorhandler(Error)
def database_error(error):
    return render_template("error.html",
        message="Could not connect to MySQL. Check that MySQL is running, the database exists, and DB_CONFIG in app.py is correct.",
        detail=str(error)), 500

if __name__ == "__main__":
    app.run(debug=True)
