
import streamlit as st
import sqlite3
import hashlib
import secrets
import json
import pandas as pd
from datetime import datetime

# ================= CONFIG =================

st.set_page_config(
    page_title="Personalised Learning System",
    page_icon="🎓",
    layout="wide"
)

DB = "learning.db"

# ================= DESIGN =================

st.markdown("""
<style>
.stTextInput input::placeholder,
.stTextArea textarea::placeholder {
    color: #64748B !important;
    opacity: 1 !important;
}

div[data-baseweb="select"] *,
ul[data-baseweb="menu"] *,
li[role="option"] {
    color: #142B4A !important;
}

.stCaption,
[data-testid="stCaptionContainer"] p,
small {
    color: #475569 !important;
}

[data-testid="stWidgetLabel"] p {
    color: #142B4A !important;
    font-weight: 600 !important;
}

[data-testid="stDataFrame"] {
    background-color: #FFFFFF !important;
}

.stProgress > div > div > div {
    background-color: #1769AA !important;
}

[data-testid="stAlert"] p {
    color: #142B4A !important;
}

section[data-testid="stSidebar"] button {
    background-color: #1769AA !important;
    color: #FFFFFF !important;
}

.main-title {
    font-size: 30px;
    font-weight: 700;
    color: #142B4A;
}

.subtitle {
    font-size: 17px;
    color: #64748B;
    margin-bottom: 20px;
}
</style>
""", unsafe_allow_html=True)


# ================= DATABASE =================

def connect():
    return sqlite3.connect(DB)


def initialise():

    conn = connect()
    c = conn.cursor()

    # USERS TABLE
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

    # SUBJECTS TABLE
    c.execute("""
    CREATE TABLE IF NOT EXISTS subjects(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT,
        active INTEGER DEFAULT 1,
        created_by INTEGER
    )
    """)

    # QUESTIONS TABLE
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
        difficulty INTEGER,
        FOREIGN KEY(subject_id) REFERENCES subjects(id)
    )
    """)

    # RESULTS TABLE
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

    # ================= DATABASE MIGRATION =================

    result_columns = {
        row[1] for row in c.execute(
            "PRAGMA table_info(results)"
        ).fetchall()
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

        if column not in result_columns:
            c.execute(
                f"ALTER TABLE results ADD COLUMN {column} {data_type}"
            )

    # Recover student IDs from older database versions
    if "student_id" not in result_columns:

        if "user_id" in result_columns:
            c.execute("""
            UPDATE results
            SET student_id = user_id
            WHERE student_id IS NULL
            """)

        elif "student_email" in result_columns:
            c.execute("""
            UPDATE results
            SET student_id = (
                SELECT id
                FROM users
                WHERE lower(users.email) =
                      lower(results.student_email)
                LIMIT 1
            )
            WHERE student_id IS NULL
            """)

    conn.commit()
    conn.close()


initialise()


# ================= PASSWORD SECURITY =================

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


# ================= SESSION =================

if "user" not in st.session_state:
    st.session_state.user = None

if "assessment" not in st.session_state:
    st.session_state.assessment = None


# ================= AUTHENTICATION =================

def register(name, email, password, role):

    conn = connect()
    c = conn.cursor()

    hashed, salt = hash_password(password)

    approved = 1 if role == "Student" else 0

    try:
        c.execute("""
        INSERT INTO users(name,email,password,salt,role,approved)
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
    c = conn.cursor()

    c.execute(
        "SELECT * FROM users WHERE email=?",
        (email.strip().lower(),)
    )

    user = c.fetchone()
    conn.close()

    if not user:
        return None, "Account not found."

    if not verify_password(password, user[3], user[4]):
        return None, "Incorrect password."

    if not user[6]:
        return None, "Teacher account awaiting admin approval."

    return {
        "id": user[0],
        "name": user[1],
        "email": user[2],
        "role": user[5]
    }, None


# ================= SUBJECT MANAGEMENT =================

def get_subjects(active_only=True):

    conn = connect()

    query = "SELECT id,name,description,active FROM subjects"

    if active_only:
        query += " WHERE active=1"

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


def add_question(subject_id, topic, concept, question,
                 options, answer, explanation, difficulty):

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


# ================= ASSESSMENT ENGINE =================

def load_questions(subject_id):

    conn = connect()

    df = pd.read_sql_query(
        "SELECT * FROM questions WHERE subject_id=?",
        conn,
        params=(subject_id,)
    )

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


# ================= LOGIN PAGE =================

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
        "Login",
        "Create Account",
        "Administrator"
    ])

    with admin_tab:
        admin_page()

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

        email = st.text_input(
            "Email address",
            key="reg_email"
        )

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

                success = register(
                    name,
                    email,
                    password,
                    role
                )

                if success:

                    if role == "Teacher":
                        st.success(
                            "Registration successful. "
                            "An administrator must approve your account."
                        )
                    else:
                        st.success(
                            "Account created. You can now log in."
                        )

                else:
                    st.error("This email is already registered.")


