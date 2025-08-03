from flask import Flask, render_template, request, jsonify, flash, session, redirect
import joblib
import psycopg2
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import warnings

warnings.filterwarnings("ignore")

# app password link https://myaccount.google.com/apppasswords
app_password = "iqil ubbk waup lefw"

app = Flask(__name__)
app.secret_key = 'behavior'

# Loading my the trained model
model = joblib.load(r"C:\Users\punee\Downloads\user_behaviour_tracking (2)\user_behaviour_tracking\user_behaviour_tracking\deploy\decision_tree_user1.pkl")


def connect_to_db():
    return psycopg2.connect(
        user="postgres",
        password="Mahendra@123",
        host="localhost",
        port=5432,
        database="mouse_patterns"
    )



conn = connect_to_db()
cursor = conn.cursor()


@app.route('/')
def login():
    return render_template("index.html")


@app.route('/add_users', methods=['POST'])
def add_users():
    name = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')

    cursor.execute("""
                INSERT INTO login(name, email, password)
               VALUES(%s, %s, %s)
               """, (name, email, password))
    conn.commit()


    cursor.execute("SELECT user_id FROM login WHERE email = %s", (email,))
    user_id = cursor.fetchone()[0]
    session['user_id'] = user_id
    session['user_name'] = name
    session['user_email'] = email

    return render_template("successful.html")


@app.route('/login_validation', methods=['POST'])
def login_validation():
    email = request.form.get('username')
    password = request.form.get('password')

    cursor.execute("SELECT user_id, name, email FROM login WHERE email = %s AND password = %s", (email, password))
    user = cursor.fetchone()

    if user:
        session['user_id'] = user[0]
        session['user_name'] = user[1]

        session['user_email'] = user[2]
        log_activity(user[0], "login", f"Login successful for {email}")
        return redirect('/starter')
    else:
        # Optionally log failed login attempt (user_id unknown)
        # log_activity(None, "login_failed", f"Failed login for {email}")
        flash('Invalid email or password', 'danger')
        return redirect('/')


@app.route('/starter')
def starter():
    name = session.get('user_name')
    if name:
        return render_template("index1.html", name=name)
    else:
        flash('Please log in first.', 'warning')
        return redirect('/')


@app.route("/user")
def user():

    return render_template("index1.html")


def send_email_alert(to_email):
    sender_email = "joelf7479@gmail.com"
    subject = "Intruder Alert on Your Website"
    body = """
    Dear User,

    An unauthorized user (bot) was detected attempting to use your account on our website. 
    As a precaution, you have been logged out automatically.

    If this was not you, please contact support immediately.

    Best regards,
    Website Security Team
    Vemana Institude of Technology Bangalore
    """

    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, app_password)
        server.sendmail(sender_email, to_email, msg.as_string())
        server.quit()
        print("Alert email sent successfully.")
        # Log the mail sent event in the activity_log table
        user_id = None
        if 'user_id' in session:
            user_id = session['user_id']
        else:
            # Try to get user_id from email if not in session
            cursor.execute("SELECT user_id FROM login WHERE email = %s", (to_email,))
            result = cursor.fetchone()
            if result:
                user_id = result[0]
        if user_id:
            cursor.execute("""
                INSERT INTO activity_log (user_id, event_type, event_details)
                VALUES (%s, %s, %s)
            """, (user_id, 'mail', f'Alert mail sent to {to_email}'))
            conn.commit()
    except Exception as e:
        print(f"Failed to send email: {e}")


def log_activity(user_id, event_type, event_details=None):
    cursor.execute("""
        INSERT INTO activity_log (user_id, event_type, event_details)
        VALUES (%s, %s, %s)
    """, (user_id, event_type, event_details))
    conn.commit()

@app.route("/track", methods=["POST"])
def track():
    data = request.json

    avg_mouse_x = data.get("avg_mouse_x")
    avg_mouse_y = data.get("avg_mouse_y")
    num_clicks = data.get("num_clicks")
    scroll_speed = data.get("scroll_speed")
    typing_speed = data.get("typing_speed")

    user_id = session.get('user_id')
    if user_id:
        details = f"Mouse:({avg_mouse_x},{avg_mouse_y}), Clicks:{num_clicks}, Scroll:{scroll_speed}, Typing:{typing_speed}"
        log_activity(user_id, "metrics", details)

    if None in [avg_mouse_x, avg_mouse_y, num_clicks, scroll_speed, typing_speed]:
        return jsonify({"error": "Missing input data"}), 400

    input_features = [[avg_mouse_x, avg_mouse_y, num_clicks, scroll_speed, typing_speed]]
    prediction = model.predict(input_features)[0]
    label_mapping = {1: 'authorized', 0: 'bot'}
    predicted_label = label_mapping[prediction]

    # Force bot detection for very fast typing (simulate bot), but only if typing activity occurred
    if typing_speed is not None and typing_speed < 20 and typing_speed > 0:
        predicted_label = "bot"

    print(f"Prediction: {predicted_label}")

    if predicted_label == "bot":
        user_email = session.get('user_email')
        # Log bot detection event
        if user_id:
            details = f"Bot detected: Mouse({avg_mouse_x},{avg_mouse_y}), Clicks:{num_clicks}, Scroll:{scroll_speed}, Typing:{typing_speed}"
            log_activity(user_id, "bot", details)
        if user_email:
            send_email_alert(user_email)
            print("Sending alert email to:", user_email)

        # Forcefully clear the session and return a logout response
        session.clear()
        flash("Unauthorized access detected. You have been logged out.", "danger")

        return jsonify({"Prediction": "bot", "Action": "logout"})

    else:
        if 'user_id' not in session:
            flash("Session expired. Please log in again.", "warning")
            return redirect('/')

        return jsonify({"Prediction": predicted_label})


