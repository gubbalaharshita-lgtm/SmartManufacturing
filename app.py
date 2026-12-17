from flask import Flask, render_template, request, redirect, url_for, jsonify, Response
from database import get_db_connection, create_tables
from datetime import datetime
import csv
import io


app = Flask(__name__)

# Create database tables if they do not already exist
create_tables()


# ============================================================
# HOME / DASHBOARD
# ============================================================

@app.route("/")
def home():

    conn = get_db_connection()

    machines = conn.execute("""
        SELECT *
        FROM machines
        ORDER BY id
    """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        machines=machines
    )


# ============================================================
# ADD MACHINE
# ============================================================

@app.route("/add_machine", methods=["POST"])
def add_machine():

    machine_name = request.form.get("machine_name")
    temperature = request.form.get("temperature")
    vibration = request.form.get("vibration")
    power = request.form.get("power")

    # Check empty values
    if not machine_name or not temperature or not vibration or not power:
        return "Error: All fields are required."

    # Convert values to numbers
    try:
        temperature_value = float(temperature)
        vibration_value = float(vibration)
        power_value = float(power)

    except ValueError:
        return "Error: Temperature, vibration and power must be numbers."

    # Validate negative values
    if temperature_value < 0:
        return "Error: Temperature cannot be negative."

    if vibration_value < 0:
        return "Error: Vibration cannot be negative."

    if power_value < 0:
        return "Error: Power cannot be negative."

    # Determine machine status
    if temperature_value >= 90 or vibration_value >= 8:
        status = "Critical"

    elif temperature_value >= 80 or vibration_value >= 6:
        status = "Warning"

    else:
        status = "Normal"

    conn = get_db_connection()

    # Insert machine
    cursor = conn.execute("""
        INSERT INTO machines
        (name, status, temperature, vibration, power)
        VALUES (?, ?, ?, ?, ?)
    """, (
        machine_name,
        status,
        temperature_value,
        vibration_value,
        power_value
    ))

    machine_id = cursor.lastrowid

    # Insert first history record
    conn.execute("""
        INSERT INTO machine_history
        (machine_id, temperature, vibration, power, recorded_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        machine_id,
        temperature_value,
        vibration_value,
        power_value,
        datetime.now()
    ))

    conn.commit()
    conn.close()

    return redirect(url_for("home"))


# ============================================================
# UPDATE MACHINE
# ============================================================

@app.route("/update_machine/<int:machine_id>", methods=["POST"])
def update_machine(machine_id):

    # --------------------------------------------------------
    # Support both form data and JSON data
    # --------------------------------------------------------

    if request.is_json:

        data = request.get_json()

        temperature = data.get("temperature")
        vibration = data.get("vibration")
        power = data.get("power")

    else:

        temperature = request.form.get("temperature")
        vibration = request.form.get("vibration")
        power = request.form.get("power")

    # Check empty values
    if temperature is None or vibration is None or power is None:
        return jsonify({
            "message": "Error: All fields are required."
        }), 400

    # Convert values
    try:

        temperature_value = float(temperature)
        vibration_value = float(vibration)
        power_value = float(power)

    except ValueError:

        return jsonify({
            "message": "Error: Temperature, vibration and power must be numbers."
        }), 400

    # Validate negative values
    if temperature_value < 0:

        return jsonify({
            "message": "Error: Temperature cannot be negative."
        }), 400

    if vibration_value < 0:

        return jsonify({
            "message": "Error: Vibration cannot be negative."
        }), 400

    if power_value < 0:

        return jsonify({
            "message": "Error: Power cannot be negative."
        }), 400

    # Determine status
    if temperature_value >= 90 or vibration_value >= 8:

        status = "Critical"

    elif temperature_value >= 80 or vibration_value >= 6:

        status = "Warning"

    else:

        status = "Normal"

    conn = get_db_connection()

    # Check if machine exists
    machine = conn.execute("""
        SELECT *
        FROM machines
        WHERE id = ?
    """, (machine_id,)).fetchone()

    if machine is None:

        conn.close()

        return jsonify({
            "message": "Error: Machine not found."
        }), 404

    # Update machine
    conn.execute("""
        UPDATE machines
        SET
            temperature = ?,
            vibration = ?,
            status = ?,
            power = ?
        WHERE id = ?
    """, (
        temperature_value,
        vibration_value,
        status,
        power_value,
        machine_id
    ))

    # Add new history record
    conn.execute("""
        INSERT INTO machine_history
        (machine_id, temperature, vibration, power, recorded_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        machine_id,
        temperature_value,
        vibration_value,
        power_value,
        datetime.now()
    ))

    conn.commit()
    conn.close()

    # JSON response for dashboard JavaScript
    return jsonify({
        "message": "Machine updated successfully!"
    })


