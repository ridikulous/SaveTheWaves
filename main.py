import os
from flask import Flask, request, session, render_template, redirect, url_for, jsonify, send_from_directory, make_response, flash
from markupsafe import Markup
import json
from replit import database
from werkzeug.utils import secure_filename
from datetime import datetime
from db import Database, Event, geocode_location
from email_utils import generate_verification_code, send_email
from openai import OpenAI

ai_client = OpenAI(
    api_key=os.environ.get("AI_INTEGRATIONS_OPENAI_API_KEY"),
    base_url=os.environ.get("AI_INTEGRATIONS_OPENAI_BASE_URL")
  
)
api_key=os.environ.get("AI_INTEGRATIONS_OPENAI_API_KEY"),
base_url=os.environ.get("AI_INTEGRATIONS_OPENAI_BASE_URL")
print(api_key, base_url)
app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
app.config['UPLOAD_FOLDER'] = 'uploads'

# Initialize database tables
Database.initialize_tables()

# Store verification codes temporarily (in a real app, you'd use a database)
verification_codes = {}

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'jfif'}


@app.route("/")
def home():
    if "user" in session:
        if session["user"]["type"] == "aquarium":
            return redirect("/org-dashboard")
        else:
            conn = Database.get_conn()
            try:
                with conn.cursor() as cur:
                    # Get all events the user has joined
                    cur.execute("""
                        SELECT e.id, e.title, e.date, e.location, a.username as creator_name
                        FROM events e
                        JOIN event_participants ep ON e.id = ep.event_id
                        JOIN accounts a ON e.creator_email = a.email
                        WHERE ep.participant_email = %s
                        ORDER BY e.date ASC
                    """, (session["user"]["email"],))
                    events = [dict(zip(['id', 'title', 'date', 'location', 'creator_name'], row)) 
                            for row in cur.fetchall()]
                    return render_template("dashboard.html", user=session["user"], 
                                        events=events, notifications=Database.get_notifications())
            finally:
                Database.put_conn(conn)
    return render_template("index.html")

@app.route("/create-notification", methods=["POST"])
def create_notification():
    if "user" not in session or session["user"]["type"] != "aquarium":
        return redirect("/login")
    message = request.form.get("message")
    event_id = request.form.get("event_id")

    if message:
        if event_id:
            # Create event-specific notification
            Database.create_event_notification(message, session["user"]["email"], event_id)

            # Send email to event participants
            conn = Database.get_conn()
            try:
                with conn.cursor() as cur:
                    # Get event details
                    cur.execute("SELECT title FROM events WHERE id = %s", (event_id,))
                    event_title = cur.fetchone()[0]

                    # Get participant emails
                    cur.execute("""
                        SELECT a.email, a.username
                        FROM accounts a
                        JOIN event_participants ep ON a.email = ep.participant_email
                        WHERE ep.event_id = %s
                    """, (event_id,))

                    participants = cur.fetchall()
                    for participant_email, username in participants:
                        subject = f"Update for event: {event_title}"
                        body = f"""
                        Hello {username},

                        There's an update for the event "{event_title}" you're participating in:

                        {message}

                        Thank you,
                        {session["user"]["username"]}
                        """
                        send_email(participant_email, subject, body)
            finally:
                Database.put_conn(conn)
        else:
            # Create general notification
            Database.create_notification(message, session["user"]["email"])
    return redirect("/org-dashboard")

@app.route("/org-dashboard")
def org_dashboard():
    if "user" not in session or session["user"]["type"] != "aquarium":
        return redirect("/login")

    # Get all events created by this organization
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT e.id, e.title, e.date, e.location, 
                       COUNT(ep.participant_email) as participant_count,
                       e.max_participants,
                       array_agg(a.username) FILTER (WHERE a.username IS NOT NULL) as participant_names
                FROM events e 
                LEFT JOIN event_participants ep ON e.id = ep.event_id
                LEFT JOIN accounts a ON ep.participant_email = a.email
                WHERE e.creator_email = %s
                GROUP BY e.id, e.title, e.date, e.location, e.max_participants
            """, (session["user"]["email"],))

            events = []
            for row in cur.fetchall():
                # Convert date string to datetime object if it's a string
                event_date = row[2]
                if isinstance(event_date, str):
                    try:
                        event_date = datetime.strptime(event_date, "%Y-%m-%d %H:%M:%S")
                    except ValueError:
                        # If the format doesn't match, keep it as string
                        pass
                
                events.append({
                    "id": str(row[0]),
                    "title": row[1],
                    "date": event_date,
                    "location": row[3],
                    "participant_count": row[4],
                    "max_participants": row[5],
                    "participants": row[6] if row[6] is not None else []
                })

            # Get notifications
            notifications = Database.get_creator_notifications(session["user"]["email"])
    finally:
        Database.put_conn(conn)

    # Get the current time
    now = datetime.now()
    return render_template("org_dashboard.html", user=session["user"], events=events, notifications=notifications, now=now)
@app.route("/send-reminders")
def send_event_reminders():
    """Send reminder emails to users for events happening tomorrow"""
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            # Get tomorrow's date in EST timezone in the format YYYY-MM-DD
            from datetime import timezone, timedelta
            est_timezone = timezone(timedelta(hours=-5))  # EST is UTC-5
            current_time = datetime.now(est_timezone)
            tomorrow = (current_time + timedelta(days=1)).strftime('%Y-%m-%d')

            # Find events that start tomorrow
            cur.execute("""
                SELECT e.id, e.title, e.location, e.date, a.email, a.username
                FROM events e
                JOIN event_participants ep ON e.id = ep.event_id
                JOIN accounts a ON ep.participant_email = a.email
                WHERE SUBSTRING(e.date, 1, 10) = %s
            """, (tomorrow,))

            reminders_sent = 0
            for row in cur.fetchall():
                event_id, event_title, event_location, event_date, user_email, username = row

                # Prepare email content
                subject = f"Reminder: Your event '{event_title}' is tomorrow!"
                body = f"""
                Hello {username},

                This is a friendly reminder that you have signed up for the following event tomorrow:

                Event: {event_title}
                Location: {event_location}
                Date and Time: {event_date}

                Please do not forget to attend! You can view more details here:
                https://savethewaves.us/event/{event_id}

                Thank you,
                Save the Waves™ Team
                """

                # Send email
                if send_email(user_email, subject, body):
                    reminders_sent += 1

            time_str = current_time.strftime('%Y-%m-%d %H:%M:%S EST')
            return f"""🕒 Running reminder service at {time_str}
