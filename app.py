from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify # <-- jsonify imported
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql
import certifi
import requests
from functools import wraps
import os
import uuid
import smtplib
import ssl
import re
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from html import escape
from email.mime.text import MIMEText 
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from datetime import date, datetime

load_dotenv()

# --------------------- APP CONFIG ---------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

if not app.config['SECRET_KEY']:
    raise RuntimeError("SECRET_KEY must be configured in .env")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
)

csrf = CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, storage_uri=os.getenv('RATELIMIT_STORAGE_URI', 'memory://'))
app.config['MAX_CONTENT_LENGTH'] = 64 * 1024

@app.errorhandler(CSRFError)
def csrf_error(error):
    if request.is_json:
        return jsonify(success=False, message='Session expired or invalid request. Reload the page.'), 400
    return 'Invalid or expired form. Reload the page and try again.', 400

def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return False
    try:
        return date.fromisoformat(value) >= date.today()
    except ValueError:
        return False

# --------------------- EMAIL CONFIG ---------------------
EMAIL_USER = os.getenv("EMAIL_USER", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
EMAIL_SERVER = os.getenv("EMAIL_SERVER", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))

EMAIL_ENABLED = os.getenv("EMAIL_ENABLED", "true").lower() == "true"
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "smtp").lower()
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL", "")
BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "HealthBlock AppointAI")
EMAIL_TEST_RECIPIENT = os.getenv("EMAIL_TEST_RECIPIENT", "")


def deliver_email(recipient, subject, html_content):
    if not EMAIL_ENABLED:
        return False
    if EMAIL_PROVIDER == "brevo":
        # Restrict demo delivery to an explicitly configured test inbox.
        if not EMAIL_TEST_RECIPIENT or recipient.casefold() != EMAIL_TEST_RECIPIENT.casefold():
            return False
        if not BREVO_API_KEY or not BREVO_SENDER_EMAIL:
            return False
        response = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": BREVO_API_KEY, "accept": "application/json"},
            json={"sender": {"name": BREVO_SENDER_NAME, "email": BREVO_SENDER_EMAIL},
                  "to": [{"email": recipient}], "subject": subject,
                  "htmlContent": html_content}, timeout=15)
        if response.status_code not in (200, 201, 202):
            app.logger.warning("Brevo request failed: HTTP %s", response.status_code)
            return False
        return True
    if EMAIL_PROVIDER != "smtp" or not EMAIL_USER or not EMAIL_PASSWORD:
        return False
    msg = MIMEMultipart('alternative')
    msg['Subject'], msg['From'], msg['To'] = subject, EMAIL_USER, recipient
    msg.attach(MIMEText(html_content, 'html', 'utf-8'))
    with smtplib.SMTP(EMAIL_SERVER, EMAIL_PORT, timeout=20) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(EMAIL_USER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_USER, recipient, msg.as_string())
    return True


# --------------------- VACCINATION DATA ---------------------
# Placeholder for ALL available vaccines (in a real app, this data would come from the DB)
ALL_VACCINES = ["Polio Vaccine", "MMR Vaccine", "Flu Vaccine", "COVID-19 Booster", "Tetanus (TT)", "Flu Shot (Pregnancy)"]


# --------------------- MYSQL CONFIG ---------------------
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DB = os.getenv("MYSQL_DB", "healthcare")
MYSQL_SSL = os.getenv("MYSQL_SSL", "false").lower() == "true"

# --------------------- DB CONNECTION ---------------------
def get_db_connection():
    try:
        config = {
            "host": MYSQL_HOST,
            "port": MYSQL_PORT,
            "user": MYSQL_USER,
            "password": MYSQL_PASSWORD,
            "database": MYSQL_DB,
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
            "connect_timeout": 10
        }

        if MYSQL_SSL:
            config.update({
                "ssl_ca": certifi.where(),
                "ssl_verify_cert": True,
                "ssl_verify_identity": True
            })

        return pymysql.connect(**config)

    except Exception as e:
        print(f"DB connection failed: {e}")
        return None

# --------------------- DATA FETCHING HELPERS ---------------------

def get_user_data(user_id):
    conn = get_db_connection()
    if not conn: return None
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT name, email FROM users WHERE id = %s", (user_id,))
            return cursor.fetchone()
    finally:
        conn.close()

def get_phc_locations():
    # Hardcoded locations for the form dropdown (id and name)
    return [
        {'id': '1', 'name': 'Gudivada PHC'},
        {'id': '2', 'name': 'Gudlavalleru PHC'},
        {'id': '3', 'name': 'Vuyyuru PHC'},
        {'id': '4', 'name': 'Kaikalur PHC'},
        {'id': '5', 'name': 'Pamarru PHC'},
    ]

def get_doctors():
    conn = get_db_connection()
    if not conn: return []
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM doctors")
        doctors = cursor.fetchall()
    conn.close()
    return doctors


def get_doctor_data(doctor_id):
    conn = get_db_connection()
    if not conn: return None
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT name, specialty FROM doctors WHERE id = %s", (doctor_id,))
            return cursor.fetchone()
    finally:
        conn.close()

# Hardcoded PHC locations (for fetching address/mobile for the email)
def get_phc_location_by_id(phc_id):
    locations = {
        '1': {'name': 'Gudivada PHC', 'address': 'Demo location only', 'mobile': 'Not provided'},
        '2': {'name': 'Gudlavalleru PHC', 'address': 'Demo location only', 'mobile': 'Not provided'},
        '3': {'name': 'Vuyyuru PHC', 'address': 'Demo location only', 'mobile': 'Not provided'},
        '4': {'name': 'Kaikalur PHC', 'address': 'Demo location only', 'mobile': 'Not provided'},
        '5': {'name': 'Pamarru PHC', 'address': 'Demo location only', 'mobile': 'Not provided'},
    }
    return locations.get(str(phc_id))

def get_appointments(user_id):
    conn = get_db_connection()
    if not conn: return []
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT a.*, d.name AS doctor_name, d.specialty AS doctor_specialty
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.user_id = %s
            ORDER BY a.date
        """, (user_id,))
        data = cursor.fetchall()
    conn.close()
    return data

def get_reminders(user_id):
    conn = get_db_connection()
    if not conn: return []
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM vaccination_reminders WHERE user_id = %s ORDER BY reminder_date", (user_id,))
        data = cursor.fetchall()
    conn.close()
    return data

def get_tips():
    conn = get_db_connection()
    if not conn: return []
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM health_tips")
        tips = cursor.fetchall()
    conn.close()
    return tips


# --------------------- EMAIL FUNCTIONS ---------------------
def send_confirmation_email(user_email, user_name, appointment_data):
    try:
        if not EMAIL_ENABLED:
            return False
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px;">
                <h2 style="color: #2ecc71;">Demo Appointment Saved!</h2>
                <p>Dear {escape(str(user_name))},</p>
                <p>Your simulated appointment has been saved. This is an academic demo, not a real medical booking.</p>
                
                <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                    <tr><td style="padding: 8px; border: 1px solid #ddd; font-weight: bold; width: 30%;">Token Number:</td><td style="padding: 8px; border: 1px solid #ddd; color: #2ecc71; font-weight: bold;">{escape(str(appointment_data['token_number']))}</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">Date:</td><td style="padding: 8px; border: 1px solid #ddd;">{escape(str(appointment_data['date']))}</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">PHC Location:</td><td style="padding: 8px; border: 1px solid #ddd;">{escape(str(appointment_data['phc_name']))}</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">PHC Address:</td><td style="padding: 8px; border: 1px solid #ddd;">{escape(str(appointment_data['phc_address']))}</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">PHC Phone:</td><td style="padding: 8px; border: 1px solid #ddd;">{escape(str(appointment_data['phc_mobile']))}</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">Doctor:</td><td style="padding: 8px; border: 1px solid #ddd;">{escape(str(appointment_data['doctor_name']))} ({escape(str(appointment_data['doctor_specialty']))})</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">Appointment Type:</td><td style="padding: 8px; border: 1px solid #ddd;">{'EMERGENCY - Priority' if appointment_data.get('is_emergency') else 'Regular'}</td></tr>
                </table>
                
                <p style="margin-top: 20px;">Do not travel to a clinic based on this demo token.</p>
                <p>Thank you,<br><strong>HealthBlock Team 💚</strong></p>
            </div>
        </body>
        </html>
        """
        return deliver_email(user_email, f"Demo appointment: Token {appointment_data['token_number']}", html_content)

    except Exception as e:
        app.logger.warning("Email delivery failed: %s", type(e).__name__)
        return False


