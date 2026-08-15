import os
import re
import sqlite3

import streamlit as st
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

st.set_page_config(
    page_title="AI Study Assistant",
    page_icon="🎓",
    layout="wide"
)

# ============================================================
# INITIALIZE SESSION STATE
# ============================================================

if "quiz_count" not in st.session_state:
    st.session_state["quiz_count"] = 0

if "best_score" not in st.session_state:
    st.session_state["best_score"] = 0.0

if "last_score" not in st.session_state:
    st.session_state["last_score"] = 0.0

if "score_history" not in st.session_state:
    st.session_state["score_history"] = []

# Fast Gemini model
MODEL = "gemini-3.5-flash-lite"

# ============================================================
# DATABASE SETUP
# ============================================================

DB_NAME = "study_history.db"

conn = sqlite3.connect(DB_NAME)

cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS quiz_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    score INTEGER NOT NULL,
    total_questions INTEGER NOT NULL,
    percentage REAL NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

conn.commit()


# ============================================================
# CUSTOM UI
# ============================================================

st.markdown("""
<style>

.main-title {
    font-size: 42px;
    font-weight: 700;
    text-align: center;
    margin-bottom: 5px;
}

.subtitle {
    text-align: center;
    font-size: 18px;
    margin-bottom: 30px;
}

div.stButton > button {
    border-radius: 10px;
    font-weight: 600;
}

</style>
""", unsafe_allow_html=True)


# ============================================================
# HEADER
# ============================================================

st.markdown(
    '<div class="main-title">🎓 AI Study Assistant</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Your intelligent learning companion'
    '</div>',
    unsafe_allow_html=True
)

st.write(
    "Upload your study notes and use AI to summarize, "
    "generate quizzes, create flashcards, and ask questions."
)

st.divider()

# ============================================================
# STUDY DASHBOARD
# ============================================================

st.subheader("📊 Study Dashboard")

dash1, dash2, dash3 = st.columns(3)

with dash1:
    st.metric(
        "❓ Quizzes Taken",
        st.session_state["quiz_count"]
    )

with dash2:
    st.metric(
        "🏆 Best Score",
        f"{st.session_state['best_score']:.0f}%"
    )

with dash3:
    st.metric(
        "📈 Last Score",
        f"{st.session_state['last_score']:.0f}%"
    )

st.divider()

# ============================================================
# STUDY PROGRESS
# ============================================================

st.subheader("📚 Study Progress")

quiz_count = st.session_state["quiz_count"]
best_score = st.session_state["best_score"]
last_score = st.session_state["last_score"]

if quiz_count > 0 and st.session_state["score_history"]:
    average_score = (
        sum(st.session_state["score_history"])
        / len(st.session_state["score_history"])
    )
else:
    average_score = 0.0
progress_col1, progress_col2 = st.columns(2)

with progress_col1:
    st.metric(
        "📊 Average Score",
        f"{average_score:.0f}%"
    )

with progress_col2:
    if last_score >= 80:
        message = "🏆 Excellent Performance"
    elif last_score >= 60:
        message = "👍 Good Performance"
    elif quiz_count > 0:
        message = "📚 Needs More Practice"
    else:
        message = "📝 Take your first quiz"

    st.info(message)

st.divider()

# ============================================================
# QUIZ HISTORY
# ============================================================
if st.button("🗑️ Clear Quiz History"):

    cursor.execute("DELETE FROM quiz_history")
    conn.commit()

    st.session_state["quiz_count"] = 0
    st.session_state["best_score"] = 0.0
    st.session_state["last_score"] = 0.0
    st.session_state["score_history"] = []

    st.success("✅ Quiz history cleared successfully!")

    st.rerun()
    
st.subheader("📊 Quiz History")

history_cursor = conn.cursor()

history_cursor.execute("""
    SELECT id, score, total_questions, percentage, created_at
    FROM quiz_history
    ORDER BY id DESC
""")

history = history_cursor.fetchall()

if history:

    st.write("Your previous quiz results:")

    for quiz_id, score, total, percentage, created_at in history:

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.write(f"**Quiz {quiz_id}**")

        with col2:
            st.write(f"Score: **{score}/{total}**")

        with col3:
            st.write(f"Result: **{percentage:.0f}%**")

        with col4:
            st.write(str(created_at))

else:

    st.info("📝 No quiz history yet. Take your first quiz!")

st.divider()

# ============================================================
# PERFORMANCE CHART
# ============================================================

st.subheader("📈 Performance Progress")

if history:

    chart_data = []

    for quiz_id, score, total, percentage, created_at in history:
        chart_data.append({
            "Quiz": f"Quiz {quiz_id}",
            "Score": percentage
        })

    # Reverse so oldest quiz appears first
    chart_data.reverse()

    st.line_chart(
        {
            item["Quiz"]: item["Score"]
            for item in chart_data
        }
    )

else:

    st.info("📊 Take a quiz to see your performance chart.")

st.divider()

# ============================================================
# CHECK API KEY
# ============================================================

