"""
ai_utils.py — Centralized Groq AI helper for StudyMate
All 10 AI features call functions from this module.
"""
import os
import json
import base64
import io


def _get_api_key():
    try:
        from django.conf import settings
        return getattr(settings, 'GROQ_API_KEY', '') or os.environ.get('GROQ_API_KEY', '')
    except Exception:
        return os.environ.get('GROQ_API_KEY', '')


def _call_groq(prompt: str, max_tokens: int = 1024) -> str:
    """Send a text prompt to Groq and return the text response."""
    api_key = _get_api_key()
    if not api_key or api_key == 'your_groq_api_key_here':
        return "⚠️ GROQ_API_KEY not configured. Add your key to the .env file."
    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        chat = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.3-70b-versatile",
            max_tokens=max_tokens,
            temperature=0.7,
        )
        return chat.choices[0].message.content
    except ImportError:
        return "⚠️ groq package not installed. Run: pip install groq"
    except Exception as exc:
        return f"Error calling Groq: {exc}"


def _call_groq_vision(image_base64_list: list, prompt: str, max_tokens: int = 3000) -> str:
    """
    Send images + a text prompt to Groq's vision model.
    Used to read scanned / handwritten PDF pages.
    Returns extracted text, or empty string on any failure.
    """
    api_key = _get_api_key()
    if not api_key or api_key == 'your_groq_api_key_here':
        return ""
    try:
        from groq import Groq
        client = Groq(api_key=api_key)

        content = []
        for img_b64 in image_base64_list[:4]:   # max 4 pages per call
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}
            })
        content.append({"type": "text", "text": prompt})

        chat = client.chat.completions.create(
            messages=[{"role": "user", "content": content}],
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            max_tokens=max_tokens,
            temperature=0.3,
        )
        return chat.choices[0].message.content.strip()
    except Exception:
        return ""


def _pdf_to_images_b64(file_path: str, max_pages: int = 5) -> list:
    """
    Convert PDF pages to JPEG base64 strings.
    Tries pdf2image first, then PyMuPDF (fitz).
    Returns list of base64 strings (may be empty if both fail).
    """
    images_b64 = []

    # Try pdf2image (requires poppler)
    try:
        from pdf2image import convert_from_path
        images = convert_from_path(file_path, dpi=150, first_page=1, last_page=max_pages)
        for img in images:
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=85)
            images_b64.append(base64.b64encode(buf.getvalue()).decode('utf-8'))
        return images_b64
    except Exception:
        pass

    # Try PyMuPDF (no poppler needed)
    try:
        import fitz
        doc = fitz.open(file_path)
        for page_num in range(min(max_pages, len(doc))):
            pix = doc[page_num].get_pixmap(dpi=150)
            images_b64.append(base64.b64encode(pix.tobytes("jpeg")).decode('utf-8'))
        return images_b64
    except Exception:
        pass

    return images_b64


def _extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from any PDF — digital or scanned/handwritten.

    Strategy:
      1. pypdf  — fast, works for digital/typed PDFs.
      2. Groq Vision — converts pages to images and sends to vision model.
                       Works for scanned / handwritten PDFs with NO extra
                       system installs beyond pdf2image or PyMuPDF.

    Returns extracted text string (empty string if everything fails).
    """
    # ── 1. Try pypdf for digital PDFs ────────────────────────────────────────
    digital_text = ''
    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        pages = []
        for page in reader.pages[:10]:
            t = page.extract_text()
            if t and t.strip():
                pages.append(t.strip())
        digital_text = '\n\n'.join(pages).strip()
    except Exception:
        pass

    if digital_text and len(digital_text) > 80:
        return digital_text  # Digital PDF — done

    # ── 2. Scanned / handwritten PDF → Vision model ───────────────────────────
    images_b64 = _pdf_to_images_b64(file_path)
    if images_b64:
        vision_text = _call_groq_vision(
            images_b64,
            "Carefully read ALL the text in these handwritten or scanned notes pages. "
            "Extract every piece of content accurately — including the aim, objectives, "
            "theory, formulas, hardware list, procedure, observations, conclusion, "
            "and any Q&A sections. Output only the raw extracted text."
        )
        if vision_text and len(vision_text) > 50:
            return vision_text

    return digital_text  # Return whatever we have (may be empty)


# ─── STUDENT FEATURES ────────────────────────────────────────────────────────

def summarize_notes(title: str, description: str) -> str:
    """Feature 1 – AI Notes Summarizer."""
    prompt = f"""You are a study assistant. Summarize the following lecture notes clearly and concisely.