def send_vaccination_confirmation(recipient_email, recipient_name, vaccine_name, reminder_date):
    """Sends a confirmation email for a set or updated vaccination reminder."""
    try:
        if not EMAIL_ENABLED:
            return False
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px;">
                <h2 style="color: #3498db;">Demo Vaccination Reminder Saved!</h2>
                <p>Dear {escape(str(recipient_name))},</p>
                <p>Your demo reminder has been saved. Scheduled email delivery is not enabled. Do not rely on this demo for medical reminders.</p>
                
                <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                    <tr><td style="padding: 8px; border: 1px solid #ddd; font-weight: bold; width: 40%;">Vaccine:</td><td style="padding: 8px; border: 1px solid #ddd; color: #3498db; font-weight: bold;">{escape(str(vaccine_name))}</td></tr>
                    <tr><td style="padding: 8px; border: 1px solid #ddd;">Reminder Date:</td><td style="padding: 8px; border: 1px solid #ddd;">{escape(str(reminder_date))}</td></tr>
                </table>
                
                <p style="margin-top: 20px;">Please consult your physician for any specific medical advice regarding your immunization schedule.</p>
                <p>Thank you,<br><strong>HealthBlock Team 💉</strong></p>
            </div>
        </body>
        </html>
        """
        
        return deliver_email(recipient_email, f"Demo vaccination reminder saved: {vaccine_name}", html_content)

    except Exception as e:
        app.logger.warning("Email delivery failed: %s", type(e).__name__)
        return False


# --------------------- TEMPLATE USER CONTEXT & AUTH FUNCTIONS ---------------------

@app.context_processor
def inject_user():
    # Helper to retrieve user's name for 'Logout (User Name)' in base.html
    user_data = {'is_authenticated': 'user_id' in session, 'name': session.get('name', 'Guest')}
    if 'user_id' in session:
        conn = get_db_connection()
        if conn:
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT name FROM users WHERE id = %s", (session['user_id'],))
                    user_record = cursor.fetchone()
                    if user_record:
                        user_data['name'] = user_record['name']
            finally:
                conn.close()
    return dict(current_user=user_data)


def check_user_credentials(email, password):
    conn = get_db_connection()

    if not conn:
        return False, None

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            record = cursor.fetchone()

            if record and check_password_hash(record['password'], password):
                record.pop('password', None)
                return True, record

            return False, None

    except Exception as e:
        print(f"Error verifying credentials: {e}")
        return False, None

    finally:
        conn.close()


def register_new_user(name, email, password):
    conn = get_db_connection()

    if not conn:
        return False

    try:
        hashed_password = generate_password_hash(password)

        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, hashed_password)
            )

        conn.commit()
        return True

    except pymysql.err.IntegrityError:
        conn.rollback()
        return False

    finally:
        conn.close()

# --------------------- LOGIN REQUIRED DECORATOR ---------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for('auth')) 
        return f(*args, **kwargs)
    return decorated_function


# --------------------- SEED DATABASE ---------------------
def seed_data():
    conn = get_db_connection()
    if not conn:
        print("Database connection failed during seeding.")
        return
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS count FROM doctors")
            count = cursor.fetchone()['count']
            if count == 0:
                sample_doctors = [
                    ("PHC Staff", "General Checkup", "BSc Nursing/MBBS", "5+ yrs", "General physician for basic screening and prescriptions.", "d0.jpg"),
                    ("Ananya Sharma", "Pediatrician", "MBBS, MD", "10 yrs", "Child growth, nutrition & immunizations expert.", "d1.jpg"),
                    ("Ramesh Kumar", "Geriatrician", "MBBS, MD", "15 yrs", "Care for seniors, chronic diseases & mobility.", "d2.jpg"),
                    ("Sneha Patel", "General Physician", "MBBS, MD", "12 yrs", "Routine checkups, diabetes, hypertension & preventive care.", "d3.jpg"),
                    ("Pooja Verma", "Obstetrician & Gynecologist", "MBBS, MS", "14 yrs", "Pregnancy care, prenatal checkups & maternity health.", "d4.jpg")
                ]
                cursor.executemany("""
                    INSERT INTO doctors (name, specialty, qualifications, experience, description, image_filename)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, sample_doctors)
                conn.commit()
    except Exception as e:
        print(f"Error during seeding: {e}")
    finally:
        conn.close()


