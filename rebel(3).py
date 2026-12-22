
import streamlit as st
import sqlite3
import json
import pandas as pd
from datetime import datetime

# -------------------- PAGE CONFIG --------------------

st.set_page_config(
    page_title="Personalised Learning System",
    page_icon="🎓",
    layout="wide"
)

st.title("🎓 Personalised Learning System")
st.caption("An adaptive learning platform that identifies learning gaps and recommends questions.")

DB_NAME = "learning.db"

# -------------------- DATABASE --------------------

def get_connection():
    return sqlite3.connect(DB_NAME)

def create_table():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student TEXT,
            score INTEGER,
            total INTEGER,
            accuracy REAL,
            topic_data TEXT,
            concept_data TEXT,
            date TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_result():
    conn = get_connection()

    score = sum(1 for a in st.session_state.answers if a["correct"])
    total = len(st.session_state.answers)
    accuracy = (score / total * 100) if total else 0

    conn.execute("""
        INSERT INTO results
        (student, score, total, accuracy, topic_data, concept_data, date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        st.session_state.student,
        score,
        total,
        accuracy,
        json.dumps(st.session_state.topic_stats),
        json.dumps(st.session_state.concept_stats),
        datetime.now().strftime("%Y-%m-%d %H:%M")
    ))

    conn.commit()
    conn.close()

create_table()

# -------------------- QUESTION BANK --------------------

questions = [
    {
        "id": 1,
        "topic": "Algebra",
        "concept": "Linear Equations",
        "difficulty": 1,
        "question": "Solve: x + 5 = 12",
        "options": ["5", "7", "8", "9"],
        "answer": "7",
        "explanation": "Subtract 5 from both sides. Therefore, x = 12 - 5 = 7."
    },
    {
        "id": 2,
        "topic": "Algebra",
        "concept": "Linear Equations",
        "difficulty": 2,
        "question": "Solve: 3x + 4 = 19",
        "options": ["3", "4", "5", "6"],
        "answer": "5",
        "explanation": "Subtract 4: 3x = 15. Divide by 3: x = 5."
    },
    {
        "id": 3,
        "topic": "Algebra",
        "concept": "Quadratic Equations",
        "difficulty": 3,
        "question": "What is the sum of the roots of x² - 5x + 6 = 0?",
        "options": ["2", "5", "6", "-5"],
        "answer": "5",
        "explanation": "For ax² + bx + c = 0, sum of roots = -b/a. Here it is 5."
    },
    {
        "id": 4,
        "topic": "Geometry",
        "concept": "Area",
        "difficulty": 1,
        "question": "What is the area of a rectangle with length 6 and breadth 4?",
        "options": ["10", "20", "24", "28"],
        "answer": "24",
        "explanation": "Area of rectangle = length × breadth = 6 × 4 = 24."
    },
    {
        "id": 5,
        "topic": "Geometry",
        "concept": "Triangles",
        "difficulty": 2,
        "question": "What is the sum of the interior angles of a triangle?",
        "options": ["90°", "180°", "270°", "360°"],
        "answer": "180°",
        "explanation": "The sum of the three interior angles of every triangle is 180°."
    },
    {
        "id": 6,
        "topic": "Geometry",
        "concept": "Area",
        "difficulty": 3,
        "question": "What is the area of a circle with radius 7? Use π = 22/7.",
        "options": ["144", "154", "164", "176"],
        "answer": "154",
        "explanation": "Area = πr² = 22/7 × 7 × 7 = 154 square units."
    },
    {
        "id": 7,
        "topic": "Probability",
        "concept": "Basic Probability",
        "difficulty": 1,
        "question": "What is the probability of getting a head when tossing a fair coin?",
        "options": ["0", "1/4", "1/2", "1"],
        "answer": "1/2",
        "explanation": "There are two equally likely outcomes. Probability = 1/2."
    },
    {
        "id": 8,
        "topic": "Probability",
        "concept": "Basic Probability",
        "difficulty": 2,
        "question": "What is the probability of getting an even number on a fair die?",
        "options": ["1/6", "1/3", "1/2", "2/3"],
        "answer": "1/2",
        "explanation": "Even outcomes are 2, 4 and 6. Probability = 3/6 = 1/2."
    },
    {
        "id": 9,
        "topic": "Probability",
        "concept": "Events",
        "difficulty": 3,
        "question": "Two coins are tossed. What is the probability of getting two heads?",
        "options": ["1/2", "1/3", "1/4", "3/4"],
        "answer": "1/4",
        "explanation": "Possible outcomes are HH, HT, TH and TT. Only HH has two heads."
    },
    {
        "id": 10,
        "topic": "Algebra",
        "concept": "Linear Equations",
        "difficulty": 1,
        "question": "Solve: 2x = 14",
        "options": ["5", "6", "7", "8"],
        "answer": "7",
        "explanation": "Divide both sides by 2. Therefore, x = 7."
    },
    {
        "id": 11,
        "topic": "Geometry",
        "concept": "Triangles",
        "difficulty": 1,
        "question": "A triangle with all three sides equal is called:",
        "options": ["Scalene", "Isosceles", "Equilateral", "Right angled"],
        "answer": "Equilateral",
        "explanation": "An equilateral triangle has three equal sides."
    },
    {
        "id": 12,
        "topic": "Probability",
        "concept": "Events",
        "difficulty": 2,
        "question": "What is the probability of an impossible event?",
        "options": ["0", "1/2", "1", "2"],
        "answer": "0",
        "explanation": "An impossible event cannot occur, so its probability is zero."
    },
    {
        "id": 13,
        "topic": "Algebra",
        "concept": "Quadratic Equations",
        "difficulty": 2,
        "question": "Factorise: x² - 9",
        "options": ["(x-3)(x+3)", "(x-9)(x+1)", "(x-3)²", "(x+9)(x-1)"],
        "answer": "(x-3)(x+3)",
        "explanation": "Using a² - b² = (a-b)(a+b), x² - 9 = (x-3)(x+3)."
    },
    {
        "id": 14,
        "topic": "Geometry",
        "concept": "Area",
        "difficulty": 2,
        "question": "What is the area of a square with side 5 cm?",
        "options": ["10 cm²", "20 cm²", "25 cm²", "30 cm²"],
        "answer": "25 cm²",
        "explanation": "Area of square = side × side = 5 × 5 = 25 cm²."
    },
    {
        "id": 15,
        "topic": "Probability",
        "concept": "Basic Probability",
        "difficulty": 3,
        "question": "A card is drawn from a standard deck. What is the probability of drawing an ace?",
        "options": ["1/4", "1/13", "1/26", "1/52"],
        "answer": "1/13",
        "explanation": "There are 4 aces in 52 cards. Probability = 4/52 = 1/13."
    }
]

MAX_QUESTIONS = 10

# -------------------- SESSION STATE --------------------

def start_assessment(student):
    st.session_state.student = student
    st.session_state.used = []
    st.session_state.answers = []
    st.session_state.topic_stats = {}
    st.session_state.concept_stats = {}
    st.session_state.difficulty = 1
    st.session_state.current_question = None
    st.session_state.finished = False
    st.session_state.saved = False

# -------------------- ADAPTIVE SELECTION --------------------

def choose_question():
    available = [
        q for q in questions
        if q["id"] not in st.session_state.used
    ]

    if not available:
        return None

    # Prefer topics with lower accuracy.
    topic_stats = st.session_state.topic_stats

    if topic_stats:
        topic = min(
            topic_stats,
            key=lambda t: (
                topic_stats[t]["correct"] /
                topic_stats[t]["attempts"]
            )
        )
        topic_questions = [q for q in available if q["topic"] == topic]
    else:
        topic_questions = []

    # If that topic has no remaining questions, use another topic.
    if not topic_questions:
        topic_questions = available

    # Choose a question close to the current difficulty.
    selected = min(
        topic_questions,
        key=lambda q: abs(q["difficulty"] - st.session_state.difficulty)
    )

    return selected

# -------------------- UPDATE PERFORMANCE --------------------

def update_performance(question, is_correct):
    topic = question["topic"]
    concept = question["concept"]

    if topic not in st.session_state.topic_stats:
        st.session_state.topic_stats[topic] = {
            "attempts": 0,
            "correct": 0
        }

    if concept not in st.session_state.concept_stats:
        st.session_state.concept_stats[concept] = {
            "attempts": 0,
            "correct": 0
        }

    for stats in [
        st.session_state.topic_stats[topic],
        st.session_state.concept_stats[concept]
    ]:
        stats["attempts"] += 1
        if is_correct:
            stats["correct"] += 1

    # Adjust difficulty based on the student's answer.
    if is_correct:
        st.session_state.difficulty = min(
            3, st.session_state.difficulty + 1
        )
    else:
        st.session_state.difficulty = max(
            1, st.session_state.difficulty - 1
        )

# -------------------- STUDENT SECTION --------------------

def student_section():
    st.header("Student Assessment")

    if "student" not in st.session_state:
        st.session_state.student = ""

    name = st.text_input(
        "Enter your name",
        value=st.session_state.student
    )

    if st.button("Start New Assessment"):
        if name.strip():
            start_assessment(name.strip())
            st.rerun()
        else:
            st.warning("Please enter your name.")

    if not st.session_state.get("student"):
        st.info("Enter your name and start an assessment.")
        return

    if st.session_state.finished:
        show_results()
        return

    if len(st.session_state.answers) >= MAX_QUESTIONS:
        st.session_state.finished = True
        st.rerun()

    if st.session_state.current_question is None:
        st.session_state.current_question = choose_question()

    question = st.session_state.current_question

    if question is None:
        st.session_state.finished = True
        st.rerun()

    progress = len(st.session_state.answers) / MAX_QUESTIONS
    st.progress(progress)

    st.write(
        f"Question {len(st.session_state.answers) + 1} "
        f"of {MAX_QUESTIONS}"
    )

    st.caption(
        f"Topic: {question['topic']} | "
        f"Concept: {question['concept']} | "
        f"Difficulty: {question['difficulty']}/3"
    )

    st.subheader(question["question"])

    with st.form(key=f"question_{question['id']}"):
        selected = st.radio(
            "Select your answer:",
            question["options"],
            index=None
        )

        submitted = st.form_submit_button("Submit Answer")

    if submitted:
        if selected is None:
            st.warning("Please select an answer.")
            return

        correct = selected == question["answer"]

        st.session_state.answers.append({
            "question": question["question"],
            "topic": question["topic"],
            "concept": question["concept"],
            "correct": correct
        })

        update_performance(question, correct)
        st.session_state.used.append(question["id"])

        st.session_state.last_feedback = {
            "correct": correct,
            "answer": question["answer"],
            "explanation": question["explanation"]
        }

        st.session_state.current_question = None

        if len(st.session_state.answers) >= MAX_QUESTIONS:
            st.session_state.finished = True

        st.rerun()

    if "last_feedback" in st.session_state:
        feedback = st.session_state.last_feedback

        if feedback["correct"]:
            st.success("Correct answer!")
        else:
            st.error(
                f"Incorrect. Correct answer: {feedback['answer']}"
            )

        st.info(f"Explanation: {feedback['explanation']}")

        if st.button("Continue to Next Question"):
            del st.session_state.last_feedback
            st.rerun()

# -------------------- RESULTS SECTION --------------------

def show_results():
    st.header("Assessment Results")

    score = sum(
        1 for answer in st.session_state.answers
        if answer["correct"]
    )

    total = len(st.session_state.answers)
    accuracy = score / total * 100 if total else 0

    col1, col2, col3 = st.columns(3)

    col1.metric("Score", f"{score}/{total}")
    col2.metric("Accuracy", f"{accuracy:.1f}%")
    col3.metric("Questions Attempted", total)

    st.subheader("Topic-wise Performance")

    topic_rows = []

    for topic, stats in st.session_state.topic_stats.items():
        percentage = stats["correct"] / stats["attempts"] * 100

        topic_rows.append({
            "Topic": topic,
            "Attempts": stats["attempts"],
            "Correct": stats["correct"],
            "Accuracy (%)": round(percentage, 1)
        })

    if topic_rows:
        df = pd.DataFrame(topic_rows)
        st.dataframe(df, use_container_width=True)

        st.bar_chart(
            df.set_index("Topic")["Accuracy (%)"]
        )

        weakest = min(
            topic_rows,
            key=lambda row: row["Accuracy (%)"]
        )

        st.warning(
            f"Recommended focus: {weakest['Topic']}. "
            "Practise this topic to improve your performance."
        )

    st.subheader("Concept Mastery")

    for concept, stats in st.session_state.concept_stats.items():
        mastery = stats["correct"] / stats["attempts"] * 100

        st.write(f"**{concept} — {mastery:.1f}%**")
        st.progress(int(mastery))

    if not st.session_state.saved:
        save_result()
        st.session_state.saved = True

    st.success("Your assessment has been saved.")

    if st.button("Start Another Assessment"):
        start_assessment(st.session_state.student)
        st.rerun()

# -------------------- TEACHER DASHBOARD --------------------

def teacher_dashboard():
    st.header("Teacher Analytics Dashboard")

    conn = get_connection()

    df = pd.read_sql_query(
        "SELECT * FROM results ORDER BY id DESC",
        conn
    )

    conn.close()

    if df.empty:
        st.info("No student assessment records available yet.")
        return

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Assessments", len(df))
    col2.metric("Students", df["student"].nunique())
    col3.metric(
        "Average Accuracy",
        f"{df['accuracy'].mean():.1f}%"
    )

    st.subheader("Student Assessment Records")

    st.dataframe(
        df[["student", "score", "total", "accuracy", "date"]],
        use_container_width=True
    )

    st.subheader("Student Performance Comparison")

    student_performance = (
        df.groupby("student")["accuracy"]
        .mean()
        .reset_index()
    )

    st.bar_chart(
        student_performance.set_index("student")
    )

    st.subheader("Students Requiring Additional Support")

    needs_support = student_performance[
        student_performance["accuracy"] < 50
    ]

    if not needs_support.empty:
        st.dataframe(needs_support, use_container_width=True)
    else:
        st.success("No students are currently below 50% average accuracy.")

# -------------------- MAIN NAVIGATION --------------------

student_tab, teacher_tab = st.tabs([
    "👨‍🎓 Student",
    "👩‍🏫 Teacher Dashboard"
])

with student_tab:
    student_section()

with teacher_tab:
    teacher_dashboard()