@app.route("/dashboard")
def dashboard():
    user_id = session.get('user_id')
    logs = []
    if user_id:
        cursor.execute("""
            SELECT event_time, event_type, event_details
            FROM activity_log
            WHERE user_id = %s
            ORDER BY event_time DESC
            LIMIT 10
        """, (user_id,))
        logs = cursor.fetchall()
    return render_template("dashboard.html", logs=logs)

@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/logout")
def logout():
    session.clear()

    response = redirect("/")
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    flash("You have been logged out.", "info")
    return response


@app.route('/api/activity_data')
def activity_data():
    try:
        cursor.execute('''
            SELECT DATE(event_time) as day, COUNT(*) as count
            FROM activity_log
            GROUP BY day
            ORDER BY day
        ''')
        data = cursor.fetchall() or []
        labels = [str(row[0]) if row[0] is not None else "Unknown" for row in data]
        counts = [row[1] if len(row) > 1 else 0 for row in data]
        return jsonify({'labels': labels, 'counts': counts})
    except Exception as e:
        print("Error in /api/activity_data:", e)
        return jsonify({'labels': [], 'counts': []})

@app.route('/api/recent_alerts')
def recent_alerts():
    cursor.execute("""
        SELECT a.event_time, a.event_type, l.email, a.event_details
        FROM activity_log a
        LEFT JOIN login l ON a.user_id = l.user_id
        WHERE LOWER(a.event_type) = 'bot' OR LOWER(a.event_details) LIKE '%bot%'
        ORDER BY a.event_time DESC
        LIMIT 8
    """)
    alerts = cursor.fetchall() or []
    alert_list = [
        {
            'event_time': str(a[0]),
            'event_type': a[1],
            'email': a[2],
            'event_details': a[3]
        } for a in alerts
    ]
    return jsonify({'alerts': alert_list})

@app.route('/api/mail_count')
def mail_count():
    cursor.execute("""
        SELECT COUNT(*) FROM activity_log
        WHERE LOWER(event_type) = 'mail'
    """)
    row = cursor.fetchone()
    count = row[0] if row else 0
    return jsonify({'mail_count': count})


@app.route('/api/dashboard_metrics')
def dashboard_metrics():
    # Total Users
    cursor.execute('SELECT COUNT(*) FROM login')
    row = cursor.fetchone()
    total_users = row[0] if row else 0

    # Active Sessions Today (unique users with activity today)
    cursor.execute('''
        SELECT COUNT(DISTINCT user_id)
        FROM activity_log
        WHERE DATE(event_time) = CURRENT_DATE
    ''')
    row = cursor.fetchone()
    active_sessions = row[0] if row else 0

    # Bot Detections (event_type = 'bot')
    cursor.execute('''
        SELECT COUNT(*) FROM activity_log
        WHERE LOWER(event_type) = 'bot'
    ''')
    bot_detections = cursor.fetchone()[0]

    # Average Session Duration (in minutes, for all sessions)
    # Assume each login-logout pair is a session; fallback to difference between first and last event for a user per day
    cursor.execute('''
        SELECT user_id, DATE(event_time), MIN(event_time), MAX(event_time)
        FROM activity_log
        GROUP BY user_id, DATE(event_time)
    ''')
    sessions = cursor.fetchall()
    durations = []
    for s in sessions:
        if len(s) >= 4:
            start, end = s[2], s[3]
            if start and end and end > start:
                delta = (end - start).total_seconds() / 60.0
                durations.append(delta)
    avg_session_duration = round(sum(durations) / len(durations), 2) if durations else 0

    return jsonify({
        'total_users': total_users,
        'active_sessions': active_sessions,
        'bot_detections': bot_detections,
        'avg_session_duration': avg_session_duration
    })

@app.route('/api/debug_activity_log')
def debug_activity_log():
    cursor.execute("SELECT event_time, event_type, event_details FROM activity_log ORDER BY event_time DESC LIMIT 10")
    rows = cursor.fetchall()
    return jsonify({'rows': [
        {'event_time': str(r[0]), 'event_type': r[1], 'event_details': r[2]} for r in rows
    ]})

if __name__ == "__main__":
    app.run(port=2000, debug=True)