# --------------------- ROUTES ---------------------
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/auth', methods=['GET', 'POST'])
@limiter.limit('10 per minute', methods=['POST'])
def auth():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        action = request.form.get('action')
        if not email or len(email) > 190 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) or not password or len(password) > 128:
            flash('Enter a valid email and password.', 'danger')
            return redirect(url_for('auth'))
        if action == 'login':
            valid, user = check_user_credentials(email, password)
            if valid:
                session.clear()
                session['user_id'] = user['id']
                session['name'] = user['name']
                flash('Logged in successfully!', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid email or password.', 'danger')
        elif action == 'signup':
            name = request.form.get('name')
            if not name or not name.strip() or len(name) > 100 or len(password) < 8:
                flash('Enter a name and a password of at least 8 characters.', 'danger')
                return redirect(url_for('auth'))
            if register_new_user(name.strip(), email, password):
                flash('Account created successfully! Please log in.', 'success')
            else:
                flash('User already exists.', 'warning')
        return redirect(url_for('auth'))
    return render_template('auth.html')

@app.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/appointment', methods=['GET', 'POST'])
@login_required
def appointment():
    doctors = get_doctors()
    # Call the fixed function to get PHC list for the form
    phc_locations = get_phc_locations() 

    if request.method == 'POST':
        user_id = session['user_id']
        doctor_id = request.form.get('doctor_id')
        date = request.form.get('date')
        phc_id = request.form.get('phc_id') 
        
        if not all([doctor_id, date, phc_id]):
            flash("⚠ All fields (PHC, Doctor, and Date) are required!", 'danger') 
            return redirect(url_for('appointment'))
        
        if not valid_date(date) or phc_id not in {p['id'] for p in phc_locations} or doctor_id not in {str(d['id']) for d in doctors}:
            flash('Choose a valid doctor, PHC and current or future date.', 'danger')
            return redirect(url_for('appointment'))
        is_emergency = request.form.get('is_emergency') == 'on'
        
        conn = get_db_connection()
        if not conn:
            flash("Database connection failed. Please check your MySQL credentials.", "danger")
            return redirect(url_for('appointment'))
            
        try:
            # --- TRANSACTION START ---
            with conn.cursor() as cursor:
                # Emergency appointments use a separate daily priority token series.
                if is_emergency:
                    cursor.execute("SELECT COUNT(*) AS total FROM appointments WHERE date=%s AND phc_id=%s AND is_emergency=1", (date, phc_id))
                    token_number = f"EMG-{date.replace('-', '')}-{cursor.fetchone()['total'] + 1:03d}"
                else:
                    cursor.execute("SELECT COUNT(*) AS total FROM appointments WHERE date=%s AND phc_id=%s AND (is_emergency=0 OR is_emergency IS NULL)", (date, phc_id))
                    token_number = f"PHC-{date.replace('-', '')}-{cursor.fetchone()['total'] + 1:03d}"
                cursor.execute(
                    "INSERT INTO appointments (user_id, doctor_id, date, phc_id, token_number, is_emergency) VALUES (%s, %s, %s, %s, %s, %s)",
                    (user_id, doctor_id, date, phc_id, token_number, 1 if is_emergency else 0)
                )
            conn.commit()
            
            if not EMAIL_ENABLED or (EMAIL_PROVIDER == "brevo" and not EMAIL_TEST_RECIPIENT):
                flash(f"Demo appointment saved. Token {token_number}. Email notifications are disabled.", "success")
                return redirect(url_for("dashboard"))

            # 2. Fetch data required for the email
            user = get_user_data(user_id)
            doctor = get_doctor_data(doctor_id)
            phc_data = get_phc_location_by_id(phc_id)

            if user and doctor and phc_data:
                appointment_details = {
                    'token_number': token_number,
                    'date': date,
                    'phc_name': phc_data['name'],
                    'phc_address': phc_data['address'],
                    'phc_mobile': phc_data['mobile'],
                    'doctor_name': doctor['name'],
                    'doctor_specialty': doctor['specialty'],
                    'is_emergency': is_emergency
                }
                
                # 3. Send the Email
                if send_confirmation_email(user['email'], user['name'], appointment_details):
                    flash(f'Appointment booked! {"EMERGENCY" if is_emergency else "Regular"} token {token_number}. Confirmation sent to {user["email"]}.', 'success')
                else:
                    flash(f'Appointment booked (token {token_number}), but no confirmation email was sent.', 'warning')
            else:
                flash(f'✅ Appointment booked (Token **{token_number}**), but email data missing. Check DB integrity.', 'warning')


            return redirect(url_for('dashboard'))
            
        except pymysql.err.IntegrityError as e:
            print(f"Appointment Booking Integrity Error: {e}")
            flash("Error booking appointment: Duplicate entry or invalid selection. Try again.", "danger")
            return redirect(url_for('appointment'))
            
        except Exception as e:
            print(f"Appointment Booking General Error: {e}")
            flash(f"Error booking appointment. Check the server logs for details.", "danger")
            return redirect(url_for('appointment'))
            
        finally:
            conn.close()
            
    return render_template('appointment.html', doctors=doctors, phc_locations=phc_locations)

@app.route('/dashboard')
@login_required
def dashboard():
    appointments = get_appointments(session['user_id'])
    reminders = get_reminders(session['user_id'])
    
    # Calculate vaccination progress
    reminders_set = [r['vaccine_name'] for r in reminders] # Get names of set reminders
    completed_count = len(reminders_set)
    total_count = len(ALL_VACCINES)
    
    return render_template('dashboard.html', 
                            appointments=appointments, 
                            reminders=reminders,
                            completed_count=completed_count, 
                            total_count=total_count)

@app.route('/tips')
def tips():
    all_tips = get_tips()
    tips_by_category = {}
    for tip in all_tips:
        tips_by_category.setdefault(tip['category'], []).append(tip)
    return render_template('tips.html', tips_by_category=tips_by_category)

# --- MODIFIED VACCINATION ROUTE TO HANDLE JSON API REQUESTS ---
@app.route('/vaccination', methods=['GET', 'POST'])
@login_required
def vaccination():
    user_id = session['user_id']
    
    if request.method == 'POST':
        # 1. Handle JSON request from front-end fetch API
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "success": False,
                "message": "Invalid JSON request."
            }), 400
        vaccine_name = data.get('vaccine_name')
        reminder_date = data.get('reminder_date')
        
        if not all([vaccine_name, reminder_date]):
            return jsonify({"success": False, "message": "Missing vaccine name or date."}), 400
            
        if vaccine_name not in ALL_VACCINES or not valid_date(reminder_date):
            return jsonify(success=False, message='Choose a valid vaccine and current or future date.'), 400
        user = get_user_data(user_id)
        if not user:
             return jsonify({"success": False, "message": "User not found."}), 404

        conn = get_db_connection()
        if not conn:
            return jsonify({"success": False, "message": "Database connection failed."}), 500
            
        try:
            with conn.cursor() as cursor:
                # Check for existing reminder
                cursor.execute(
                    "SELECT id FROM vaccination_reminders WHERE user_id = %s AND vaccine_name = %s",
                    (user_id, vaccine_name)
                )
                existing = cursor.fetchone()
                
                if existing:
                    # Update
                    cursor.execute(
                        "UPDATE vaccination_reminders SET reminder_date = %s, email_reminder_sent = 0 WHERE id = %s",
                        (reminder_date, existing['id'])
                    )
                else:
                    # Insert
                    cursor.execute(
                        "INSERT INTO vaccination_reminders (user_id, vaccine_name, reminder_date) VALUES (%s, %s, %s)",
                        (user_id, vaccine_name, reminder_date)
                    )
                    
                conn.commit()
                
                if not EMAIL_ENABLED or (EMAIL_PROVIDER == "brevo" and not EMAIL_TEST_RECIPIENT):
                    return jsonify(success=True, message="Demo reminder saved. Email notifications are disabled.", email_status="disabled")

                # Send email
                email_sent = send_vaccination_confirmation(user['email'], user['name'], vaccine_name, reminder_date)
                
                if email_sent:
                    return jsonify({"success": True, "message": f"Reminder set for {vaccine_name} and confirmation email sent to {user['email']}."})
                else:
                    return jsonify({"success": True, "message": f"Reminder set for {vaccine_name}, but no email was sent.", "email_status": "failed"})

        except Exception as e:
            print(f"Vaccination POST Error: {e}")
            return jsonify({"success": False, "message": "An error occurred while setting the reminder."}), 500
        
        finally:
            conn.close()
    
    # GET request logic (for rendering the page)
    reminders = get_reminders(user_id)
    reminders_set = [r['vaccine_name'] for r in reminders] 
    
    completed_count = len(reminders_set)
    total_count = len(ALL_VACCINES)
    
    return render_template('vaccination.html', 
                            reminders=reminders,
                            completed_count=completed_count,
                            total_count=total_count)


