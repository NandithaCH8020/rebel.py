
import streamlit as st
import sqlite3
from datetime import datetime

st.set_page_config(
    page_title="Personalised Learning System",
    page_icon="📚",
    layout="wide"
)

# ---------------- QUESTION BANK ----------------

QUESTIONS = [
    {
        "id": 1, "topic": "Algebra", "level": 1,
        "question": "What is 5 + 3?",
        "options": ["6", "7", "8", "9"],
        "answer": "8"
    },
    {
        "id": 2, "topic": "Algebra", "level": 1,
        "question": "What is 10 - 4?",
        "options": ["4", "5", "6", "7"],
        "answer": "6"
    },
    {
        "id": 3, "topic": "Algebra", "level": 2,
        "question": "Solve: 2x + 4 = 12",
        "options": ["2", "3", "4", "5"],
        "answer": "4"
    },
    {
        "id": 4, "topic": "Algebra", "level": 3,
        "question": "Solve: 3x - 7 = 14",
        "options": ["5", "6", "7", "8"],
        "answer": "7"
    },
    {
        "id": 5, "topic": "Geometry", "level": 1,
        "question": "How many sides does a triangle have?",
        "options": ["2", "3", "4", "5"],
        "answer": "3"
    },
    {
        "id": 6, "topic": "Geometry", "level": 1,
        "question": "How many degrees are in a right angle?",
        "options": ["45", "60", "90", "180"],
        "answer": "90"
    },
    {
        "id": 7, "topic": "Geometry", "level": 2,
        "question": "What is the area of a rectangle of length 5 and width 4?",
        "options": ["9", "15", "20", "25"],
        "answer": "20"
    },
    {
        "id": 8, "topic": "Geometry", "level": 3,
        "question": "What is the area of a circle with radius 7?",
        "options": ["49π", "14π", "7π", "21π"],
        "answer": "49π"
    },
    {
        "id": 9, "topic": "Probability", "level": 1,
        "question": "What is the probability of getting heads when tossing a fair coin?",
        "options": ["0", "1/4", "1/2", "1"],
        "answer": "1/2"
    },
    {
        "id": 10, "topic": "Probability", "level": 1,
        "question": "What is the probability of an impossible event?",
        "options": ["0", "1/2", "1", "2"],
        "answer": "0"
    },
    {
        "id": 11, "topic": "Probability", "level": 2,
        "question": "A die is rolled. What is the probability of getting 6?",
        "options": ["1/2", "1/3", "1/6", "1/4"],
        "answer": "1/6"
    },
    {
        "id": 12, "topic": "Probability", "level": 3,
        "question": "Two fair coins are tossed. What is the probability of getting two heads?",
        "options": ["1/2", "1/3", "1/4", "1/8"],
        "answer": "1/4"
    }
]

# ---------------- DATABASE ----------------

def save_result(name, score, total, topic_scores):
    conn = sqlite3.connect("learning.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student TEXT,
            score INTEGER,
            total INTEGER,
            accuracy REAL,
            topic_results TEXT,
            date TEXT
        )
    """)

    cursor.execute("""
        INSERT INTO results
        (student, score, total, accuracy, topic_results, date)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        name,
        score,
        total,
        score / total * 100,
        str(topic_scores),
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


# ---------------- ADAPTIVE ALGORITHM ----------------

def choose_question():
    used = st.session_state.used_questions

    available = [
        q for q in QUESTIONS if q["id"] not in used
    ]

    if not available:
        return None

    topics = ["Algebra", "Geometry", "Probability"]

    # Prioritise topics with fewer attempts.
    topic = min(
        topics,
        key=lambda t: (
            st.session_state.topic_stats[t]["attempts"],
            st.session_state.topic_stats[t]["correct"]
            / max(1, st.session_state.topic_stats[t]["attempts"])
        )
    )

    topic_questions = [
        q for q in available if q["topic"] == topic
    ]

    # Select a question near the current difficulty.
    target = st.session_state.difficulty[topic]

    selected = min(
        topic_questions,
        key=lambda q: abs(q["level"] - target)
    )

    return selected


# ---------------- SESSION INITIALISATION ----------------

if "started" not in st.session_state:
    st.session_state.started = False

if "used_questions" not in st.session_state:
    st.session_state.used_questions = []

if "answers" not in st.session_state:
    st.session_state.answers = []

if "topic_stats" not in st.session_state:
    st.session_state.topic_stats = {
        topic: {"attempts": 0, "correct": 0}
        for topic in ["Algebra", "Geometry", "Probability"]
    }

if "difficulty" not in st.session_state:
    st.session_state.difficulty = {
        "Algebra": 1,
        "Geometry": 1,
        "Probability": 1
    }

if "current_question" not in st.session_state:
    st.session_state.current_question = None

if "finished" not in st.session_state:
    st.session_state.finished = False

# ---------------- APPLICATION UI ----------------

st.title("📚 Personalised Learning System")
st.subheader("Intelligent Diagnostic Question Selection")

st.write(
    "An adaptive learning platform that identifies "
    "student knowledge levels and selects suitable questions."
)

st.divider()

# ---------------- START SCREEN ----------------

if not st.session_state.started:

    st.header("Welcome to your learning assessment!")

    name = st.text_input("Enter your name")

    st.info(
        "This assessment covers Algebra, Geometry "
        "and Probability."
    )

    if st.button("Start Diagnostic Assessment"):

        if name.strip():

            st.session_state.student_name = name.strip()
            st.session_state.started = True
            st.session_state.current_question = choose_question()

            st.rerun()

        else:
            st.warning("Please enter your name.")

# ---------------- QUIZ SCREEN ----------------

elif not st.session_state.finished:

    q = st.session_state.current_question

    if q is None or len(st.session_state.answers) >= 10:
        st.session_state.finished = True
        st.rerun()

    else:

        progress = len(st.session_state.answers) / 10

        st.progress(progress)

        st.caption(
            f"Question {len(st.session_state.answers) + 1} of 10"
        )

        st.markdown(f"### Topic: {q['topic']}")

        st.markdown(f"## {q['question']}")

        with st.form(key=f"question_{q['id']}"):

            selected = st.radio(
                "Choose your answer:",
                q["options"]
            )

            submitted = st.form_submit_button("Submit Answer")

            if submitted:

                correct = selected == q["answer"]

                st.session_state.answers.append({
                    "question_id": q["id"],
                    "topic": q["topic"],
                    "correct": correct
                })

                st.session_state.used_questions.append(q["id"])

                stats = st.session_state.topic_stats[q["topic"]]
                stats["attempts"] += 1

                if correct:
                    stats["correct"] += 1

                    st.session_state.difficulty[q["topic"]] = min(
                        3,
                        st.session_state.difficulty[q["topic"]] + 1
                    )

                else:
                    st.session_state.difficulty[q["topic"]] = max(
                        1,
                        st.session_state.difficulty[q["topic"]] - 1
                    )

                if len(st.session_state.answers) >= 10:
                    st.session_state.finished = True
                else:
                    st.session_state.current_question = choose_question()

                st.rerun()

# ---------------- RESULTS SCREEN ----------------

else:

    total = len(st.session_state.answers)

    score = sum(
        1 for a in st.session_state.answers if a["correct"]
    )

    accuracy = score / total * 100 if total else 0

    st.success("Diagnostic assessment completed!")

    st.header(f"Learning Report: {st.session_state.student_name}")

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Questions", total)
    col2.metric("Correct Answers", score)
    col3.metric("Accuracy", f"{accuracy:.1f}%")

    st.divider()

    st.subheader("Topic-wise Performance")

    for topic, stats in st.session_state.topic_stats.items():

        attempts = stats["attempts"]

        if attempts > 0:
            percentage = stats["correct"] / attempts * 100
        else:
            percentage = 0

        st.write(f"**{topic}: {percentage:.1f}%**")
        st.progress(percentage / 100)

        if percentage < 60:
            st.warning(f"Recommended: Revise {topic} fundamentals.")

        elif percentage < 80:
            st.info(f"Recommended: Practise more {topic} questions.")

        else:
            st.success(f"Good progress in {topic}!")

    st.divider()

    st.subheader("Personalised Learning Recommendations")

    weakest = min(
        st.session_state.topic_stats,
        key=lambda t: (
            st.session_state.topic_stats[t]["correct"]
            / max(1, st.session_state.topic_stats[t]["attempts"])
        )
    )

    st.write(
        f"Your next learning priority should be **{weakest}**."
    )

    if "saved" not in st.session_state:
        save_result(
            st.session_state.student_name,
            score,
            total,
            st.session_state.topic_stats
        )
        st.session_state.saved = True

    if st.button("Start New Assessment"):
        for key in [
            "started", "used_questions", "answers",
            "topic_stats", "difficulty",
            "current_question", "finished", "saved"
        ]:
            if key in st.session_state:
                del st.session_state[key]

        st.rerun()