Provide:
- A 2-3 sentence overview
- 5-7 key bullet points students must remember
- Any important terms or formulas

Notes Title: {title}
Notes Description / Content: {description}

Format the response with clear sections using markdown-style headings."""
    return _call_groq(prompt, max_tokens=600)


def chat_with_ai(conversation_history: list, new_message: str, subject_name: str = '') -> str:
    """Feature 2 – AI Study Chat (multi-turn)."""
    history_text = '\n'.join(
        f"{'Student' if m['role'] == 'user' else 'AI Tutor'}: {m['content']}"
        for m in conversation_history[-10:]
    )
    subject_ctx = f" The student is studying {subject_name}." if subject_name else ""
    prompt = f"""You are a helpful, friendly AI tutor for school and college students.{subject_ctx}
Answer questions clearly, encourage learning, and explain concepts step by step.
Keep answers concise but thorough. Use examples when helpful.

Conversation so far:
{history_text}

Student: {new_message}
AI Tutor:"""
    return _call_groq(prompt, max_tokens=512)


def generate_practice_quiz(notes_text: str, subject_name: str, num_questions: int = 5) -> list:
    """Feature 3 – AI Practice Quiz Generator. Returns list of question dicts."""
    prompt = f"""Generate {num_questions} practice quiz questions based on the following notes.
Return ONLY valid JSON — a list of objects. Each object must have:
- "question": the question text
- "type": "mcq" or "short"
- "options": list of 4 options (only for mcq, else null)
- "answer": correct answer string

Subject: {subject_name}
Notes: {notes_text[:2000]}

Return JSON only, no markdown, no extra text."""
    raw = _call_groq(prompt, max_tokens=1200)
    try:
        clean = raw.strip().lstrip('```json').lstrip('```').rstrip('```').strip()
        return json.loads(clean)
    except Exception:
        return [{"question": "Could not parse AI response. Please try again.",
                 "type": "short", "options": None, "answer": "N/A"}]


def analyze_student_performance(student_name: str, marks_data: list, attendance_pct: float,
                                rewards_count: int, pending_assignments: int) -> str:
    """Feature 4 – AI Performance Analysis (student view)."""
    marks_summary = '; '.join(
        f"{m['subject']}: {m['obtained']}/{m['total']}" for m in marks_data[:8]
    ) or 'No marks data'
    prompt = f"""You are an AI academic advisor. Analyze this student's performance and give personalized insights.

Student: {student_name}
Attendance: {attendance_pct}%
Marks: {marks_summary}
Rewards earned: {rewards_count}
Pending assignments: {pending_assignments}

Provide:
1. Overall performance summary (2-3 sentences)
2. Strengths to celebrate
3. Areas needing improvement
4. 3 specific, actionable study tips
5. Motivational closing message

Be encouraging, specific, and constructive."""
    return _call_groq(prompt, max_tokens=600)


# ─── TEACHER FEATURES ────────────────────────────────────────────────────────

def generate_quiz_questions(notes_title: str, notes_content: str,
                            num_questions: int = 5, question_type: str = 'mcq') -> list:
    """
    Feature 5 – AI Quiz Question Generator (teacher).

    notes_title   : title of the uploaded note  e.g. "Full Wave Rectifier"
    notes_content : full text extracted from the PDF by the view layer using
                    _extract_text_from_pdf(). May be empty for unreadable files.

    Returns a list of question dicts.
    """
    content = (notes_content or '').strip()

    if not content or len(content) < 30:
        # No content extracted — generate from topic knowledge using the title
        prompt = f"""You are an experienced teacher. Generate {num_questions} {question_type.upper()} questions about the topic: "{notes_title}".
Use your subject knowledge to create meaningful, accurate questions.

Return ONLY a valid JSON array. Each object must have:
- "question": a meaningful question about {notes_title}
- "type": "{question_type}"
- "options": list of exactly 4 strings (for mcq) or null (for short answer)
- "answer": the correct answer (must exactly match one option for mcq)
- "marks": integer 1-5

JSON array only. No markdown. No extra text."""
    else:
        # We have real content — generate questions strictly from it
        prompt = f"""You are an experienced teacher creating exam questions.

STRICT RULES — follow these exactly:
1. Generate questions ONLY about the subject matter in the content
2. Do NOT ask about the document title, structure, or formatting
3. Do NOT generate "What does the title represent?" type questions
4. Questions must test real understanding: concepts, formulas, procedures, facts, observations

Generate exactly {num_questions} {question_type.upper()} questions from the content below.

Return ONLY a valid JSON array. Each object must have:
- "question": a subject-focused question
- "type": "{question_type}"
- "options": list of exactly 4 strings A/B/C/D (for mcq) or null (for short answer)
- "answer": the correct answer string (must exactly match one option for mcq)
- "marks": integer 1-5

Topic: {notes_title}
Content:
{content[:5000]}

JSON array only. No markdown. No extra text."""

    raw = _call_groq(prompt, max_tokens=2000)

    # Parse JSON — handle markdown fences gracefully
    try:
        clean = raw.strip()
        if '```' in clean:
            for part in clean.split('```'):
                part = part.strip().lstrip('json').strip()
                try:
                    result = json.loads(part)
                    if isinstance(result, list) and result:
                        return result
                except Exception:
                    continue
        return json.loads(clean)
    except Exception:
        return [{"question": "Could not parse AI response. Please try again.",
                 "type": question_type, "options": None, "answer": "N/A", "marks": 1}]


def grade_assignment(submission_text: str, assignment_title: str,
                     assignment_description: str, max_marks: int) -> dict:
    """Feature 6 – AI Handwritten Assignment Grader. Returns {marks, feedback}."""
    prompt = f"""You are a strict but fair teacher grading a student assignment.

Assignment: {assignment_title}
Requirements: {assignment_description}
Maximum Marks: {max_marks}

Student's Submission:
{submission_text[:3000]}

Evaluate and return ONLY valid JSON with:
- "marks": integer between 0 and {max_marks}
- "feedback": detailed feedback string (strengths, weaknesses, suggestions)
- "grade_breakdown": short explanation of how marks were awarded

Return JSON only. No markdown. No extra text."""
    raw = _call_groq(prompt, max_tokens=600)
    try:
        clean = raw.strip().lstrip('```json').lstrip('```').rstrip('```').strip()
        return json.loads(clean)
    except Exception:
        return {"marks": 0, "feedback": "Could not parse AI response. Please grade manually.",
                "grade_breakdown": "N/A"}


def analyze_student_performance_teacher(student_name: str, subject: str,
                                        marks_data: list, attendance_pct: float,
                                        submission_rate: float) -> str:
    """Feature 7 – AI Student Performance Analysis (teacher view)."""
    marks_summary = '; '.join(
        f"{m['subject']}: {m['obtained']}/{m['total']}" for m in marks_data[:6]
    ) or 'No marks data'
    prompt = f"""You are an AI teaching assistant helping a teacher understand a student's academic performance.

Student: {student_name}
Subject taught: {subject}
Attendance: {attendance_pct}%
Assignment submission rate: {submission_rate}%
Marks: {marks_summary}

Provide a professional teacher-facing report with:
1. Academic performance summary
2. Behavioral/engagement insights (from attendance & submissions)
3. Risk level: Low / Medium / High
4. Recommended interventions (specific actions the teacher can take)
5. Suggested parent communication points (if needed)