if not API_KEY:

    st.error(
        "❌ Gemini API key was not found. "
        "Please check your .env file."
    )

    st.stop()


# ============================================================
# GEMINI CLIENT
# ============================================================

client = genai.Client(api_key=API_KEY)

# ============================================================
# STUDY DASHBOARD STATE
# ============================================================

if "quiz_count" not in st.session_state:
    st.session_state["quiz_count"] = 0

if "best_score" not in st.session_state:
    st.session_state["best_score"] = 0.0

if "last_score" not in st.session_state:
    st.session_state["last_score"] = 0.0

if "score_history" not in st.session_state:
    st.session_state["score_history"] = []    
# ============================================================
# PDF UPLOAD
# ============================================================

st.header("📚 Upload Your Study Material")

MAX_FILE_SIZE = 2 * 1024 * 1024

uploaded_file = st.file_uploader(
    "Choose a PDF containing your study notes (Maximum 2 MB)",
    type=["pdf"]
)


# ============================================================
# FILE SIZE CHECK
# ============================================================

if uploaded_file is not None:

    if uploaded_file.size > MAX_FILE_SIZE:

        st.error(
            "❌ File is too large. "
            "Please upload a PDF smaller than 2 MB."
        )

        st.stop()


# ============================================================
# PROCESS PDF
# ============================================================