# ================= STUDENT DASHBOARD =================

def student_dashboard():

    user = st.session_state.user

    st.markdown(
        f'<div class="main-title">Welcome, {user["name"]} 👋</div>',
        unsafe_allow_html=True
    )

    st.caption("Your personal learning space")

    conn = connect()

    history = pd.read_sql_query("""
    SELECT r.*,s.name AS subject
    FROM results r
    JOIN subjects s ON r.subject_id=s.id
    WHERE r.student_id=?
    ORDER BY r.id DESC
    """, conn, params=(user["id"],))

    conn.close()

    a, b, c = st.columns(3)

    a.metric("Assessments", len(history))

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

    st.subheader("Choose your subject")

    subjects = get_subjects()

    if subjects.empty:
        st.info("No subjects have been added by teachers yet.")
        return

    selected = st.selectbox(
        "Select a subject",
        subjects["name"].tolist()
    )

    subject_id = int(
        subjects[subjects["name"] == selected]["id"].iloc[0]
    )

    if st.button("Start Assessment", type="primary"):

        question_list = load_questions(subject_id)

        if not question_list:
            st.warning("No approved questions are available.")

        else:

            st.session_state.assessment = {
                "subject_id": subject_id,
                "questions": question_list,
                "used": [],
                "answers": [],
                "difficulty": 1,
                "current": None,
                "finished": False
            }

            st.rerun()

    if not history.empty:

        st.subheader("Previous assessments")

        st.dataframe(
            history[[
                "subject",
                "score",
                "total",
                "accuracy",
                "date"
            ]],
            use_container_width=True
        )

        st.subheader("Your progress")

        st.line_chart(
            history.iloc[::-1].set_index("date")["accuracy"]
        )


# ================= ASSESSMENT PAGE =================

