import os
import sqlite3
import uuid

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename


# ==============================
# PROJECT DIRECTORIES
# ==============================

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

TEMPLATE_DIR = os.path.join(
    BASE_DIR, "frontend", "Templates"
)

STATIC_DIR = os.path.join(
    BASE_DIR, "frontend", "static"
)

UPLOAD_DIR = os.path.join(
    BASE_DIR, "frontend", "uploads"
)

DATABASE_DIR = os.path.join(
    BASE_DIR, "database"
)

DATABASE = os.path.join(
    DATABASE_DIR, "civicflow.db"
)

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DATABASE_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)


# ==============================
# FLASK APP
# ==============================

app = Flask(
    __name__,
    template_folder=TEMPLATE_DIR,
    static_folder=STATIC_DIR
)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "civicflow-development-secret"
)

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


# ==============================
# DATABASE
# ==============================

def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():

    with get_db() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                location TEXT NOT NULL,
                image TEXT NOT NULL,
                detection TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)


# ==============================
# IMAGE VALIDATION
# ==============================

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def detect_image(image_path):

    try:
        from PIL import Image

        with Image.open(image_path) as img:
            img.verify()

        return "Image uploaded and verified successfully."

    except Exception:
        return "Image uploaded, but could not be processed."


# ==============================
# DEFAULT ROUTE
# ==============================

@app.route("/")
def index():
    return redirect(url_for("login"))


# ==============================
# REGISTER
# ==============================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        if not username or not email or len(password) < 6:

            flash("Invalid user details! Please create an account first.")

            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        try:

            with get_db() as db:

                db.execute(
                    """
                    INSERT INTO users (username, email, password)
                    VALUES (?, ?, ?)
                    """,
                    (username, email, hashed_password)
                )

            flash("Account created successfully. Please login.")

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash("Email already registered.")

            return redirect(url_for("register"))

    return render_template("register.html")


# ==============================
# LOGIN
# ==============================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        with get_db() as db:

            user = db.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

        if user and check_password_hash(
            user["password"], password
        ):

            session["user_id"] = user["id"]
            session["username"] = user["username"]

            return redirect(url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")


# ==============================
# HOME
# ==============================

@app.route("/home")
def home():

    if "user_id" not in session:

        return redirect(url_for("login"))

    return render_template(
        "home.html",
        username=session.get("username")
    )


# ==============================
# IMAGE DETECTION / COMPLAINT
# ==============================

@app.route("/image-detection", methods=["GET", "POST"])
def image_detection():

    if "user_id" not in session:

        return redirect(url_for("login"))

    if request.method == "POST":

        category = request.form.get(
            "category", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        location = request.form.get(
            "location", ""
        ).strip()

        image = request.files.get("image")

        if not category or not description or not location:

            flash("Please fill all complaint details.")

            return redirect(url_for("image_detection"))

        if image is None or image.filename == "":

            flash("Please select an image.")

            return redirect(url_for("image_detection"))

        if not allowed_file(image.filename):

            flash("Only JPG, JPEG, PNG and WEBP files are allowed.")

            return redirect(url_for("image_detection"))

        filename = (
            str(uuid.uuid4())
            + "_"
            + secure_filename(image.filename)
        )

        image_path = os.path.join(
            UPLOAD_DIR, filename
        )

        image.save(image_path)

        detection = detect_image(image_path)

        with get_db() as db:

            db.execute(
                """
                INSERT INTO complaints
                (user_id, category, description, location, image, detection)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session["user_id"],
                    category,
                    description,
                    location,
                    filename,
                    detection
                )
            )

        return render_template(
            "thankyou.html",
            category=category,
            detection=detection
        )

    return render_template("image_detection.html")


# ==============================
# LOGOUT
# ==============================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==============================
# START APPLICATION
# ==============================

if __name__ == "__main__":

    create_tables()

    print("CivicFlow AI is running!")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )