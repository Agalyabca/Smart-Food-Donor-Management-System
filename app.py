from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from functools import wraps
import random
import requests


# =========================================================
# FLASK APPLICATION
# =========================================================

app = Flask(__name__)

app.secret_key = "smart_food_donor_secret_key_2026"


# =========================================================
# TEXTBEE CONFIGURATION
# =========================================================

TEXTBEE_API_URL = "https://api.textbee.dev/api/v1/gateway/send-sms"

# Keep your actual credentials in your local file
TEXTBEE_API_KEY = headers = {
    "x-api-key": os.getenv("TEXTBEE_API_KEY")
}
TEXTBEE_DEVICE_ID = url = f"{os.getenv('TEXTBEE_URL')}/{os.getenv('TEXTBEE_DEVICE_ID')}"


# =========================================================
# MYSQL DATABASE CONNECTION
# =========================================================

def get_db_connection():

    return mysql.connector.connect(
        host="localhost",
        user="root",
        password=os.getenv("DB_PASSWORD")
        database="smart_food_donor"
    )


# =========================================================
# FORMAT PHONE NUMBER
# =========================================================

def format_phone(phone):

    if not phone:
        return None

    phone = phone.strip()
    phone = phone.replace(" ", "")
    phone = phone.replace("-", "")

    if phone.isdigit() and len(phone) == 10:
        return "+91" + phone

    if phone.startswith("+91") and len(phone) == 13:
        return phone

    return None


# =========================================================
# SEND OTP SMS
# =========================================================

def send_otp_sms(phone, otp_code):

    formatted_phone = format_phone(phone)

    if not formatted_phone:

        print("INVALID PHONE NUMBER:", phone)

        return False

    message = (
        "Smart Food Donor Management System. "
        "Your OTP is " + otp_code +
        ". Please do not share this OTP with anyone."
    )

    headers = {
        "Content-Type": "application/json",
        "x-api-key": TEXTBEE_API_KEY
    }

    data = {
        "recipients": [
            formatted_phone
        ],
        "message": message,
        "deviceId": TEXTBEE_DEVICE_ID
    }

    try:

        response = requests.post(
            TEXTBEE_API_URL,
            headers=headers,
            json=data,
            timeout=20
        )

        print()
        print("==========================================")
        print("TEXTBEE SMS RESPONSE")
        print("==========================================")
        print("Phone    :", formatted_phone)
        print("Status   :", response.status_code)
        print("Response :", response.text)
        print("==========================================")
        print()

        if response.status_code in [200, 201]:
            return True

        return False

    except requests.exceptions.RequestException as error:

        print()
        print("==========================================")
        print("TEXTBEE CONNECTION ERROR")
        print("==========================================")
        print(error)
        print("==========================================")
        print()

        return False

# =========================================================
# SEND PICKUP PLANNED SMS TO DONOR
# =========================================================

def send_pickup_planned_sms(
    phone,
    food_name,
    quantity,
    ngo_name,
    ngo_id,
    ngo_email,
    pickup_location
):

    formatted_phone = format_phone(phone)

    if not formatted_phone:
        print("INVALID DONOR PHONE NUMBER:", phone)
        return False

    message = (
        "Smart Food Donor Management System. "
        "Pickup Planned: Your donated food is planned for pickup. "
        f"Food: {food_name}. "
        f"Quantity: {quantity}. "
        f"NGO Name: {ngo_name}. "
        f"NGO ID: {ngo_id}. "
        f"NGO Email: {ngo_email}. "
        f"Pickup Location: {pickup_location}. "
        "The food has not yet been confirmed as collected."
    )

    headers = {
        "Content-Type": "application/json",
        "x-api-key": TEXTBEE_API_KEY
    }

    data = {
        "recipients": [formatted_phone],
        "message": message,
        "deviceId": TEXTBEE_DEVICE_ID
    }

    try:
        response = requests.post(
            TEXTBEE_API_URL,
            headers=headers,
            json=data,
            timeout=20
        )

        print("PICKUP PLANNED SMS STATUS:", response.status_code)
        print("PICKUP PLANNED SMS RESPONSE:", response.text)

        return response.status_code in [200, 201]

    except requests.exceptions.RequestException as error:
        print("PICKUP PLANNED SMS ERROR:", error)
        return False



# =========================================================
# OTP REQUIRED
# =========================================================

def otp_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:

            flash("Please login first.")

            return redirect(
                url_for("login")
            )

        if session.get("otp_verified") is not True:

            flash("Please verify OTP first.")

            return redirect(
                url_for("otp")
            )

        return function(*args, **kwargs)

    return wrapper


# =========================================================
# HOME
# =========================================================

@app.route("/")
def index():

    return render_template("index.html")


# =========================================================
# REGISTER PAGE
# =========================================================

@app.route("/register", methods=["GET"])
def register_page():

    return render_template("register.html")


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["POST"])
def register():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "").strip()
    phone = request.form.get("phone", "").strip()
    role = request.form.get("role", "").strip().lower()

    if not name or not email or not password or not phone or not role:

        flash("Please fill all fields.")

        return redirect(
            url_for("register_page")
        )

    if role not in ["donor", "ngo"]:

        flash("Please select Donor or NGO.")

        return redirect(
            url_for("register_page")
        )

    if not phone.isdigit() or len(phone) != 10:

        flash(
            "Please enter a valid 10-digit mobile number."
        )

        return redirect(
            url_for("register_page")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        # -------------------------------------------------
        # CHECK EXISTING EMAIL
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id,
                name,
                email,
                password,
                phone,
                role,
                otp_verified
            FROM users
            WHERE email = %s
            """,
            (email,)
        )

        existing_email = cursor.fetchone()

        if existing_email:

            if str(existing_email["phone"]) == phone:

                user_id = existing_email["id"]

                actual_name = existing_email["name"]
                actual_email = existing_email["email"]
                actual_phone = existing_email["phone"]
                actual_role = existing_email["role"]

            else:

                flash(
                    "Email already registered. Please use another email."
                )

                return redirect(
                    url_for("login")
                )

        else:

            # -------------------------------------------------
            # CHECK EXISTING PHONE
            # -------------------------------------------------

            cursor.execute(
                """
                SELECT
                    id,
                    name,
                    email,
                    password,
                    phone,
                    role,
                    otp_verified
                FROM users
                WHERE phone = %s
                """,
                (phone,)
            )

            existing_phone = cursor.fetchone()

            if existing_phone:

                user_id = existing_phone["id"]

                actual_name = existing_phone["name"]
                actual_email = existing_phone["email"]
                actual_phone = existing_phone["phone"]
                actual_role = existing_phone["role"]

            else:

                # -------------------------------------------------
                # CREATE NEW USER
                # -------------------------------------------------

                cursor.execute(
                    """
                    INSERT INTO users
                    (
                        name,
                        email,
                        password,
                        phone,
                        role,
                        otp_verified
                    )
                    VALUES
                    (
                        %s,
                        %s,
                        %s,
                        %s,
                        %s,
                        %s
                    )
                    """,
                    (
                        name,
                        email,
                        password,
                        phone,
                        role,
                        0
                    )
                )

                user_id = cursor.lastrowid

                actual_name = name
                actual_email = email
                actual_phone = phone
                actual_role = role

        # -------------------------------------------------
        # CREATE NGO PROFILE IF IT DOES NOT EXIST
        # -------------------------------------------------

        if actual_role == "ngo":

            cursor.execute(
                """
                SELECT
                    id
                FROM ngos
                WHERE user_id = %s
                """,
                (user_id,)
            )

            ngo_profile = cursor.fetchone()

            if not ngo_profile:

                cursor.execute(
                    """
                    INSERT INTO ngos
                    (
                        user_id,
                        ngo_name,
                        address,
                        people_in_need,
                        urgency,
                        latitude,
                        longitude
                    )
                    VALUES
                    (
                        %s,
                        %s,
                        %s,
                        %s,
                        %s,
                        %s,
                        %s
                    )
                    """,
                    (
                        user_id,
                        actual_name,
                        "",
                        0,
                        0,
                        0.0,
                        0.0
                    )
                )

        db.commit()

        # -------------------------------------------------
        # GENERATE OTP
        # -------------------------------------------------

        otp_code = str(
            random.randint(100000, 999999)
        )

        cursor.execute(
            """
            UPDATE users
            SET otp_verified = 0
            WHERE id = %s
            """,
            (user_id,)
        )

        db.commit()

        # -------------------------------------------------
        # SAVE SESSION
        # -------------------------------------------------

        session.clear()

        session["user_id"] = user_id
        session["name"] = actual_name
        session["email"] = actual_email
        session["phone"] = actual_phone
        session["role"] = actual_role
        session["otp_code"] = otp_code
        session["otp_verified"] = False

        # -------------------------------------------------
        # SEND OTP
        # -------------------------------------------------

        sms_sent = send_otp_sms(
            actual_phone,
            otp_code
        )

        if not sms_sent:

            print(
                "OTP SMS FAILED FOR:",
                actual_phone
            )

            flash(
                "OTP request processed. Please check your mobile for the OTP."
            )

            return redirect(
                url_for("otp")
            )

        # -------------------------------------------------
        # PRINT OTP FOR TESTING
        # -------------------------------------------------

        print()
        print("==========================================")
        print("REGISTRATION OTP")
        print("==========================================")
        print("Name  :", actual_name)
        print("Email :", actual_email)
        print("Phone :", actual_phone)
        print("Role  :", actual_role)
        print("OTP   :", otp_code)
        print("==========================================")
        print()

        flash(
            "OTP sent successfully to your mobile number."
        )

        return redirect(
            url_for("otp")
        )

    except mysql.connector.Error as error:

        print()
        print("==========================================")
        print("REGISTER DATABASE ERROR")
        print("==========================================")
        print("ERROR       :", error)
        print("ERROR NUMBER:", error.errno)
        print("SQL STATE   :", error.sqlstate)
        print("==========================================")
        print()

        if db:
            db.rollback()

        flash(
            "Registration failed. Please check your database."
        )

        return redirect(
            url_for("register_page")
        )

    except Exception as error:

        print()
        print("==========================================")
        print("REGISTER GENERAL ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("==========================================")
        print()

        if db:
            db.rollback()

        flash(
            "Registration failed. Please try again."
        )

        return redirect(
            url_for("register_page")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# LOGIN PAGE
# =========================================================

@app.route("/login", methods=["GET"])
def login():

    return render_template(
        "login.html"
    )


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["POST"])
def login_user():

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "").strip()

    if not email or not password:

        flash(
            "Please enter email and password."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                name,
                email,
                password,
                phone,
                role,
                otp_verified
            FROM users
            WHERE email = %s
            AND password = %s
            """,
            (
                email,
                password
            )
        )

        user = cursor.fetchone()

        if not user:

            flash(
                "Invalid email or password."
            )

            return redirect(
                url_for("login")
            )

        session.clear()

        session["user_id"] = user["id"]
        session["name"] = user["name"]
        session["email"] = user["email"]
        session["phone"] = user["phone"]
        session["role"] = user["role"]

        print(
            "LOGIN USER ID:",
            session.get("user_id")
        )

        print(
            "LOGIN ROLE:",
            session.get("role")
        )

        # =================================================
        # ADMIN LOGIN - NO OTP
        # =================================================

        if user["role"] == "admin":

            session["otp_verified"] = True

            print()
            print("==========================================")
            print("ADMIN LOGIN")
            print("==========================================")
            print("Email:", user["email"])
            print("Role :", user["role"])
            print("OTP  : NOT REQUIRED")
            print("==========================================")
            print()

            return redirect(
                url_for("admin")
            )

        # =================================================
        # DONOR / NGO OTP LOGIN
        # =================================================

        otp_code = str(
            random.randint(100000, 999999)
        )

        session["otp_code"] = otp_code
        session["otp_verified"] = False

        sms_sent = send_otp_sms(
            user["phone"],
            otp_code
        )

        if not sms_sent:

            flash(
                "OTP request processed. Please check your mobile for the OTP."
            )

            return redirect(
                url_for("otp")
            )

        print()
        print("==========================================")
        print("LOGIN OTP")
        print("==========================================")
        print("Email:", user["email"])
        print("Phone:", user["phone"])
        print("Role :", user["role"])
        print("OTP  :", otp_code)
        print("==========================================")
        print()

        return redirect(
            url_for("otp")
        )

    except mysql.connector.Error as error:

        print()
        print("==========================================")
        print("LOGIN DATABASE ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("ERROR NUMBER:", error.errno)
        print("SQL STATE:", error.sqlstate)
        print("==========================================")
        print()

        flash(
            "Database connection error."
        )

        return redirect(
            url_for("login")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# OTP PAGE
# =========================================================

@app.route("/otp", methods=["GET", "POST"])
def otp():

    if "user_id" not in session:

        flash(
            "Please login first."
        )

        return redirect(
            url_for("login")
        )

    # -----------------------------------------------------
    # ADMIN SHOULD NEVER NEED OTP
    # -----------------------------------------------------

    if session.get("role") == "admin":

        session["otp_verified"] = True

        return redirect(
            url_for("admin")
        )

    if request.method == "POST":

        entered_otp = request.form.get(
            "otp",
            ""
        ).strip()

        correct_otp = session.get(
            "otp_code"
        )

        if entered_otp == correct_otp:

            session["otp_verified"] = True

            session.pop(
                "otp_code",
                None
            )

            db = None
            cursor = None

            try:

                db = get_db_connection()

                cursor = db.cursor()

                cursor.execute(
                    """
                    UPDATE users
                    SET otp_verified = 1
                    WHERE id = %s
                    """,
                    (
                        session["user_id"],
                    )
                )

                db.commit()

            except mysql.connector.Error as error:

                print(
                    "OTP DATABASE ERROR:",
                    error
                )

            finally:

                if cursor:
                    cursor.close()

                if db:
                    db.close()

            flash(
                "OTP verified successfully."
            )

            if session.get("role") == "donor":

                return redirect(
                    url_for("donor_dashboard")
                )

            if session.get("role") == "ngo":

                return redirect(
                    url_for("ngo_dashboard")
                )

            if session.get("role") == "admin":

                return redirect(
                    url_for("admin")
                )

            flash("Invalid user role.")

            return redirect(
                url_for("logout")
            )

        else:

            flash(
                "Invalid OTP. Please try again."
            )

            return redirect(
                url_for("otp")
            )

    return render_template(
        "otp.html",
        email=session.get("email")
    )


# =========================================================
# RESEND OTP
# =========================================================

@app.route("/resend-otp")
def resend_otp():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") == "admin":

        session["otp_verified"] = True

        return redirect(
            url_for("admin")
        )

    phone = session.get("phone")

    if not phone:

        flash(
            "Phone number not found."
        )

        return redirect(
            url_for("login")
        )

    new_otp = str(
        random.randint(100000, 999999)
    )

    session["otp_code"] = new_otp
    session["otp_verified"] = False

    sms_sent = send_otp_sms(
        phone,
        new_otp
    )

    if not sms_sent:

        flash(
            "OTP request processed. Please check your mobile for the OTP."
        )

        return redirect(
            url_for("otp")
        )

    print()
    print("==========================================")
    print("NEW OTP")
    print("==========================================")
    print("Phone:", phone)
    print("OTP  :", new_otp)
    print("==========================================")
    print()

    flash(
        "New OTP sent successfully."
    )

    return redirect(
        url_for("otp")
    )



# =========================================================
# DONOR DASHBOARD
# =========================================================

@app.route("/donor/dashboard")
@otp_required
def donor_dashboard():

    if session.get("role") != "donor":
        flash("Donor access only.")
        return redirect(url_for("login"))

    db = None
    cursor = None
    notifications = []

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, message, is_read, created_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            """,
            (session["user_id"],)
        )

        notifications = cursor.fetchall()

    except mysql.connector.Error as error:
        print("DONOR NOTIFICATION ERROR:", error)
        flash("Could not load notifications.")

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()

    return render_template(
        "donor_dashboard.html",
        name=session.get("name"),
        email=session.get("email"),
        notifications=notifications
    )

# =========================================================
# DONOR - DONATE FOOD
# =========================================================

@app.route("/donor/donate-food", methods=["GET", "POST"])
@otp_required
def donate_food():

    if session.get("role") != "donor":
        flash("Donor access only.")
        return redirect(url_for("login"))

    if request.method == "POST":

        food_name = request.form.get("food_name", "").strip()
        food_type = request.form.get("food_type", "").strip()
        quantity = request.form.get("quantity", "").strip()
        prepared_time = request.form.get("prepared_time") or None
        expiry_time = request.form.get("expiry_time") or None
        location = request.form.get("location", "").strip()

        if not food_name or not quantity or not location:
            flash("Please fill in all required fields.")
            return redirect(url_for("donate_food"))

        try:
            quantity = int(quantity)
            if quantity <= 0:
                raise ValueError
        except ValueError:
            flash("Please enter a valid quantity.")
            return redirect(url_for("donate_food"))

        db = None
        cursor = None

        try:
            db = get_db_connection()
            cursor = db.cursor()

            cursor.execute(
                """
                INSERT INTO food_donations
                (
                    donor_id,
                    food_name,
                    quantity,
                    food_type,
                    prepared_time,
                    expiry_time,
                    location,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'Available')
                """,
                (
                    session["user_id"],
                    food_name,
                    quantity,
                    food_type or None,
                    prepared_time,
                    expiry_time,
                    location
                )
            )

            db.commit()
            flash("Food donation submitted successfully!")
            return redirect(url_for("my_donations"))

        except mysql.connector.Error as error:
            if db:
                db.rollback()
            print("DONATE FOOD ERROR:", error)
            flash("Could not save food donation. Please try again.")
            return redirect(url_for("donate_food"))

        finally:
            if cursor:
                cursor.close()
            if db:
                db.close()

    return render_template("donate_food.html")


# =========================================================
# DONOR - MY DONATIONS
# =========================================================

@app.route("/donor/my-donations")
@otp_required
def my_donations():

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                food_name,
                quantity,
                food_type,
                prepared_time,
                expiry_time,
                location,
                status,
                created_at
            FROM food_donations
            WHERE donor_id = %s
            ORDER BY id DESC
            """,
            (
                session["user_id"],
            )
        )

        donations = cursor.fetchall()

        return render_template(
            "my_donations.html",
            donations=donations,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print(
            "MY DONATIONS ERROR:",
            error
        )

        return render_template(
            "my_donations.html",
            donations=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# DONOR - NGO REQUESTS
# =========================================================

@app.route("/donor/ngo-requests")
@otp_required
def ngo_requests():

    if session.get("role") != "donor":

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,
                fd.food_name,
                fd.quantity,
                fd.location
            FROM food_requests fr
            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id
            WHERE fd.donor_id = %s
            ORDER BY fr.id DESC
            """,
            (
                session["user_id"],
            )
        )

        requests_data = cursor.fetchall()

        return render_template(
            "ngo_requests.html",
            requests=requests_data
        )

    except mysql.connector.Error as error:

        print(
            "NGO REQUEST ERROR:",
            error
        )

        return render_template(
            "ngo_requests.html",
            requests=[]
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# DONOR - ACCEPT REQUEST
# =========================================================

@app.route(
    "/donor/request/<int:request_id>/accept",
    methods=["POST"]
)
@otp_required
def accept_request(request_id):

    if session.get("role") != "donor":

        flash(
            "Donor access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.status,
                fd.donor_id,
                fd.quantity,
                fd.status AS donation_status
            FROM food_requests fr
            INNER JOIN food_donations fd
                ON fr.donation_id = fd.id
            WHERE fr.id = %s
            """,
            (
                request_id,
            )
        )

        req = cursor.fetchone()

        if not req:

            flash(
                "Food request not found."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if int(req["donor_id"]) != int(session["user_id"]):

            flash(
                "You cannot manage this request."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if req["status"] != "Pending":

            flash(
                "This request has already been processed."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if req["donation_status"] != "Available":

            flash(
                "This food is no longer available."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if req["requested_quantity"] is None:

            flash(
                "Requested quantity is missing."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if int(req["requested_quantity"]) > int(req["quantity"]):

            flash(
                "Requested quantity is greater than available quantity."
            )

            return redirect(
                url_for("ngo_requests")
            )

        cursor.execute(
            """
            UPDATE food_requests
            SET status = 'Accepted'
            WHERE id = %s
            AND status = 'Pending'
            """,
            (
                request_id,
            )
        )

        cursor.execute(
            """
            UPDATE food_donations
            SET status = 'Requested'
            WHERE id = %s
            AND donor_id = %s
            AND status = 'Available'
            """,
            (
                req["donation_id"],
                session["user_id"]
            )
        )

        db.commit()

        flash(
            "Food request accepted successfully."
        )

        return redirect(
            url_for("ngo_requests")
        )

    except mysql.connector.Error as error:

        print(
            "ACCEPT REQUEST DATABASE ERROR",
            error,
            error.errno,
            error.sqlstate
        )

        if db:
            db.rollback()

        flash(
            "Could not accept request. Please check database."
        )

        return redirect(
            url_for("ngo_requests")
        )

    except Exception as error:

        print(
            "ACCEPT REQUEST GENERAL ERROR",
            error
        )

        if db:
            db.rollback()

        flash(
            "Could not accept request."
        )

        return redirect(
            url_for("ngo_requests")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# DONOR - REJECT REQUEST
# =========================================================

@app.route(
    "/donor/request/<int:request_id>/reject",
    methods=["POST", "GET"]
)
@otp_required
def reject_request(request_id):

    if session.get("role") != "donor":

        flash(
            "Donor access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.status,
                fd.donor_id,
                fd.status AS donation_status
            FROM food_requests fr
            INNER JOIN food_donations fd
                ON fr.donation_id = fd.id
            WHERE fr.id = %s
            """,
            (
                request_id,
            )
        )

        req = cursor.fetchone()

        if not req:

            flash(
                "Food request not found."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if int(req["donor_id"]) != int(session["user_id"]):

            flash(
                "You cannot manage this request."
            )

            return redirect(
                url_for("ngo_requests")
            )

        if req["status"] != "Pending":

            flash(
                "This request has already been processed."
            )

            return redirect(
                url_for("ngo_requests")
            )

        cursor.execute(
            """
            UPDATE food_requests
            SET status = 'Rejected'
            WHERE id = %s
            AND status = 'Pending'
            """,
            (
                request_id,
            )
        )

        cursor.execute(
            """
            UPDATE food_donations
            SET status = 'Available'
            WHERE id = %s
            AND donor_id = %s
            """,
            (
                req["donation_id"],
                session["user_id"]
            )
        )

        db.commit()

        flash(
            "Food request rejected successfully."
        )

        return redirect(
            url_for("ngo_requests")
        )

    except mysql.connector.Error as error:

        print(
            "REJECT REQUEST DATABASE ERROR",
            error,
            error.errno,
            error.sqlstate
        )

        if db:
            db.rollback()

        flash(
            "Could not reject request. Please check database."
        )

        return redirect(
            url_for("ngo_requests")
        )

    except Exception as error:

        print(
            "REJECT REQUEST GENERAL ERROR",
            error
        )

        if db:
            db.rollback()

        flash(
            "Could not reject request."
        )

        return redirect(
            url_for("ngo_requests")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# FEEDBACK
# =========================================================

@app.route(
    "/feedback",
    methods=["GET", "POST"]
)
@otp_required
def feedback():

    if request.method == "POST":

        rating = request.form.get(
            "rating"
        )

        message = request.form.get(
            "message",
            ""
        ).strip()

        if not rating or not message:

            flash(
                "Please enter rating and feedback."
            )

            return redirect(
                url_for("feedback")
            )

        db = None
        cursor = None

        try:

            db = get_db_connection()

            cursor = db.cursor()

            cursor.execute(
                """
                INSERT INTO feedback
                (
                    user_id,
                    rating,
                    message
                )
                VALUES
                (
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    session["user_id"],
                    rating,
                    message
                )
            )

            db.commit()

            flash(
                "Feedback submitted successfully."
            )

            return redirect(
                url_for("feedback")
            )

        except mysql.connector.Error as error:

            print(
                "FEEDBACK ERROR:",
                error
            )

            if db:
                db.rollback()

            flash(
                "Could not save feedback."
            )

            return redirect(
                url_for("feedback")
            )

        finally:

            if cursor:
                cursor.close()

            if db:
                db.close()

    return render_template(
        "feedback.html"
    )


# =========================================================
# NGO DASHBOARD
# =========================================================

@app.route("/ngo")
@otp_required
def ngo_dashboard():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    return render_template(
        "ngo.html",
        name=session.get("name"),
        email=session.get("email")
    )


# =========================================================
# NGO - AVAILABLE FOOD
# =========================================================

@app.route("/ngo/available-food")
@otp_required
def ngo_available_food():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                donor_id,
                food_name,
                quantity,
                food_type,
                prepared_time,
                expiry_time,
                location,
                status,
                created_at
            FROM food_donations
            WHERE status = 'Available'
            ORDER BY id DESC
            """
        )

        foods = cursor.fetchall()

        return render_template(
            "ngo_available_food.html",
            foods=foods,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print(
            "NGO AVAILABLE FOOD ERROR:",
            error
        )

        return render_template(
            "ngo_available_food.html",
            foods=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - REQUEST FOOD
# =========================================================

@app.route(
    "/ngo/request-food/<int:donation_id>",
    methods=["POST"]
)
@otp_required
def request_food(donation_id):

    print("REQUEST FOOD ROUTE CALLED")
    print("DONATION ID:", donation_id)
    print("USER ID:", session.get("user_id"))
    print("ROLE:", session.get("role"))

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    requested_quantity = request.form.get(
        "requested_quantity",
        ""
    ).strip()

    if not requested_quantity:

        flash(
            "Please enter requested quantity."
        )

        return redirect(
            url_for("ngo_available_food")
        )

    try:

        requested_quantity = int(
            requested_quantity
        )

        if requested_quantity <= 0:

            flash(
                "Requested quantity must be greater than 0."
            )

            return redirect(
                url_for("ngo_available_food")
            )

    except ValueError:

        flash(
            "Please enter a valid quantity."
        )

        return redirect(
            url_for("ngo_available_food")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        # -------------------------------------------------
        # GET NGO ID
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (
                session.get("user_id"),
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO profile not found."
            )

            return redirect(
                url_for("ngo_available_food")
            )

        ngo_id = ngo["id"]

        # -------------------------------------------------
        # GET FOOD
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id,
                quantity,
                status
            FROM food_donations
            WHERE id = %s
            """,
            (
                donation_id,
            )
        )

        food = cursor.fetchone()

        if not food:

            flash(
                "Food donation not found."
            )

            return redirect(
                url_for("ngo_available_food")
            )

        if food["status"] != "Available":

            flash(
                "This food is no longer available."
            )

            return redirect(
                url_for("ngo_available_food")
            )

        if requested_quantity > int(food["quantity"]):

            flash(
                f"Only {food['quantity']} quantity is available."
            )

            return redirect(
                url_for("ngo_available_food")
            )

        # -------------------------------------------------
        # CHECK DUPLICATE PENDING REQUEST
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id
            FROM food_requests
            WHERE ngo_id = %s
            AND donation_id = %s
            AND status = 'Pending'
            """,
            (
                ngo_id,
                donation_id
            )
        )

        existing_request = cursor.fetchone()

        if existing_request:

            flash(
                "You have already requested this food."
            )

            return redirect(
                url_for("ngo_available_food")
            )

        # -------------------------------------------------
        # INSERT REQUEST
        # -------------------------------------------------

        cursor.execute(
            """
            INSERT INTO food_requests
            (
                ngo_id,
                donation_id,
                requested_quantity,
                request_time,
                status
            )
            VALUES
            (
                %s,
                %s,
                %s,
                NOW(),
                %s
            )
            """,
            (
                ngo_id,
                donation_id,
                requested_quantity,
                "Pending"
            )
        )

        db.commit()

        flash(
            "Food request submitted successfully."
        )

        return redirect(
            url_for("ngo_food_requests")
        )

    except mysql.connector.Error as error:

        print()
        print("==========================================")
        print("NGO FOOD REQUEST DATABASE ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("ERROR NUMBER:", error.errno)
        print("SQL STATE:", error.sqlstate)
        print("==========================================")
        print()

        if db:
            db.rollback()

        flash(
            "Could not submit food request. "
            "Please check food_requests table."
        )

        return redirect(
            url_for("ngo_available_food")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - MY FOOD REQUESTS
# =========================================================

@app.route("/ngo/food-requests")
@otp_required
def ngo_food_requests():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        cursor.execute(
            """
            SELECT
                id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (
                session.get("user_id"),
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO profile not found."
            )

            return render_template(
                "ngo_my_requests.html",
                requests=[],
                name=session.get("name")
            )

        ngo_id = ngo["id"]

        print("==========================================")
        print("NGO FOOD REQUESTS")
        print("USER ID:", session.get("user_id"))
        print("NGO ID:", ngo_id)
        print("==========================================")

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location

            FROM food_requests fr

            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.ngo_id = %s

            ORDER BY fr.id DESC
            """,
            (
                ngo_id,
            )
        )

        requests_data = cursor.fetchall()

        print(
            "REQUESTED FOOD:",
            requests_data
        )

        return render_template(
            "ngo_my_requests.html",
            requests=requests_data,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print("==========================================")
        print("NGO FOOD REQUEST LIST ERROR")
        print("ERROR:", error)
        print("==========================================")

        return render_template(
            "ngo_my_requests.html",
            requests=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - ACCEPTED FOOD
# =========================================================

@app.route("/ngo/accepted-food")
@otp_required
def ngo_accepted_food():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        cursor.execute(
            """
            SELECT
                id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (
                session.get("user_id"),
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO profile not found."
            )

            return render_template(
                "ngo_accepted_food.html",
                requests=[],
                name=session.get("name")
            )

        ngo_id = ngo["id"]

        print("==========================================")
        print("NGO ACCEPTED FOOD")
        print("USER ID:", session.get("user_id"))
        print("NGO ID:", ngo_id)
        print("==========================================")

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location

            FROM food_requests fr

            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.ngo_id = %s
            AND fr.status = 'Accepted'

            ORDER BY fr.id DESC
            """,
            (
                ngo_id,
            )
        )

        requests_data = cursor.fetchall()

        print(
            "ACCEPTED FOOD:",
            requests_data
        )

        return render_template(
            "ngo_accepted_food.html",
            requests=requests_data,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print("==========================================")
        print("NGO ACCEPTED FOOD ERROR")
        print("ERROR:", error)
        print("==========================================")

        return render_template(
            "ngo_accepted_food.html",
            requests=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - REJECTED FOOD
# =========================================================

@app.route("/ngo/rejected-food")
@otp_required
def ngo_rejected_food():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        cursor.execute(
            """
            SELECT
                id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (
                session.get("user_id"),
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO profile not found."
            )

            return render_template(
                "ngo_rejected_food.html",
                requests=[],
                name=session.get("name")
            )

        ngo_id = ngo["id"]

        print("==========================================")
        print("NGO REJECTED FOOD")
        print("USER ID:", session.get("user_id"))
        print("NGO ID:", ngo_id)
        print("==========================================")

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location

            FROM food_requests fr

            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.ngo_id = %s
            AND fr.status = 'Rejected'

            ORDER BY fr.id DESC
            """,
            (
                ngo_id,
            )
        )

        requests_data = cursor.fetchall()

        print(
            "REJECTED FOOD:",
            requests_data
        )

        return render_template(
            "ngo_rejected_food.html",
            requests=requests_data,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print("==========================================")
        print("NGO REJECTED FOOD ERROR")
        print("ERROR:", error)
        print("==========================================")

        return render_template(
            "ngo_rejected_food.html",
            requests=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - CONFIRM FOOD PICKUP PAGE
# =========================================================
#
# IMPORTANT:
# Only ONE ngo_pickup() route is kept.
#
# Accepted food appears here.
# After confirmation:
#
# Accepted -> Picked Up
#
# =========================================================

@app.route("/ngo/pickup")
@otp_required
def ngo_pickup():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        # -------------------------------------------------
        # GET NGO ID
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (
                session["user_id"],
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO profile not found."
            )

            return render_template(
                "ngo_pickup.html",
                requests=[],
                name=session.get("name")
            )

        ngo_id = ngo["id"]

        # -------------------------------------------------
        # GET ACCEPTED FOOD REQUESTS
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location

            FROM food_requests fr

            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.ngo_id = %s
            AND fr.status = 'Accepted'

            ORDER BY fr.id DESC
            """,
            (
                ngo_id,
            )
        )

        requests_data = cursor.fetchall()

        print("==========================================")
        print("NGO PICKUP PAGE")
        print("USER ID:", session.get("user_id"))
        print("NGO ID:", ngo_id)
        print("ACCEPTED REQUESTS:", requests_data)
        print("==========================================")

        return render_template(
            "ngo_pickup.html",
            requests=requests_data,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print(
            "NGO PICKUP ERROR:",
            error
        )

        return render_template(
            "ngo_pickup.html",
            requests=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - CONFIRM PICKUP
# =========================================================
#
# Accepted -> Picked Up
#
# =========================================================


@app.route("/ngo/pickup/<int:request_id>/confirm", methods=["POST"])
@otp_required
def confirm_pickup(request_id):

    print("CONFIRM PICKUP ROUTE CALLED")
    print("REQUEST ID:", request_id)

    if session.get("role") != "ngo":
        flash("NGO access only.")
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True, buffered=True)

        # -------------------------------------------------
        # GET NGO ID
        # -------------------------------------------------

        cursor.execute("""
            SELECT id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
        """, (session["user_id"],))

        ngo = cursor.fetchone()

        if not ngo:
            flash("NGO profile not found.")
            return redirect(url_for("ngo_pickup"))

        ngo_id = ngo["id"]

        # -------------------------------------------------
        # GET REQUEST
        # -------------------------------------------------

        cursor.execute("""
            SELECT id, donation_id, status
            FROM food_requests
            WHERE id = %s
            AND ngo_id = %s
            LIMIT 1
        """, (request_id, ngo_id))

        req = cursor.fetchone()

        if not req:
            flash("Food request not found.")
            return redirect(url_for("ngo_pickup"))

        if str(req["status"]).lower() != "accepted":
            flash("Only accepted food can be picked up.")
            return redirect(url_for("ngo_pickup"))

        # -------------------------------------------------
        # UPDATE FOOD REQUEST
        # -------------------------------------------------
        print("STEP 1: Updating food_requests status")

        cursor.execute("""
            UPDATE food_requests
            SET status = 'Picked Up'
            WHERE id = %s
            AND ngo_id = %s
        """, (request_id, ngo_id))

        # -------------------------------------------------
        # UPDATE DONATION
        # -------------------------------------------------
        print("STEP 2: Updating food_donations status")

        cursor.execute("""
            UPDATE food_donations
            SET status = 'Collected'
            WHERE id = %s
        """, (req["donation_id"],))

                # -------------------------------------------------
        # UPDATE OR CREATE PICKUP DISTRIBUTION
        # -------------------------------------------------

        print("STEP 3: Updating pickup_distribution")

        cursor.execute("""
            SELECT id
            FROM pickup_distribution
            WHERE allocation_id = (
                SELECT id
                FROM allocations
                WHERE request_id = %s
                LIMIT 1
            )
            LIMIT 1
        """, (request_id,))

        pickup_row = cursor.fetchone()

        cursor.execute("""
            SELECT id
            FROM allocations
            WHERE request_id = %s
            LIMIT 1
        """, (request_id,))

        allocation_row = cursor.fetchone()

        if not allocation_row:
            raise Exception("Allocation record not found for this request.")

        allocation_id = allocation_row["id"]

        if pickup_row:
            cursor.execute("""
                UPDATE pickup_distribution
                SET pickup_status = 'Picked Up',
                    pickup_time = NOW()
                WHERE id = %s
            """, (pickup_row["id"],))
        else:
            cursor.execute("""
                INSERT INTO pickup_distribution
                (allocation_id, pickup_status, distribution_status, pickup_time)
                VALUES (%s, 'Picked Up', 'Pending', NOW())
            """, (allocation_id,))

        print("STEP 3 COMPLETED")

        # -------------------------------------------------
        # COMMIT
        # -------------------------------------------------

        db.commit()

        print("==========================================")
        print("FOOD PICKUP CONFIRMED")
        print("REQUEST ID:", request_id)
        print("DONATION ID:", req["donation_id"])
        print("PICKUP STATUS: Picked Up")
        print("DONATION STATUS: Collected")
        print("==========================================")

        flash("Food pickup confirmed successfully.")
        return redirect(url_for("ngo_pickup"))

    except mysql.connector.Error as error:

        print("CONFIRM PICKUP ERROR:", error)

        if db:
            db.rollback()

        flash("Could not confirm pickup.")
        return redirect(url_for("ngo_pickup"))

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()

# =========================================================
# NGO - DISTRIBUTION FOOD
# =========================================================
#
# Picked Up food is shown here.
#
# Picked Up -> Distributed
#
# =========================================================

@app.route("/ngo/distributed")
@otp_required
def ngo_distributed():

    if session.get("role") != "ngo":

        flash(
            "NGO access only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        # -------------------------------------------------
        # GET NGO ID
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (
                session["user_id"],
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO profile not found."
            )

            return render_template(
                "ngo_distributed.html",
                requests=[],
                name=session.get("name")
            )

        ngo_id = ngo["id"]

        # -------------------------------------------------
        # GET PICKED UP / DISTRIBUTED FOOD
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location

            FROM food_requests fr

            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.ngo_id = %s

            AND LOWER(
                TRIM(fr.status)
            ) IN (
                'picked up',
                'distributed'
            )

            ORDER BY fr.id DESC
            """,
            (
                ngo_id,
            )
        )

        requests_data = cursor.fetchall()

        print("==========================================")
        print("NGO DISTRIBUTION FOOD")
        print("NGO ID:", ngo_id)
        print("DISTRIBUTION REQUESTS:", requests_data)
        print("==========================================")

        return render_template(
            "ngo_distributed.html",
            requests=requests_data,
            name=session.get("name")
        )

    except mysql.connector.Error as error:

        print(
            "NGO DISTRIBUTION ERROR:",
            error
        )

        return render_template(
            "ngo_distributed.html",
            requests=[],
            name=session.get("name")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# NGO - MARK FOOD AS DISTRIBUTED
# =========================================================
#
# Picked Up -> Distributed
#
# =========================================================

@app.route(
    "/ngo/distributed/<int:request_id>/confirm",
    methods=["POST"]
)
@otp_required
def mark_food_distributed(request_id):

    if session.get("role") != "ngo":

        flash("NGO access only.")

        return redirect(url_for("login"))

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True,
            buffered=True
        )

        # -------------------------------------------------
        # GET NGO ID
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT id
            FROM ngos
            WHERE user_id = %s
            LIMIT 1
            """,
            (session["user_id"],)
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash("NGO profile not found.")

            return redirect(url_for("ngo_distributed"))

        ngo_id = ngo["id"]

        # -------------------------------------------------
        # GET FOOD REQUEST
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT id, donation_id, status
            FROM food_requests
            WHERE id = %s
            AND ngo_id = %s
            LIMIT 1
            """,
            (request_id, ngo_id)
        )

        food_request = cursor.fetchone()

        if not food_request:

            flash("Food request not found.")

            return redirect(url_for("ngo_distributed"))

        # -------------------------------------------------
        # ONLY PICKED UP FOOD CAN BE DISTRIBUTED
        # -------------------------------------------------

        current_status = str(food_request["status"]).strip().lower()

        if current_status != "picked up":

            if current_status == "distributed":
                flash("This food has already been distributed.")
            else:
                flash("Only picked-up food can be distributed.")

            return redirect(url_for("ngo_distributed"))

        # -------------------------------------------------
        # UPDATE REQUEST STATUS
        # -------------------------------------------------

        cursor.execute(
            """
            UPDATE food_requests
            SET status = 'Distributed'
            WHERE id = %s
            AND ngo_id = %s
            AND status = 'Picked Up'
            """,
            (request_id, ngo_id)
        )

        
        # -------------------------------------------------
        # UPDATE DONATION STATUS
        # -------------------------------------------------

        cursor.execute(
            """
            UPDATE food_donations
            SET status = 'distributed'
            WHERE id = %s
            """,
            (food_request["donation_id"],)
        )

        # -------------------------------------------------
        # UPDATE PICKUP DISTRIBUTION STATUS
        # -------------------------------------------------

        cursor.execute(
            """
            UPDATE pickup_distribution
            SET distribution_status = 'Distributed',
                distribution_time = NOW()
            WHERE allocation_id IN (
                SELECT id
                FROM allocations
                WHERE request_id = %s
            )
            """,
            (request_id,)
        )

        db.commit()


        print("==========================================")
        print("FOOD DISTRIBUTED")
        print("REQUEST ID:", request_id)
        print("DONATION ID:", food_request["donation_id"])
        print("NEW STATUS: Distributed")
        print("==========================================")

        flash("Food successfully distributed.")

        return redirect(url_for("ngo_distributed"))

    except mysql.connector.Error as error:

        print("MARK DISTRIBUTED ERROR:", error)

        if db:
            db.rollback()

        flash("Could not mark food as distributed.")

        return redirect(url_for("ngo_distributed"))

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
#                    ADMIN SECTION
# =========================================================


# =========================================================
# PRIORITY CALCULATION
# =========================================================

def calculate_priority(
    urgency,
    people_in_need
):

    try:

        urgency = int(
            urgency or 0
        )

    except:

        urgency = 0

    try:

        people_in_need = int(
            people_in_need or 0
        )

    except:

        people_in_need = 0

    # -----------------------------------------------------
    # PRIORITY LOGIC
    #
    # 3 = High
    # 2 = Medium
    # 1 = Low
    # 0 = Normal
    #
    # Formula:
    # urgency * 100 + people_in_need
    # -----------------------------------------------------

    urgency_score = urgency * 100

    people_score = people_in_need

    priority_score = (
        urgency_score +
        people_score
    )

    return priority_score


# =========================================================
# GET PRIORITY REQUESTS
# =========================================================

def get_priority_requests(db):

    cursor = None

    try:

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                fr.id AS request_id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status AS request_status,

                n.ngo_name,
                n.address,
                n.people_in_need,
                n.urgency,

                fd.food_name,
                fd.quantity AS available_quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location,
                fd.status AS food_status,

                u.name AS contact_name,
                u.email,
                u.phone

            FROM food_requests fr

            INNER JOIN ngos n
                ON fr.ngo_id = n.id

            INNER JOIN food_donations fd
                ON fr.donation_id = fd.id

            INNER JOIN users u
                ON n.user_id = u.id

            WHERE LOWER(fr.status) IN ('pending', 'accepted')
            AND LOWER(fd.status) IN ('available', 'requested')
            ORDER BY
                n.urgency DESC,
                n.people_in_need DESC,
                fr.request_time ASC
            """
        )

        requests_data = cursor.fetchall()

        # -------------------------------------------------
        # ADD PRIORITY SCORE
        # -------------------------------------------------

        for item in requests_data:

            item["priority_score"] = calculate_priority(
                item["urgency"],
                item["people_in_need"]
            )

        # -------------------------------------------------
        # FINAL SORT
        # -------------------------------------------------

        requests_data.sort(
            key=lambda x: x["priority_score"],
            reverse=True
        )

        return requests_data

    finally:

        if cursor:
            cursor.close()


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin")
def admin():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    session["otp_verified"] = True

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        # TOTAL USERS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role != 'admin'
            """
        )

        total_users = cursor.fetchone()["total"]

        # TOTAL DONORS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'donor'
            """
        )

        total_donors = cursor.fetchone()["total"]

        # TOTAL NGOS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'ngo'
            """
        )

        total_ngos = cursor.fetchone()["total"]

        # TOTAL DONATIONS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_donations
            """
        )

        total_donations = cursor.fetchone()["total"]

        # AVAILABLE FOOD

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_donations
            WHERE LOWER(status) = 'available'
            """
        )

        available_food = cursor.fetchone()["total"]

        # TOTAL REQUESTS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_requests
            """
        )

        total_requests = cursor.fetchone()["total"]

        # PENDING REQUESTS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_requests
            WHERE LOWER(status) = 'pending'
            """
        )

        pending_requests = cursor.fetchone()["total"]

        # ACCEPTED REQUESTS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_requests
            WHERE LOWER(status) = 'accepted'
            """
        )

        accepted_requests = cursor.fetchone()["total"]

        # REJECTED REQUESTS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_requests
            WHERE LOWER(status) = 'rejected'
            """
        )

        rejected_requests = cursor.fetchone()["total"]

        # RECENT USERS

        cursor.execute(
            """
            SELECT
                id,
                name,
                email,
                phone,
                role,
                created_at
            FROM users
            WHERE role != 'admin'
            ORDER BY id DESC
            LIMIT 10
            """
        )

        recent_users = cursor.fetchall()

        # RECENT DONATIONS

        cursor.execute(
            """
            SELECT
                fd.id,
                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.location,
                fd.status,
                fd.created_at,
                u.name AS donor_name
            FROM food_donations fd
            LEFT JOIN users u
                ON fd.donor_id = u.id
            ORDER BY fd.id DESC
            LIMIT 10
            """
        )

        recent_donations = cursor.fetchall()

        # RECENT REQUESTS

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,
                fd.food_name,
                n.ngo_name,
                u.name AS donor_name
            FROM food_requests fr
            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id
            LEFT JOIN ngos n
                ON fr.ngo_id = n.id
            LEFT JOIN users u
                ON fd.donor_id = u.id
            ORDER BY fr.id DESC
            LIMIT 10
            """
        )

        recent_requests = cursor.fetchall()

        return render_template(
            "admin.html",
            total_users=total_users,
            total_donors=total_donors,
            total_ngos=total_ngos,
            total_donations=total_donations,
            available_food=available_food,
            total_requests=total_requests,
            pending_requests=pending_requests,
            accepted_requests=accepted_requests,
            rejected_requests=rejected_requests,
            recent_users=recent_users,
            recent_donations=recent_donations,
            recent_requests=recent_requests
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN DASHBOARD ERROR:",
            error
        )

        flash(
            "Unable to load Admin Dashboard."
        )

        return redirect(
            url_for("login")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - MANAGE DONORS
# =========================================================

@app.route("/admin/donors")
def admin_donors():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                name,
                email,
                phone,
                role,
                otp_verified,
                created_at
            FROM users
            WHERE role = 'donor'
            ORDER BY id DESC
            """
        )

        donors = cursor.fetchall()

        return render_template(
            "admin_donors.html",
            donors=donors
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN DONORS ERROR:",
            error
        )

        flash(
            "Unable to load donors."
        )

        return redirect(
            url_for("admin")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - DONOR DETAILS
# =========================================================

@app.route(
    "/admin/donor/<int:donor_id>"
)
def admin_donor_detail(donor_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                name,
                email,
                phone,
                role,
                otp_verified,
                created_at
            FROM users
            WHERE id = %s
            AND role = 'donor'
            """,
            (
                donor_id,
            )
        )

        donor = cursor.fetchone()

        if not donor:

            flash(
                "Donor not found."
            )

            return redirect(
                url_for("admin_donors")
            )

        cursor.execute(
            """
            SELECT
                id,
                food_name,
                quantity,
                food_type,
                prepared_time,
                expiry_time,
                location,
                status,
                created_at
            FROM food_donations
            WHERE donor_id = %s
            ORDER BY id DESC
            """,
            (
                donor_id,
            )
        )

        donations = cursor.fetchall()

        return render_template(
            "admin_donor_detail.html",
            donor=donor,
            donations=donations
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN DONOR DETAIL ERROR:",
            error
        )

        flash(
            "Unable to load donor details."
        )

        return redirect(
            url_for("admin_donors")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - MANAGE NGOS
# =========================================================

@app.route("/admin/ngos")
def admin_ngos():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                n.id,
                n.user_id,
                n.ngo_name,
                n.address,
                n.people_in_need,
                n.urgency,
                n.latitude,
                n.longitude,

                u.name,
                u.email,
                u.phone,
                u.created_at

            FROM ngos n

            INNER JOIN users u
                ON n.user_id = u.id

            ORDER BY n.id DESC
            """
        )

        ngos = cursor.fetchall()

        return render_template(
            "admin_ngos.html",
            ngos=ngos
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN NGOS ERROR:",
            error
        )

        flash(
            "Unable to load NGOs."
        )

        return redirect(
            url_for("admin")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - NGO DETAILS
# =========================================================

@app.route(
    "/admin/ngo/<int:ngo_id>"
)
def admin_ngo_view(ngo_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                n.id,
                n.user_id,
                n.ngo_name,
                n.address,
                n.people_in_need,
                n.urgency,
                n.latitude,
                n.longitude,

                u.name,
                u.email,
                u.phone,
                u.created_at

            FROM ngos n

            INNER JOIN users u
                ON n.user_id = u.id

            WHERE n.id = %s
            """,
            (
                ngo_id,
            )
        )

        ngo = cursor.fetchone()

        if not ngo:

            flash(
                "NGO not found."
            )

            return redirect(
                url_for("admin_ngos")
            )

        # -------------------------------------------------
        # NGO REQUESTS
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.location

            FROM food_requests fr

            LEFT JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.ngo_id = %s

            ORDER BY fr.id DESC
            """,
            (
                ngo_id,
            )
        )

        requests_data = cursor.fetchall()

        return render_template(
            "admin_ngo_detail.html",
            ngo=ngo,
            requests=requests_data
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN NGO DETAIL ERROR:",
            error
        )

        flash(
            "Unable to load NGO details."
        )

        return redirect(
            url_for("admin_ngos")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - FOOD DONATIONS
# =========================================================

@app.route("/admin/food-donations")
def admin_food_donations():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                fd.id,
                fd.food_name,
                fd.quantity,
                fd.food_type,
                fd.prepared_time,
                fd.expiry_time,
                fd.location,
                fd.status,
                fd.created_at,

                u.name AS donor_name,
                u.email AS donor_email

            FROM food_donations fd

            LEFT JOIN users u
                ON fd.donor_id = u.id

            ORDER BY fd.id DESC
            """
        )

        donations = cursor.fetchall()

        return render_template(
            "admin_food_donations.html",
            donations=donations
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN FOOD DONATIONS ERROR:",
            error
        )

        flash(
            "Unable to load food donations."
        )

        return redirect(
            url_for("admin")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - FOOD REQUESTS
# =========================================================

@app.route("/admin/food-requests")
def admin_food_requests():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                fr.id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                n.ngo_name,
                n.people_in_need,
                n.urgency,

                fd.food_name,
                fd.quantity AS available_quantity,
                fd.food_type,
                fd.location,

                u.name AS donor_name

            FROM food_requests fr

            INNER JOIN ngos n
                ON fr.ngo_id = n.id

            INNER JOIN food_donations fd
                ON fr.donation_id = fd.id

            LEFT JOIN users u
                ON fd.donor_id = u.id

            ORDER BY fr.id DESC
            """
        )

        requests_data = cursor.fetchall()

        return render_template(
            "admin_food_requests.html",
            requests=requests_data
        )

    except mysql.connector.Error as error:

        print(
            "ADMIN FOOD REQUESTS ERROR:",
            error
        )

        flash(
            "Unable to load food requests."
        )

        return redirect(
            url_for("admin")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - APPROVE REQUEST
# =========================================================

@app.route(
    "/admin/request/<int:request_id>/approve",
    methods=["POST"]
)
def admin_approve_request(request_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                donation_id,
                status
            FROM food_requests
            WHERE id = %s
            """,
            (
                request_id,
            )
        )

        food_request = cursor.fetchone()

        if not food_request:

            flash(
                "Food request not found."
            )

            return redirect(
                url_for("admin_food_requests")
            )

        if str(
            food_request["status"]
        ).lower() != "pending":

            flash(
                "This food request has already been processed."
            )

            return redirect(
                url_for("admin_food_requests")
            )

        cursor.execute(
            """
            UPDATE food_requests
            SET status = 'Accepted'
            WHERE id = %s
            """,
            (
                request_id,
            )
        )

        cursor.execute(
            """
            UPDATE food_donations
            SET status = 'Requested'
            WHERE id = %s
            """,
            (
                food_request["donation_id"],
            )
        )

        db.commit()

        flash(
            "Food request approved successfully."
        )

        return redirect(
            url_for("admin_food_requests")
        )

    except mysql.connector.Error as error:

        if db:
            db.rollback()

        print(
            "ADMIN APPROVE ERROR:",
            error
        )

        flash(
            "Unable to approve request."
        )

        return redirect(
            url_for("admin_food_requests")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - REJECT REQUEST
# =========================================================

@app.route(
    "/admin/request/<int:request_id>/reject",
    methods=["POST"]
)
def admin_reject_request(request_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                donation_id,
                status
            FROM food_requests
            WHERE id = %s
            """,
            (
                request_id,
            )
        )

        food_request = cursor.fetchone()

        if not food_request:

            flash(
                "Food request not found."
            )

            return redirect(
                url_for("admin_food_requests")
            )

        if str(
            food_request["status"]
        ).lower() != "pending":

            flash(
                "This food request has already been processed."
            )

            return redirect(
                url_for("admin_food_requests")
            )

        cursor.execute(
            """
            UPDATE food_requests
            SET status = 'Rejected'
            WHERE id = %s
            """,
            (
                request_id,
            )
        )

        cursor.execute(
            """
            UPDATE food_donations
            SET status = 'Available'
            WHERE id = %s
            """,
            (
                food_request["donation_id"],
            )
        )

        db.commit()

        flash(
            "Food request rejected successfully."
        )

        return redirect(
            url_for("admin_food_requests")
        )

    except mysql.connector.Error as error:

        if db:
            db.rollback()

        print(
            "ADMIN REJECT ERROR:",
            error
        )

        flash(
            "Unable to reject request."
        )

        return redirect(
            url_for("admin_food_requests")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - PRIORITY ALLOCATION
# =========================================================

@app.route(
    "/admin/priority-allocation"
)
def admin_priority_allocation():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None

    try:

        db = get_db_connection()

        priority_requests = get_priority_requests(
            db
        )

        return render_template(
            "admin_priority_allocation.html",
            requests=priority_requests
        )

    except Exception as error:

        print()
        print("==========================================")
        print("ADMIN PRIORITY ALLOCATION ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("==========================================")
        print()

        flash(
            "Unable to load priority allocation."
        )

        return redirect(
            url_for("admin")
        )

    finally:

        if db:
            db.close()


# =========================================================
# ADMIN - ALLOCATE FOOD BASED ON PRIORITY
# =========================================================

@app.route(
    "/admin/allocate-food/<int:request_id>",
    methods=["POST"]
)
def admin_allocate_food(request_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "admin":

        flash("Access denied. Admin only.")

        return redirect(url_for("login"))

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(dictionary=True)

        # -------------------------------------------------
        # GET REQUEST + NGO + DONATION DETAILS
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                fr.id AS request_id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.status AS request_status,

                n.urgency,
                n.people_in_need,

                fd.quantity AS available_quantity,
                fd.status AS food_status

            FROM food_requests fr

            INNER JOIN ngos n
                ON fr.ngo_id = n.id

            INNER JOIN food_donations fd
                ON fr.donation_id = fd.id

            WHERE fr.id = %s
            """,
            (request_id,)
        )

        req = cursor.fetchone()

        if not req:

            flash("Food request not found.")

            return redirect(
                url_for("admin_priority_allocation")
            )

        # -------------------------------------------------
        # ALREADY ALLOCATED CHECK
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT id
            FROM allocations
            WHERE request_id = %s
            """,
            (request_id,)
        )

        existing_allocation = cursor.fetchone()

        if existing_allocation:

            flash(
                "Food has already been allocated for this request."
            )

            return redirect(
                url_for("admin_priority_allocation")
            )

        # -------------------------------------------------
        # CHECK FOOD STATUS
        # -------------------------------------------------

        if str(req["food_status"]).lower() not in (
            "available",
            "requested"
        ):

            flash(
                "This food is no longer available."
            )

            return redirect(
                url_for("admin_priority_allocation")
            )

        # -------------------------------------------------
        # QUANTITY
        # -------------------------------------------------

        requested_quantity = int(
            req["requested_quantity"]
        )

        available_quantity = int(
            req["available_quantity"]
        )

        if requested_quantity <= 0:

            flash(
                "Invalid requested quantity."
            )

            return redirect(
                url_for("admin_priority_allocation")
            )

        if available_quantity <= 0:

            flash(
                "No food quantity is available."
            )

            return redirect(
                url_for("admin_priority_allocation")
            )

        # -------------------------------------------------
        # ALLOCATED QUANTITY
        # -------------------------------------------------

        allocated_quantity = min(
            requested_quantity,
            available_quantity
        )

        # -------------------------------------------------
        # CALCULATE PRIORITY SCORE
        # -------------------------------------------------

        priority_score = calculate_priority(
            req["urgency"],
            req["people_in_need"]
        )

        print()
        print("==========================================")
        print("PRIORITY FOOD ALLOCATION")
        print("==========================================")
        print("Request ID       :", request_id)
        print("NGO ID           :", req["ngo_id"])
        print("Donation ID      :", req["donation_id"])
        print("Urgency          :", req["urgency"])
        print("People in Need   :", req["people_in_need"])
        print("Priority Score   :", priority_score)
        print("Requested Qty    :", requested_quantity)
        print("Available Qty    :", available_quantity)
        print("Allocated Qty    :", allocated_quantity)
        print("==========================================")
        print()

        # -------------------------------------------------
        # INSERT ALLOCATION
        # -------------------------------------------------

        cursor.execute(
            """
            INSERT INTO allocations
            (
                donation_id,
                request_id,
                priority_score,
                allocated_quantity,
                allocated_at
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                NOW()
            )
            """,
            (
                req["donation_id"],
                request_id,
                priority_score,
                allocated_quantity
            )
        )

        # -------------------------------------------------
        # UPDATE FOOD QUANTITY
        # -------------------------------------------------

        remaining_quantity = (
            available_quantity -
            allocated_quantity
        )

        if remaining_quantity == 0:

            cursor.execute(
                """
                UPDATE food_donations
                SET
                    quantity = %s,
                    status = 'Requested'
                WHERE id = %s
                """,
                (
                    remaining_quantity,
                    req["donation_id"]
                )
            )

        else:

            cursor.execute(
                """
                UPDATE food_donations
                SET
                    quantity = %s,
                    status = 'Available'
                WHERE id = %s
                """,
                (
                    remaining_quantity,
                    req["donation_id"]
                )
            )

        # -------------------------------------------------
        # KEEP REQUEST AS ACCEPTED
        # -------------------------------------------------

        cursor.execute(
            """
            UPDATE food_requests
            SET status = 'Accepted'
            WHERE id = %s
            """,
            (request_id,)
        )

        # -------------------------------------------------
        # COMMIT
        # -------------------------------------------------

        db.commit()

        flash(
            "Food allocated successfully based on priority."
        )

        return redirect(
            url_for("admin_priority_allocation")
        )

    except mysql.connector.Error as error:

        if db:
            db.rollback()

        print()
        print("==========================================")
        print("ADMIN ALLOCATION DATABASE ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("ERROR NUMBER:", error.errno)
        print("SQL STATE:", error.sqlstate)
        print("==========================================")
        print()

        flash(
            "Unable to allocate food. Please check database."
        )

        return redirect(
            url_for("admin_priority_allocation")
        )

    except Exception as error:

        if db:
            db.rollback()

        print()
        print("==========================================")
        print("ADMIN ALLOCATION GENERAL ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("==========================================")
        print()

        flash(
            "Unable to allocate food."
        )

        return redirect(
            url_for("admin_priority_allocation")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()

# =========================================================
# ADMIN - REPORTS
# =========================================================

@app.route("/admin/reports")
def admin_reports():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'donor'
            """
        )

        total_donors = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM ngos
            """
        )

        total_ngos = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_donations
            """
        )

        total_food_donations = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM food_requests
            """
        )

        total_food_requests = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT
                status,
                COUNT(*) AS total
            FROM food_donations
            GROUP BY status
            ORDER BY status
            """
        )

        donation_status = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                status,
                COUNT(*) AS total
            FROM food_requests
            GROUP BY status
            ORDER BY status
            """
        )

        request_status = cursor.fetchall()

        return render_template(
            "admin_reports.html",
            total_donors=total_donors,
            total_ngos=total_ngos,
            total_food_donations=total_food_donations,
            total_food_requests=total_food_requests,
            donation_status=donation_status,
            request_status=request_status
        )

    except Exception as error:

        print()
        print("==========================================")
        print("ADMIN REPORTS ERROR")
        print("==========================================")
        print("ERROR:", error)
        print("==========================================")
        print()

        flash(
            "Unable to load reports."
        )

        return redirect(
            url_for("admin")
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# ADMIN - SYSTEM SETTINGS
# =========================================================

@app.route("/admin/settings")
def admin_settings():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    return render_template(
        "admin_settings.html"
    )


# =========================================================
# ADMIN LOGOUT
# =========================================================

@app.route("/admin/logout")
def admin_logout():

    session.clear()

    flash(
        "Admin logged out successfully."
    )

    return redirect(
        url_for("login")
    )


# =========================================================
# ALLOCATION
# =========================================================

@app.route("/allocation")
def allocation():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if session.get("role") != "admin":

        flash(
            "Access denied. Admin only."
        )

        return redirect(
            url_for("login")
        )

    return redirect(
        url_for("admin_priority_allocation")
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    flash(
        "You have been logged out."
    )

    return redirect(
        url_for("login")
    )

# =========================================================
# NGO - NOTIFY DONOR THAT FOOD PICKUP IS PLANNED
# =========================================================

@app.route(
    "/ngo/pickup/<int:request_id>/notify-donor",
    methods=["POST"]
)
@otp_required
def notify_donor_pickup_planned(request_id):

    if session.get("role") != "ngo":
        flash("NGO access only.")
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True, buffered=True)

        # GET LOGGED-IN NGO PROFILE
        cursor.execute("""
            SELECT
                n.id AS ngo_id,
                n.ngo_name,
                n.address,
                u.email AS ngo_email
            FROM ngos n
            JOIN users u ON u.id = n.user_id
            WHERE n.user_id = %s
            LIMIT 1
        """, (session["user_id"],))

        ngo = cursor.fetchone()

        if not ngo:
            flash("NGO profile not found.")
            return redirect(url_for("ngo_pickup"))

        # GET REQUEST, DONOR, FOOD AND ALLOCATION DETAILS
        cursor.execute("""
            SELECT
                fr.id AS request_id,
                fr.status AS request_status,
                fr.donation_id,
                fr.ngo_id,

                fd.food_name,
                fd.location AS pickup_location,
                fd.donor_id AS donor_id,

                u.name AS donor_name,
                u.phone AS donor_phone,

                a.id AS allocation_id,
                a.allocated_quantity

            FROM food_requests fr

            JOIN food_donations fd
                ON fd.id = fr.donation_id

            JOIN users u
                ON u.id = fd.donor_id

            JOIN allocations a
                ON a.request_id = fr.id
                AND a.donation_id = fr.donation_id

            WHERE fr.id = %s
              AND fr.ngo_id = %s

            LIMIT 1
        """, (request_id, ngo["ngo_id"]))

        details = cursor.fetchone()

        if not details:
            flash(
                "Request or allocation details not found. "
                "Please check Priority Based Food Allocation."
            )
            return redirect(url_for("ngo_pickup"))

        if str(details["request_status"]).lower() not in (
            "accepted", "allocated"
        ):
            flash(
                "Only accepted or allocated food can be notified."
            )
            return redirect(url_for("ngo_pickup"))

        if not details["donor_phone"]:
            flash("Donor mobile number not found.")
            return redirect(url_for("ngo_pickup"))

        # CREATE DONOR DASHBOARD NOTIFICATION
        notification_message = (
            "Pickup Planned: "
            f"{ngo['ngo_name']} (NGO ID: {ngo['ngo_id']}, "
            f"Email: {ngo['ngo_email']}) plans to collect "
            f"{details['allocated_quantity']} units of "
            f"{details['food_name']}. "
            f"Pickup location: {details['pickup_location']}. "
            "Food has not yet been confirmed as collected."
        )

        cursor.execute("""
            INSERT INTO notifications
                (user_id, message, is_read, created_at)
            VALUES
                (%s, %s, 0, NOW())
        """, (
            details["donor_id"],
            notification_message
        ))

        # SEND SMS TO DONOR
        sms_sent = send_pickup_planned_sms(
            details["donor_phone"],
            details["food_name"],
            details["allocated_quantity"],
            ngo["ngo_name"],
            ngo["ngo_id"],
            ngo["ngo_email"],
            details["pickup_location"]
        )

        if not sms_sent:
            # Keep the dashboard notification even if SMS fails.
            db.commit()
            flash(
                "Dashboard notification saved, but SMS failed. "
                "Please check TextBee."
            )
            return redirect(url_for("ngo_pickup"))

        db.commit()

        flash(
            "Donor notified successfully by SMS and dashboard."
        )
        return redirect(url_for("ngo_pickup"))

    except Exception as error:
        if db:
            db.rollback()

        print("NOTIFY DONOR ERROR:", error)
        flash("Could not notify donor. Please check the server terminal.")
        return redirect(url_for("ngo_pickup"))

    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()



# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )