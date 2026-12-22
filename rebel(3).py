
import streamlit as st
import sqlite3
import hashlib
import secrets
import json
import pandas as pd
from datetime import datetime

# ==================================================
# CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Personalised Learning System",
    page_icon="🎓",
    layout="wide"
)

DB = "learning.db"

STARTER_SUBJECTS = [
    ("Mathematics", "Learn mathematical concepts and problem-solving."),
    ("Science", "Explore scientific concepts and principles."),
    ("Geography", "Learn about Earth, places, environments and people."),
    ("Digital Logic", "Learn logic gates, Boolean algebra and digital circuits."),
    ("Algebra", "Understand variables, equations and algebraic expressions."),
    ("Geometry and Probability", "Explore shapes, measurements and probability.")
]

# ==================================================
# WHITE BACKGROUND + BLACK TEXT DESIGN
# ==================================================

st.markdown("""
<style>

/* Main application */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"] {
    background-color: #FFFFFF !important;
    color: #000000 !important;
}

/* All general text */
html, body, p, span, label, li,
div, h1, h2, h3, h4, h5, h6,
.stMarkdown, .stCaption {
    color: #000000 !important;
}

/* Main headings */
.main-title {
    font-size: 30px;
    font-weight: 750;
    color: #000000 !important;
}

.subtitle {
    color: #000000 !important;
    font-size: 16px;
}

/* Sidebar */
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] > div {
    background-color: #FFFFFF !important;
    color: #000000 !important;
}

/* Input fields */
.stTextInput input,
.stTextArea textarea,
.stNumberInput input,
.stDateInput input {
    background-color: #FFFFFF !important;
    color: #000000 !important;
    border: 1px solid #777777 !important;
}

/* Dropdowns and selected values */
.stSelectbox div,
.stMultiSelect div,
.stSelectSlider div {
    color: #000000 !important;
}

/* Buttons */
.stButton button,
.stDownloadButton button,
.stFormSubmitButton button {
    background-color: #FFFFFF !important;
    color: #000000 !important;
    border: 1px solid #000000 !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
}

/* Button hover */
.stButton button:hover,
.stDownloadButton button:hover,
.stFormSubmitButton button:hover {
    background-color: #EEEEEE !important;
    color: #000000 !important;
    border: 1px solid #000000 !important;
}

/* Metrics */
[data-testid="stMetric"] {
    background-color: #FFFFFF !important;
    padding: 16px;
    border-radius: 12px;
    border: 1px solid #000000 !important;
}

[data-testid="stMetricLabel"],
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"] {
    color: #000000 !important;
}

/* Tables */
[data-testid="stDataFrame"],
[data-testid="stTable"] {
    background-color: #FFFFFF !important;
    color: #000000 !important;
}

/* Tabs */
button[data-baseweb="tab"] {
    color: #000000 !important;
}

/* Radio buttons and checkboxes */
.stRadio label,
.stCheckbox label {
    color: #000000 !important;
}

/* Expanders and containers */
[data-testid="stExpander"],
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF !important;
    border-color: #777777 !important;
}

/* Alerts */
[data-testid="stAlert"] {
    background-color: #FFFFFF !important;
    color: #000000 !important;
}

/* Links */
a {
    color: #000000 !important;
}

/* Horizontal lines */
hr {
    border-color: #CCCCCC !important;
}

</style>
""", unsafe_allow_html=True)


# ==================================================
# DATABASE
# ==================================================

def connect():
    return sqlite3.connect(DB)


