import sqlite3
from datetime import datetime
from pathlib import Path
from flask import Flask, flash, redirect, render_template_string, request, url_for  # type: ignore[import-not-found]

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = str(BASE_DIR / "system.db")

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-in-production"

SUSPECT_STATUSES = ["At Large", "In Custody", "Released on Bail", "Cleared"]
INCIDENT_STATUSES = ["Open", "Under Investigation", "Closed", "Cold Case"]
INCIDENT_ROLES = ["Primary Suspect", "Accomplice", "Person of Interest"]


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def is_valid_date(val: str) -> bool:
    try:
        parsed = datetime.strptime(val.strip(), "%Y-%m-%d")
        return parsed.strftime("%Y-%m-%d") == val.strip()
    except (TypeError, ValueError):
        return False


def is_valid_time(val: str) -> bool:
    try:
        parsed = datetime.strptime(val.strip(), "%H:%M:%S")
        return parsed.strftime("%H:%M:%S") == val.strip()
    except (TypeError, ValueError):
        return False


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Criminal Investigation Database — Flask UI</title>
  <style>
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: #0f172a; color: #e2e8f0; padding: 24px; }
    .container { max-width: 1280px; margin: 0 auto; }
    h1 { margin: 0 0 6px; font-size: 1.6rem; color: #f8fafc; }
    .subtitle { color: #94a3b8; margin-bottom: 20px; font-size: 0.95rem; }
    .flash { padding: 10px 14px; border-radius: 8px; margin-bottom: 16px; font-weight: 500; }
    .flash.success { background: #14532d; color: #bbf7d0; border: 1px solid #22c55e; }
    .flash.error { background: #450a0a; color: #fecaca; border: 1px solid #ef4444; }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 18px; margin-bottom: 24px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 18px; }
    .card h2 { margin: 0 0 12px; font-size: 1.1rem; color: #38bdf8; }
    label { display: block; font-size: 0.82rem; color: #cbd5e1; margin-top: 8px; margin-bottom: 3px; }
    input, select, textarea {
      width: 100%; padding: 8px 10px; border-radius: 6px;
      border: 1px solid #475569; background: #0f172a; color: #f8fafc;
    }
    button {
      margin-top: 12px; padding: 8px 14px; border-radius: 6px; border: none;
      background: #0284c7; color: white; font-weight: 600; cursor: pointer;
    }
    button:hover { background: #0369a1; }
    button.danger { background: #dc2626; padding: 5px 10px; font-size: 0.8rem; margin-top: 0; }
    button.danger:hover { background: #b91c1c; }
    table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
    th, td { padding: 8px 10px; border-bottom: 1px solid #334155; text-align: left; vertical-align: top; }
    th { background: #0f172a; color: #93c5fd; position: sticky; top: 0; }
    .table-wrap { overflow-x: auto; max-height: 420px; overflow-y: auto; margin-bottom: 24px; border-radius: 10px; border: 1px solid #334155; }
    .inline-form { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
    .inline-form select, .inline-form input { width: auto; padding: 5px 8px; font-size: 0.8rem; }
    .inline-form button { margin-top: 0; padding: 5px 10px; font-size: 0.8rem; }
    .badge { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 0.75rem; background: #334155; color: #f1f5f9; }
  </style>
</head>
<body>
<div class="container">
  <h1>Criminal Investigation Management System</h1>
  <div class="subtitle">Phase 4 Flask Frontend connected to <code>system.db</code> (Foreign Keys Enforced)</div>

  {% with messages = get_flashed_messages(with_categories=true) %}
    {% if messages %}
      {% for category, msg in messages %}
        <div class="flash {{ category }}">{{ msg }}</div>
      {% endfor %}
    {% endif %}
  {% endwith %}

  <div class="grid-2">
    <form class="card" method="POST" action="{{ url_for('add_suspect') }}">
      <h2>Add New Suspect (Create)</h2>
      <label>First Name *</label><input name="first_name" required>
      <label>Last Name *</label><input name="last_name" required>
      <label>Date of Birth (YYYY-MM-DD) *</label><input name="dob" placeholder="1992-05-14" required>
      <label>Gender *</label><input name="gender" placeholder="Male / Female / Non-Binary" required>
      <label>Address *</label><input name="address" required>
      <label>Status *</label>
      <select name="status">
        {% for s in suspect_statuses %}<option value="{{ s }}">{{ s }}</option>{% endfor %}
      </select>
      <label>Alias (Optional)</label><input name="alias">
      <label>Criminal Record *</label><input name="record" required>
      <button type="submit">Create Suspect</button>
    </form>

    <div>
      <form class="card" method="POST" action="{{ url_for('add_incident') }}" style="margin-bottom: 18px;">
        <h2>Log New Incident (Create)</h2>
        <label>Date (YYYY-MM-DD) *</label><input name="inc_date" placeholder="2026-12-08" required>
        <label>Time (HH:MM:SS) *</label><input name="inc_time" placeholder="14:30:00" required>
        <label>Location *</label><input name="location" required>
        <label>Incident Type *</label><input name="inc_type" placeholder="Grand Larceny" required>
        <label>Status *</label>
        <select name="status">
          {% for s in incident_statuses %}<option value="{{ s }}">{{ s }}</option>{% endfor %}
        </select>
        <label>Description *</label><input name="description" required>
        <label>Handling OfficerID *</label><input name="officer_id" type="number" min="1" required>
        <button type="submit">Create Incident</button>
      </form>

      <form class="card" method="POST" action="{{ url_for('link_suspect') }}">
        <h2>Link Suspect to Incident (M:N)</h2>
        <label>IncidentID *</label><input name="incident_id" type="number" min="1" required>
        <label>SuspectID *</label><input name="suspect_id" type="number" min="1" required>
        <label>Role *</label>
        <select name="role">
          {% for r in incident_roles %}<option value="{{ r }}">{{ r }}</option>{% endfor %}
        </select>
        <label>Date Linked (YYYY-MM-DD) *</label><input name="date_linked" placeholder="2026-12-08" required>
        <label>Statement (Optional)</label><input name="statement">
        <button type="submit">Link Suspect</button>
      </form>
    </div>
  </div>

  <div class="card" style="margin-bottom: 24px;">
    <h2>Suspects Dossier (JOIN Biometrics, Incidents, Charges, Warrants)</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>ID</th><th>Name</th><th>Alias</th><th>Status</th><th>Linked Incidents</th>
            <th>Fingerprint</th><th>Charges</th><th>Warrants</th><th>Update / Delete</th>
          </tr>
        </thead>
        <tbody>
          {% for s in suspects %}
          <tr>
            <td>{{ s["SuspectID"] }}</td>
            <td><strong>{{ s["SuspectName"] }}</strong><br><small>{{ s["Gender"] }} | {{ s["DateOfBirth"] }}</small></td>
            <td>{{ s["Alias"] or "-" }}</td>
            <td><span class="badge">{{ s["Status"] }}</span></td>
            <td>{{ s["LinkedIncidents"] }}</td>
            <td><code>{{ s["Fingerprint"] }}</code></td>
            <td>{{ s["Charges"] }}</td>
            <td>{{ s["Warrants"] }}</td>
            <td>
              <form class="inline-form" method="POST" action="{{ url_for('update_suspect', suspect_id=s['SuspectID']) }}" style="margin-bottom: 6px;">
                <select name="status">
                  {% for st in suspect_statuses %}
                    <option value="{{ st }}" {% if st == s["Status"] %}selected{% endif %}>{{ st }}</option>
                  {% endfor %}
                </select>
                <input name="address" value="{{ s['Address'] }}" title="Address">
                <button type="submit">Save</button>
              </form>
              <form method="POST" action="{{ url_for('delete_suspect', suspect_id=s['SuspectID']) }}" onsubmit="return confirm('Delete Suspect #{{ s['SuspectID'] }}?');">
                <button type="submit" class="danger">Delete</button>
              </form>
            </td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2>Incidents Log (JOIN Officers, Users, Precincts)</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>ID</th><th>Date & Time</th><th>Type</th><th>Location</th><th>Status</th>
            <th>Handling Officer</th><th>Precinct</th><th>Update / Delete</th>
          </tr>
        </thead>
        <tbody>
          {% for i in incidents %}
          <tr>
            <td>{{ i["IncidentID"] }}</td>
            <td>{{ i["IncidentDate"] }}<br><small>{{ i["IncidentTime"] }}</small></td>
            <td><strong>{{ i["IncidentType"] }}</strong><br><small>{{ i["Description"] }}</small></td>
            <td>{{ i["Location"] }}</td>
            <td><span class="badge">{{ i["Status"] }}</span></td>
            <td>{{ i["Rank"] }} ({{ i["BadgeNumber"] }})<br><small>@{{ i["OfficerUser"] }}</small></td>
            <td>{{ i["Precinct"] }}</td>
            <td>
              <form class="inline-form" method="POST" action="{{ url_for('update_incident', incident_id=i['IncidentID']) }}" style="margin-bottom: 6px;">
                <select name="status">
                  {% for st in incident_statuses %}
                    <option value="{{ st }}" {% if st == i["Status"] %}selected{% endif %}>{{ st }}</option>
                  {% endfor %}
                </select>
                <button type="submit">Update</button>
              </form>
              <form method="POST" action="{{ url_for('delete_incident', incident_id=i['IncidentID']) }}" onsubmit="return confirm('Delete Incident #{{ i['IncidentID'] }}?');">
                <button type="submit" class="danger">Delete</button>
              </form>
            </td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
</div>
</body>
</html>
"""


@app.route("/")
def index():
    if not Path(DB_PATH).exists():
        flash("system.db not found. Run sql.py first to initialize the database.", "error")
        return render_template_string(
            HTML_TEMPLATE,
            suspects=[],
            incidents=[],
            suspect_statuses=SUSPECT_STATUSES,
            incident_statuses=INCIDENT_STATUSES,
            incident_roles=INCIDENT_ROLES,
        )

    conn = get_db_connection()
    try:
        suspects = conn.execute("""
            SELECT s.SuspectID,
                   s.FirstName || ' ' || s.LastName AS SuspectName,
                   s.DateOfBirth, s.Gender, s.Address, s.Status, s.Alias,
                   COALESCE(inc_agg.IncidentsList, 'None') AS LinkedIncidents,
                   COALESCE(b.FingerprintHash, 'None') AS Fingerprint,
                   COALESCE(chg_agg.ChargesList, 'None') AS Charges,
                   COALESCE(war_agg.WarrantsList, 'None') AS Warrants
            FROM Suspects s
            LEFT JOIN BiometricProfiles b ON s.SuspectID = b.SuspectID
            LEFT JOIN (
                SELECT inc_s.SuspectID,
                       GROUP_CONCAT(inc.IncidentID || ':' || inc.IncidentType || ' (' || inc_s.Role || ')', '; ') AS IncidentsList
                FROM IncidentSuspects inc_s
                JOIN Incidents inc ON inc_s.IncidentID = inc.IncidentID
                GROUP BY inc_s.SuspectID
            ) inc_agg ON s.SuspectID = inc_agg.SuspectID
            LEFT JOIN (
                SELECT SuspectID,
                       GROUP_CONCAT(LawSection || ' - ' || Degree, '; ') AS ChargesList
                FROM Charges
                GROUP BY SuspectID
            ) chg_agg ON s.SuspectID = chg_agg.SuspectID
            LEFT JOIN (
                SELECT SuspectID,
                       GROUP_CONCAT(Type || ' [' || Status || ']', '; ') AS WarrantsList
                FROM Warrants
                GROUP BY SuspectID
            ) war_agg ON s.SuspectID = war_agg.SuspectID
            ORDER BY s.SuspectID DESC;
        """).fetchall()

        incidents = conn.execute("""
            SELECT i.IncidentID, i.IncidentDate, i.IncidentTime, i.Location,
                   i.IncidentType, i.Status, i.Description,
                   o.BadgeNumber, o.Rank, u.Username AS OfficerUser, p.Name AS Precinct
            FROM Incidents i
            JOIN Officers o ON i.HandlingOfficerID = o.OfficerID
            JOIN Users u ON o.OfficerID = u.UserID
            JOIN Precincts p ON o.PrecinctID = p.PrecinctID
            ORDER BY i.IncidentID DESC;
        """).fetchall()
    finally:
        conn.close()

    return render_template_string(
        HTML_TEMPLATE,
        suspects=suspects,
        incidents=incidents,
        suspect_statuses=SUSPECT_STATUSES,
        incident_statuses=INCIDENT_STATUSES,
        incident_roles=INCIDENT_ROLES,
    )


@app.route("/suspects/add", methods=["POST"])
def add_suspect():
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    dob = request.form.get("dob", "").strip()
    gender = request.form.get("gender", "").strip()
    address = request.form.get("address", "").strip()
    status = request.form.get("status", "").strip()
    alias = request.form.get("alias", "").strip() or None
    record = request.form.get("record", "").strip()

    if not all([first_name, last_name, dob, gender, address, status, record]):
        flash("All required suspect fields must be filled out.", "error")
        return redirect(url_for("index"))
    if not is_valid_date(dob):
        flash("Date of Birth must use YYYY-MM-DD format.", "error")
        return redirect(url_for("index"))
    if status not in SUSPECT_STATUSES:
        flash("Invalid suspect status selected.", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Suspects (FirstName, LastName, DateOfBirth, Gender, Address, Status, Alias, CriminalRecord)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, (first_name, last_name, dob, gender, address, status, alias, record))
        conn.commit()
        flash(f"Added suspect '{first_name} {last_name}' (ID #{cur.lastrowid}).", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Database error adding suspect: {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/suspects/<int:suspect_id>/update", methods=["POST"])
def update_suspect(suspect_id: int):
    status = request.form.get("status", "").strip()
    address = request.form.get("address", "").strip()

    if status not in SUSPECT_STATUSES or not address:
        flash("Invalid status or empty address.", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Suspects SET Status = ?, Address = ? WHERE SuspectID = ?;", (status, address, suspect_id))
        conn.commit()
        if cur.rowcount == 0:
            flash(f"Suspect #{suspect_id} not found.", "error")
        else:
            flash(f"Updated Suspect #{suspect_id}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Update error: {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/suspects/<int:suspect_id>/delete", methods=["POST"])
def delete_suspect(suspect_id: int):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM Suspects WHERE SuspectID = ?;", (suspect_id,))
        conn.commit()
        if cur.rowcount == 0:
            flash(f"Suspect #{suspect_id} not found.", "error")
        else:
            flash(f"Deleted Suspect #{suspect_id}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Delete error: {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/incidents/add", methods=["POST"])
def add_incident():
    inc_date = request.form.get("inc_date", "").strip()
    inc_time = request.form.get("inc_time", "").strip()
    location = request.form.get("location", "").strip()
    inc_type = request.form.get("inc_type", "").strip()
    status = request.form.get("status", "").strip()
    description = request.form.get("description", "").strip()
    officer_raw = request.form.get("officer_id", "").strip()

    if not all([inc_date, inc_time, location, inc_type, status, description, officer_raw]):
        flash("All incident fields are required.", "error")
        return redirect(url_for("index"))
    if not is_valid_date(inc_date):
        flash("Incident date must be a valid date in YYYY-MM-DD format.", "error")
        return redirect(url_for("index"))
    if not is_valid_time(inc_time):
        flash("Incident time must be a valid time in HH:MM:SS format.", "error")
        return redirect(url_for("index"))
    if status not in INCIDENT_STATUSES:
        flash("Invalid incident status.", "error")
        return redirect(url_for("index"))
    try:
        officer_id = int(officer_raw)
    except ValueError:
        flash("Handling OfficerID must be a valid integer.", "error")
        return redirect(url_for("index"))
    if officer_id < 1:
        flash("Handling OfficerID must be greater than zero.", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Incidents (IncidentDate, IncidentTime, Location, IncidentType, Status, Description, HandlingOfficerID)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (inc_date, inc_time, location, inc_type, status, description, officer_id))
        conn.commit()
        flash(f"Logged Incident #{cur.lastrowid}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Database error adding incident (check OfficerID): {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/incidents/<int:incident_id>/update", methods=["POST"])
def update_incident(incident_id: int):
    status = request.form.get("status", "").strip()
    if status not in INCIDENT_STATUSES:
        flash("Invalid incident status.", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Incidents SET Status = ? WHERE IncidentID = ?;", (status, incident_id))
        conn.commit()
        if cur.rowcount == 0:
            flash(f"Incident #{incident_id} not found.", "error")
        else:
            flash(f"Updated Incident #{incident_id} status to {status}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Update error: {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/incidents/<int:incident_id>/delete", methods=["POST"])
def delete_incident(incident_id: int):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM Incidents WHERE IncidentID = ?;", (incident_id,))
        conn.commit()
        if cur.rowcount == 0:
            flash(f"Incident #{incident_id} not found.", "error")
        else:
            flash(f"Deleted Incident #{incident_id}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Delete error: {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/incidents/link-suspect", methods=["POST"])
def link_suspect():
    inc_raw = request.form.get("incident_id", "").strip()
    sus_raw = request.form.get("suspect_id", "").strip()
    role = request.form.get("role", "").strip()
    date_linked = request.form.get("date_linked", "").strip()
    statement = request.form.get("statement", "").strip() or None

    if not all([inc_raw, sus_raw, role, date_linked]):
        flash("IncidentID, SuspectID, Role, and Date Linked are required.", "error")
        return redirect(url_for("index"))
    if role not in INCIDENT_ROLES:
        flash("Invalid role selected.", "error")
        return redirect(url_for("index"))
    if not is_valid_date(date_linked):
        flash("Date Linked must use YYYY-MM-DD format.", "error")
        return redirect(url_for("index"))

    try:
        incident_id = int(inc_raw)
        suspect_id = int(sus_raw)
    except ValueError:
        flash("IncidentID and SuspectID must be integers.", "error")
        return redirect(url_for("index"))
    if incident_id < 1 or suspect_id < 1:
        flash("IncidentID and SuspectID must be greater than zero.", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        conn.execute("""
            INSERT INTO IncidentSuspects (IncidentID, SuspectID, Role, Statement, DateLinked)
            VALUES (?, ?, ?, ?, ?);
        """, (incident_id, suspect_id, role, statement, date_linked))
        conn.commit()
        flash(f"Linked Suspect #{suspect_id} to Incident #{incident_id} as {role}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Could not link suspect: {e}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)