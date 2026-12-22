import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="LearnLens API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

students = {}
questions = [
    {
        "id": 1,
        "topic": "Fractions",
        "question": "What is 1/2 + 1/3?",
        "options": ["2/5", "5/6", "1/6", "2/6"],
        "answer": 1,
        "difficulty": 1
    },
    {
        "id": 2,
        "topic": "Fractions",
        "question": "What is 3/4 of 20?",
        "options": ["12", "15", "16", "17"],
        "answer": 1,
        "difficulty": 1
    },
    {
        "id": 3,
        "topic": "Fractions",
        "question": "Which fraction equals 2/3?",
        "options": ["3/5", "4/6", "4/9", "2/6"],
        "answer": 1,
        "difficulty": 2
    }
]

@app.get("/")
def home():
    return {"message": "LearnLens API is running"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/students/{name}")
def create_student(name: str):
    students[name] = {
        "answers": [],
        "mastery": 20
    }
    return {"message": "Student created", "name": name}

@app.get("/questions")
def get_questions():
    return questions

@app.post("/answer/{name}/{question_id}/{selected}")
def submit_answer(name: str, question_id: int, selected: int):
    if name not in students:
        return {"error": "Student not found"}

    question = next(
        (q for q in questions if q["id"] == question_id),
        None
    )

    if question is None:
        return {"error": "Question not found"}

    correct = selected == question["answer"]

    students[name]["answers"].append({
        "question_id": question_id,
        "correct": correct
    })

    if correct:
        students[name]["mastery"] = min(
            100, students[name]["mastery"] + 10
        )
    else:
        students[name]["mastery"] = max(
            0, students[name]["mastery"] - 5
        )

    return {
        "correct": correct,
        "mastery": students[name]["mastery"],
        "explanation": "Review the concept and try another question."
    }

@app.get("/dashboard/{name}")
def dashboard(name: str):
    if name not in students:
        return {"error": "Student not found"}

    return students[name]