# ============================================================
# DELETE MACHINE
# ============================================================

@app.route("/delete_machine/<int:machine_id>", methods=["POST"])
def delete_machine(machine_id):

    conn = get_db_connection()

    # Check whether machine exists
    machine = conn.execute("""
        SELECT *
        FROM machines
        WHERE id = ?
    """, (machine_id,)).fetchone()

    if machine is None:

        conn.close()

        return jsonify({
            "message": "Error: Machine not found."
        }), 404

    # Delete machine history first
    conn.execute("""
        DELETE FROM machine_history
        WHERE machine_id = ?
    """, (machine_id,))

    # Delete machine
    conn.execute("""
        DELETE FROM machines
        WHERE id = ?
    """, (machine_id,))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Machine deleted successfully!"
    })


# ============================================================
# MACHINE HISTORY PAGE
# ============================================================

@app.route("/history")
def history():

    conn = get_db_connection()

    # Today's history
    today_data = conn.execute("""
        SELECT
            machine_history.id,
            machines.name,
            machine_history.temperature,
            machine_history.vibration,
            machine_history.power,
            machine_history.recorded_at
        FROM machine_history
        JOIN machines
            ON machine_history.machine_id = machines.id
        WHERE DATE(machine_history.recorded_at) = DATE('now')
        ORDER BY machine_history.recorded_at DESC
    """).fetchall()

    # Last 7 days
    last_7_days = conn.execute("""
        SELECT
            machine_history.id,
            machines.name,
            machine_history.temperature,
            machine_history.vibration,
            machine_history.power,
            machine_history.recorded_at
        FROM machine_history
        JOIN machines
            ON machine_history.machine_id = machines.id
        WHERE DATE(machine_history.recorded_at)
              >= DATE('now', '-6 days')
        ORDER BY machine_history.recorded_at DESC
    """).fetchall()

    # Complete history
    history_data = conn.execute("""
        SELECT
            machine_history.id,
            machines.name,
            machine_history.temperature,
            machine_history.vibration,
            machine_history.power,
            machine_history.recorded_at
        FROM machine_history
        JOIN machines
            ON machine_history.machine_id = machines.id
        ORDER BY machine_history.recorded_at DESC
    """).fetchall()

    conn.close()

    return render_template(
        "history.html",
        today_data=today_data,
        last_7_days=last_7_days,
        history_data=history_data
    )


# ============================================================
# API - ALL MACHINES
# ============================================================

@app.route("/api/machines")
def api_machines():

    conn = get_db_connection()

    machines = conn.execute("""
        SELECT
            id,
            name,
            status,
            temperature,
            vibration,
            power
        FROM machines
        ORDER BY id
    """).fetchall()

    conn.close()

    machines_list = []

    for machine in machines:

        machines_list.append({
            "id": machine["id"],
            "name": machine["name"],
            "status": machine["status"],
            "temperature": machine["temperature"],
            "vibration": machine["vibration"],
            "power": machine["power"]
        })

    return jsonify(machines_list)


# ============================================================
# API - MACHINE HISTORY
# ============================================================

@app.route("/api/machine/<int:machine_id>/history")
def machine_history(machine_id):

    conn = get_db_connection()

    history = conn.execute("""
        SELECT
            temperature,
            vibration,
            power,
            recorded_at
        FROM machine_history
        WHERE machine_id = ?
        ORDER BY recorded_at DESC
    """, (machine_id,)).fetchall()

    conn.close()

    history_list = []

    for record in history:

        history_list.append({
            "temperature": record["temperature"],
            "vibration": record["vibration"],
            "power": record["power"],
            "recorded_at": record["recorded_at"]
        })

    return jsonify(history_list)


# ============================================================
# API - ANALYTICS
# ============================================================

@app.route("/api/analytics")
def analytics():

    conn = get_db_connection()

    # Total machines
    total_machines = conn.execute("""
        SELECT COUNT(*) AS total
        FROM machines
    """).fetchone()["total"]

    # Average temperature
    avg_temp = conn.execute("""
        SELECT AVG(temperature) AS average
        FROM machines
    """).fetchone()["average"]

    # Average vibration
    avg_vibration = conn.execute("""
        SELECT AVG(vibration) AS average
        FROM machines
    """).fetchone()["average"]

    # Average power
    avg_power = conn.execute("""
        SELECT AVG(power) AS average
        FROM machines
    """).fetchone()["average"]

    # Maximum temperature
    max_temp = conn.execute("""
        SELECT MAX(temperature) AS maximum
        FROM machines
    """).fetchone()["maximum"]

    # Maximum vibration
    max_vibration = conn.execute("""
        SELECT MAX(vibration) AS maximum
        FROM machines
    """).fetchone()["maximum"]

    # Status counts
    status_rows = conn.execute("""
        SELECT
            status,
            COUNT(*) AS count
        FROM machines
        GROUP BY status
    """).fetchall()

    conn.close()

    status_counts = {}

    for row in status_rows:

        status_counts[row["status"]] = row["count"]

    return jsonify({

        "total_machines": total_machines,

        "avg_temp": avg_temp or 0,

        "avg_vibration": avg_vibration or 0,

        "avg_power": avg_power or 0,

        "max_temp": max_temp or 0,

        "max_vibration": max_vibration or 0,

        "status_counts": status_counts

    })


# ============================================================
# API - ALERTS
# ============================================================

@app.route("/api/alerts")
def alerts():

    conn = get_db_connection()

    machines = conn.execute("""
        SELECT
            id,
            name,
            temperature,
            vibration,
            status
        FROM machines
        WHERE temperature >= 80
           OR vibration >= 6
        ORDER BY id
    """).fetchall()

    conn.close()

    alerts_list = []

    for machine in machines:

        messages = []

        # Temperature alert
        if machine["temperature"] >= 90:

            messages.append("Very high temperature")

        elif machine["temperature"] >= 80:

            messages.append("High temperature")

        # Vibration alert
        if machine["vibration"] >= 8:

            messages.append("Very high vibration")

        elif machine["vibration"] >= 6:

            messages.append("High vibration")

        alerts_list.append({

            "id": machine["id"],

            "name": machine["name"],

            "message": " and ".join(messages),

            "temperature": machine["temperature"],

            "vibration": machine["vibration"],

            "status": machine["status"],

            "time": datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

        })

    return jsonify(alerts_list)


# ============================================================
# API - PREDICTIVE MAINTENANCE
# ============================================================

@app.route("/api/maintenance")
def predictive_maintenance():

    conn = get_db_connection()

    machines = conn.execute("""
        SELECT
            id,
            name,
            temperature,
            vibration,
            status
        FROM machines
        ORDER BY id
    """).fetchall()

    conn.close()

    maintenance_list = []

    for machine in machines:

        temperature = machine["temperature"]
        vibration = machine["vibration"]

        # Critical - both values are extremely high
        if temperature >= 90 and vibration >= 8:

            priority = "Critical"

            recommendation = (
                "Immediate inspection required. "
                "Check cooling system, bearings and "
                "machine alignment."
            )

        # High - vibration is extremely high
        elif temperature >= 80 and vibration >= 8:

            priority = "High"

            recommendation = (
                "Inspect bearings, shaft alignment "
                "and moving components."
            )

        # Critical - temperature extremely high
        elif temperature >= 90:

            priority = "Critical"

            recommendation = (
                "Immediate inspection required. "
                "Check cooling system and "
                "temperature control."
            )

        # High - vibration extremely high
        elif vibration >= 8:

            priority = "High"

            recommendation = (
                "Inspect bearings, shaft alignment "
                "and moving components."
            )

        # Medium - temperature high
        elif temperature >= 80:

            priority = "Medium"

            recommendation = (
                "Monitor temperature and schedule "
                "preventive cooling-system inspection."
            )

        # Medium - vibration high
        elif vibration >= 6:

            priority = "Medium"

            recommendation = (
                "Monitor vibration and schedule "
                "preventive mechanical inspection."
            )

        # Normal
        else:

            priority = "Low"

            recommendation = (
                "Machine operating normally. "
                "Continue routine maintenance."
            )

        maintenance_list.append({

            "id": machine["id"],

            "name": machine["name"],

            "temperature": temperature,

            "vibration": vibration,

            "status": machine["status"],

            "priority": priority,

            "recommendation": recommendation

        })

    return jsonify(maintenance_list)


# ============================================================
# CSV EXPORT
# ============================================================

@app.route("/export_csv")
def export_csv():

    conn = get_db_connection()

    machines = conn.execute("""
        SELECT
            id,
            name,
            temperature,
            vibration,
            power,
            status
        FROM machines
        ORDER BY id
    """).fetchall()

    conn.close()

    # Create CSV in memory
    output = io.StringIO()

    writer = csv.writer(output)

    # CSV header
    writer.writerow([
        "ID",
        "Machine Name",
        "Temperature (°C)",
        "Vibration (mm/s)",
        "Power (kW)",
        "Status"
    ])

    # Machine data
    for machine in machines:

        writer.writerow([
            machine["id"],
            machine["name"],
            machine["temperature"],
            machine["vibration"],
            machine["power"],
            machine["status"]
        ])

    # Send CSV file to browser
    response = Response(
        output.getvalue(),
        mimetype="text/csv"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=machine_data.csv"
    )

    return response


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )