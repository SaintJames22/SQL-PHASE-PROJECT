import sqlite3
from pathlib import Path

DB_PATH = str(Path(__file__).resolve().parent / "system.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def print_rows(rows):
    if not rows:
        print("\n[No records found.]\n")
        return
    headers = rows[0].keys()
    widths = {
        h: max(len(h), max(len(str(r[h] if r[h] is not None else "NULL")) for r in rows))
        for h in headers
    }
    line = "+" + "+".join("-" * (widths[h] + 2) for h in headers) + "+"
    header_str = "|" + "|".join(f" {h:<{widths[h]}} " for h in headers) + "|"
    print("\n" + line)
    print(header_str)
    print(line)
    for r in rows:
        vals = [f" {str(r[h] if r[h] is not None else 'NULL'):<{widths[h]}} " for h in headers]
        print("|" + "|".join(vals) + "|")
    print(line + "\n")


def prompt_int(label, allow_empty=False):
    while True:
        raw = input(f"{label}: ").strip()
        if allow_empty and raw == "":
            return None
        try:
            return int(raw)
        except ValueError:
            print("  -> Please enter a valid integer.")


def prompt_non_empty(label):
    while True:
        val = input(f"{label}: ").strip()
        if val:
            return val
        print("  -> This field cannot be empty.")


# ---------------- READ / MULTI-TABLE JOIN REPORTS ----------------

def view_incidents_with_officers():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT i.IncidentID, i.IncidentDate, i.IncidentType, i.Status, i.Location,
                   o.BadgeNumber, o.Rank, u.Username AS OfficerUser, p.Name AS Precinct
            FROM Incidents i
            JOIN Officers o ON i.HandlingOfficerID = o.OfficerID
            JOIN Users u ON o.OfficerID = u.UserID
            JOIN Precincts p ON o.PrecinctID = p.PrecinctID
            ORDER BY i.IncidentID;
        """).fetchall()
        print_rows(rows)
    finally:
        conn.close()


def view_suspects_full_dossier():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT s.SuspectID,
                   s.FirstName || ' ' || s.LastName AS SuspectName,
                   s.Alias, s.Status, s.Gender,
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
            ORDER BY s.SuspectID;
        """).fetchall()
        print_rows(rows)
    finally:
        conn.close()


def view_evidence_with_incidents():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT e.EvidenceID, e.Type AS EvidenceType, e.DateCollected, e.Location AS StorageLocation,
                   e.ChainOfCustody, i.IncidentID, i.IncidentType, i.Status AS IncidentStatus
            FROM Evidence e
            JOIN Incidents i ON e.IncidentID = i.IncidentID
            ORDER BY e.EvidenceID;
        """).fetchall()
        print_rows(rows)
    finally:
        conn.close()


# ---------------- SUSPECTS CRUD ----------------

def create_suspect():
    print("\n--- Add New Suspect ---")
    first_name = prompt_non_empty("First Name")
    last_name = prompt_non_empty("Last Name")
    dob = prompt_non_empty("Date of Birth (YYYY-MM-DD)")
    gender = prompt_non_empty("Gender")
    address = prompt_non_empty("Address")
    print("Statuses: At Large | In Custody | Released on Bail | Cleared")
    status = prompt_non_empty("Status")
    alias = input("Alias (optional, press Enter to skip): ").strip() or None
    record = prompt_non_empty("Criminal Record summary")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Suspects (FirstName, LastName, DateOfBirth, Gender, Address, Status, Alias, CriminalRecord)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, (first_name, last_name, dob, gender, address, status, alias, record))
        conn.commit()
        print(f"[SUCCESS] Suspect created with SuspectID = {cur.lastrowid}.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Could not insert suspect: {e}\n")
    finally:
        conn.close()


def update_suspect_status():
    suspect_id = prompt_int("Enter SuspectID to update")
    print("Statuses: At Large | In Custody | Released on Bail | Cleared")
    new_status = prompt_non_empty("New Status")
    new_address = input("New Address (or press Enter to keep current): ").strip()

    conn = get_connection()
    try:
        cur = conn.cursor()
        if new_address:
            cur.execute(
                "UPDATE Suspects SET Status = ?, Address = ? WHERE SuspectID = ?;",
                (new_status, new_address, suspect_id),
            )
        else:
            cur.execute(
                "UPDATE Suspects SET Status = ? WHERE SuspectID = ?;",
                (new_status, suspect_id),
            )
        conn.commit()
        if cur.rowcount == 0:
            print(f"[INFO] No suspect found with SuspectID = {suspect_id}.\n")
        else:
            print(f"[SUCCESS] Updated SuspectID = {suspect_id}.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Update failed: {e}\n")
    finally:
        conn.close()


def delete_suspect():
    suspect_id = prompt_int("Enter SuspectID to delete")
    confirm = input(
        f"Are you sure you want to delete SuspectID {suspect_id}? This cascades to linked biometrics/charges/warrants/links (y/N): "
    ).strip().lower()
    if confirm != "y":
        print("[CANCELLED] Delete aborted.\n")
        return

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM Suspects WHERE SuspectID = ?;", (suspect_id,))
        conn.commit()
        if cur.rowcount == 0:
            print(f"[INFO] No suspect found with SuspectID = {suspect_id}.\n")
        else:
            print(f"[SUCCESS] Deleted SuspectID = {suspect_id}.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Delete failed (foreign key or database constraint): {e}\n")
    finally:
        conn.close()


# ---------------- INCIDENTS CRUD ----------------

def create_incident():
    print("\n--- Log New Incident ---")
    inc_date = prompt_non_empty("Incident Date (YYYY-MM-DD)")
    inc_time = prompt_non_empty("Incident Time (HH:MM:SS)")
    location = prompt_non_empty("Location")
    inc_type = prompt_non_empty("Incident Type")
    print("Statuses: Open | Under Investigation | Closed | Cold Case")
    status = prompt_non_empty("Status")
    description = prompt_non_empty("Description")
    officer_id = prompt_int("Handling OfficerID (1-15)")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Incidents (IncidentDate, IncidentTime, Location, IncidentType, Status, Description, HandlingOfficerID)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (inc_date, inc_time, location, inc_type, status, description, officer_id))
        conn.commit()
        print(f"[SUCCESS] Incident created with IncidentID = {cur.lastrowid}.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Could not insert incident: {e}\n")
    finally:
        conn.close()


def update_incident_status():
    incident_id = prompt_int("Enter IncidentID to update")
    print("Statuses: Open | Under Investigation | Closed | Cold Case")
    new_status = prompt_non_empty("New Status")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Incidents SET Status = ? WHERE IncidentID = ?;", (new_status, incident_id))
        conn.commit()
        if cur.rowcount == 0:
            print(f"[INFO] No incident found with IncidentID = {incident_id}.\n")
        else:
            print(f"[SUCCESS] Updated IncidentID = {incident_id} status to '{new_status}'.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Update failed: {e}\n")
    finally:
        conn.close()


def delete_incident():
    incident_id = prompt_int("Enter IncidentID to delete")
    confirm = input(
        f"Delete IncidentID {incident_id}? Linked evidence, charges, warrants, and suspect links will cascade (y/N): "
    ).strip().lower()
    if confirm != "y":
        print("[CANCELLED] Delete aborted.\n")
        return

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM Incidents WHERE IncidentID = ?;", (incident_id,))
        conn.commit()
        if cur.rowcount == 0:
            print(f"[INFO] No incident found with IncidentID = {incident_id}.\n")
        else:
            print(f"[SUCCESS] Deleted IncidentID = {incident_id}.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Delete failed: {e}\n")
    finally:
        conn.close()


# ---------------- LINK M:N & ADD EVIDENCE ----------------

def link_suspect_to_incident():
    print("\n--- Link Suspect to Incident (M:N) ---")
    incident_id = prompt_int("IncidentID")
    suspect_id = prompt_int("SuspectID")
    print("Roles: Primary Suspect | Accomplice | Person of Interest")
    role = prompt_non_empty("Role")
    statement = input("Statement (optional): ").strip() or None
    date_linked = prompt_non_empty("Date Linked (YYYY-MM-DD)")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO IncidentSuspects (IncidentID, SuspectID, Role, Statement, DateLinked)
            VALUES (?, ?, ?, ?, ?);
        """, (incident_id, suspect_id, role, statement, date_linked))
        conn.commit()
        print("[SUCCESS] Linked suspect to incident.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Could not link suspect (duplicate pair, invalid ID, or invalid role): {e}\n")
    finally:
        conn.close()


def add_evidence():
    print("\n--- Add Evidence Item ---")
    incident_id = prompt_int("IncidentID")
    ev_type = prompt_non_empty("Evidence Type")
    desc = prompt_non_empty("Description")
    date_col = prompt_non_empty("Date Collected (YYYY-MM-DD)")
    custody = prompt_non_empty("Chain of Custody")
    loc = prompt_non_empty("Storage Location")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Evidence (IncidentID, Type, Description, DateCollected, ChainOfCustody, Location)
            VALUES (?, ?, ?, ?, ?, ?);
        """, (incident_id, ev_type, desc, date_col, custody, loc))
        conn.commit()
        print(f"[SUCCESS] Evidence added with EvidenceID = {cur.lastrowid}.\n")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[ERROR] Could not add evidence: {e}\n")
    finally:
        conn.close()


def main_menu():
    if not Path(DB_PATH).exists():
        print(f"[WARNING] Database not found at {DB_PATH}. Run sql.py first to create system.db.\n")

    while True:
        print("\n=== CRIMINAL INVESTIGATION DATABASE CLI ===")
        print("1. View Incidents (JOIN Officers, Users, Precincts)")
        print("2. View Suspects Full Dossier (JOIN Biometrics, Incidents, Charges, Warrants)")
        print("3. View Evidence with Incident Details (JOIN Incidents)")
        print("4. Add New Suspect (Create)")
        print("5. Update Suspect Status / Address (Update)")
        print("6. Delete Suspect")
        print("7. Log New Incident")
        print("8. Update Incident Status")
        print("9. Delete Incident")
        print("10. Link Suspect to Incident (M:N)")
        print("11. Add Evidence Item")
        print("0. Exit")

        choice = input("Enter choice: ").strip()

        if choice == "1":
            view_incidents_with_officers()
        elif choice == "2":
            view_suspects_full_dossier()
        elif choice == "3":
            view_evidence_with_incidents()
        elif choice == "4":
            create_suspect()
        elif choice == "5":
            update_suspect_status()
        elif choice == "6":
            delete_suspect()
        elif choice == "7":
            create_incident()
        elif choice == "8":
            update_incident_status()
        elif choice == "9":
            delete_incident()
        elif choice == "10":
            link_suspect_to_incident()
        elif choice == "11":
            add_evidence()
        elif choice in ("0", "q", "exit"):
            print("Exiting CLI.")
            break
        else:
            print("Invalid choice. Please enter a number from 0 to 11.")
if __name__ == "__main__":
    main_menu()