✅ Success! Sent {reminders_sent} reminder emails.
Date: {time_str}
Target date for events: {tomorrow}
📧 Reminder service completed with success
"""
    finally:
        Database.put_conn(conn)

@app.route("/api/send-reminders", methods=["POST"])
def api_send_reminders():
    """API endpoint for external services to trigger reminders"""
    # Check for API key in the request for basic authentication
    api_key = request.headers.get('X-API-Key')
    secret_key = os.environ.get('REMINDER_API_KEY', 'default-secure-key-change-me')

    if not api_key or api_key != secret_key:
        return jsonify({
            "success": False,
            "message": "Unauthorized: Invalid or missing API key"
        }), 401

    try:
        # Call the reminder function
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Get tomorrow's date in EST timezone in the format YYYY-MM-DD
                from datetime import timezone, timedelta
                est_timezone = timezone(timedelta(hours=-5))  # EST is UTC-5
                current_time = datetime.now(est_timezone)
                tomorrow = (current_time + timedelta(days=1)).strftime('%Y-%m-%d')
                time_str = current_time.strftime('%Y-%m-%d %H:%M:%S EST')

                # Find events that start tomorrow
                cur.execute("""
                    SELECT e.id, e.title, e.location, e.date, a.email, a.username
                    FROM events e
                    JOIN event_participants ep ON e.id = ep.event_id
                    JOIN accounts a ON ep.participant_email = a.email
                    WHERE SUBSTRING(e.date, 1, 10) = %s
                """, (tomorrow,))

                reminders_sent = 0
                emails_sent = []

                for row in cur.fetchall():
                    event_id, event_title, event_location, event_date, user_email, username = row

                    # Prepare email content
                    subject = f"Reminder: Your event '{event_title}' is tomorrow!"
                    body = f"""
                    Hello {username},

                    This is a friendly reminder that you have signed up for the following event tomorrow:

                    Event: {event_title}
                    Location: {event_location}
                    Date and Time: {event_date}

                    Please do not forget to attend! You can view more details here:
                    https://savethewaves.us/event/{event_id}

                    Thank you,
                    Save the Waves™ Team
                    """

                    # Send email
                    if send_email(user_email, subject, body):
                        reminders_sent += 1
                        emails_sent.append(f"{username} ({user_email})")

                # Create the formatted message
                formatted_message = f"""🕒 Running reminder service at {time_str}
✅ Success! Sent {reminders_sent} reminder emails.
Date: {time_str}
Target date for events: {tomorrow}
📧 Reminder service completed with success"""

                # Print it to the console
                print(formatted_message)

                return jsonify({
                    "success": True,
                    "reminders_sent": reminders_sent,
                    "message": formatted_message,
                    "date": time_str,
                    "target_date": tomorrow,
                    "emails_sent": emails_sent
                })
        finally:
            Database.put_conn(conn)
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Error sending reminders: {str(e)}"
        }), 500
@app.route("/login")
def login():
  if "user" in session:
    return redirect("/")
  return render_template("login.html")

@app.route("/select-account")
def select_account():
    if "user" in session:
        return redirect("/")
    return render_template("select_account_type.html")

@app.route("/signup")
def signup():
    if "user" in session:
        return redirect("/")
    account_type = request.args.get('type', 'joiner')
    return render_template("signup.html", account_type=account_type)

@app.route("/logout")
def logout():
  session.clear()
  return redirect("/")

@app.route("/create-event", methods=["GET", "POST"])
def create_event():
    if "user" not in session or session["user"]["type"] != "aquarium":
        return redirect("/login")

    if request.method == "POST":
        title = request.form.get("title")
        description = request.form.get("description")
        location = session["user"]["location"]
        date = request.form.get("date")
        max_participants = int(request.form.get("max_participants", 10))
        description_image = request.files.get("description_image")
        description_image_url = ""

        if description_image and description_image.filename:
            if description_image.filename.split('.')[-1].lower() in ALLOWED_EXTENSIONS:
                filename = secure_filename(description_image.filename)
                if not os.path.exists(UPLOAD_FOLDER):
                    os.makedirs(UPLOAD_FOLDER)
                description_image.save(os.path.join(UPLOAD_FOLDER, filename))
                description_image_url = f"/uploads/{filename}"

        event_id = Database.create_event(
            title, description, location, date,
            session["user"]["email"], max_participants,
            description_image_url
        )
        return redirect("/org-dashboard")

    account = Database.find_account_by_email(session['user']['email'])
    return render_template("create_event.html", user={'address': account.location if account else ''})

@app.route("/events")
def events():
    user_location = request.args.get("location", "")
    events = Database.get_events_by_location(user_location)
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            for event in events:
                cur.execute("SELECT COUNT(*) FROM event_participants WHERE event_id = %s", (event.id,))
                participant_count = cur.fetchone()[0]
                event.participant_count = participant_count
                event.spots_available = event.max_participants - participant_count
    finally:
        Database.put_conn(conn)
        
    notifications = Database.get_notifications()
    return render_template("events.html", events=events, notifications=notifications, 
                         user=session.get('user'), has_joined_event=has_joined_event)

@app.route("/delete-event/<event_id>")
def delete_event(event_id):
    if "user" not in session or session["user"]["type"] != "aquarium":
        return redirect("/login")

    result = Database.delete_event(event_id, session["user"]["email"])
    if result:
        participants, event_title = result
        for participant_email, username in participants:
            subject = f"Event Cancelled: {event_title}"
            body = f"""
            Hello {username},

            We regret to inform you that the event "{event_title}" has been cancelled by the organizer.

            Thank you for your interest in this event. We hope to see you at future events.

            Best regards,
            {session["user"]["username"]}
            """

            send_email(participant_email, subject, body)

        flash(f"Event '{event_title}' has been cancelled and all participants have been notified.")
        return redirect("/org-dashboard")

    return render_template("error.html", error="Could not delete event")

@app.route("/leave-event/<event_id>")
def leave_event(event_id):
    if "user" not in session:
        return redirect("/login")
    Database.leave_event(event_id, session["user"]["email"])
    return redirect(f"/event/{event_id}")

@app.route("/join-event/<event_id>")
def join_event(event_id):
    if "user" not in session:
        return redirect("/login")

    event = Database.get_event(event_id)
    if not event:
        return render_template("error.html", error="Event not found")

    if event.creator_email == session["user"]["email"]:
        return render_template("events.html", events=Database.get_events_by_location(request.args.get("location", "")), 
                             notifications=Database.get_notifications(), user=session.get('user'),
                             error="You cannot join your own event")

    if Database.join_event(event_id, session["user"]["email"]):
        return render_template("success.html")

    user_location = request.args.get("location", "")
    events = Database.get_events_by_location(user_location)
    notifications = Database.get_notifications()
    return render_template("events.html", events=events, notifications=notifications, 
                         user=session.get('user'), error="Could not join event - You have already joined or the event is full")

def has_joined_event(event_id, user_email):
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM event_participants 
                WHERE event_id = %s AND participant_email = %s
            """, (event_id, user_email))
            return cur.fetchone() is not None
    finally:
        Database.put_conn(conn)

@app.route("/send-verification", methods=["POST"])
def send_verification():
    email = request.form.get("email")
    if not email:
        return jsonify({"success": False, "message": "Email is required"}), 400

    code = generate_verification_code()
    verification_codes[email] = code

    subject = "Save the Waves™ - Email Verification"
    body = f"""
    Hello from Save the Waves™!

    Your verification code is: {code}

    Please enter this code to verify your email address.

    Thank you,
    Save the Waves™ Team
    """

    if send_email(email, subject, body):
        return jsonify({"success": True, "message": "Verification code sent"})
    else:
        return jsonify({"success": False, "message": "Failed to send verification code"}), 500

