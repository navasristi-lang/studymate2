# STUDYMATE – College Management System

A complete full-stack college management platform built with **Django** (backend) and **HTML/CSS/JavaScript** (frontend), using **SQLite** as the database.

---

## 🏫 Features

### Institution Portal
- Register and manage your institution
- Auto-generate unique Student & Faculty IDs (e.g. `26BCSA11`)
- Add students and faculty with profile pictures
- Define academic structure: Streams → Branches → Subjects
- Track attendance across all classes
- View student profiles, marks, and rewards

### 👨‍🏫 Teacher Portal
- Dashboard with quick overview
- **Assignments** – Create & grade student submissions
- **Quizzes** – MCQ and short-answer quizzes with auto/manual grading
- **Notes** – Upload PDF/PPT study material
- **Doubts** – Answer student questions
- **Attendance** – Mark present/absent/late with bulk select
- **Marks** – Record marks by category (exam, quiz, project, etc.)
- **Rewards** – Award badges and stars to outstanding students

### 🎓 Student Portal
- Dashboard with stats (attendance %, avg score, stars)
- **Assignments** – Submit via text or file upload
- **Quizzes** – Interactive MCQ with visual selection
- **Notes** – Download PDF/PPT notes by subject
- **Doubts** – Ask questions and help peers
- **Marks** – View all scores with progress bars
- **Attendance** – Full attendance log
- **Rewards** – Display earned badges
- **Theme Store** – Purchase & apply colour themes via UPI

---

## 🚀 Quick Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Migrations
```bash
python manage.py makemigrations core
python manage.py makemigrations
python manage.py migrate
```

### 3. Create Superuser (optional)
```bash
python manage.py createsuperuser
```

### 4. Create Default Themes
```bash
python setup_themes.py
```

### 5. Run the Server
```bash
python manage.py runserver
```

Visit: **http://127.0.0.1:8000**

---

## 🔑 How Login Works

| User Type   | Username                   | Default Password |
|-------------|----------------------------|------------------|
| Institution | Institution Code (e.g. `ABCTECH`) | Set at registration |
| Faculty     | Faculty ID (e.g. `26FMAA01`) | `12345678` |
| Student     | Student ID (e.g. `26BCSA11`) | `12345678` |

> All faculty/students are **forced to change** their password on first login.

---

## 🆔 ID Format

```
26  B  CS  A  11
|   |   |  |   |
|   |   |  |   └── Serial number (01–99 then B01...)
|   |   |  └──── Serial letter (A, B, C...)
|   |   └────── Branch code (CS = Computer Science)
|   └─────────── Stream code (B = Bachelor)
└──────────────── Year of joining (26 = 2026)
```

---

## 📁 Project Structure

```
studymate/
├── manage.py
├── requirements.txt
├── setup_themes.py
├── studymate/          # Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── core/               # All database models & utilities
│   ├── models.py       # CustomUser, Institution, Student, Faculty, etc.
│   └── utils.py        # ID generation functions
├── accounts/           # Login, register, change password
├── institution/        # Institution dashboard & management
├── teacher/            # Teacher features
├── student/            # Student features
├── templates/
│   ├── base.html       # Shared layout with sidebar
│   ├── accounts/       # Login, register, change password
│   ├── institution/    # Institution templates
│   ├── teacher/        # Teacher templates
│   └── student/        # Student templates
├── static/             # CSS, JS, images
└── media/              # Uploaded files
```

---

## 💡 First-Time Workflow

1. **Register** your institution at `/accounts/register/`
2. Go to **Structure** → Add Streams, Branches, Subjects
3. Go to **Add Faculty** → Enter details → Get Faculty ID
4. Go to **Add Student** → Enter details → Get Student ID
5. Share the IDs with faculty/students; default password: `12345678`
6. Faculty logs in → Creates assignments, quizzes, notes
7. Students log in → Submit work, ask doubts, take quizzes

---

## 🎨 Theme Store

Students can purchase visual themes from the **Theme Store**:
1. Student sees the theme price
2. Transfers payment to the institution's UPI ID
3. Shows payment screenshot to institution
4. Institution unlocks the theme for the student (or student self-confirms)

---

## ⚙️ Production Notes

- Change `SECRET_KEY` in `settings.py`
- Set `DEBUG = False`
- Configure a production database (PostgreSQL recommended)
- Set up `ALLOWED_HOSTS`
- Run `python manage.py collectstatic`
- Use Gunicorn + Nginx for deployment

---

## 🛠 Tech Stack

| Layer    | Technology             |
|----------|------------------------|
| Backend  | Django 4.2             |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Frontend | HTML5, CSS3, Vanilla JS |
| Fonts    | Syne + DM Sans (Google Fonts) |
| Icons    | Font Awesome 6         |
| Auth     | Django built-in auth   |

---

Built with ❤️ by STUDYMATE