Be professional, data-driven, and actionable."""
    return _call_groq(prompt, max_tokens=600)


def suggest_reward(student_name: str, recent_achievements: list,
                   marks_data: list, attendance_pct: float) -> dict:
    """Feature 8 – AI Reward Suggester. Returns {badge, stars, message}."""
    achievements = '; '.join(recent_achievements) or 'No recent achievements'
    marks_summary = '; '.join(
        f"{m['subject']}: {m['obtained']}/{m['total']}" for m in marks_data[:4]
    ) or 'No marks data'
    prompt = f"""You are an AI reward advisor for teachers. Suggest the most appropriate reward for a student.

Student: {student_name}
Attendance: {attendance_pct}%
Marks: {marks_summary}
Recent achievements: {achievements}

Available badge types:
- gold_star (top academic performance)
- silver_star (good consistent performance)
- bronze_star (showing improvement)
- excellence (outstanding in a specific area)
- participation (active participation)
- top_performer (best in class)
- most_improved (significant improvement)
- creative (creative thinking)
- helper (helping peers)

Return ONLY valid JSON with:
- "badge_type": one of the badge types above
- "stars": integer 1-5
- "message": a warm, specific congratulatory message (2-3 sentences)
- "reasoning": brief explanation for the teacher

JSON only. No markdown."""
    raw = _call_groq(prompt, max_tokens=400)
    try:
        clean = raw.strip().lstrip('```json').lstrip('```').rstrip('```').strip()
        return json.loads(clean)
    except Exception:
        return {"badge_type": "gold_star", "stars": 3,
                "message": "Great work! Keep it up.",
                "reasoning": "Could not parse AI response."}


# ─── INSTITUTION FEATURES ────────────────────────────────────────────────────

def write_announcement(prompt_text: str, institution_name: str,
                       target_audience: str = 'all') -> str:
    """Feature 9 – AI Announcement Writer."""
    audience_map = {'all': 'students and faculty', 'students': 'students',
                    'faculty': 'faculty members'}
    audience = audience_map.get(target_audience, 'all members')
    prompt = f"""You are a professional communications officer for {institution_name} educational institution.
Expand the following brief into a complete, professional announcement for {audience}.

Brief: {prompt_text}

Write a polished announcement with:
- A clear, engaging subject/title suggestion
- A proper formal greeting
- Well-structured body (2-4 paragraphs)
- Clear call-to-action or next steps (if applicable)
- Professional closing

Keep the tone warm yet professional. Do not invent specific dates/names unless given."""
    return _call_groq(prompt, max_tokens=700)


def advise_on_leave(student_name: str, leave_type: str, from_date: str,
                    to_date: str, reason: str, attendance_pct: float,
                    num_days: int) -> dict:
    """Feature 10 – AI Leave Advisor. Returns {recommendation, reasoning, note}."""
    prompt = f"""You are an AI advisor helping a school/college institution decide on a student leave request.

Student: {student_name}
Leave type: {leave_type}
Duration: {from_date} to {to_date} ({num_days} days)
Reason: {reason}
Current attendance: {attendance_pct}%

Institutional policy context:
- Minimum attendance required: 75%
- Medical emergencies always deserve consideration
- Repeated leaves should be flagged

Return ONLY valid JSON with:
- "recommendation": "approve" or "reject" or "conditional"
- "reasoning": 2-3 sentences explaining the recommendation
- "suggested_note": a professional response note to the student (1-2 sentences)
- "attendance_risk": "low", "medium", or "high"

JSON only. No markdown."""
    raw = _call_groq(prompt, max_tokens=400)
    try:
        clean = raw.strip().lstrip('```json').lstrip('```').rstrip('```').strip()
        return json.loads(clean)
    except Exception:
        return {"recommendation": "review",
                "reasoning": "Could not get AI advice. Please review manually.",
                "suggested_note": "Your leave request is under review.",
                "attendance_risk": "medium"}