if uploaded_file:

    try:

        reader = PdfReader(uploaded_file)

        text = ""

        for page in reader.pages:

            page_text = page.extract_text()

            if page_text:
                text += page_text + "\n"


        # --------------------------------------------------------
        # Check extracted text
        # --------------------------------------------------------

        if not text.strip():

            st.error(
                "❌ Could not extract text from this PDF. "
                "Please upload a text-based PDF."
            )

            st.stop()


        st.success(
            f"✅ PDF successfully read! "
            f"({len(reader.pages)} pages)"
        )


        # --------------------------------------------------------
        # Extracted text
        # --------------------------------------------------------

        with st.expander("📄 View Extracted Text"):

            st.text_area(
                "PDF Content",
                text,
                height=300
            )


        st.divider()


        # ========================================================
        # AI TOOLS
        # ========================================================

        st.header("🤖 AI Study Tools")

        col1, col2, col3 = st.columns(3)


        with col1:

            summarize = st.button(
                "📝 Summarize",
                use_container_width=True
            )


        with col2:

            quiz = st.button(
                "❓ Take Quiz",
                use_container_width=True
            )


        with col3:

            flashcards = st.button(
                "🧠 Flashcards",
                use_container_width=True
            )


        # ========================================================
        # SUMMARY
        # ========================================================

        if summarize:

            with st.spinner(
                "⚡ Generating quick summary..."
            ):

                summary_prompt = f"""
Summarize these college study notes.

Include:

1. Main concepts
2. Important definitions
3. Key points
4. Exam revision points

Use simple language.
Keep the answer concise.

NOTES:

{text}
"""

                try:

                    response = client.models.generate_content(
                        model=MODEL,
                        contents=summary_prompt,
                        config={
                            "max_output_tokens": 800
                        }
                    )

                    st.subheader(
                        "📝 AI Generated Summary"
                    )

                    st.write(response.text)

                except Exception as e:

                    st.error(
                        f"❌ Summary error: {e}"
                    )


        # ========================================================
        # INTERACTIVE QUIZ
        # ========================================================

        if quiz:

            with st.spinner(
                "⚡ Creating quiz..."
            ):

                quiz_prompt = f"""
Create exactly 5 multiple-choice questions
from the study material.

Return ONLY the questions using this exact format:

QUESTION 1:
Question text

A) option
B) option
C) option
D) option

ANSWER: A

QUESTION 2:
Question text

A) option
B) option
C) option
D) option

ANSWER: B

Continue until QUESTION 5.

Make questions suitable for college exam
preparation.

STUDY MATERIAL:

{text}
"""

                try:

                    quiz_response = client.models.generate_content(
                        model=MODEL,
                        contents=quiz_prompt,
                        config={
                            "max_output_tokens": 1400
                        }
                    )

                    quiz_text = quiz_response.text

                    st.session_state["quiz_text"] = quiz_text

                except Exception as e:

                    st.error(
                        f"❌ Quiz generation error: {e}"
                    )


        # ========================================================
        # DISPLAY QUIZ
        # ========================================================

        if "quiz_text" in st.session_state:

            st.subheader(
                "❓ AI Generated Quiz"
            )

            quiz_text = st.session_state["quiz_text"]

            # Extract questions
            question_blocks = re.split(
                r"QUESTION\s+\d+:",
                quiz_text,
                flags=re.IGNORECASE
            )

            questions = []

            for block in question_blocks:

                block = block.strip()

                if not block:
                    continue

                answer_match = re.search(
                    r"ANSWER:\s*([ABCD])",
                    block,
                    flags=re.IGNORECASE
                )

                if not answer_match:
                    continue

                correct_answer = (
                    answer_match.group(1)
                    .upper()
                )

                question_part = re.sub(
                    r"ANSWER:\s*[ABCD].*",
                    "",
                    block,
                    flags=re.IGNORECASE |
                    re.DOTALL
                ).strip()

                option_matches = re.findall(
                    r"([ABCD])\)\s*(.*)",
                    question_part
                )

                if len(option_matches) >= 4:

                    lines = question_part.splitlines()

                    question_lines = []

                    for line in lines:

                        if not re.match(
                            r"^[ABCD]\)",
                            line.strip()
                        ):

                            question_lines.append(
                                line.strip()
                            )

                    question_text = " ".join(
                        question_lines
                    )

                    options = {
                        letter: value
                        for letter, value
                        in option_matches
                    }

                    questions.append({
                        "question": question_text,
                        "options": options,
                        "answer": correct_answer
                    })


            # ----------------------------------------------------
            # Quiz Form
            # ----------------------------------------------------

            if questions:

                with st.form("quiz_form"):

                    user_answers = []

                    for i, q in enumerate(questions):

                        st.markdown(
                            f"### Question {i + 1}"
                        )

                        st.write(
                            q["question"]
                        )

                        option_text = [
                            f"{letter}) {q['options'][letter]}"
                            for letter in ["A", "B", "C", "D"]
                        ]

                        selected = st.radio(
                            "Choose your answer:",
                            option_text,
                            key=f"question_{i}"
                        )

                        selected_letter = selected[0]

                        user_answers.append(
                            selected_letter
                        )

                    submitted = st.form_submit_button(
                        "📊 Submit Quiz"
                    )


                if submitted:

                    score = 0

                    for i, q in enumerate(questions):

                        if user_answers[i] == q["answer"]:

                            score += 1


                    percentage = (
                        score / len(questions)
                    ) * 100

                                    # Save quiz result to SQLite database
                    cursor.execute(
                    """
                    INSERT INTO quiz_history
                    (score, total_questions, percentage)
                    VALUES (?, ?, ?)
                    """,
                    (
                        score,
                        len(questions),
                        percentage
                    )
                      )

                    conn.commit()

                 
                    st.divider()

                    st.subheader(
                        "📊 Your Quiz Result"
                    )

                    st.metric(
                        "Score",
                        f"{score}/{len(questions)}"
                    )

                    st.progress(
                        percentage / 100
                    )

                    st.write(
                        f"### 🎯 Percentage: "
                        f"{percentage:.0f}%"
                    )


                    if percentage >= 80:

                        st.success(
                            "🏆 Excellent! "
                            "You have a strong understanding."
                        )

                    elif percentage >= 60:

                        st.info(
                            "👍 Good job! "
                            "Review a few topics."
                        )

                    else:

                        st.warning(
                            "📚 Keep studying! "
                            "Review the notes and try again."
                        )


        # ========================================================
        # FLASHCARDS
        # ========================================================

        if flashcards:

            with st.spinner(
                "⚡ Creating flashcards..."
            ):

                flashcard_prompt = f"""
Create exactly 8 flashcards from these
college study notes.

Use this format:

FLASHCARD 1:
Question:
Answer:

FLASHCARD 2:
Question:
Answer:

Continue until FLASHCARD 8.

Keep answers short and easy to remember.

Focus on important definitions,
concepts and exam facts.

NOTES:

{text}
"""

                try:

                    flashcard_response = client.models.generate_content(
                        model=MODEL,
                        contents=flashcard_prompt,
                        config={
                            "max_output_tokens": 1000
                        }
                    )

                    st.subheader(
                        "🧠 AI Generated Flashcards"
                    )

                    st.write(
                        flashcard_response.text
                    )

                except Exception as e:

                    st.error(
                        f"❌ Flashcard error: {e}"
                    )


        # ========================================================
        # ASK AI
        # ========================================================

        st.divider()

        st.header(
            "💬 Ask AI About Your Notes"
        )

        question = st.text_input(
            "Ask a question about your uploaded PDF:"
        )


        if st.button(
            "🤖 Ask AI"
        ):

            if not question.strip():

                st.warning(
                    "⚠️ Please enter a question."
                )

            else:

                with st.spinner(
                    "⚡ Finding answer..."
                ):

                    question_prompt = f"""
Answer the student's question using
the study notes below.

Keep the answer short and simple.

If the answer is not available in the notes,
say:

"This information was not found in the notes."

QUESTION:

{question}

STUDY NOTES:

{text}
"""

                    try:

                        answer = client.models.generate_content(
                            model=MODEL,
                            contents=question_prompt,
                            config={
                                "max_output_tokens": 500
                            }
                        )

                        st.subheader(
                            "💡 AI Answer"
                        )

                        st.write(
                            answer.text
                        )

                    except Exception as e:

                        st.error(
                            f"❌ Answer error: {e}"
                        )


    except Exception as e:

        st.error(
            f"❌ PDF processing error: {e}"
        )


else:

    st.info(
        "👆 Upload a PDF above to start studying."
    )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "🎓 AI Study Assistant | "
    "Python + Streamlit + Gemini AI"
)   