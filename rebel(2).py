import streamlit as st

st.set_page_config(
    page_title="LearnWise",
    page_icon="📚",
    layout="centered"
)

# Sample question bank
questions = [
    {
        "topic": "Algebra",
        "difficulty": 1,
        "question": "What is 2 + 3?",
        "options": ["4", "5", "6"],
        "answer": "5"
    },
    {
        "topic": "Algebra",
        "difficulty": 2,
        "question": "Solve: 2x = 10",
        "options": ["2", "5", "10"],
        "answer": "5"
    },
    {
        "topic": "Algebra",
        "difficulty": 3,
        "question": "Solve: 3x + 2 = 14",
        "options": ["3", "4", "5"],
        "answer": "4"
    },
    {
        "topic": "Geometry",
        "difficulty": 1,
        "question": "How many sides does a triangle have?",
        "options": ["2", "3", "4"],
        "answer": "3"
    },
    {
        "topic": "Geometry",
        "difficulty": 2,
        "question": "What is the sum of angles in a triangle?",
        "options": ["90°", "180°", "360°"],
        "answer": "180°"
    },
    {
        "topic": "Geometry",
        "difficulty": 3,
        "question": "A square has a side of 5 cm. What is its area?",
        "options": ["10 cm²", "20 cm²", "25 cm²"],
        "answer": "25 cm²"
    }
]

# Initialise app data
if "results" not in st.session_state:
    st.session_state.results = []

if "used" not in st.session_state:
    st.session_state.used = []

if "current" not in st.session_state:
    st.session_state.current = 0

st.title("📚 LearnWise")
st.subheader("Personalised Learning System")
st.write("Answer questions and learn at your own level.")

name = st.text_input("Enter your name")

if name:
    st.write(f"Welcome, {name}!")

# Calculate topic accuracy
def topic_accuracy(topic):
    topic_results = [
        r for r in st.session_state.results
        if r["topic"] == topic
    ]

    if not topic_results:
        return 0

    return sum(r["correct"] for r in topic_results) / len(topic_results)

# Choose the next question
def choose_question():
    available = [
        i for i in range(len(questions))
        if i not in st.session_state.used
    ]

    if not available:
        return None

    # Find the weakest topic
    topics = list(set(questions[i]["topic"] for i in available))
    weakest_topic = min(topics, key=topic_accuracy)

    # Adjust difficulty based on recent answers
    recent = st.session_state.results[-3:]

    if len(recent) == 0:
        target = 1
    else:
        score = sum(r["correct"] for r in recent) / len(recent)

        if score >= 0.67:
            target = 3
        elif score <= 0.33:
            target = 1
        else:
            target = 2

    topic_questions = [
        i for i in available
        if questions[i]["topic"] == weakest_topic
    ]

    return min(
        topic_questions,
        key=lambda i: abs(questions[i]["difficulty"] - target)
    )

# Start or continue quiz
if st.button("Start / Next Question"):
    st.session_state.current = choose_question()

if st.session_state.current is not None:
    q = questions[st.session_state.current]

    st.divider()
    st.write(f"**Topic:** {q['topic']}")
    st.write(f"**Difficulty:** {q['difficulty']}")
    st.subheader(q["question"])

    choice = st.radio(
        "Choose your answer:",
        q["options"],
        key=f"answer_{st.session_state.current}"
    )

    if st.button("Submit Answer"):
        correct = choice == q["answer"]

        st.session_state.results.append({
            "topic": q["topic"],
            "correct": correct
        })

        st.session_state.used.append(
            st.session_state.current
        )

        st.session_state.current = None

        if correct:
            st.success("Correct answer!")
        else:
            st.error(f"Incorrect. Correct answer: {q['answer']}")

        st.rerun()

# Performance report
st.divider()
st.header("📊 Your Performance Report")

if st.session_state.results:
    total = len(st.session_state.results)
    correct = sum(r["correct"] for r in st.session_state.results)

    st.metric("Questions Answered", total)
    st.metric("Correct Answers", correct)
    st.metric("Accuracy", f"{correct / total * 100:.1f}%")

    st.subheader("Topic-wise Performance")

    for topic in ["Algebra", "Geometry"]:
        records = [
            r for r in st.session_state.results
            if r["topic"] == topic
        ]

        if records:
            accuracy = sum(r["correct"] for r in records) / len(records)
            st.write(f"{topic}: {accuracy * 100:.0f}%")
            st.progress(accuracy)

    if len(st.session_state.used) == len(questions):
        st.success("You completed all sample questions!")
else:
    st.info("Your performance report will appear here after answering questions.")