@app.route("/verify-email", methods=["POST"])
def verify_email():
    email = request.form.get("email")
    code = request.form.get("code")

    if not email or not code:
        return jsonify({"success": False, "message": "Email and code are required"}), 400

    if email in verification_codes and verification_codes[email] == code:
        verification_codes.pop(email, None)
        return jsonify({"success": True, "message": "Email verified successfully"})
    else:
        return jsonify({"success": False, "message": "Invalid verification code"}), 400

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "GET":
        return render_template("forgot_password.html")

    email = request.form.get("email")
    if not email:
        return render_template("forgot_password.html", error="Email is required")
    account = Database.find_account_by_email(email)
    if not account:
        return render_template("forgot_password.html", error="No account found with this email")
    temp_password = secrets.token_urlsafe(12)
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            hashed_temp_password = Database.hash_password(temp_password)
            cur.execute("""
                UPDATE accounts 
                SET password = %s
                WHERE email = %s
            """, (hashed_temp_password, email))
            conn.commit()
    finally:
        Database.put_conn(conn)

    subject = "Save the Waves™ - Password Reset"
    body = f"""
    Hello {account.username},

    You requested a password reset for Save the Waves™.

    Your temporary password is: {temp_password}

    Please log in with this temporary password and change it immediately in your settings.

    Thank you,
    Save the Waves™ Team
    """

    if send_email(email, subject, body):
        return render_template("forgot_password.html", success="Temporary password sent to your email")
    else:
        return render_template("forgot_password.html", error="Failed to send email")

@app.route("/signup/api", methods=["POST"])
def signup_api():
    email = request.form.get("email")
    username = request.form.get("username")
    password = request.form.get("password")
    code = request.form.get("verification_code")
    age = request.form.get("age")
    bio = request.form.get("bio", "")

    if not code:
        return render_template("signup.html", error="Please verify your email before signing up", account_type=request.form.get("address") and "aquarium" or "joiner")

    if email not in verification_codes or verification_codes[email] != code:
        return render_template("signup.html", error="Invalid verification code. Please try again.", account_type=request.form.get("address") and "aquarium" or "joiner")
    verification_codes.pop(email, None)

    account_type = "aquarium" if request.form.get("address") else "joiner"
    location = request.form.get("address") if account_type == "aquarium" else ""
    phone = request.form.get("phone") if account_type == "aquarium" else ""

    print(f"Signup attempt - Email: {email}, Username: {username}, Type: {account_type}")
    profile_pic = request.files.get("profile_pic")
    profile_pic_url = ""

    if profile_pic and profile_pic.filename:
        if profile_pic.filename.split('.')[-1].lower() in ALLOWED_EXTENSIONS:
            filename = secure_filename(profile_pic.filename)
            if not os.path.exists(UPLOAD_FOLDER):
                os.makedirs(UPLOAD_FOLDER)
            profile_pic.save(os.path.join(UPLOAD_FOLDER, filename))
            profile_pic_url = f"/uploads/{filename}"
            print(f"Profile picture saved: {profile_pic_url}")
        else:
            print("Invalid file type for profile picture")
            return render_template("signup.html", error="Invalid file type")
    success = Database.create_account(email, username, password, profile_pic_url, account_type, location, bio)
    print(f"Account creation {'successful' if success else 'failed'}")

    if success:
        return redirect("/login")
    else:
        return render_template("signup.html", error="Email or username already exists")

@app.route("/login/api", methods=["POST"])
def login_api():
  email = request.form.get("email")
  password = request.form.get("password")

  account = Database.find_account_by_email(email)
  if account and Database.verify_password(password, account.password):
    session["user"] = {
      "email": account.email,
      "username": account.username,
      "type": account.type,
      "location": account.location,
      "login_method": account.login_method
    }
    return redirect("/")
  else:
    return render_template("login.html", error="Invalid email or password")

@app.route('/donate')
def donate():
    return render_template('donate.html', user=session.get('user'))

@app.route('/event/<event_id>')
def event_detail(event_id):
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, title, description, location, date, 
                       creator_email, max_participants, description_image
                FROM events 
                WHERE id = %s
            """, (event_id,))
            result = cur.fetchone()

            if result:

                cur.execute("""
                    SELECT username, profile_pic_url
                    FROM accounts
                    WHERE email = %s
                """, (result[5],))
                creator_info = cur.fetchone()
                creator_username = creator_info[0] 
                creator_pic_url = creator_info[1] 
            if not result:
                return render_template('error.html', error="Event not found")

            event = Event(
                id=str(result[0]), 
                title=result[1], 
                description=result[2], 
                location=result[3],
                date=result[4], 
                creator_email=result[5], 
                max_participants=result[6], 
                description_image=result[7],
                creator_username=creator_username,
                creator_pic_url=creator_pic_url
            )

            cur.execute("SELECT COUNT(*) FROM event_participants WHERE event_id = %s", (event_id,))
            participant_count = cur.fetchone()[0]

            cur.execute("""
                SELECT message, created_at 
                FROM notifications 
                WHERE creator_email = %s 
                ORDER BY created_at DESC
                LIMIT 5
            """, (event.creator_email,))
            notifications = cur.fetchall()

            spots_left = event.max_participants - participant_count

            return render_template('event_detail.html', 
                                event=event,
                                spots_left=spots_left,
                                user=session.get('user'),
                                has_joined_event=has_joined_event,
                                notifications=notifications)
    finally:
        Database.put_conn(conn)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route('/checkin-verify')
def checkin_verify():
    """Generate or validate a secure check-in token"""
    event_id = request.args.get('event_id')
    user_email = request.args.get('user')
    fetch_token = request.args.get('fetch_token') == 'true'
    token = request.args.get('token')
    
    if not event_id or not user_email:
      return render_template('error.html', error="Missing required parameters")
  

    if fetch_token:
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT token FROM checkin_tokens 
                    WHERE event_id = %s AND participant_email = %s 
                    AND used = FALSE AND (expires_at IS NULL OR expires_at > NOW())
                    ORDER BY created_at DESC LIMIT 1
                """, (event_id, user_email))
                result = cur.fetchone()
                
                if result:
                    token = result[0]
                else:
                    token = Database.generate_checkin_token(event_id, user_email)
        finally:
            Database.put_conn(conn)
            
        if not token:
            return render_template('error.html', error="Could not generate check-in token")
        return redirect(f'/checkin?event_id={event_id}&user={user_email}&token={token}')
    
    if token:
        return redirect(f'/checkin?event_id={event_id}&user={user_email}&token={token}')
    
    return render_template('error.html', error="Invalid check-in request")

@app.route('/checkin')
def checkin_page():
    """Display check-in confirmation page with QR code"""
    event_id = request.args.get('event_id')
    user_email = request.args.get('user')
    token = request.args.get('token')
    
    if not event_id or not user_email or not token:
        return render_template('error.html', error="Missing required parameters")

    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT e.title, e.location, e.date, a.username, e.creator_email
                FROM events e
                JOIN accounts a ON e.creator_email = a.email
                WHERE e.id = %s
            """, (event_id,))
            event_info = cur.fetchone()
            
            if not event_info:
                return render_template("error.html", error="Event not found")
            
            event_title, event_location, event_date, organizer_name, creator_email = event_info
            
            cur.execute("SELECT username FROM accounts WHERE email = %s", (user_email,))
            result = cur.fetchone()
            participant_name = result[0] if result else user_email
            

            checkin_url = f"{request.host_url}process-checkin?event_id={event_id}&user={user_email}&token={token}"
            
            return render_template("check_in_confirmation.html", 
                                  event_id=event_id,
                                  event_title=event_title,
                                  event_location=event_location,
                                  event_date=event_date,
                                  organizer_name=organizer_name,
                                  participant_name=participant_name,
                                  checkin_url=checkin_url,
                                  token=token)
    finally:
        Database.put_conn(conn)

@app.route('/process-checkin')
def process_checkin():
    """Process the check-in with the secure token"""
    event_id = request.args.get('event_id')
    user_email = request.args.get('user')
    token = request.args.get('token')
    
    if not event_id or not user_email or not token:
        return render_template('error.html', error="Missing required parameters")
    

    if "user" not in session:
        return redirect(f"/login?redirect=/process-checkin?event_id={event_id}&user={user_email}&token={token}")
    
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT creator_email FROM events WHERE id = %s
            """, (event_id,))
            result = cur.fetchone()
            
            if not result or result[0] != session["user"]["email"]:
                return render_template("error.html", 
                                     error="Only event organizers can process check-ins")
            

            attendance_id, message = Database.validate_checkin_token(token, event_id, user_email)
            
            if attendance_id:
               
                cur.execute("""
                    SELECT a.username, e.title
                    FROM accounts a, events e
                    WHERE a.email = %s AND e.id = %s
                """, (user_email, event_id))
                
                result = cur.fetchone()
                username, event_title = result if result else (user_email, "this event")
                
                
                cur.execute("""
                    DELETE FROM event_participants 
                    WHERE event_id = %s AND participant_email = %s
                """, (event_id, user_email))
                
                conn.commit()
                
                return render_template("success.html", 
                                     message=f"Successfully checked in {username} for {event_title}!",
                                     event_id=event_id)
            else:
                return render_template("error.html", error=f"Check-in failed: {message}")
    finally:
        Database.put_conn(conn)

@app.route('/bio')
def biho():
    return render_template("biho.html", user=session.get('user'))

@app.route('/calendar')
def calendar():
    
    if "user" not in session:
        return redirect("/login")

    
    user_events = Database.get_user_registered_events(session["user"]["email"])
    
    
    personal_events = Database.get_personal_events(session["user"]["email"])
    
    
    all_events = user_events + personal_events
    
    
    from datetime import datetime
    
    return render_template('calendar.html', events=all_events, user=session["user"], now=datetime.now)

@app.route('/add-personal-event', methods=["POST"])
def add_personal_event():
    if "user" not in session:
        return jsonify({"success": False, "message": "Please log in"}), 401
    
    
    title = request.form.get("title")
    description = request.form.get("description", "")
    location = request.form.get("location", "")
    date = request.form.get("date")
    color = request.form.get("color", "#4CAF50")
    
    if not title or not date:
        return jsonify({"success": False, "message": "Title and date are required"}), 400
    
    
    event_id = Database.create_personal_event(
        title, description, location, date, 
        session["user"]["email"], color
    )
    
    if event_id:
        return jsonify({
            "success": True, 
            "message": "Event added successfully",
            "event": {
                "id": event_id,
                "title": title,
                "description": description,
                "location": location,
                "date": date,
                "color": color,
                "is_personal": True
            }
        })
    
    return jsonify({"success": False, "message": "Failed to add event"}), 500

@app.route('/delete-personal-event/<event_id>', methods=["POST"])
def delete_personal_event(event_id):
    if "user" not in session:
        return jsonify({"success": False, "message": "Please log in"}), 401
    
    success = Database.delete_personal_event(event_id, session["user"]["email"])
    
    if success:
        return jsonify({"success": True, "message": "Event deleted successfully"})
    
    return jsonify({"success": False, "message": "Failed to delete event"}), 404

@app.route('/update-personal-event/<event_id>', methods=["POST"])
def update_personal_event(event_id):
    if "user" not in session:
        return jsonify({"success": False, "message": "Please log in"}), 401
    
   
    title = request.form.get("title")
    description = request.form.get("description", "")
    location = request.form.get("location", "")
    date = request.form.get("date")
    color = request.form.get("color", "#4CAF50")
    
    if not title or not date:
        return jsonify({"success": False, "message": "Title and date are required"}), 400
    
    success = Database.update_personal_event(
        event_id, title, description, location, date, 
        session["user"]["email"], color
    )
    
    if success:
        return jsonify({
            "success": True, 
            "message": "Event updated successfully",
            "event": {
                "id": event_id,
                "title": title,
                "description": description,
                "location": location,
                "date": date,
                "color": color,
                "is_personal": True
            }
        })
    
    return jsonify({"success": False, "message": "Failed to update event"}), 404

@app.route('/settings')
def settings():
    if "user" not in session:
        return redirect("/login")

    
    account = Database.find_account_by_email(session["user"]["email"])
    if not account:
        return render_template("error.html", error="User not found")

    return render_template("settings.html", user=account)

@app.route('/update_profile', methods=["POST"])
def update_profile():
    if "user" not in session:
        return redirect("/login")
    account = Database.find_account_by_email(session["user"]["email"])
    if not account:
        return render_template("error.html", error="User not found")
    username = request.form.get("username")
    location = request.form.get("location", account.location)
    bio = request.form.get("bio", account.bio)
    profile_pic = request.files.get("profile_pic")
    profile_pic_url = account.profile_pic_url
    return redirect("/")
@app.route("/is_logged_in")
def is_logged_in():
  if "user" not in session:
    return jsonify({"success": False, "message": "Not Logged in"})
  else:
    return jsonify({"success": False, "message": "Logged in"})
def scheduled_reminders():
    """Function to be called by a scheduled task to send reminders"""
    with app.app_context():
        result = send_event_reminders()
        print(result)
        return result



@app.route('/change_password', methods=["POST"])
def change_password():
    if "user" not in session:
        return redirect("/login")

    account = Database.find_account_by_email(session["user"]["email"])
    if not account:
        return render_template("error.html", error="User not found")

    current_password = request.form.get("current_password")
    new_password = request.form.get("new_password")
    confirm_password = request.form.get("confirm_password")

    if not Database.verify_password(current_password, account.password):
        return render_template("settings.html", user=account, error="Current password is incorrect")
    if new_password != confirm_password:
        return render_template("settings.html", user=account, error="New passwords do not match")
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            hashed_password = Database.hash_password(new_password)
            cur.execute("""
                UPDATE accounts 
                SET password = %s
                WHERE email = %s
            """, (hashed_password, session["user"]["email"]))
            conn.commit()
            return render_template("settings.html", user=account, success="Password updated successfully")
    finally:
        Database.put_conn(conn)

import urllib.parse

@app.route('/auth/google/login')
def google_login():
    redirect_uri = "https://savethewaves.us/oauth2callback"
    state = "login"
    return redirect(build_google_auth_url(redirect_uri, state))
@app.route('/auth/google/signup')
def google_signup():
    role = request.args.get("role")
    if role not in ["aquariums", "volunteers"]:
        return "Invalid signup role", 400

    redirect_uri = "https://savethewaves.us/oauth2callback"
    state = f"signup:{role}"
    return redirect(build_google_auth_url(redirect_uri, state))
import urllib.parse

def build_google_auth_url(redirect_uri, state):
    base_url = "https://accounts.google.com/o/oauth2/v2/auth"
    params = {
        "client_id": "712312857113-9a2i4p60hjl6e00lb67tvvtiiuc0lhim.apps.googleusercontent.com",
        "redirect_uri": "https://savethewaves.us/oauth2callback",
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "consent"
    }
    return f"{base_url}?{urllib.parse.urlencode(params)}"

import requests

@app.route('/oauth2callback')
def oauth2callback():
    code = request.args.get("code")
    state = request.args.get("state", "login") 
    if not code:
        return "Authorization failed", 400

    token_url = "https://oauth2.googleapis.com/token"
    data = {
        "code": code,
        "client_id": "712312857113-9a2i4p60hjl6e00lb67tvvtiiuc0lhim.apps.googleusercontent.com",
        "client_secret": os.environ["Googlesecretkey"],
        "redirect_uri": "https://savethewaves.us/oauth2callback",
        "grant_type": "authorization_code"
    }
    token_resp = requests.post(token_url, data=data)
    token_data = token_resp.json()

    id_token = token_data.get("id_token")
    access_token = token_data.get("access_token")

    if not access_token:
        return render_template("login.html", error="Google sign-in failed. Please try again.")

    user_info = requests.get(
        "https://www.googleapis.com/oauth2/v2/userinfo",
        headers={"Authorization": f"Bearer {access_token}"}
    ).json()

    try:
        account = Database.find_account_by_email(user_info['email'])

        if state == "login":
            if account:
                session["user"] = {
                    "email": account.email,
                    "username": account.username,
                    "type": account.type,
                    "location": account.location,
                    "login_method": account.login_method
                }
                return redirect("/")
            else:
                return render_template("login.html", error="Account does not exist!")

        elif state.startswith("signup:"):
            role = state.split(":")[1]  
            if account:
                return render_template("login.html", error="Account already exists — please log in.")

            suggested_username = user_info.get("name", "").lower().replace(" ", "")
            
            return render_template("gloginstep2.html",
                                 email=user_info.get("email", ""),
                                 name=user_info.get("name", ""),
                                 picture=user_info.get("picture", ""),
                                 suggested_username=suggested_username,
                                 role=role)

        else:
            return render_template("login.html", error="Invalid authentication flow.")

    except Exception as e:
        print(f"Database error during OAuth callback: {e}")
        return render_template("login.html", error="Database connection error. Please try again.")


@app.route('/complete-google-signup', methods=["POST"])
def complete_google_signup():
    user_email = request.form.get("google_email")
    user_name = request.form.get("google_name")
    user_picture = request.form.get("google_picture")
    role = request.form.get("role")
    is_passkey = request.form.get("is_passkey") == "true"
    username = request.form.get("username")
    account_type = request.form.get("account_type")
    location = request.form.get("location", "")
    bio = request.form.get("bio", "")
    if not all([user_email, username, account_type, role]):
        return render_template("gloginstep2.html",
                             email=user_email,
                             name=user_name,
                             picture=user_picture,
                             suggested_username=username,
                             role=role,
                             is_passkey=is_passkey,
                             error="Please fill in all required fields")
    
    if account_type == "aquarium" and not location:

        if is_passkey and user_email.endswith('@ryecountryday.org'):
            location = "Rye Country Day School"
        else:
            return render_template("gloginstep2.html",
                                 email=user_email,
                                 name=user_name,
                                 picture=user_picture,
                                 suggested_username=username,
                                 role=role,
                                 is_passkey=is_passkey,
                                 error="Organization address is required for aquarium accounts")

    if Database.find_account_by_email(user_email):
        return render_template("login.html", error="Account already exists — please log in.")

    if is_passkey:
        login_method = "passkey"
        placeholder_password = "passkey_placeholder"
        bio = bio or "Authenticated via Passkey"
    else:
        login_method = "google"
        placeholder_password = "google_placeholder"
        bio = bio or "Authenticated via Google"
    
    success = Database.create_account(
        email=user_email,
        username=username,
        password=placeholder_password,
        profile_pic_url=user_picture,
        account_type=account_type,
        location=location,
        bio=bio,
        login_method=login_method
    )
    
    if success:
        session["user"] = {
            "email": user_email,
            "username": username,
            "type": account_type,
            "location": location,
            "login_method": login_method
        }
        return redirect("/")
    else:
        return render_template("gloginstep2.html",
                             email=user_email,
                             name=user_name,
                             picture=user_picture,
                             suggested_username=username,
                             role=role,
                             is_passkey=is_passkey,
                             error="Username already exists or other error occurred")

@app.route('/authenticate/<account_type>')
@app.route('/authenticate/<account_type>/<email>')
def passkey_authenticate(account_type, email=None):
    """Handle Passkey authentication redirects"""
    
    # If no email provided, get it from query parameters
    if not email:
        email = request.args.get('email')
    
    if not email:
        return render_template("error.html", error="No email provided for authentication")
    
    # Validate email format (should be firstname_lastname@ryecountryday.org)
    if not email.endswith('@ryecountryday.org'):
        return render_template("error.html", error="Invalid email domain. Must be @ryecountryday.org")
    
    # Extract username from email (firstname_lastname part)
    username_part = email.split('@')[0]
    
    # Check if user already exists
    account = Database.find_account_by_email(email)
    
    if account_type == 'login':
        # Handle login
        if account:
            session["user"] = {
                "email": account.email,
                "username": account.username,
                "type": account.type,
                "location": account.location,
                "login_method": account.login_method
            }
            return redirect("/")
        else:
            return render_template("login.html", error="Account does not exist. Please sign up first.")
    
    else:
        # Handle signup
        if account:
            return render_template("login.html", error="Account already exists. Please log in instead.")
        
        # Generate display name and suggested username from email
        name_parts = username_part.split('_')
        if len(name_parts) >= 2:
            display_name = ' '.join([part.capitalize() for part in name_parts])
            suggested_username = username_part
        else:
            display_name = username_part.capitalize()
            suggested_username = username_part
        
        # Generate profile picture with initials for later use
        initials = ''.join([part[0].upper() for part in name_parts[:2]] if len(name_parts) >= 2 else [username_part[:2].upper()])
        profile_pic_url = generate_initials_image(initials)
        
        # Determine role based on account type
        role = 'aquariums' if account_type == 'aquarium' else 'volunteers'
        
        # Redirect to Google step 2 page with Passkey user data
        return render_template("gloginstep2.html",
                             email=email,
                             name=display_name,
                             picture=profile_pic_url,
                             suggested_username=suggested_username,
                             role=role,
                             is_passkey=True)

def generate_initials_image(initials):
    """Generate a simple profile picture with initials"""
    from PIL import Image, ImageDraw, ImageFont
    import io
    import base64
    import random
    
    # Create a colored circle with initials
    size = (200, 200)
    
    # Generate a consistent color based on initials
    colors = [
        '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', 
        '#FFEAA7', '#DDA0DD', '#98D8C8', '#AED581'
    ]
    color = colors[hash(initials) % len(colors)]
    
    # Create image
    img = Image.new('RGB', size, color)
    draw = ImageDraw.Draw(img)
    
    # Try to use a decent font, fallback to default if not available
    try:
        # This might not work on all systems, but it's worth trying
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 80)
    except:
        try:
            font = ImageFont.load_default()
        except:
            font = None
    
    # Calculate text position to center it
    if font:
        bbox = draw.textbbox((0, 0), initials, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
    else:
        text_width = len(initials) * 30  # Rough estimate
        text_height = 40
    
    x = (size[0] - text_width) // 2
    y = (size[1] - text_height) // 2
    
    # Draw text
    draw.text((x, y), initials, fill='white', font=font)
    
    # Save to uploads directory
    if not os.path.exists('uploads'):
        os.makedirs('uploads')
    
    filename = f"initials_{initials.lower()}_{hash(initials) % 10000}.png"
    filepath = os.path.join('uploads', filename)
    img.save(filepath)
    
    return f"/uploads/{filename}"

@app.route('/validate-user', methods=["POST"])
def validate_user():
    """API endpoint to check if a user exists in the database"""
    print("==== VALIDATE USER REQUEST ====")
    print(f"Session data: {session}")
    print(f"Request JSON: {request.json}")
    
    # First check if the user is logged in via session
    if "user" in session:
        session_email = session["user"]["email"]
        print(f"Session email found: {session_email}")
        account = Database.find_account_by_email(session_email)
        print(f"Account lookup result for session email: {account is not None}")
        
        if account:
            print(f"User validated from session: {account.email}, {account.username}, type: {account.type}")
            return jsonify({
                "valid": True, 
                "email": session_email,
                "username": account.username,
                "account_type": account.type
            })
    else:
        print("No user in session")
    
    # If not in session or session user not found, check provided email
    if request.json and 'email' in request.json:
        email = request.json.get('email')
        print(f"Checking email from JSON: {email}")
        
        if email:
            account = Database.find_account_by_email(email)
            print(f"Account lookup result for JSON email: {account is not None}")
            
            if account:
                print(f"User validated from JSON: {account.email}, {account.username}, type: {account.type}")
                return jsonify({
                    "valid": True,
                    "email": account.email,
                    "username": account.username,
                    "account_type": account.type
                })
            else:
                print(f"No account found for email: {email}")
                # Let's check the database to see if there are any accounts
                conn = Database.get_conn()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT COUNT(*) FROM accounts")
                        count = cur.fetchone()[0]
                        print(f"Total accounts in database: {count}")
                        
                        # Show first 5 accounts for debugging
                        if count > 0:
                            cur.execute("SELECT email, username, account_type FROM accounts LIMIT 5")
                            accounts = cur.fetchall()
                            print(f"Sample accounts: {accounts}")
                finally:
                    Database.put_conn(conn)
                
                return jsonify({"valid": False, "error": f"No account found for email: {email}"})
    else:
        print("No email in request JSON")
    
    # If we get here, no valid user was found
    print("No valid user found")
    return jsonify({"valid": False, "error": "User not found"})

@app.route('/wallet')
def wallet():
    if "user" not in session:
        return redirect("/login")

    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT e.id, e.title, e.date, e.location
                FROM events e
                JOIN event_participants ep ON e.id = ep.event_id
                WHERE ep.participant_email = %s
            """, (session["user"]["email"],))
            events = [dict(zip(['id', 'title', 'date', 'location'], row)) 
                     for row in cur.fetchall()]
            return render_template("wallet.html", events=events, user=session["user"])
    finally:
        Database.put_conn(conn)

@app.route('/scan')
def scan():
    if "user" not in session or session["user"]["type"] != "aquarium":
        return redirect("/login")
    return render_template("scan.html")

@app.route('/check-in', methods=['POST'])
def check_in():
    if "user" not in session or session["user"]["type"] != "aquarium":
        return jsonify({"message": "Unauthorized", "success": False}), 401

    event_id = request.json.get('eventId')
    if not event_id:
        return jsonify({"message": "Invalid QR code", "success": False}), 400

    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            # Verify event belongs to organizer
            cur.execute("""
                SELECT title FROM events 
                WHERE id = %s AND creator_email = %s
            """, (event_id, session["user"]["email"]))
            event_result = cur.fetchone()
            if not event_result:
                return jsonify({"message": "Not your event", "success": False}), 403
            
            event_title = event_result[0]

            # Find a participant for this event
            cur.execute("""
                SELECT ep.participant_email, a.username 
                FROM event_participants ep
                JOIN accounts a ON ep.participant_email = a.email
                WHERE ep.event_id = %s
                LIMIT 1
            """, (event_id,))
            participant = cur.fetchone()
            
            if not participant:
                return jsonify({"message": "No participants found for this event", "success": False}), 404
            
            participant_email, username = participant
            
            # Check in the participant
            cur.execute("""
                DELETE FROM event_participants 
                WHERE event_id = %s AND participant_email = %s
            """, (event_id, participant_email))
            
            if cur.rowcount > 0:
                return jsonify({
                    "message": f"Check-in successful for {username}!",
                    "success": True,
                    "event": event_title
                })
            
            return jsonify({"message": "Check-in failed", "success": False}), 500
    finally:
        Database.put_conn(conn)

@app.route('/check-in-event/<event_id>/')
def check_in_event(event_id):
    # Check if the user is logged in as an aquarium (organizer)
    if "user" in session and session["user"]["type"] == "aquarium":
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Verify event belongs to organizer
                cur.execute("""
                    SELECT title FROM events 
                    WHERE id = %s AND creator_email = %s
                """, (event_id, session["user"]["email"]))
                event_result = cur.fetchone()
                
                if event_result:
                    # If event belongs to this organizer, perform auto check-in
                    # Find a participant for this event
                    cur.execute("""
                        SELECT ep.participant_email, a.username 
                        FROM event_participants ep
                        JOIN accounts a ON ep.participant_email = a.email
                        WHERE ep.event_id = %s
                        LIMIT 1
                    """, (event_id,))
                    participant = cur.fetchone()
                    
                    if not participant:
                        return render_template("success.html", message="No participants left to check in")
                    
                    participant_email, username = participant
                    
                    # Check in the participant
                    cur.execute("""
                        DELETE FROM event_participants 
                        WHERE event_id = %s AND participant_email = %s
                    """, (event_id, participant_email))
                    
                    if cur.rowcount > 0:
                        conn.commit()
                        return render_template("success.html", 
                                              message=f"Successfully checked in {username}!",
                                              event_id=event_id)
                    else:
                        return render_template("error.html", error="Check-in failed")
                else:
                    # Event doesn't belong to this organizer, redirect to scan page
                    return redirect(f"/scan?event_id={event_id}")
        finally:
            Database.put_conn(conn)
    else:
        # For non-organizers or non-logged in users, show a confirmation page
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Get event details
                cur.execute("""
                    SELECT e.title, e.location, e.date, a.username, e.creator_email,
                           EXTRACT(EPOCH FROM (NOW() - 
                               CASE
                                   WHEN e.date ~ '^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}' 
                                       THEN TO_TIMESTAMP(REPLACE(e.date, 'T', ' '), 'YYYY-MM-DD HH24:MI:SS')
                                   WHEN e.date ~ '^\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}'
                                       THEN TO_TIMESTAMP(e.date, 'YYYY-MM-DD HH24:MI:SS')
                                   ELSE NOW() -- Fallback to current time if format doesn't match
                               END)
                           ) as seconds_passed
                    FROM events e
                    JOIN accounts a ON e.creator_email = a.email
                    WHERE e.id = %s
                """, (event_id,))
                event_info = cur.fetchone()
                
                if not event_info:
                    return render_template("error.html", error="Event not found")
                
                event_title, event_location, event_date, organizer_name, creator_email, seconds_passed = event_info
                
                # Check if event has passed more than an hour ago
                if seconds_passed and seconds_passed > 3600:  # More than 1 hour (3600 seconds)
                    return render_template("error.html", 
                                          error="This event has already completed. Check-in is no longer available.")
                
                # Create a simple check-in confirmation page
                return render_template("check_in_confirmation.html", 
                                      event_id=event_id,
                                      event_title=event_title,
                                      event_location=event_location,
                                      event_date=event_date,
                                      organizer_name=organizer_name)
        finally:
            Database.put_conn(conn)

@app.route('/delete_account', methods=["POST"])
def delete_account():
    if "user" not in session:
        return redirect("/login")

    # Get user details
    account = Database.find_account_by_email(session["user"]["email"])
    if not account:
        return render_template("error.html", error="User not found")

    auth_type = request.form.get("auth_type")
    
    # Verify deletion confirmation based on authentication type
    if auth_type == "oauth":
        # For Google/Passkey users, check confirmation text
        confirmation = request.form.get("confirmation", "").strip().upper()
        if confirmation != "DELETE":
            return render_template("settings.html", user=account, error="Please type 'DELETE' to confirm account deletion")
    else:
        # For regular users, verify password
        password = request.form.get("password")
        if not Database.verify_password(password, account.password):
            return render_template("settings.html", user=account, error="Incorrect password, account not deleted")

    # Delete the account and related data
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            # First delete related data
            if account.type == "aquarium":
                # Delete all events created by this user
                cur.execute("SELECT id FROM events WHERE creator_email = %s", (account.email,))
                event_ids = cur.fetchall()
                for event_id in event_ids:
                    cur.execute("DELETE FROM event_participants WHERE event_id = %s", (event_id[0],))
                    cur.execute("DELETE FROM creator_notifications WHERE event_id = %s", (event_id[0],))
                    cur.execute("DELETE FROM checkin_tokens WHERE event_id = %s", (event_id[0],))
                    cur.execute("DELETE FROM attendance_records WHERE event_id = %s", (event_id[0],))

                cur.execute("DELETE FROM events WHERE creator_email = %s", (account.email,))
                cur.execute("DELETE FROM creator_notifications WHERE creator_email = %s", (account.email,))
            else:
                # Delete user participation in events
                cur.execute("DELETE FROM event_participants WHERE participant_email = %s", (account.email,))
                # Delete check-in tokens and attendance records for this user
                cur.execute("DELETE FROM checkin_tokens WHERE participant_email = %s", (account.email,))
                cur.execute("DELETE FROM attendance_records WHERE participant_email = %s", (account.email,))

            # Delete personal events
            cur.execute("DELETE FROM personal_events WHERE user_email = %s", (account.email,))

            # Delete reviews
            cur.execute("DELETE FROM reviews WHERE reviewer_email = %s", (account.email,))
            cur.execute("DELETE FROM reviews WHERE organizer_email = %s", (account.email,))

            # Delete notifications
            cur.execute("DELETE FROM notifications WHERE creator_email = %s", (account.email,))

            # Finally delete the account
            cur.execute("DELETE FROM accounts WHERE email = %s", (account.email,))
            conn.commit()

            # Clear session
            session.clear()
            return redirect("/")
    except Exception as e:
        conn.rollback()
        return render_template("settings.html", user=account, error=f"Error deleting account: {str(e)}")
    finally:
        Database.put_conn(conn)

@app.route('/map')
def conservation_map():
    """Display interactive map of marine conservation centers"""
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            # Get all aquarium accounts with their stats
            cur.execute("""
                SELECT a.email, a.username, a.location, a.bio, a.profile_pic_url,
                       COUNT(DISTINCT e.id) as event_count,
                       COUNT(DISTINCT ep.participant_email) as volunteer_count
                FROM accounts a
                LEFT JOIN events e ON a.email = e.creator_email
                LEFT JOIN event_participants ep ON e.id = ep.event_id
                WHERE a.account_type = 'aquarium'
                GROUP BY a.email, a.username, a.location, a.bio, a.profile_pic_url
            """)
            
            centers_data = []
            total_events = 0
            total_volunteers = 0
            
            for row in cur.fetchall():
                email, username, location, bio, profile_pic, event_count, volunteer_count = row
                
                # Geocode the location
                try:
                    geocode_results = geocode_location(location)
                    if geocode_results:
                        lat = float(geocode_results[0]["lat"])
                        lng = float(geocode_results[0]["lon"])
                        
                        centers_data.append({
                            'email': email,
                            'username': username,
                            'location': location,
                            'bio': bio or 'Marine conservation center dedicated to protecting our oceans.',
                            'profile_pic_url': profile_pic or '/static/logo.png',
                            'lat': lat,
                            'lng': lng,
                            'event_count': event_count or 0,
                            'volunteer_count': volunteer_count or 0,
                            'join_date': '2024-01-15'  # Placeholder date
                        })
                        
                        total_events += event_count or 0
                        total_volunteers += volunteer_count or 0
                except Exception as e:
                    print(f"Failed to geocode location {location}: {e}")
                    continue
                    
            return render_template('map.html', 
                                 centers=centers_data,
                                 total_events=total_events,
                                 total_volunteers=total_volunteers,
                                 user=session.get('user'))
    finally:
        Database.put_conn(conn)

@app.route('/organizer/<email>')
def organizer_profile(email):
    organizer = Database.find_account_by_email(email)
    if not organizer or organizer.type != "aquarium":
        return render_template('error.html', error="Organizer not found")

    reviews = Database.get_organizer_reviews(email)
    return render_template('organizer_profile.html', 
                         organizer=organizer,
                         reviews=reviews,
                         user=session.get('user'))

@app.route('/submit-review/<organizer_email>', methods=['POST'])
def submit_review(organizer_email):
    if "user" not in session:
        return redirect("/login")

    rating = int(request.form.get('rating'))
    comment = request.form.get('comment')

    if Database.add_review(organizer_email, session['user']['email'], rating, comment):
        return redirect(f'/organizer/{organizer_email}')
    return render_template('error.html', error="Could not submit review")


@app.route('/sitemap.xml')
def sitemap():
    """Generate sitemap.xml for SEO"""
    base_url = "https://savethewaves.us"
    
    pages = []
    
    static_pages = [
        ('/', '1.0', 'daily'),
        ('/events', '0.9', 'daily'),
        ('/login', '0.5', 'monthly'),
        ('/signup', '0.5', 'monthly'),
        ('/donate', '0.7', 'monthly'),
        ('/bio', '0.6', 'monthly'),
        ('/map', '0.7', 'weekly'),
    ]
    
    for page, priority, changefreq in static_pages:
        pages.append({
            'loc': base_url + page,
            'priority': priority,
            'changefreq': changefreq
        })
    
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, date FROM events ORDER BY date DESC LIMIT 100")
            events = cur.fetchall()
            for event in events:
                pages.append({
                    'loc': f"{base_url}/event/{event[0]}",
                    'priority': '0.8',
                    'changefreq': 'weekly'
                })
            
            cur.execute("SELECT email FROM accounts WHERE account_type = 'aquarium' LIMIT 50")
            organizers = cur.fetchall()
            for org in organizers:
                pages.append({
                    'loc': f"{base_url}/organizer/{org[0]}",
                    'priority': '0.6',
                    'changefreq': 'weekly'
                })
    finally:
        Database.put_conn(conn)
    
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    
    for page in pages:
        xml += '  <url>\n'
        xml += f'    <loc>{page["loc"]}</loc>\n'
        xml += f'    <priority>{page["priority"]}</priority>\n'
        xml += f'    <changefreq>{page["changefreq"]}</changefreq>\n'
        xml += '  </url>\n'
    
    xml += '</urlset>'
    
    response = make_response(xml)
    response.headers['Content-Type'] = 'application/xml'
    return response

@app.route('/robots.txt')
def robots():
    """Generate robots.txt for SEO"""
    base_url = "https://savethewaves.us"
    
    content = f"""User-agent: *
Allow: /
Allow: /events
Allow: /event/
Allow: /organizer/
Allow: /donate
Allow: /bio
Allow: /map

Disallow: /login
Disallow: /signup
Disallow: /logout
Disallow: /settings
Disallow: /wallet
Disallow: /org-dashboard
Disallow: /api/
Disallow: /uploads/

Sitemap: {base_url}/sitemap.xml
"""
    
    response = make_response(content)
    response.headers['Content-Type'] = 'text/plain'
    return response

@app.route('/api/chat', methods=['POST'])
def chat_api():
    """AI Assistant chatbot endpoint with event creation for organizations"""
    data = request.get_json()
    user_message = data.get('message', '')
    
    if not user_message:
        return jsonify({'error': 'No message provided'}), 400
    
    # Check if user is logged in and is an organization
    user = session.get('user')
    is_organization = user and user.get('type') == 'aquarium'
    
    # Build context-aware system prompt
    user_context = ""
    if user:
        user_context = f"\n\nCurrent user: {user.get('username')} (logged in as {'organization' if is_organization else 'volunteer'})"
        if is_organization:
            user_context += "\nThis user can create events. If they want to create an event, collect the details and return a JSON object with action='create_event' and the event details."
    
    system_prompt = f"""You are Wave Assistant, a friendly and helpful AI assistant for Save The Waves, a marine conservation organization that connects volunteers with ocean protection events.

About Save The Waves:
- Save the Waves is a volunteer-based platform for helping aquariums and marine research centers
- Our goal is to help out understaffed marine centers by giving citizens the opportunity to volunteer with tasks that aquariums may not have enough staff to do
- We organize volunteer events including beach cleanups, aquarium tank cleaning, feeding programs, pump repairs, field work, cafe work, and social media outreach
- Our mission is to protect marine life and ocean ecosystems through community engagement
- Volunteers can sign up for events near their location and earn rewards for participating
{user_context}

EVENT CREATION (Organizations only):
If an organization user wants to create an event, help them by asking for these details:
- Event title/name
- Description
- Date and time
- Location/address
- Max participants
- Duration (in hours)
- Skill level (Beginner, Intermediate, Advanced, All Levels)
- Event type (Beach Cleanup, Pump Repair, Field Work, Tank Cleaning, Feeding, Cafe Work, Social Media Outreach, Other)

Once you have all the required details, respond with ONLY a JSON object in this exact format:
{{"action": "create_event", "title": "...", "description": "...", "date": "YYYY-MM-DD HH:MM", "location": "...", "max_participants": number, "time_length": number, "skill_level": "...", "event_type": "..."}}

How to use the app:
- Browse Events: Visit /events to see all volunteer opportunities
- Join an Event: Click "Join Event" on any event card (requires login)
- Create Account: Go to /signup to register as a volunteer or organization
- For Organizations: You can create events through this chat or at /create-event
- View Your Dashboard: After logging in, see your upcoming events
- Check In: Use the /checkin page with your QR code
- Donate: Support us at /donate
- View Map: See events on a map at /map

Be helpful, concise, and enthusiastic about marine conservation. Keep responses brief and friendly."""

    try:
        response = ai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            max_tokens=500
        )
        
        assistant_message = response.choices[0].message.content
        
        # Check if the response is an event creation request
        if is_organization and assistant_message.strip().startswith('{') and '"action": "create_event"' in assistant_message:
            try:
                import json
                event_data = json.loads(assistant_message)
                if event_data.get('action') == 'create_event':
                    # Validate required fields
                    required_fields = ['title', 'description', 'date', 'location']
                    missing = [f for f in required_fields if not event_data.get(f)]
                    if missing:
                        return jsonify({
                            'response': f"I need a few more details to create your event. Please provide: {', '.join(missing)}."
                        })
                    
                    # Create the event using Database class
                    from datetime import datetime
                    event_date = datetime.strptime(event_data['date'], '%Y-%m-%d %H:%M')
                    
                    event_id = Database.create_event(
                        title=event_data['title'],
                        description=event_data['description'],
                        location=event_data['location'],
                        date=event_date,
                        creator_email=user['email'],
                        max_participants=event_data.get('max_participants', 20),
                        description_image="",
                        time_length=str(event_data.get('time_length', 2)),
                        skill_level=event_data.get('skill_level', 'All Levels'),
                        event_type=event_data.get('event_type', 'Other')
                    )
                    
                    return jsonify({
                        'response': f"Great news! I've created your event **\"{event_data['title']}\"** scheduled for {event_data['date']}. You can view and manage it from your dashboard or the /events page.",
                        'event_created': True,
                        'event_id': event_id
                    })
            except json.JSONDecodeError:
                return jsonify({
                    'response': "I had trouble processing that. Could you please provide the event details again?"
                })
            except (KeyError, ValueError) as e:
                return jsonify({
                    'response': f"I couldn't create the event due to a formatting issue. Please try again with valid details."
                })
        
        return jsonify({'response': assistant_message})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(500)
@app.errorhandler(501)
@app.errorhandler(502)
@app.errorhandler(503)
@app.errorhandler(504)
@app.errorhandler(505)
def error(error):
  return render_template('error.html', error=error, user=session.get('user'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)