import streamlit as st
import sqlite3
import hashlib
import secrets
import json
import random
import pandas as pd
from datetime import datetime
from google import genai

# ==================================================
# CONFIGURATION
# ==================================================
st.set_page_config(page_title="Personalised Learning System", page_icon="🎓", layout="wide")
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
# DESIGN: WHITE BACKGROUND + BLACK TEXT
# ==================================================
st.markdown("""
<style>
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#fff!important;color:#000!important}
html,body,p,span,label,li,div,h1,h2,h3,h4,h5,h6,.stMarkdown,.stCaption{color:#000!important}
section[data-testid="stSidebar"],section[data-testid="stSidebar"]>div{background:#fff!important;color:#000!important}
.stTextInput input,.stTextArea textarea,.stNumberInput input,.stDateInput input{background:#fff!important;color:#000!important;border:1px solid #777!important}
.stSelectbox div,.stMultiSelect div,.stSelectSlider div{color:#000!important}
.stButton button,.stDownloadButton button,.stFormSubmitButton button{background:#fff!important;color:#000!important;border:1px solid #000!important;border-radius:8px!important;font-weight:600!important}
.stButton button:hover,.stDownloadButton button:hover,.stFormSubmitButton button:hover{background:#eee!important;color:#000!important}
[data-testid="stMetric"]{background:#fff!important;padding:16px;border-radius:12px;border:1px solid #000!important}
[data-testid="stMetricLabel"],[data-testid="stMetricValue"],[data-testid="stMetricDelta"]{color:#000!important}
[data-testid="stDataFrame"],[data-testid="stTable"]{background:#fff!important;color:#000!important}
button[data-baseweb="tab"]{color:#000!important}
.stRadio label,.stCheckbox label{color:#000!important}
[data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"]{background:#fff!important;border:1px solid #bbb!important}
[data-testid="stAlert"]{background:#fff!important;color:#000!important;border:1px solid #bbb!important}
a{color:#000!important} hr{border-color:#ccc!important}
/* Consistent dashboard-style cards on student pages */
.activity-card{background:#fff;border:1px solid #111;border-radius:12px;padding:14px 16px;margin:8px 0;color:#000}
.activity-card p,.activity-card span,.activity-card strong{color:#000!important}
.small-muted{color:#333!important;font-size:13px}
</style>
""", unsafe_allow_html=True)

# ==================================================
# DATABASE
# ==================================================
def connect():
    return sqlite3.connect(DB, check_same_thread=False)


def initialise():
    conn = connect()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,salt TEXT NOT NULL,role TEXT NOT NULL,approved INTEGER DEFAULT 1)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subjects(
        id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT UNIQUE NOT NULL,description TEXT,
        active INTEGER DEFAULT 1,created_by INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,subject_id INTEGER,topic TEXT,concept TEXT,
        question TEXT,option_a TEXT,option_b TEXT,option_c TEXT,option_d TEXT,
        answer TEXT,explanation TEXT,difficulty INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS results(
        id INTEGER PRIMARY KEY AUTOINCREMENT,student_id INTEGER,subject_id INTEGER,
        score INTEGER,total INTEGER,accuracy REAL,concept_data TEXT,date TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS student_preferences(
        student_id INTEGER PRIMARY KEY, interests TEXT DEFAULT '', preferred_context TEXT DEFAULT '', updated_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS activities(
        id INTEGER PRIMARY KEY AUTOINCREMENT,student_id INTEGER,subject_id INTEGER,
        activity_type TEXT,details TEXT,created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS assessment_question_records(
        id INTEGER PRIMARY KEY AUTOINCREMENT,result_id INTEGER,question TEXT,topic TEXT,concept TEXT,
        option_a TEXT,option_b TEXT,option_c TEXT,option_d TEXT,correct_answer TEXT,
        student_answer TEXT,is_correct INTEGER,explanation TEXT,difficulty INTEGER)""")

    # Add missing columns to older results tables.
    old_columns = {row[1] for row in c.execute("PRAGMA table_info(results)").fetchall()}
    required = {"student_id":"INTEGER","subject_id":"INTEGER","score":"INTEGER","total":"INTEGER",
                "accuracy":"REAL","concept_data":"TEXT","date":"TEXT"}
    for col, typ in required.items():
        if col not in old_columns:
            c.execute(f"ALTER TABLE results ADD COLUMN {col} {typ}")
    if "student_id" not in old_columns:
        if "user_id" in old_columns:
            c.execute("UPDATE results SET student_id=user_id WHERE student_id IS NULL")
        elif "student_email" in old_columns:
            c.execute("""UPDATE results SET student_id=(SELECT id FROM users
                       WHERE lower(users.email)=lower(results.student_email) LIMIT 1)
                       WHERE student_id IS NULL""")
    for name, description in STARTER_SUBJECTS:
        c.execute("INSERT OR IGNORE INTO subjects(name,description,active,created_by) VALUES(?,?,1,NULL)",
                  (name, description))
    conn.commit()
    conn.close()

initialise()

# ==================================================
# SESSION STATE
# ==================================================
defaults = {"user":None,"assessment":None,"test_started":False,"selected_subject":None,
            "student_nav":"Dashboard","teacher_nav":"Dashboard","pending_page":None}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value
if st.session_state.pending_page and st.session_state.user:
    target = "student_nav" if st.session_state.user["role"] == "Student" else "teacher_nav"
    st.session_state[target] = st.session_state.pending_page
    st.session_state.pending_page = None

# ==================================================
# AUTHENTICATION
# ==================================================
def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000).hex()
    return hashed, salt


def verify_password(password, stored, salt):
    hashed, _ = hash_password(password, salt)
    return secrets.compare_digest(hashed, stored)


def register(name, email, password, role):
    conn = connect()
    hashed, salt = hash_password(password)
    approved = 1 if role == "Student" else 0
    try:
        conn.execute("INSERT INTO users(name,email,password,salt,role,approved) VALUES(?,?,?,?,?,?)",
                     (name.strip(), email.strip().lower(), hashed, salt, role, approved))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def login(email, password):
    conn = connect()
    user = conn.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    conn.close()
    if not user:
        return None, "Account not found."
    if not verify_password(password, user[3], user[4]):
        return None, "Incorrect password."
    if not user[6]:
        return None, "Your teacher account is awaiting administrator approval."
    return {"id":user[0],"name":user[1],"email":user[2],"role":user[5]}, None

# ==================================================
# SUBJECTS, QUESTION BANK AND ACTIVITY DATA
# ==================================================
def get_subjects(active_only=True):
    conn = connect()
    query = "SELECT id,name,description,active,created_by FROM subjects"
    if active_only:
        query += " WHERE active=1"
    df = pd.read_sql_query(query + " ORDER BY name", conn)
    conn.close()
    return df


def add_subject(name, description, teacher_id):
    conn = connect()
    try:
        conn.execute("INSERT INTO subjects(name,description,created_by) VALUES(?,?,?)",
                     (name.strip(), description, teacher_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def add_question(subject_id, topic, concept, question, options, answer, explanation, difficulty):
    conn = connect()
    conn.execute("""INSERT INTO questions(subject_id,topic,concept,question,option_a,option_b,
                 option_c,option_d,answer,explanation,difficulty) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                 (subject_id,topic,concept,question,*options,answer,explanation,int(difficulty)))
    conn.commit()
    conn.close()


def get_questions(subject_id=None):
    conn = connect()
    if subject_id:
        df = pd.read_sql_query("""SELECT q.*,s.name AS subject FROM questions q
            JOIN subjects s ON q.subject_id=s.id WHERE q.subject_id=? ORDER BY q.id DESC""",
            conn, params=(subject_id,))
    else:
        df = pd.read_sql_query("SELECT q.*,s.name AS subject FROM questions q JOIN subjects s ON q.subject_id=s.id ORDER BY q.id DESC", conn)
    conn.close()
    return df


def delete_question(question_id):
    conn = connect()
    conn.execute("DELETE FROM questions WHERE id=?", (int(question_id),))
    conn.commit()
    conn.close()


def log_activity(student_id, subject_id, activity_type, details):
    conn = connect()
    conn.execute("INSERT INTO activities(student_id,subject_id,activity_type,details,created_at) VALUES(?,?,?,?,?)",
                 (student_id, subject_id, activity_type, details,
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()


def get_activities(student_id, limit=30):
    conn = connect()
    df = pd.read_sql_query("""SELECT a.*,s.name AS subject FROM activities a
        LEFT JOIN subjects s ON a.subject_id=s.id WHERE a.student_id=?
        ORDER BY a.id DESC LIMIT ?""", conn, params=(student_id, limit))
    conn.close()
    return df


def save_preferences(student_id, interests, context):
    conn = connect()
    conn.execute("""INSERT INTO student_preferences(student_id,interests,preferred_context,updated_at)
        VALUES(?,?,?,?) ON CONFLICT(student_id) DO UPDATE SET interests=excluded.interests,
        preferred_context=excluded.preferred_context,updated_at=excluded.updated_at""",
        (student_id, interests.strip(), context.strip(), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()


def get_preferences(student_id):
    conn = connect()
    row = conn.execute("SELECT interests,preferred_context FROM student_preferences WHERE student_id=?",
                       (student_id,)).fetchone()
    conn.close()
    return row if row else ("", "")


def get_student_results(student_id):
    conn = connect()
    df = pd.read_sql_query("""SELECT r.*,s.name AS subject FROM results r
        JOIN subjects s ON r.subject_id=s.id WHERE r.student_id=? ORDER BY r.id DESC""",
        conn, params=(student_id,))
    conn.close()
    return df


def get_performance_context(student_id, subject_id):
    """Build a compact prompt context from the student's real past attempts."""
    history = get_student_results(student_id)
    subject_history = history[history["subject_id"] == subject_id] if not history.empty else pd.DataFrame()
    concept_stats = {}
    for raw in (subject_history["concept_data"] if not subject_history.empty else []):
        try:
            parsed = json.loads(raw or "{}")
        except (ValueError, TypeError):
            continue
        for concept, values in parsed.items():
            stats = concept_stats.setdefault(concept, [0, 0])
            stats[0] += int(values.get("correct", 0))
            stats[1] += int(values.get("attempts", 0))
    weak, strong = [], []
    for concept, (correct, attempts) in concept_stats.items():
        pct = (correct / attempts * 100) if attempts else 0
        item = f"{concept}: {pct:.0f}% ({correct}/{attempts})"
        (weak if pct < 65 else strong).append(item)
    recent = subject_history.head(5)
    recent_scores = [f"{float(r.accuracy):.0f}%" for r in recent.itertuples() if pd.notna(r.accuracy)]
    return {"weak_concepts":weak[:8],"strong_concepts":strong[:8],"recent_scores":recent_scores,
            "attempt_count":len(subject_history)}

# ==================================================
# GEMINI QUESTION GENERATION
# ==================================================
def get_gemini_client():
    try:
        api_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        api_key = ""
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def generate_personalised_questions(subject, topic, count, difficulty, interests, context, performance):
    client = get_gemini_client()
    if client is None:
        raise RuntimeError("Gemini API key is missing. Add GEMINI_API_KEY in Streamlit Cloud → Settings → Secrets.")

    model = "gemini-2.5-flash"
    try:
        model = st.secrets.get("GEMINI_MODEL", model)
    except Exception:
        pass

    adaptive_guidance = difficulty
    if difficulty == "Adaptive (recommended)":
        if performance["attempt_count"] == 0:
            adaptive_guidance = "Balanced diagnostic: mix easy and medium, with a few challenging questions."
        elif performance["recent_scores"]:
            latest_score = float(performance["recent_scores"][0].replace("%", ""))
            if latest_score < 50:
                adaptive_guidance = "Start easy and medium, prioritising confidence-building practice."
            elif latest_score < 75:
                adaptive_guidance = "Use mostly medium questions with a few easy and challenging questions."
            else:
                adaptive_guidance = "Use mostly medium and hard questions, including extension questions."

    prompt = f"""
You are an expert school/college educator and assessment designer.
Create exactly {int(count)} original multiple-choice questions for the subject: {subject}.
Requested topic: {topic if topic else 'Choose suitable syllabus-relevant topics for this subject'}.
Requested difficulty: {adaptive_guidance}.
Student interests: {interests or 'Not provided; use relatable everyday examples'}.
Preferred examples/context: {context or 'Choose clear, familiar examples'}.
Student performance from previous assessments in this subject:
- Previous attempts: {performance['attempt_count']}
- Weak concepts to reinforce: {performance['weak_concepts'] or 'Not enough data yet'}
- Strong concepts: {performance['strong_concepts'] or 'Not enough data yet'}
- Recent scores: {performance['recent_scores'] or 'No previous scores'}

Personalisation rules:
1. Use the student's interests as examples or story contexts where educationally appropriate, without changing the actual learning objective.
2. Give extra coverage to weak concepts, but do not make every question about weaknesses.
3. Include some extension questions from strong concepts when suitable.
4. If there is no performance history, create a balanced diagnostic mix at the requested difficulty.
5. Every question must have exactly four distinct options and one unambiguous correct answer.
6. Ensure the correct answer is exactly one of options A, B, C or D (return the letter only).
7. Explanations must briefly explain why the answer is correct.
8. Do not repeat questions within this batch. Keep content accurate, age-appropriate and syllabus-relevant.
9. Difficulty must be an integer from 1 (easy) to 3 (hard).

Return ONLY valid JSON in this exact structure:
{{"questions":[{{"topic":"...","concept":"...","question":"...","options":{{"A":"...","B":"...","C":"...","D":"..."}},"answer":"A","explanation":"...","difficulty":1}}]}}
"""
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={"response_mime_type":"application/json"}
    )
    raw = response.text or ""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise RuntimeError("Gemini did not return valid question data. Please try again.")
        payload = json.loads(raw[start:end+1])

    generated = payload.get("questions", [])
    clean = []
    for item in generated:
        opts = item.get("options", {})
        answer_letter = str(item.get("answer", "")).strip().upper()
        if not all(k in opts for k in ["A", "B", "C", "D"]):
            continue
        if answer_letter not in ["A", "B", "C", "D"]:
            continue
        options = [str(opts[k]).strip() for k in ["A", "B", "C", "D"]]
        if not all(options) or len(set(options)) != 4:
            continue
        question_text = str(item.get("question", "")).strip()
        if not question_text:
            continue
        clean.append({
            "id": secrets.token_hex(8),
            "topic": str(item.get("topic", topic or subject)).strip(),
            "concept": str(item.get("concept", topic or subject)).strip(),
            "question": question_text,
            "option_a": options[0], "option_b": options[1],
            "option_c": options[2], "option_d": options[3],
            "answer": options[ord(answer_letter)-ord("A")],
            "explanation": str(item.get("explanation", "Review the concept and try again.")).strip(),
            "difficulty": max(1, min(3, int(item.get("difficulty", 1))))
        })
    if len(clean) != int(count):
        raise RuntimeError(f"Gemini returned {len(clean)} valid questions instead of {count}. Please generate again.")
    random.shuffle(clean)
    return clean

# ==================================================
# SAVE COMPLETED ASSESSMENT AND ANSWER REVIEW DATA
# ==================================================
def save_result(student_id, subject_id, answers, assessment_mode="AI generated"):
    total = len(answers)
    score = sum(1 for x in answers if x["correct"])
    accuracy = score / total * 100 if total else 0
    concept_data = {}
    for item in answers:
        concept = item["concept"]
        if concept not in concept_data:
            concept_data[concept] = {"attempts":0,"correct":0}
        concept_data[concept]["attempts"] += 1
        concept_data[concept]["correct"] += int(item["correct"])
    conn = connect()
    cur = conn.cursor()
    cur.execute("""INSERT INTO results(student_id,subject_id,score,total,accuracy,concept_data,date)
        VALUES(?,?,?,?,?,?,?)""", (student_id,subject_id,score,total,accuracy,json.dumps(concept_data),
        datetime.now().strftime("%Y-%m-%d %H:%M")))
    result_id = cur.lastrowid
    for item in answers:
        q = item["question_data"]
        cur.execute("""INSERT INTO assessment_question_records(result_id,question,topic,concept,
            option_a,option_b,option_c,option_d,correct_answer,student_answer,is_correct,explanation,difficulty)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (result_id,q["question"],q["topic"],q["concept"],q["option_a"],q["option_b"],
             q["option_c"],q["option_d"],q["answer"],item["student_answer"],int(item["correct"]),
             q["explanation"],q["difficulty"]))
    conn.commit()
    conn.close()
    log_activity(student_id, subject_id, "Assessment completed",
                 f"{assessment_mode}: scored {score}/{total} ({accuracy:.1f}%).")
    return result_id

# ==================================================
# AUTHENTICATION PAGE
# ==================================================
def auth_page():
    st.markdown('<div style="font-size:30px;font-weight:750">🎓 Personalised Learning System</div>', unsafe_allow_html=True)
    st.write("Learn smarter. Improve continuously.")
    login_tab, register_tab, admin_tab = st.tabs(["Login", "Create Account", "Administrator"])
    with login_tab:
        st.subheader("Welcome back")
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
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
        password = st.text_input("Create password", type="password", key="reg_password")
        confirm = st.text_input("Confirm password", type="password", key="reg_confirm")
        role = st.selectbox("Register as", ["Student", "Teacher"])
        if st.button("Register", use_container_width=True):
            if not name.strip() or not email.strip():
                st.error("Enter your name and email.")
            elif len(password) < 8:
                st.error("Password must contain at least 8 characters.")
            elif password != confirm:
                st.error("Passwords do not match.")
            elif register(name,email,password,role):
                st.success("Registration successful. " + ("Wait for administrator approval." if role == "Teacher" else "Please log in."))
            else:
                st.error("Email already registered.")
    with admin_tab:
        admin_page()

# ==================================================
# STUDENT DASHBOARD + RECENT ACTIVITY
# ==================================================
def render_recent_activities(student_id, limit=8):
    activities = get_activities(student_id, limit)
    if activities.empty:
        st.info("Your learning activities will appear here as you use the app.")
        return
    for row in activities.itertuples():
        subject = row.subject or "General"
        st.markdown(f"""<div class="activity-card"><strong>{row.activity_type}</strong>
            <span style="float:right">{row.created_at}</span><br>
            <span>{subject} · {row.details}</span></div>""", unsafe_allow_html=True)


def student_dashboard():
    user = st.session_state.user
    history = get_student_results(user["id"])
    st.markdown(f'<div style="font-size:30px;font-weight:750">Welcome, {user["name"]} 👋</div>', unsafe_allow_html=True)
    st.caption("Your personal learning space")
    a,b,c = st.columns(3)
    a.metric("Completed Tests", len(history))
    b.metric("Average Accuracy", f"{history.accuracy.mean():.1f}%" if not history.empty else "0%")
    c.metric("Best Accuracy", f"{history.accuracy.max():.1f}%" if not history.empty else "0%")
    st.divider()
    st.subheader("Continue learning")
    subjects = get_subjects()
    if subjects.empty:
        st.info("No subjects are available yet.")
    else:
        cols = st.columns(2)
        for index, (_, subject) in enumerate(subjects.iterrows()):
            with cols[index % 2]:
                with st.container(border=True):
                    st.subheader(subject["name"])
                    st.write(subject["description"] or "Explore this subject.")
                    if st.button("Start learning", key=f"start_{subject['id']}"):
                        st.session_state.selected_subject = int(subject["id"])
                        st.session_state.pending_page = "Take Test"
                        st.rerun()
    st.divider()
    st.subheader("Recent Activities")
    render_recent_activities(user["id"], 5)

# ==================================================
# STUDENT PREFERENCES
# ==================================================
def interests_page():
    st.title("⭐ My Interests")
    user_id = st.session_state.user["id"]
    interests, context = get_preferences(user_id)
    st.write("Tell the system what you enjoy. Gemini uses these interests to make examples and question contexts more engaging.")
    with st.form("interest_form"):
        new_interests = st.text_area("Your interests", value=interests, placeholder="Example: space, cricket, music, nature, computers, history...")
        new_context = st.text_area("Examples or learning contexts you prefer", value=context, placeholder="Example: real-life situations, technology, sports examples, everyday applications...")
        submitted = st.form_submit_button("Save my interests")
    if submitted:
        save_preferences(user_id,new_interests,new_context)
        log_activity(user_id,None,"Interests updated","Updated learning interests and preferred examples.")
        st.success("Your interests have been saved and will be used in future generated questions.")

# ==================================================
# STUDENT TEST SETUP AND ASSESSMENT
# ==================================================
def testing_page():
    st.title("📝 Personalised AI Assessment")
    subjects = get_subjects()
    if subjects.empty:
        st.warning("No subjects are available.")
        return
    subject_names = subjects.name.tolist()
    saved_subject = st.session_state.get("selected_subject")
    default_index = 0
    if saved_subject is not None:
        matched = subjects.index[subjects["id"] == saved_subject].tolist()
        if matched:
            default_index = matched[0]
    selected_subject = st.selectbox("Choose subject", subject_names, index=default_index, key="test_subject")
    subject_id = int(subjects.loc[subjects.name == selected_subject, "id"].iloc[0])
    suggested_topic = st.session_state.get("practice_topic", "")
    topic = st.text_input("Topic or concept (optional)", value=suggested_topic, placeholder="Example: Newton's laws, Boolean algebra, climate...")
    interests, context = get_preferences(st.session_state.user["id"])
    with st.expander("Your personalisation settings", expanded=True):
        st.write("**Saved interests:**", interests or "Not added yet")
        st.write("**Preferred examples:**", context or "Not added yet")
        st.caption("You can update these from the My Interests page.")
    difficulty = st.selectbox("Starting difficulty", ["Adaptive (recommended)","Easy","Medium","Hard"])
    count = st.number_input("Number of questions", min_value=3, max_value=30, value=10, step=1)
    mode = st.radio("Assessment type", ["Practice", "Test"], horizontal=True)
    performance = get_performance_context(st.session_state.user["id"], subject_id)
    with st.expander("How your previous performance will be used"):
        st.write(f"Previous attempts in {selected_subject}: {performance['attempt_count']}")
        st.write("Concepts to reinforce:", ", ".join(performance["weak_concepts"]) if performance["weak_concepts"] else "Not enough history yet; a balanced diagnostic will be generated.")
        st.write("Strong concepts:", ", ".join(performance["strong_concepts"]) if performance["strong_concepts"] else "No strong concepts identified yet.")
    if st.button("Generate my personalised questions", type="primary", use_container_width=True):
        with st.spinner("Gemini is preparing questions based on your interests and learning history..."):
            try:
                questions = generate_personalised_questions(selected_subject,topic,int(count),difficulty,interests,context,performance)
                if difficulty == "Adaptive (recommended)" and performance["weak_concepts"]:
                    # Keep generated order mixed, but start around a suitable level.
                    pass
                st.session_state.assessment = {"subject_id":subject_id,"subject":selected_subject,
                    "questions":questions,"answers":[],"current_index":0,"mode":mode,"saved":False,
                    "topic_request":topic,"difficulty":difficulty}
                st.session_state.test_started = True
                st.session_state.practice_topic = ""
                st.session_state.selected_subject = subject_id
                log_activity(st.session_state.user["id"],subject_id,"Questions generated",
                             f"Gemini generated {len(questions)} personalised {mode.lower()} questions.")
                st.rerun()
            except Exception as exc:
                st.error(f"Question generation failed: {exc}")
                st.info("Check that GEMINI_API_KEY is configured and that google-genai is listed in requirements.txt.")


def run_assessment():
    data = st.session_state.assessment
    if not data:
        st.session_state.test_started = False
        st.rerun()
        return
    questions = data["questions"]
    index = data["current_index"]
    if index >= len(questions):
        if not data["saved"]:
            result_id = save_result(st.session_state.user["id"],data["subject_id"],data["answers"],data["mode"])
            data["saved"] = True
            data["result_id"] = result_id
        st.success("Assessment completed! Your result and question review have been saved.")
        score = sum(1 for item in data["answers"] if item["correct"])
        total = len(data["answers"])
        accuracy = score/total*100 if total else 0
        a,b,c = st.columns(3)
        a.metric("Score",f"{score}/{total}")
        b.metric("Accuracy",f"{accuracy:.1f}%")
        c.metric("Subject",data["subject"])
        st.subheader("Concept performance")
        concept_stats = {}
        for item in data["answers"]:
            stats = concept_stats.setdefault(item["concept"],[0,0])
            stats[0] += int(item["correct"]); stats[1] += 1
        for concept,(correct,attempts) in concept_stats.items():
            mastery = correct/attempts*100
            st.write(f"**{concept} — {mastery:.1f}%**")
            st.progress(int(mastery))
        st.subheader("Answer review")
        for i,item in enumerate(data["answers"],1):
            with st.expander(f"Question {i}: {'Correct' if item['correct'] else 'Review this answer'}"):
                st.write(item["question_data"]["question"])
                st.write("Your answer:",item["student_answer"])
                st.write("Correct answer:",item["question_data"]["answer"])
                st.write("Explanation:",item["question_data"]["explanation"])
        if st.button("Return to Dashboard"):
            st.session_state.assessment = None
            st.session_state.test_started = False
            st.session_state.pending_page = "Dashboard"
            st.rerun()
        return
    q = questions[index]
    st.subheader(f"{data['subject']} · {data['mode']}")
    st.progress(index/len(questions))
    st.caption(f"Question {index+1} of {len(questions)} · {q['topic']} · {q['concept']} · Difficulty {q['difficulty']}/3")
    st.markdown(f"### {q['question']}")
    options = [q["option_a"],q["option_b"],q["option_c"],q["option_d"]]
    form_key = f"answer_form_{index}"
    with st.form(form_key):
        selected = st.radio("Select your answer",options,index=None,key=f"answer_{index}")
        submitted = st.form_submit_button("Submit Answer",use_container_width=True)
    if submitted:
        if selected is None:
            st.warning("Select an answer before continuing.")
            return
        correct = selected == q["answer"]
        data["answers"].append({"concept":q["concept"],"correct":correct,
            "student_answer":selected,"question_data":q})
        log_activity(st.session_state.user["id"],data["subject_id"],"Question answered",
                     f"{q['concept']}: {'correct' if correct else 'needs revision'}.")
        st.session_state.assessment["current_index"] += 1
        st.rerun()

# ==================================================
# STUDENT RECENT ACTIVITIES, PROGRESS, LEARNING ACTIVITIES
# ==================================================
def recent_activities_page():
    st.title("🕘 Recent Activities")
    st.write("A live record of the learning actions you complete in this app.")
    render_recent_activities(st.session_state.user["id"],40)


def progress_page():
    st.title("📊 My Progress")
    history = get_student_results(st.session_state.user["id"])
    if history.empty:
        st.info("Complete an assessment to see your progress.")
        return
    a,b,c,d = st.columns(4)
    a.metric("Completed Tests",len(history))
    b.metric("Average Accuracy",f"{history.accuracy.mean():.1f}%")
    c.metric("Highest Accuracy",f"{history.accuracy.max():.1f}%")
    c2 = history.accuracy.iloc[0] - history.accuracy.iloc[-1] if len(history)>1 else 0
    d.metric("Latest vs First",f"{c2:+.1f}%")
    st.subheader("Performance trend")
    chart = history.iloc[::-1].copy()
    chart["Attempt"] = range(1,len(chart)+1)
    st.line_chart(chart.set_index("Attempt")["accuracy"])
    st.subheader("Subject-wise performance")
    st.bar_chart(history.groupby("subject")["accuracy"].mean())
    st.subheader("Recent learning activity")
    render_recent_activities(st.session_state.user["id"],6)


def build_concept_totals(history):
    totals = {}
    for raw in history["concept_data"]:
        try:
            concepts = json.loads(raw or "{}")
        except (ValueError,TypeError):
            continue
        for concept,values in concepts.items():
            stats = totals.setdefault(concept,[0,0])
            stats[0] += int(values.get("correct",0)); stats[1] += int(values.get("attempts",0))
    return totals


def learning_profile():
    st.title("🎯 My Learning Profile")
    history = get_student_results(st.session_state.user["id"])
    if history.empty:
        st.info("Your learning profile will appear after your first completed assessment.")
        return
    totals = build_concept_totals(history)
    if not totals:
        st.info("Concept information is not available yet.")
        return
    st.subheader("Concept mastery")
    for concept,(correct,attempts) in sorted(totals.items()):
        mastery = correct/attempts*100 if attempts else 0
        st.write(f"**{concept}**")
        st.progress(int(mastery))
        st.caption(f"{mastery:.1f}% mastery · {correct} correct out of {attempts}")
        if mastery < 50: st.warning("Needs more practice.")
        elif mastery < 75: st.info("Developing understanding.")
        else: st.success("Strong performance.")


def learning_activities_page():
    st.title("📘 Learning Activities")
    history = get_student_results(st.session_state.user["id"])
    if history.empty:
        st.info("Complete your first assessment to receive personalised practice recommendations.")
        st.write("You can also save your interests from the My Interests page to personalise examples.")
        return
    totals = build_concept_totals(history)
    weak = []
    strong = []
    for concept,(correct,attempts) in totals.items():
        pct = correct/attempts*100 if attempts else 0
        if pct < 65: weak.append((concept,pct,attempts))
        else: strong.append((concept,pct,attempts))
    st.subheader("Recommended next steps")
    if weak:
        for concept,pct,attempts in sorted(weak,key=lambda x:x[1]):
            with st.container(border=True):
                st.markdown(f"**Revise: {concept}**")
                st.write(f"Current mastery: {pct:.1f}% across {attempts} questions.")
                st.write("Suggested activity: review the core idea, work through a guided example, then take a short personalised practice assessment on this concept.")
                if st.button("Practice this concept",key=f"practice_{concept}"):
                    matching_subject_id = int(history.iloc[0]["subject_id"])
                    for past_result in history.itertuples():
                        try:
                            past_concepts = json.loads(past_result.concept_data or "{}")
                        except (ValueError, TypeError):
                            past_concepts = {}
                        if concept in past_concepts:
                            matching_subject_id = int(past_result.subject_id)
                            break
                    st.session_state.practice_topic = concept
                    st.session_state.selected_subject = matching_subject_id
                    st.session_state.pending_page = "Take Test"
                    st.rerun()
    else:
        st.success("No major weak concepts detected from your recorded attempts. Try a harder assessment to extend your learning.")
    if strong:
        st.subheader("Concepts going well")
        for concept,pct,attempts in sorted(strong,key=lambda x:-x[1]):
            st.markdown(f"<div class='activity-card'><strong>{concept}</strong><br>{pct:.1f}% mastery · {attempts} questions</div>",unsafe_allow_html=True)
    st.subheader("Recent learning actions")
    render_recent_activities(st.session_state.user["id"],8)


def test_history_page():
    st.title("📚 Test History")
    history = get_student_results(st.session_state.user["id"])
    if history.empty:
        st.info("No completed assessments yet.")
        return
    for row in history.itertuples():
        with st.container(border=True):
            st.markdown(f"**{row.subject}**")
            a,b,c = st.columns(3)
            a.metric("Score",f"{row.score}/{row.total}")
            b.metric("Accuracy",f"{row.accuracy:.1f}%")
            c.write(f"**Date**\n{row.date}")
            conn = connect()
            details = pd.read_sql_query("SELECT question,topic,concept,student_answer,correct_answer,is_correct,explanation FROM assessment_question_records WHERE result_id=?",conn,params=(row.id,))
            conn.close()
            if not details.empty:
                with st.expander("Review questions and answers"):
                    for i,q in enumerate(details.itertuples(),1):
                        st.write(f"**Q{i}. {q.question}**")
                        st.write(f"Your answer: {q.student_answer}")
                        st.write(f"Correct answer: {q.correct_answer}")
                        st.write(f"Explanation: {q.explanation}")
                        st.divider()
    csv = history.to_csv(index=False).encode("utf-8")
    st.download_button("Download my test history",csv,file_name="learning_history.csv",mime="text/csv")

# ==================================================
# TEACHER DASHBOARD AND MANAGEMENT
# ==================================================
def teacher_dashboard():
    st.title("👩‍🏫 Teacher Dashboard")
    conn = connect()
    students = pd.read_sql_query("SELECT id FROM users WHERE role='Student'",conn)
    questions = pd.read_sql_query("SELECT id FROM questions",conn)
    results = pd.read_sql_query("SELECT id FROM results",conn)
    conn.close()
    subjects = get_subjects()
    a,b,c,d = st.columns(4)
    a.metric("Students",len(students)); b.metric("Subjects",len(subjects)); c.metric("Teacher Questions",len(questions)); d.metric("Completed Assessments",len(results))
    st.subheader("Available subjects")
    if not subjects.empty:
        st.dataframe(subjects[["name","description","active"]],use_container_width=True)
    st.caption("AI-generated student questions are saved with each completed assessment for review in the student's test history.")


def subject_management():
    st.title("📖 Subject Management")
    user = st.session_state.user
    name = st.text_input("Subject name")
    description = st.text_area("Description")
    if st.button("Add Subject"):
        if not name.strip(): st.error("Enter a subject name.")
        elif add_subject(name,description,user["id"]): st.success("Subject added."); st.rerun()
        else: st.error("Subject already exists.")
    st.divider(); st.subheader("Manage existing subjects")
    subjects = get_subjects(active_only=False)
    for _,subject in subjects.iterrows():
        col1,col2 = st.columns([3,1])
        col1.write(f"**{subject['name']}** — {subject['description'] or ''}")
        if subject["active"]:
            if col2.button("Deactivate",key=f"deactivate_{subject['id']}"):
                conn=connect(); conn.execute("UPDATE subjects SET active=0 WHERE id=?",(int(subject["id"]),)); conn.commit(); conn.close(); st.rerun()
        else:
            if col2.button("Activate",key=f"activate_{subject['id']}"):
                conn=connect(); conn.execute("UPDATE subjects SET active=1 WHERE id=?",(int(subject["id"]),)); conn.commit(); conn.close(); st.rerun()


def question_bank():
    st.title("📚 Teacher Question Bank")
    st.caption("Teachers can add curated questions. Students can also receive fresh Gemini-generated questions in the assessment page.")
    subjects=get_subjects()
    if subjects.empty: st.warning("Create a subject first."); return
    subject=st.selectbox("Select subject",subjects.name.tolist(),key="bank_subject")
    subject_id=int(subjects.loc[subjects.name==subject,"id"].iloc[0])
    topic=st.text_input("Topic",key="bank_topic"); concept=st.text_input("Concept",key="bank_concept")
    question=st.text_area("Question",key="bank_question")
    options=[st.text_input(f"Option {letter}",key=f"bank_option_{letter}") for letter in ["A","B","C","D"]]
    answer=st.selectbox("Correct answer",options if all(options) else ["Enter all four options first"])
    explanation=st.text_area("Explanation",key="bank_explanation")
    difficulty=st.select_slider("Difficulty",options=[1,2,3],value=1)
    if st.button("Save Question"):
        if topic.strip() and concept.strip() and question.strip() and all(options) and answer in options and explanation.strip():
            add_question(subject_id,topic,concept,question,options,answer,explanation,difficulty); st.success("Question added."); st.rerun()
        else: st.error("Complete all fields.")
    st.divider(); st.subheader("Existing teacher questions")
    df=get_questions(subject_id)
    if df.empty: st.info("No teacher questions have been added.")
    else:
        st.dataframe(df[["topic","concept","question","difficulty"]],use_container_width=True)
        delete_id=st.selectbox("Select question to delete",df.id.tolist())
        if st.button("Delete Selected Question"):
            delete_question(delete_id); st.success("Question deleted."); st.rerun()


def assessment_management():
    st.title("📝 Assessment Management")
    subjects=get_subjects()
    for _,subject in subjects.iterrows():
        df=get_questions(int(subject.id))
        with st.expander(subject["name"]):
            st.write(f"Teacher-authored questions: {len(df)}")
            st.write("Gemini-generated questions are created for each student's assessment and stored in the completed test records.")


def teacher_analytics():
    st.title("📈 Student Analytics")
    conn=connect()
    df=pd.read_sql_query("""SELECT u.name AS student,u.email,s.name AS subject,r.score,r.total,r.accuracy,r.date
        FROM results r JOIN users u ON r.student_id=u.id JOIN subjects s ON r.subject_id=s.id ORDER BY r.id DESC""",conn)
    conn.close()
    if df.empty: st.info("No assessment records available."); return
    st.metric("Overall student accuracy",f"{df.accuracy.mean():.1f}%")
    st.subheader("Assessment records"); st.dataframe(df,use_container_width=True)
    st.subheader("Subject performance"); st.bar_chart(df.groupby("subject").accuracy.mean())
    st.subheader("Students needing additional support")
    support=df[df.accuracy<50]
    if support.empty: st.success("No low-scoring assessments found.")
    else: st.dataframe(support,use_container_width=True)
    st.subheader("Student-wise performance"); st.bar_chart(df.groupby("student").accuracy.mean())

# ==================================================
# ADMINISTRATOR
# ==================================================
def admin_page():
    st.title("🔐 Administrator Panel")
    try: admin_key=st.secrets.get("ADMIN_KEY","")
    except Exception: admin_key=""
    entered=st.text_input("Administrator key",type="password",key="administrator_password")
    if not admin_key:
        st.warning("Configure ADMIN_KEY in Streamlit Secrets."); return
    if not secrets.compare_digest(entered.encode(),admin_key.encode()):
        st.info("Enter the administrator key."); return
    tabs=st.tabs(["Teacher Approvals","User Management"])
    with tabs[0]:
        conn=connect(); pending=pd.read_sql_query("SELECT id,name,email FROM users WHERE role='Teacher' AND approved=0",conn); conn.close()
        if pending.empty: st.success("No pending teacher accounts.")
        for _,teacher in pending.iterrows():
            st.write(f"**{teacher['name']}** — {teacher['email']}")
            if st.button("Approve",key=f"approve_{teacher['id']}"):
                conn=connect(); conn.execute("UPDATE users SET approved=1 WHERE id=?",(int(teacher.id),)); conn.commit(); conn.close(); st.success("Teacher approved."); st.rerun()
    with tabs[1]:
        conn=connect(); users=pd.read_sql_query("SELECT id,name,email,role,approved FROM users",conn); conn.close()
        st.dataframe(users,use_container_width=True)

# ==================================================
# MAIN NAVIGATION
# ==================================================
if st.session_state.user is None:
    auth_page()
else:
    user=st.session_state.user
    with st.sidebar:
        st.title("🎓 Learning System")
        st.write(f"Welcome, {user['name']}")
        st.caption(user["role"])
        st.divider()
        if user["role"] == "Student":
            page=st.radio("Student Navigation",["Dashboard","Take Test","Recent Activities","My Progress","Learning Activities","Learning Profile","Test History","My Interests"],key="student_nav")
        else:
            page=st.radio("Teacher Navigation",["Dashboard","Manage Subjects","Question Bank","Assessment Management","Student Analytics","Administrator"],key="teacher_nav")
        st.divider()
        if st.button("Logout",use_container_width=True):
            st.session_state.user=None; st.session_state.assessment=None; st.session_state.test_started=False
            st.session_state.student_nav="Dashboard"; st.session_state.teacher_nav="Dashboard"; st.rerun()

    if user["role"] == "Student":
        if page != "Take Test":
            st.session_state.assessment=None; st.session_state.test_started=False
        if page == "Dashboard": student_dashboard()
        elif page == "Take Test": run_assessment() if st.session_state.test_started else testing_page()
        elif page == "Recent Activities": recent_activities_page()
        elif page == "My Progress": progress_page()
        elif page == "Learning Activities": learning_activities_page()
        elif page == "Learning Profile": learning_profile()
        elif page == "Test History": test_history_page()
        elif page == "My Interests": interests_page()
    elif user["role"] == "Teacher":
        if page == "Dashboard": teacher_dashboard()
        elif page == "Manage Subjects": subject_management()
        elif page == "Question Bank": question_bank()
        elif page == "Assessment Management": assessment_management()
        elif page == "Student Analytics": teacher_analytics()
        elif page == "Administrator": admin_page()