def initialise():

    conn = connect()
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        salt TEXT NOT NULL,
        role TEXT NOT NULL,
        approved INTEGER DEFAULT 1
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS subjects(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT,
        active INTEGER DEFAULT 1,
        created_by INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject_id INTEGER,
        topic TEXT,
        concept TEXT,
        question TEXT,
        option_a TEXT,
        option_b TEXT,
        option_c TEXT,
        option_d TEXT,
        answer TEXT,
        explanation TEXT,
        difficulty INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS results(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        subject_id INTEGER,
        score INTEGER,
        total INTEGER,
        accuracy REAL,
        concept_data TEXT,
        date TEXT
    )
    """)

    # Migrate older results tables
    old_columns = {
        row[1] for row in
        c.execute("PRAGMA table_info(results)").fetchall()
    }

    required_columns = {
        "student_id": "INTEGER",
        "subject_id": "INTEGER",
        "score": "INTEGER",
        "total": "INTEGER",
        "accuracy": "REAL",
        "concept_data": "TEXT",
        "date": "TEXT"
    }

    for column, data_type in required_columns.items():
        if column not in old_columns:
            c.execute(
                f"ALTER TABLE results ADD COLUMN {column} {data_type}"
            )

    if "student_id" not in old_columns:

        if "user_id" in old_columns:
            c.execute("""
            UPDATE results
            SET student_id = user_id
            WHERE student_id IS NULL
            """)

        elif "student_email" in old_columns:
            c.execute("""
            UPDATE results
            SET student_id = (
                SELECT id FROM users
                WHERE lower(users.email) =
                      lower(results.student_email)
                LIMIT 1
            )
            WHERE student_id IS NULL
            """)

    # Add starter subjects without creating duplicates
    for name, description in STARTER_SUBJECTS:
        c.execute("""
        INSERT OR IGNORE INTO subjects(
            name, description, active, created_by
        )
        VALUES (?, ?, 1, NULL)
        """, (name, description))

    conn.commit()
    conn.close()


initialise()


# ==================================================
# PASSWORD SECURITY
# ==================================================

def hash_password(password, salt=None):

    if salt is None:
        salt = secrets.token_hex(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        310000
    ).hex()

    return hashed, salt


def verify_password(password, stored, salt):

    hashed, _ = hash_password(password, salt)

    return secrets.compare_digest(hashed, stored)


# ==================================================
# SESSION STATE
# ==================================================

defaults = {
    "user": None,
    "assessment": None,
    "page": "Dashboard",
    "test_started": False,
    "selected_subject": None,
    "student_nav": "Dashboard",
    "teacher_nav": "Dashboard",
    "pending_page": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# Process navigation requests before creating the sidebar radio
if st.session_state.pending_page:
    if st.session_state.user:
        if st.session_state.user["role"] == "Student":
            st.session_state.student_nav = st.session_state.pending_page
        else:
            st.session_state.teacher_nav = st.session_state.pending_page

    st.session_state.pending_page = None


# ==================================================
# AUTHENTICATION
# ==================================================

def register(name, email, password, role):

    conn = connect()

    hashed, salt = hash_password(password)
    approved = 1 if role == "Student" else 0

    try:
        conn.execute("""
        INSERT INTO users(
            name,email,password,salt,role,approved
        )
        VALUES(?,?,?,?,?,?)
        """, (
            name.strip(),
            email.strip().lower(),
            hashed,
            salt,
            role,
            approved
        ))

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


def login(email, password):

    conn = connect()

    user = conn.execute(
        "SELECT * FROM users WHERE email=?",
        (email.strip().lower(),)
    ).fetchone()

    conn.close()

    if not user:
        return None, "Account not found."

    if not verify_password(password, user[3], user[4]):
        return None, "Incorrect password."

    if not user[6]:
        return None, "Your teacher account is awaiting approval."

    return {
        "id": user[0],
        "name": user[1],
        "email": user[2],
        "role": user[5]
    }, None


# ==================================================
# SUBJECT FUNCTIONS
# ==================================================

def get_subjects(active_only=True):

    conn = connect()

    query = """
    SELECT id,name,description,active,created_by
    FROM subjects
    """

    if active_only:
        query += " WHERE active=1"

    query += " ORDER BY name"

    df = pd.read_sql_query(query, conn)
    conn.close()

    return df


def add_subject(name, description, teacher_id):

    conn = connect()

    try:
        conn.execute("""
        INSERT INTO subjects(name,description,created_by)
        VALUES(?,?,?)
        """, (name.strip(), description, teacher_id))

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


# ==================================================
# QUESTION BANK
# ==================================================

def add_question(
    subject_id, topic, concept, question,
    options, answer, explanation, difficulty
):

    conn = connect()

    conn.execute("""
    INSERT INTO questions(
        subject_id,topic,concept,question,
        option_a,option_b,option_c,option_d,
        answer,explanation,difficulty
    )
    VALUES(?,?,?,?,?,?,?,?,?,?,?)
    """, (
        subject_id,
        topic,
        concept,
        question,
        options[0],
        options[1],
        options[2],
        options[3],
        answer,
        explanation,
        difficulty
    ))

    conn.commit()
    conn.close()


def get_questions(subject_id=None):

    conn = connect()

    if subject_id:
        df = pd.read_sql_query("""
        SELECT q.*,s.name AS subject
        FROM questions q
        JOIN subjects s ON q.subject_id=s.id
        WHERE q.subject_id=?
        ORDER BY q.id DESC
        """, conn, params=(subject_id,))
    else:
        df = pd.read_sql_query("""
        SELECT q.*,s.name AS subject
        FROM questions q
        JOIN subjects s ON q.subject_id=s.id
        ORDER BY q.id DESC
        """, conn)

    conn.close()
    return df


def delete_question(question_id):

    conn = connect()

    conn.execute(
        "DELETE FROM questions WHERE id=?",
        (int(question_id),)
    )

    conn.commit()
    conn.close()


# ==================================================
# ADAPTIVE ASSESSMENT ENGINE
# ==================================================

def load_questions(subject_id, topic=None):

    conn = connect()

    if topic and topic != "All Topics":

        df = pd.read_sql_query("""
        SELECT * FROM questions
        WHERE subject_id=? AND topic=?
        """, conn, params=(subject_id, topic))

    else:

        df = pd.read_sql_query("""
        SELECT * FROM questions
        WHERE subject_id=?
        """, conn, params=(subject_id,))

    conn.close()

    return df.to_dict("records")


def select_question(available, history, difficulty):

    if not available:
        return None

    concept_accuracy = {}

    for item in history:

        concept = item["concept"]

        if concept not in concept_accuracy:
            concept_accuracy[concept] = [0, 0]

        concept_accuracy[concept][1] += 1

        if item["correct"]:
            concept_accuracy[concept][0] += 1

    if concept_accuracy:

        weakest = min(
            concept_accuracy,
            key=lambda x:
            concept_accuracy[x][0] /
            concept_accuracy[x][1]
        )

        matching = [
            q for q in available
            if q["concept"] == weakest
        ]

        if matching:
            available = matching

    return min(
        available,
        key=lambda q: abs(q["difficulty"] - difficulty)
    )


def save_result(student_id, subject_id, answers):

    total = len(answers)
    score = sum(x["correct"] for x in answers)

    accuracy = score / total * 100 if total else 0

    concept_data = {}

    for item in answers:

        concept = item["concept"]

        if concept not in concept_data:
            concept_data[concept] = {
                "attempts": 0,
                "correct": 0
            }

        concept_data[concept]["attempts"] += 1
        concept_data[concept]["correct"] += int(item["correct"])

    conn = connect()

    conn.execute("""
    INSERT INTO results(
        student_id,subject_id,score,total,
        accuracy,concept_data,date
    )
    VALUES(?,?,?,?,?,?,?)
    """, (
        student_id,
        subject_id,
        score,
        total,
        accuracy,
        json.dumps(concept_data),
        datetime.now().strftime("%Y-%m-%d %H:%M")
    ))

    conn.commit()
    conn.close()


def get_student_results(student_id):

    conn = connect()

    df = pd.read_sql_query("""
    SELECT r.*,s.name AS subject
    FROM results r
    JOIN subjects s ON r.subject_id=s.id
    WHERE r.student_id=?
    ORDER BY r.id DESC
    """, conn, params=(student_id,))

    conn.close()

    return df


# ==================================================
# LOGIN AND REGISTRATION PAGE
# ==================================================

def auth_page():

    st.markdown(
        '<div class="main-title">🎓 Personalised Learning System</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="subtitle">Learn smarter. Improve continuously.</div>',
        unsafe_allow_html=True
    )

    login_tab, register_tab, admin_tab = st.tabs([
        "Login", "Create Account", "Administrator"
    ])

    with login_tab:

        st.subheader("Welcome back")

        email = st.text_input("Email", key="login_email")

        password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button("Login", use_container_width=True):

            user, error = login(email, password)

            if error:
                st.error(error)
            else:
                st.session_state.user = user
                st.rerun()

    with register_tab:

        st.subheader("Create your account")

        name = st.text_input("Full name", key="reg_name")
        email = st.text_input("Email address", key="reg_email")

        password = st.text_input(
            "Create password",
            type="password",
            key="reg_password"
        )

        confirm = st.text_input(
            "Confirm password",
            type="password",
            key="reg_confirm"
        )

        role = st.selectbox(
            "Register as",
            ["Student", "Teacher"]
        )

        if st.button("Register", use_container_width=True):

            if not name.strip() or not email.strip():
                st.error("Enter your name and email.")

            elif len(password) < 8:
                st.error("Password must contain at least 8 characters.")

            elif password != confirm:
                st.error("Passwords do not match.")

            else:

                if register(name, email, password, role):

                    if role == "Teacher":
                        st.success(
                            "Registration successful. "
                            "Wait for administrator approval."
                        )
                    else:
                        st.success("Account created. Please log in.")

                else:
                    st.error("Email already registered.")

    with admin_tab:
        admin_page()


# ==================================================
# STUDENT DASHBOARD
# ==================================================

def student_dashboard():

    user = st.session_state.user
    history = get_student_results(user["id"])

    st.markdown(
        f'<div class="main-title">Welcome, {user["name"]} 👋</div>',
        unsafe_allow_html=True
    )

    st.caption("Your personal learning space")

    a, b, c = st.columns(3)

    a.metric("Completed Tests", len(history))

    b.metric(
        "Average Accuracy",
        f"{history['accuracy'].mean():.1f}%"
        if not history.empty else "0%"
    )

    c.metric(
        "Best Accuracy",
        f"{history['accuracy'].max():.1f}%"
        if not history.empty else "0%"
    )

    st.divider()

    st.subheader("Continue learning")

    subjects = get_subjects()

    if subjects.empty:
        st.info("No subjects are available yet.")
        return

    cols = st.columns(2)

    for index, (_, subject) in enumerate(subjects.iterrows()):

        with cols[index % 2]:

            with st.container(border=True):

                st.subheader(subject["name"])
                st.write(subject["description"] or "Explore this subject.")

                if st.button(
                    "Start learning",
                    key=f"start_{subject['id']}"
                ):
                    st.session_state.selected_subject = int(subject["id"])
                    st.session_state.pending_page = "Take Test"
                    st.rerun()

    st.divider()

    st.subheader("Recent activity")

    if history.empty:
        st.info("You haven't completed any tests yet.")
    else:
        st.dataframe(
            history[[
                "subject", "score", "total", "accuracy", "date"
            ]].head(5),
            use_container_width=True
        )


# ==================================================
# STUDENT TESTING PAGE
# ==================================================

def testing_page():

    st.title("📝 Take an Assessment")

    subjects = get_subjects()

    if subjects.empty:
        st.warning("No subjects are available.")
        return

    subject_names = subjects["name"].tolist()

    default_subject = st.session_state.get("selected_subject")

    default_index = 0

    if default_subject is not None:
        matches = subjects.index[
            subjects["id"] == default_subject
        ].tolist()

        if matches:
            default_index = matches[0]

    selected_subject = st.selectbox(
        "Choose subject",
        subject_names,
        index=default_index,
        key="test_subject"
    )

    subject_id = int(
        subjects[
            subjects["name"] == selected_subject
        ]["id"].iloc[0]
    )

    all_questions = load_questions(subject_id)

    if not all_questions:
        st.info("No questions have been added for this subject.")
        return

    topics = sorted(set(q["topic"] for q in all_questions))

    selected_topic = st.selectbox(
        "Choose topic",
        ["All Topics"] + topics
    )

    available_questions = load_questions(
        subject_id,
        selected_topic
    )

    st.caption(
        f"{len(available_questions)} questions available."
    )

    if not available_questions:
        st.warning("No questions available for this topic.")
        return

    st.divider()

    number = st.select_slider(
        "Number of questions",
        options=list(range(
            1,
            min(10, len(available_questions)) + 1
        )),
        value=min(5, len(available_questions))
    )

    st.write(
        "The assessment adjusts the difficulty of upcoming "
        "questions based on your answers."
    )

    if st.button("Begin Assessment", type="primary"):

        st.session_state.assessment = {
            "subject_id": subject_id,
            "questions": available_questions,
            "used": [],
            "answers": [],
            "difficulty": 1,
            "current": None,
            "finished": False,
            "limit": number,
            "saved": False
        }

        st.session_state.test_started = True
        st.rerun()


def run_assessment():

    data = st.session_state.assessment

    if not data:
        return

    if data["finished"]:

        st.success("Assessment completed!")

        score = sum(
            item["correct"] for item in data["answers"]
        )

        total = len(data["answers"])

        accuracy = score / total * 100 if total else 0

        st.metric("Score", f"{score}/{total}")
        st.metric("Accuracy", f"{accuracy:.1f}%")

        st.subheader("Concept performance")

        concept_data = {}

        for item in data["answers"]:

            concept = item["concept"]

            if concept not in concept_data:
                concept_data[concept] = [0, 0]

            concept_data[concept][1] += 1
            concept_data[concept][0] += int(item["correct"])

        for concept, values in concept_data.items():

            mastery = values[0] / values[1] * 100

            st.write(f"**{concept} — {mastery:.1f}%**")
            st.progress(int(mastery))

        st.info(
            "Your results have been saved to your learning history."
        )

        if st.button("Return to Dashboard"):

            st.session_state.assessment = None
            st.session_state.test_started = False
            st.session_state.pending_page = "Dashboard"
            st.rerun()

        return

    remaining = [
        q for q in data["questions"]
        if q["id"] not in data["used"]
    ]

    if (
        not remaining
        or len(data["answers"]) >= data["limit"]
    ):

        if not data["saved"]:

            save_result(
                st.session_state.user["id"],
                data["subject_id"],
                data["answers"]
            )

            data["saved"] = True

        data["finished"] = True
        st.rerun()

    if data["current"] is None:

        data["current"] = select_question(
            remaining,
            data["answers"],
            data["difficulty"]
        )

    q = data["current"]

    st.subheader("Adaptive Assessment")

    progress = len(data["answers"]) / data["limit"]

    st.progress(progress)

    st.caption(
        f"Question {len(data['answers']) + 1} "
        f"of {data['limit']}"
    )

    st.caption(
        f"Topic: {q['topic']} | "
        f"Concept: {q['concept']} | "
        f"Difficulty: {q['difficulty']}/3"
    )

    st.markdown(f"### {q['question']}")

    options = [
        q["option_a"],
        q["option_b"],
        q["option_c"],
        q["option_d"]
    ]

    with st.form("assessment_answer"):

        selected = st.radio(
            "Select your answer",
            options,
            index=None
        )

        submitted = st.form_submit_button(
            "Submit Answer",
            use_container_width=True
        )

    if submitted:

        if selected is None:
            st.warning("Select an answer.")
            return

        correct = selected == q["answer"]

        data["answers"].append({
            "concept": q["concept"],
            "correct": correct
        })

        data["used"].append(q["id"])

        if correct:
            data["difficulty"] = min(
                3, data["difficulty"] + 1
            )
        else:
            data["difficulty"] = max(
                1, data["difficulty"] - 1
            )

        data["current"] = None
        st.rerun()


# ==================================================
# STUDENT PROGRESS PAGE
# ==================================================

def progress_page():

    st.title("📊 My Progress")

    history = get_student_results(
        st.session_state.user["id"]
    )

    if history.empty:
        st.info("Complete an assessment to see your progress.")
        return

    a, b, c = st.columns(3)

    a.metric("Tests", len(history))

    b.metric(
        "Average Accuracy",
        f"{history['accuracy'].mean():.1f}%"
    )

    c.metric(
        "Highest Accuracy",
        f"{history['accuracy'].max():.1f}%"
    )

    st.subheader("Performance trend")

    chart = history.iloc[::-1].copy()
    chart["Attempt"] = range(1, len(chart) + 1)

    st.line_chart(
        chart.set_index("Attempt")["accuracy"]
    )

    st.subheader("Subject-wise performance")

    performance = history.groupby(
        "subject"
    )["accuracy"].mean()

    st.bar_chart(performance)


# ==================================================
# LEARNING PROFILE
# ==================================================

def learning_profile():

    st.title("🎯 My Learning Profile")

    history = get_student_results(
        st.session_state.user["id"]
    )

    if history.empty:
        st.info("Your learning profile will appear after your first test.")
        return

    concept_totals = {}

    for raw_data in history["concept_data"]:

        if not raw_data:
            continue

        try:
            concepts = json.loads(raw_data)
        except (ValueError, TypeError):
            continue

        for concept, values in concepts.items():

            if concept not in concept_totals:
                concept_totals[concept] = [0, 0]

            concept_totals[concept][0] += values["correct"]
            concept_totals[concept][1] += values["attempts"]

    if not concept_totals:
        st.info("Concept information is not available yet.")
        return

    st.subheader("Concept mastery")

    for concept, values in concept_totals.items():

        mastery = values[0] / values[1] * 100

        st.write(f"**{concept}**")
        st.progress(int(mastery))

        st.caption(
            f"{mastery:.1f}% mastery | "
            f"{values[0]} correct out of {values[1]}"
        )

        if mastery < 50:
            st.warning("Needs more practice.")
        elif mastery < 75:
            st.info("Developing understanding.")
        else:
            st.success("Strong performance.")


# ==================================================
# TEST HISTORY
# ==================================================

def test_history_page():

    st.title("📚 Test History")

    history = get_student_results(
        st.session_state.user["id"]
    )

    if history.empty:
        st.info("No completed assessments yet.")
        return

    st.dataframe(
        history[[
            "subject", "score", "total",
            "accuracy", "date"
        ]],
        use_container_width=True
    )

    csv = history.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download my test history",
        csv,
        file_name="learning_history.csv",
        mime="text/csv"
    )


# ==================================================
# TEACHER DASHBOARD
# ==================================================

def teacher_dashboard():

    st.title("👩‍🏫 Teacher Dashboard")

    conn = connect()

    students = pd.read_sql_query(
        "SELECT id FROM users WHERE role='Student'",
        conn
    )

    subjects = get_subjects()

    questions = pd.read_sql_query(
        "SELECT id FROM questions",
        conn
    )

    results = pd.read_sql_query(
        "SELECT id FROM results",
        conn
    )

    conn.close()

    a, b, c, d = st.columns(4)

    a.metric("Students", len(students))
    b.metric("Subjects", len(subjects))
    c.metric("Questions", len(questions))
    d.metric("Assessments", len(results))

    st.subheader("Available subjects")

    if not subjects.empty:
        st.dataframe(
            subjects[["name", "description", "active"]],
            use_container_width=True
        )


# ==================================================
# TEACHER SUBJECT MANAGEMENT
# ==================================================

def subject_management():

    st.title("📖 Subject Management")

    user = st.session_state.user

    st.subheader("Add subject")

    name = st.text_input("Subject name")
    description = st.text_area("Description")

    if st.button("Add Subject"):

        if not name.strip():
            st.error("Enter a subject name.")

        elif add_subject(name, description, user["id"]):
            st.success("Subject added.")
            st.rerun()

        else:
            st.error("Subject already exists.")

    st.divider()

    st.subheader("Manage existing subjects")

    subjects = get_subjects(active_only=False)

    if subjects.empty:
        st.info("No subjects have been created.")
        return

    for _, subject in subjects.iterrows():

        col1, col2 = st.columns([3, 1])

        col1.write(
            f"**{subject['name']}** — "
            f"{subject['description'] or ''}"
        )

        if subject["active"]:

            if col2.button(
                "Deactivate",
                key=f"deactivate_{subject['id']}"
            ):

                conn = connect()
                conn.execute(
                    "UPDATE subjects SET active=0 WHERE id=?",
                    (int(subject["id"]),)
                )
                conn.commit()
                conn.close()
                st.rerun()

        else:

            if col2.button(
                "Activate",
                key=f"activate_{subject['id']}"
            ):

                conn = connect()
                conn.execute(
                    "UPDATE subjects SET active=1 WHERE id=?",
                    (int(subject["id"]),)
                )
                conn.commit()
                conn.close()
                st.rerun()


# ==================================================
# TEACHER QUESTION BANK
# ==================================================

def question_bank():

    st.title("📚 Question Bank")

    subjects = get_subjects()

    if subjects.empty:
        st.warning("Create a subject first.")
        return

    subject = st.selectbox(
        "Select subject",
        subjects["name"].tolist(),
        key="bank_subject"
    )

    subject_id = int(
        subjects[
            subjects["name"] == subject
        ]["id"].iloc[0]
    )

    st.subheader("Create a question")

    topic = st.text_input("Topic", key="bank_topic")
    concept = st.text_input("Concept", key="bank_concept")

    question = st.text_area(
        "Question",
        key="bank_question"
    )

    options = []

    for letter in ["A", "B", "C", "D"]:
        options.append(
            st.text_input(
                f"Option {letter}",
                key=f"bank_option_{letter}"
            )
        )

    answer = st.selectbox(
        "Correct answer",
        options if all(options)
        else ["Enter all four options first"]
    )

    explanation = st.text_area(
        "Explanation",
        key="bank_explanation"
    )

    difficulty = st.select_slider(
        "Difficulty",
        options=[1, 2, 3],
        value=1
    )

    if st.button("Save Question"):

        if (
            topic.strip()
            and concept.strip()
            and question.strip()
            and all(options)
            and answer in options
            and explanation.strip()
        ):

            add_question(
                subject_id,
                topic,
                concept,
                question,
                options,
                answer,
                explanation,
                difficulty
            )

            st.success("Question added successfully.")
            st.rerun()

        else:
            st.error("Complete all fields.")

    st.divider()

    st.subheader("Existing questions")

    df = get_questions(subject_id)

    if df.empty:
        st.info("No questions have been added.")
    else:

        st.dataframe(
            df[[
                "topic", "concept", "question", "difficulty"
            ]],
            use_container_width=True
        )

        question_ids = df["id"].tolist()

        delete_id = st.selectbox(
            "Select question to delete",
            question_ids
        )

        if st.button("Delete Selected Question"):

            delete_question(delete_id)
            st.success("Question deleted.")
            st.rerun()


# ==================================================
# TEACHER ASSESSMENT MANAGEMENT
# ==================================================

def assessment_management():

    st.title("📝 Assessment Management")

    subjects = get_subjects()

    if subjects.empty:
        st.info("No subjects available.")
        return

    for _, subject in subjects.iterrows():

        questions = load_questions(int(subject["id"]))

        with st.expander(subject["name"]):

            st.write(f"Total questions: {len(questions)}")

            if questions:

                topic_counts = {}

                for q in questions:
                    topic_counts[q["topic"]] = (
                        topic_counts.get(q["topic"], 0) + 1
                    )

                st.write("Questions by topic:")

                for topic, count in topic_counts.items():
                    st.write(f"- {topic}: {count}")


# ==================================================
# TEACHER ANALYTICS
# ==================================================

def teacher_analytics():

    st.title("📈 Student Analytics")

    conn = connect()

    df = pd.read_sql_query("""
    SELECT
        u.name AS student,
        u.email,
        s.name AS subject,
        r.score,
        r.total,
        r.accuracy,
        r.date
    FROM results r
    JOIN users u ON r.student_id=u.id
    JOIN subjects s ON r.subject_id=s.id
    ORDER BY r.id DESC
    """, conn)

    conn.close()

    if df.empty:
        st.info("No assessment records available.")
        return

    st.metric(
        "Overall student accuracy",
        f"{df['accuracy'].mean():.1f}%"
    )

    st.subheader("Assessment records")
    st.dataframe(df, use_container_width=True)

    st.subheader("Subject performance")

    performance = df.groupby(
        "subject"
    )["accuracy"].mean()

    st.bar_chart(performance)

    st.subheader("Students needing additional support")

    support = df[df["accuracy"] < 50]

    if support.empty:
        st.success("No low-scoring assessments found.")
    else:
        st.dataframe(support, use_container_width=True)

    st.subheader("Student-wise performance")

    student_performance = df.groupby(
        "student"
    )["accuracy"].mean()

    st.bar_chart(student_performance)


# ==================================================
# ADMINISTRATOR
# ==================================================

def admin_page():

    st.title("🔐 Administrator Panel")

    try:
        admin_key = st.secrets.get("ADMIN_KEY", "")
    except FileNotFoundError:
        admin_key = ""

    entered = st.text_input(
        "Administrator key",
        type="password",
        key="administrator_password"
    )

    if not admin_key:
        st.warning("Configure ADMIN_KEY in Streamlit Secrets.")
        return

    if not secrets.compare_digest(
        entered.encode(),
        admin_key.encode()
    ):
        st.info("Enter the administrator key.")
        return

    tabs = st.tabs([
        "Teacher Approvals",
        "User Management"
    ])

    with tabs[0]:

        conn = connect()

        pending = pd.read_sql_query("""
        SELECT id,name,email
        FROM users
        WHERE role='Teacher' AND approved=0
        """, conn)

        conn.close()

        if pending.empty:
            st.success("No pending teacher accounts.")

        for _, teacher in pending.iterrows():

            st.write(
                f"**{teacher['name']}** — {teacher['email']}"
            )

            if st.button(
                "Approve",
                key=f"approve_{teacher['id']}"
            ):

                conn = connect()
                conn.execute(
                    "UPDATE users SET approved=1 WHERE id=?",
                    (int(teacher["id"]),)
                )
                conn.commit()
                conn.close()

                st.success("Teacher approved.")
                st.rerun()

    with tabs[1]:

        conn = connect()

        users = pd.read_sql_query("""
        SELECT id,name,email,role,approved
        FROM users
        """, conn)

        conn.close()

        st.dataframe(users, use_container_width=True)


# ==================================================
# MAIN NAVIGATION
# ==================================================

if st.session_state.user is None:

    auth_page()

else:

    user = st.session_state.user

    with st.sidebar:

        st.title("🎓 Learning System")

        st.write(f"Welcome, {user['name']}")
        st.caption(user["role"])

        st.divider()

        if user["role"] == "Student":

            page = st.radio(
                "Student Navigation",
                [
                    "Dashboard",
                    "Take Test",
                    "My Progress",
                    "Learning Profile",
                    "Test History"
                ],
                key="student_nav"
            )

        else:

            page = st.radio(
                "Teacher Navigation",
                [
                    "Dashboard",
                    "Manage Subjects",
                    "Question Bank",
                    "Assessment Management",
                    "Student Analytics",
                    "Administrator"
                ],
                key="teacher_nav"
            )

        st.divider()

        if st.button("Logout", use_container_width=True):

            st.session_state.user = None
            st.session_state.assessment = None
            st.session_state.test_started = False
            st.session_state.student_nav = "Dashboard"
            st.session_state.teacher_nav = "Dashboard"
            st.rerun()

    # STUDENT PAGES

    if user["role"] == "Student":

        if page != "Take Test":
            st.session_state.assessment = None
            st.session_state.test_started = False

        if page == "Dashboard":
            student_dashboard()

        elif page == "Take Test":

            if st.session_state.get("test_started"):
                run_assessment()
            else:
                testing_page()

        elif page == "My Progress":
            progress_page()

        elif page == "Learning Profile":
            learning_profile()

        elif page == "Test History":
            test_history_page()

    # TEACHER PAGES

    elif user["role"] == "Teacher":

        if page == "Dashboard":
            teacher_dashboard()

        elif page == "Manage Subjects":
            subject_management()

        elif page == "Question Bank":
            question_bank()

        elif page == "Assessment Management":
            assessment_management()

        elif page == "Student Analytics":
            teacher_analytics()

        elif page == "Administrator":
            admin_page()