def assessment_page():

    data = st.session_state.assessment

    if not data:
        return

    if data["finished"]:

        st.success("Assessment completed!")

        score = sum(
            x["correct"] for x in data["answers"]
        )

        total = len(data["answers"])

        st.metric("Your score", f"{score}/{total}")

        st.metric(
            "Accuracy",
            f"{score / total * 100:.1f}%"
            if total else "0%"
        )

        if total:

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

                st.write(
                    f"**{concept}: {mastery:.1f}%**"
                )

                st.progress(int(mastery))

        if st.button("Return to Dashboard"):

            st.session_state.assessment = None
            st.rerun()

        return

    remaining = [
        q for q in data["questions"]
        if q["id"] not in data["used"]
    ]

    if not remaining or len(data["answers"]) >= 10:

        save_result(
            st.session_state.user["id"],
            data["subject_id"],
            data["answers"]
        )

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

    st.progress(
        len(data["answers"]) /
        min(10, len(data["questions"]))
    )

    st.caption(
        f"Question {len(data['answers']) + 1} | "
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

    with st.form("answer_form"):

        selected = st.radio(
            "Choose your answer",
            options,
            index=None
        )

        submitted = st.form_submit_button(
            "Submit Answer",
            use_container_width=True
        )

    if submitted:

        if selected is None:
            st.warning("Choose an answer first.")
            return

        correct = selected == q["answer"]

        data["answers"].append({
            "concept": q["concept"],
            "correct": correct
        })

        data["used"].append(q["id"])

        if correct:

            data["difficulty"] = min(
                3,
                data["difficulty"] + 1
            )

            st.success(
                "Correct! " + str(q["explanation"])
            )

        else:

            data["difficulty"] = max(
                1,
                data["difficulty"] - 1
            )

            st.error(
                "Correct answer: " + str(q["answer"])
            )

            st.info(q["explanation"])

        data["current"] = None

        st.rerun()


# ================= TEACHER DASHBOARD =================

def teacher_dashboard():

    user = st.session_state.user

    st.markdown(
        '<div class="main-title">Teacher Dashboard 👩‍🏫</div>',
        unsafe_allow_html=True
    )

    st.caption(f"Welcome, {user['name']}")

    tabs = st.tabs([
        "Overview",
        "Manage Subjects",
        "Manage Questions",
        "Student Analytics"
    ])

    # -------- OVERVIEW --------

    with tabs[0]:

        subjects = get_subjects()

        conn = connect()

        students = pd.read_sql_query(
            "SELECT id,name,email FROM users WHERE role='Student'",
            conn
        )

        results = pd.read_sql_query(
            "SELECT * FROM results",
            conn
        )

        conn.close()

        x, y, z = st.columns(3)

        x.metric("Subjects", len(subjects))
        y.metric("Students", len(students))
        z.metric("Assessments", len(results))

        st.subheader("Available subjects")

        st.dataframe(
            subjects,
            use_container_width=True
        )

    # -------- SUBJECT MANAGEMENT --------

    with tabs[1]:

        st.subheader("Add a new subject")

        name = st.text_input(
            "Subject name",
            key="new_subject"
        )

        description = st.text_area(
            "Subject description"
        )

        if st.button("Add Subject"):

            if name.strip():

                if add_subject(
                    name,
                    description,
                    user["id"]
                ):

                    st.success("Subject added successfully.")
                    st.rerun()

                else:
                    st.error("Subject already exists.")

            else:
                st.error("Enter a subject name.")

        st.divider()

        st.subheader("Existing subjects")

        subjects = get_subjects(active_only=False)

        for _, subject in subjects.iterrows():

            col1, col2 = st.columns([3, 1])

            col1.write(
                f"**{subject['name']}** — {subject['description']}"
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

    # -------- QUESTION MANAGEMENT --------

    with tabs[2]:

        st.subheader("Create questions")

        subjects = get_subjects()

        if subjects.empty:

            st.warning("Add a subject first.")

        else:

            subject = st.selectbox(
                "Subject",
                subjects["name"].tolist(),
                key="question_subject"
            )

            subject_id = int(
                subjects[
                    subjects["name"] == subject
                ]["id"].iloc[0]
            )

            topic = st.text_input("Topic")
            concept = st.text_input("Concept")

            question = st.text_area("Question")

            options = []

            for letter in ["A", "B", "C", "D"]:

                options.append(
                    st.text_input(
                        f"Option {letter}",
                        key=f"option_{letter}"
                    )
                )

            answer = st.selectbox(
                "Correct answer",
                options if all(options)
                else ["Enter all options first"]
            )

            explanation = st.text_area(
                "Answer explanation"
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

                    st.success("Question saved.")
                    st.rerun()

                else:
                    st.error("Complete all question fields.")

    # -------- ANALYTICS --------

    with tabs[3]:

        conn = connect()

        df = pd.read_sql_query("""
        SELECT u.name, s.name AS subject,
        r.score,r.total,r.accuracy,r.date
        FROM results r
        JOIN users u ON r.student_id=u.id
        JOIN subjects s ON r.subject_id=s.id
        ORDER BY r.id DESC
        """, conn)

        conn.close()

        if df.empty:

            st.info("No assessment records yet.")

        else:

            st.metric(
                "Average student accuracy",
                f"{df['accuracy'].mean():.1f}%"
            )

            st.dataframe(
                df,
                use_container_width=True
            )

            st.subheader("Performance by subject")

            performance = (
                df.groupby("subject")["accuracy"]
                .mean()
            )

            st.bar_chart(performance)

            st.subheader("Students needing support")

            support = df[df["accuracy"] < 50]

            if not support.empty:
                st.dataframe(
                    support,
                    use_container_width=True
                )
            else:
                st.success(
                    "No low-scoring assessments found."
                )


# ================= ADMIN APPROVAL =================

def admin_page():

    st.subheader("Teacher account approvals")

    try:
        admin_key = st.secrets.get("ADMIN_KEY", "")
    except FileNotFoundError:
        admin_key = ""

    entered = st.text_input(
        "Administrator key",
        type="password",
        key="admin_key_input"
    )

    if not admin_key:

        st.warning(
            "Administrator key is not configured."
        )

        return

    if not secrets.compare_digest(
        entered.encode(),
        admin_key.encode()
    ):

        st.info(
            "Enter the administrator key to continue."
        )

        return

    conn = connect()

    pending = pd.read_sql_query("""
    SELECT id,name,email
    FROM users
    WHERE role='Teacher' AND approved=0
    """, conn)

    conn.close()

    if pending.empty:

        st.success("No pending teacher accounts.")
        return

    for _, teacher in pending.iterrows():

        st.write(
            f"**{teacher['name']}** — {teacher['email']}"
        )

        if st.button(
            "Approve teacher",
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


# ================= MAIN =================

if st.session_state.user is None:

    auth_page()

else:

    user = st.session_state.user

    with st.sidebar:

        st.title("🎓 Learning System")

        st.write(user["name"])
        st.caption(user["role"])

        if st.button(
            "Logout",
            use_container_width=True
        ):

            st.session_state.user = None
            st.session_state.assessment = None
            st.rerun()

        if user["role"] == "Teacher":

            page = st.radio(
                "Navigation",
                ["Dashboard", "Administrator"]
            )

        else:
            page = "Dashboard"

    if user["role"] == "Student":

        if st.session_state.assessment:
            assessment_page()
        else:
            student_dashboard()

    elif user["role"] == "Teacher":

        if page == "Dashboard":
            teacher_dashboard()
        else:
            admin_page()