@app.route('/doctors')
def doctors():
    doctors_list = get_doctors()
    return render_template('doctors.html', doctors=doctors_list)

@app.route('/contact')
def contact():
    return render_template('contact.html')



def ensure_schema_updates():
    """Add columns used by emergency tokens and scheduled vaccination emails."""
    conn = get_db_connection()
    if not conn:
        print("Database unavailable; schema migration skipped.")
        return
    try:
        with conn.cursor() as cursor:
            for column, definition in [
                ("phc_id", "INT NULL"),
                ("token_number", "VARCHAR(40) NULL"),
                ("is_emergency", "TINYINT(1) NOT NULL DEFAULT 0")
            ]:
                cursor.execute("SHOW COLUMNS FROM appointments LIKE %s", (column,))
                if not cursor.fetchone():
                    cursor.execute(f"ALTER TABLE appointments ADD COLUMN {column} {definition}")
            cursor.execute("SHOW COLUMNS FROM vaccination_reminders LIKE 'email_reminder_sent'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE vaccination_reminders ADD COLUMN email_reminder_sent TINYINT(1) NOT NULL DEFAULT 0")
        conn.commit()
    except Exception as exc:
        print(f"Schema update failed: {exc}")
    finally:
        conn.close()

# --------------------- RUN APP ---------------------
if __name__ == '__main__':
    ensure_schema_updates()
    seed_data()
    app.run(debug=False)