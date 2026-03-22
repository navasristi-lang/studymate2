from django.db import models
from django.contrib.auth.models import AbstractUser


class CustomUser(AbstractUser):
    USER_TYPES = (
        ('institution', 'Institution'),
        ('student', 'Student'),
        ('faculty', 'Faculty'),
    )
    user_type = models.CharField(max_length=20, choices=USER_TYPES, default='student')
    must_change_password = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.username} ({self.user_type})"


class Institution(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='institution')
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=10, unique=True)
    email = models.EmailField()
    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    logo = models.ImageField(upload_to='institution_logos/', blank=True, null=True)
    upi_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Stream(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='streams')
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=2)

    def __str__(self):
        return f"{self.code} - {self.name}"

    class Meta:
        unique_together = ['institution', 'code']


class Branch(models.Model):
    stream = models.ForeignKey(Stream, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=2)

    def __str__(self):
        return f"{self.code} - {self.name}"


class Subject(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='subjects')
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=2)

    def __str__(self):
        return f"{self.code} - {self.name}"


class Faculty(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='faculty')
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='faculty_members')
    faculty_id = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, related_name='faculty')
    profile_pic = models.ImageField(upload_to='faculty_pics/', blank=True, null=True)
    year_joined = models.IntegerField()
    bio = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.faculty_id} - {self.name}"


class Section(models.Model):
    SEMESTER_CHOICES = [(i, f'Semester {i}') for i in range(1, 9)]
    YEAR_CHOICES = [(i, f'Year {i}') for i in range(1, 5)]

    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='sections')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=10)
    year = models.IntegerField(choices=YEAR_CHOICES)
    semester = models.IntegerField(choices=SEMESTER_CHOICES)
    faculty = models.ManyToManyField('Faculty', through='SectionFaculty', related_name='sections', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['branch', 'year', 'semester', 'name']
        ordering = ['branch', 'year', 'semester', 'name']

    def __str__(self):
        return f"{self.branch.name} | Yr {self.year} Sem {self.semester} | Sec {self.name}"

    def get_student_count(self):
        return self.students.count()

    def get_display_name(self):
        return f"{self.branch.code}-Y{self.year}S{self.semester}-{self.name}"


class SectionFaculty(models.Model):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='section_faculty')
    faculty = models.ForeignKey('Faculty', on_delete=models.CASCADE, related_name='section_assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['section', 'faculty']

    def __str__(self):
        return f"{self.faculty.name} → {self.section}"


class Student(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='student')
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='students')
    student_id = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, related_name='students')
    section = models.ForeignKey('Section', on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    profile_pic = models.ImageField(upload_to='student_pics/', blank=True, null=True)
    year_joined = models.IntegerField()
    bio = models.TextField(blank=True)
    total_stars = models.IntegerField(default=0)
    active_theme = models.ForeignKey('Theme', on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student_id} - {self.name}"

    def get_attendance_percent(self):
        total = Attendance.objects.filter(student=self).count()
        if total == 0:
            return 0
        present = Attendance.objects.filter(student=self, status='present').count()
        return round((present / total) * 100, 1)


class Theme(models.Model):
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    primary_color = models.CharField(max_length=7, default='#1A1D3E')
    accent_color = models.CharField(max_length=7, default='#F5A623')
    bg_color = models.CharField(max_length=7, default='#FAFAF5')
    css_vars = models.TextField(blank=True)
    description = models.TextField(blank=True)
    preview_image = models.ImageField(upload_to='theme_previews/', blank=True, null=True)
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class StudentTheme(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='owned_themes')
    theme = models.ForeignKey(Theme, on_delete=models.CASCADE)
    purchased_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['student', 'theme']


class Assignment(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='assignments')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    due_date = models.DateTimeField()
    attachment = models.FileField(upload_to='assignments/', blank=True, null=True)
    max_marks = models.IntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} - {self.subject.name}"

    def get_submission_count(self):
        return self.submissions.count()


class AssignmentSubmission(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='assignment_submissions')
    text_answer = models.TextField(blank=True)
    file_submission = models.FileField(upload_to='submissions/', blank=True, null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    marks_obtained = models.FloatField(null=True, blank=True)
    feedback = models.TextField(blank=True)
    is_graded = models.BooleanField(default=False)

    class Meta:
        unique_together = ['assignment', 'student']

    def __str__(self):
        return f"{self.student.name} - {self.assignment.title}"


class Note(models.Model):
    FILE_TYPES = (('pdf', 'PDF'), ('ppt', 'PowerPoint'), ('doc', 'Document'), ('other', 'Other'))
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='notes')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to='notes/')
    file_type = models.CharField(max_length=10, choices=FILE_TYPES, default='pdf')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.subject.name}"


class Quiz(models.Model):
    QUIZ_TYPES = (('mcq', 'Multiple Choice'), ('short', 'Short Answer'), ('mixed', 'Mixed'))
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='quizzes')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    quiz_type = models.CharField(max_length=10, choices=QUIZ_TYPES, default='mcq')
    due_date = models.DateTimeField()
    total_marks = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.title

    def update_total_marks(self):
        total = sum(q.marks for q in self.questions.all())
        self.total_marks = total
        self.save()


class QuizQuestion(models.Model):
    Q_TYPES = (('mcq', 'MCQ'), ('short', 'Short Answer'))
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    question_type = models.CharField(max_length=10, choices=Q_TYPES, default='mcq')
    question = models.TextField()
    option_a = models.CharField(max_length=300, blank=True)
    option_b = models.CharField(max_length=300, blank=True)
    option_c = models.CharField(max_length=300, blank=True)
    option_d = models.CharField(max_length=300, blank=True)
    correct_answer = models.CharField(max_length=300)
    marks = models.IntegerField(default=1)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order']


class QuizSubmission(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='quiz_submissions')
    submitted_at = models.DateTimeField(auto_now_add=True)
    total_marks = models.FloatField(null=True, blank=True)
    is_graded = models.BooleanField(default=False)

    class Meta:
        unique_together = ['quiz', 'student']


class QuizAnswer(models.Model):
    submission = models.ForeignKey(QuizSubmission, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(QuizQuestion, on_delete=models.CASCADE)
    answer = models.TextField()
    marks_obtained = models.FloatField(null=True, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)


class Attendance(models.Model):
    STATUS_CHOICES = (('present', 'Present'), ('absent', 'Absent'), ('late', 'Late'))
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='attendance_records')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='present')
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = ['student', 'subject', 'date']

    def __str__(self):
        return f"{self.student.name} - {self.subject.name} - {self.date} - {self.status}"


class Doubt(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='doubts')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    question = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_answered = models.BooleanField(default=False)
    is_resolved = models.BooleanField(default=False)
    upvotes = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.title} by {self.student.name}"


class DoubtReply(models.Model):
    doubt = models.ForeignKey(Doubt, on_delete=models.CASCADE, related_name='replies')
    replied_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    reply = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_faculty_reply = models.BooleanField(default=False)

    def __str__(self):
        return f"Reply by {self.replied_by.username} on {self.doubt.title}"


class Marks(models.Model):
    CATEGORY_CHOICES = (
        ('assignment', 'Assignment'),
        ('quiz', 'Quiz'),
        ('daily', 'Daily Performance'),
        ('exam', 'Exam'),
        ('project', 'Project'),
        ('other', 'Other'),
    )
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='marks')
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='given_marks')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    marks_obtained = models.FloatField()
    total_marks = models.FloatField()
    description = models.CharField(max_length=200, blank=True)
    date = models.DateField(auto_now_add=True)

    def __str__(self):
        return f"{self.student.name} - {self.subject.name} - {self.marks_obtained}/{self.total_marks}"


class Reward(models.Model):
    BADGE_TYPES = (
        ('gold_star', '⭐ Gold Star'),
        ('silver_star', '🌟 Silver Star'),
        ('bronze_star', '✨ Bronze Star'),
        ('excellence', '🏆 Excellence'),
        ('participation', '🎖️ Participation'),
        ('top_performer', '👑 Top Performer'),
        ('most_improved', '📈 Most Improved'),
        ('creative', '🎨 Creative'),
        ('helper', '🤝 Helper'),
    )
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='rewards')
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='given_rewards')
    badge_type = models.CharField(max_length=30, choices=BADGE_TYPES)
    stars = models.IntegerField(default=1)
    message = models.TextField(blank=True)
    awarded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.badge_type} to {self.student.name}"


class Notification(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    link = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-created_at']


# ─── Timetable ────────────────────────────────────────────────────────────────

class TimetableSlot(models.Model):
    DAY_CHOICES = [
        (0, 'Monday'), (1, 'Tuesday'), (2, 'Wednesday'),
        (3, 'Thursday'), (4, 'Friday'), (5, 'Saturday'),
    ]
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='timetable_slots')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetable_slots')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='timetable_slots')
    faculty = models.ForeignKey(Faculty, on_delete=models.SET_NULL, null=True, blank=True, related_name='timetable_slots')
    day = models.IntegerField(choices=DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ['day', 'start_time']

    def __str__(self):
        return f"{self.get_day_display()} {self.start_time} – {self.subject.name}"

    def get_duration_minutes(self):
        from datetime import datetime, date
        start = datetime.combine(date.today(), self.start_time)
        end = datetime.combine(date.today(), self.end_time)
        return int((end - start).seconds / 60)


# ─── Announcements ────────────────────────────────────────────────────────────

class Announcement(models.Model):
    TARGET_CHOICES = [
        ('all', 'Everyone'),
        ('students', 'All Students'),
        ('faculty', 'All Faculty'),
        ('section', 'Specific Section'),
    ]
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='announcements')
    created_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='announcements')
    title = models.CharField(max_length=200)
    body = models.TextField()
    target = models.CharField(max_length=20, choices=TARGET_CHOICES, default='all')
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='announcements')
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return self.title


# ─── Event Calendar ───────────────────────────────────────────────────────────

class CalendarEvent(models.Model):
    EVENT_TYPES = [
        ('holiday', 'Holiday'), ('exam', 'Exam'), ('event', 'Event'),
        ('deadline', 'Deadline'), ('meeting', 'Meeting'), ('other', 'Other'),
    ]
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='events')
    created_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='events')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES, default='event')
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='events')
    is_institution_wide = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_date']

    def __str__(self):
        return f"{self.title} ({self.start_date})"


# ─── Syllabus Tracker ─────────────────────────────────────────────────────────

class SyllabusTopic(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='syllabus_topics')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='syllabus_topics')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='syllabus_topics')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = models.IntegerField(default=0)
    is_covered = models.BooleanField(default=False)
    covered_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']

    def __str__(self):
        return f"{self.subject.name} – {self.title}"


# ─── Leave Management ─────────────────────────────────────────────────────────

class LeaveRequest(models.Model):
    """
    Student leave request — 2-stage approval:
      Stage 1: Teacher gives a recommendation (teacher_status).
      Stage 2: Institution makes the FINAL decision (status).
    The student is notified only after institution's final decision.
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    TEACHER_STATUS_CHOICES = [
        ('pending', 'Pending Teacher Review'),
        ('recommended_approve', 'Teacher Recommends Approve'),
        ('recommended_reject', 'Teacher Recommends Reject'),
    ]
    LEAVE_TYPES = [
        ('medical', 'Medical'),
        ('personal', 'Personal'),
        ('family', 'Family Emergency'),
        ('other', 'Other'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='leave_requests')
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPES, default='personal')
    from_date = models.DateField()
    to_date = models.DateField()
    reason = models.TextField()

    # ── Stage 1: Teacher recommendation ──────────────────────────────────────
    teacher_status = models.CharField(
        max_length=30, choices=TEACHER_STATUS_CHOICES, default='pending'
    )
    teacher_note = models.CharField(max_length=300, blank=True)
    reviewed_by = models.ForeignKey(
        Faculty, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_leaves'
    )
    teacher_reviewed_at = models.DateTimeField(null=True, blank=True)

    # ── Stage 2: Institution final decision ───────────────────────────────────
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    review_note = models.CharField(max_length=300, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.name} – {self.from_date} to {self.to_date} ({self.status})"

    def get_days(self):
        return (self.to_date - self.from_date).days + 1

    def teacher_recommendation_display(self):
        if self.teacher_status == 'recommended_approve':
            return '✅ Recommends Approve'
        elif self.teacher_status == 'recommended_reject':
            return '❌ Recommends Reject'
        return '⏳ Awaiting Teacher'


class FacultyLeaveRequest(models.Model):
    """
    Leave request submitted by a teacher/faculty member.
    Approved or rejected directly by the institution.
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    LEAVE_TYPES = [
        ('medical', 'Medical'),
        ('personal', 'Personal'),
        ('family', 'Family Emergency'),
        ('duty', 'On Duty / Official'),
        ('other', 'Other'),
    ]

    faculty = models.ForeignKey(
        Faculty, on_delete=models.CASCADE, related_name='leave_requests'
    )
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPES, default='personal')
    from_date = models.DateField()
    to_date = models.DateField()
    reason = models.TextField()

    # Institution decision
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    review_note = models.CharField(max_length=300, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.faculty.name} – {self.from_date} to {self.to_date} ({self.status})"

    def get_days(self):
        return (self.to_date - self.from_date).days + 1


# ─── Internal Marks Weightage ─────────────────────────────────────────────────

class InternalWeightage(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='weightages')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='weightages')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='weightages')
    exam_weight = models.FloatField(default=40.0)
    quiz_weight = models.FloatField(default=20.0)
    assignment_weight = models.FloatField(default=20.0)
    daily_weight = models.FloatField(default=10.0)
    project_weight = models.FloatField(default=10.0)
    total_internal_marks = models.FloatField(default=100.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['subject', 'section']

    def __str__(self):
        return f"Weightage for {self.subject.name} – {self.section}"