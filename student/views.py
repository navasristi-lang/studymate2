from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum
from core.models import (Student, Faculty, Assignment, AssignmentSubmission,
                         Note, Quiz, QuizQuestion, QuizSubmission, QuizAnswer,
                         Attendance, Doubt, DoubtReply, Marks, Reward, Theme,
                         StudentTheme, Notification, Subject,
                         Announcement, CalendarEvent, TimetableSlot,
                         SyllabusTopic, LeaveRequest, InternalWeightage)
from datetime import date
from core.utils import calculate_internal_marks


def student_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or request.user.user_type != 'student':
            messages.error(request, 'Access denied.')
            return redirect('accounts:login')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


def get_student(request):
    return get_object_or_404(Student, user=request.user)


@student_required
def dashboard(request):
    student = get_student(request)
    branch = student.branch

    # Attendance summary
    total_att = Attendance.objects.filter(student=student).count()
    present_att = Attendance.objects.filter(student=student, status='present').count()
    att_pct = round((present_att / total_att * 100), 1) if total_att > 0 else 0

    # Pending assignments
    subject_ids = Subject.objects.filter(branch=branch).values_list('id', flat=True) if branch else []
    pending = Assignment.objects.filter(
        subject__in=subject_ids, is_active=True
    ).exclude(
        submissions__student=student
    ).count()

    # Total marks
    marks_data = Marks.objects.filter(student=student)
    total_scored = marks_data.aggregate(s=Sum('marks_obtained'))['s'] or 0
    total_possible = marks_data.aggregate(s=Sum('total_marks'))['s'] or 1
    avg_pct = round((total_scored / total_possible * 100), 1)

    # Recent items
    recent_assignments = Assignment.objects.filter(subject__in=subject_ids).order_by('-created_at')[:4]
    recent_notes = Note.objects.filter(subject__in=subject_ids).order_by('-uploaded_at')[:4]
    my_rewards = student.rewards.all().order_by('-awarded_at')[:6]
    my_marks = marks_data.order_by('-date')[:5]
    notifications = Notification.objects.filter(user=request.user, is_read=False)[:5]

    context = {
        'student': student,
        'att_pct': att_pct,
        'total_att': total_att,
        'present_att': present_att,
        'pending_assignments': pending,
        'avg_pct': avg_pct,
        'total_stars': student.total_stars,
        'recent_assignments': recent_assignments,
        'recent_notes': recent_notes,
        'my_rewards': my_rewards,
        'my_marks': my_marks,
        'notifications': notifications,
    }
    return render(request, 'student/dashboard.html', context)


@student_required
def assignments(request):
    student = get_student(request)
    branch = student.branch
    subject_ids = Subject.objects.filter(branch=branch).values_list('id', flat=True) if branch else []
    all_assignments = Assignment.objects.filter(subject__in=subject_ids).order_by('-created_at')

    if request.method == 'POST':
        assignment_id = request.POST.get('assignment_id')
        assignment = get_object_or_404(Assignment, id=assignment_id)
        text_answer = request.POST.get('text_answer', '')
        file_sub = request.FILES.get('file_submission')

        if AssignmentSubmission.objects.filter(assignment=assignment, student=student).exists():
            messages.error(request, 'You have already submitted this assignment.')
        else:
            sub = AssignmentSubmission(assignment=assignment, student=student, text_answer=text_answer)
            if file_sub:
                sub.file_submission = file_sub
            sub.save()
            Notification.objects.create(
                user=assignment.faculty.user,
                title=f'New Submission: {assignment.title}',
                message=f'{student.name} submitted assignment "{assignment.title}"',
                link=f'/teacher/assignments/{assignment.id}/'
            )
            messages.success(request, 'Assignment submitted!')

    assignments_with_status = []
    for a in all_assignments:
        sub = AssignmentSubmission.objects.filter(assignment=a, student=student).first()
        assignments_with_status.append({'assignment': a, 'submission': sub})

    context = {'student': student, 'assignments': assignments_with_status}
    return render(request, 'student/assignments.html', context)


@student_required
def doubts(request):
    student = get_student(request)
    branch = student.branch
    subject_ids = Subject.objects.filter(branch=branch).values_list('id', flat=True) if branch else []

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'ask':
            title = request.POST.get('title', '').strip()
            question = request.POST.get('question', '').strip()
            subject_id = request.POST.get('subject_id')
            if title and question and subject_id:
                subject = get_object_or_404(Subject, id=subject_id)
                d = Doubt.objects.create(student=student, subject=subject, title=title, question=question)
                # Notify faculty
                faculties = Faculty.objects.filter(subject=subject)
                for f in faculties:
                    Notification.objects.create(
                        user=f.user,
                        title=f'New Doubt: {title}',
                        message=f'{student.name} asked: {question[:80]}',
                        link='/teacher/doubts/'
                    )
                messages.success(request, 'Doubt posted!')
            else:
                messages.error(request, 'All fields are required.')
        elif action == 'reply':
            doubt_id = request.POST.get('doubt_id')
            reply_text = request.POST.get('reply', '').strip()
            if doubt_id and reply_text:
                doubt = get_object_or_404(Doubt, id=doubt_id)
                DoubtReply.objects.create(
                    doubt=doubt, replied_by=request.user,
                    reply=reply_text, is_faculty_reply=False
                )
                messages.success(request, 'Reply posted!')

    all_doubts = Doubt.objects.filter(subject__in=subject_ids).order_by('-created_at').prefetch_related('replies')
    my_doubts = all_doubts.filter(student=student)
    other_doubts = all_doubts.exclude(student=student)
    subjects = Subject.objects.filter(branch=branch) if branch else []

    context = {
        'student': student,
        'my_doubts': my_doubts,
        'other_doubts': other_doubts,
        'subjects': subjects
    }
    return render(request, 'student/doubts.html', context)


@student_required
def quizzes(request):
    student = get_student(request)
    branch = student.branch
    subject_ids = Subject.objects.filter(branch=branch).values_list('id', flat=True) if branch else []
    all_quizzes = Quiz.objects.filter(subject__in=subject_ids, is_active=True).order_by('-created_at')

    quizzes_with_status = []
    for q in all_quizzes:
        sub = QuizSubmission.objects.filter(quiz=q, student=student).first()
        quizzes_with_status.append({'quiz': q, 'submission': sub})

    context = {'student': student, 'quizzes': quizzes_with_status}
    return render(request, 'student/quizzes.html', context)


@student_required
def take_quiz(request, pk):
    student = get_student(request)
    quiz = get_object_or_404(Quiz, pk=pk)

    if QuizSubmission.objects.filter(quiz=quiz, student=student).exists():
        messages.info(request, 'You have already submitted this quiz.')
        return redirect('student:quizzes')

    if request.method == 'POST':
        submission = QuizSubmission.objects.create(quiz=quiz, student=student)
        total_auto = 0
        needs_grading = False
        for question in quiz.questions.all():
            ans = request.POST.get(f'q_{question.id}', '')
            is_correct = None
            marks_obt = None
            if question.question_type == 'mcq':
                is_correct = ans.strip().upper() == question.correct_answer.strip().upper()
                marks_obt = question.marks if is_correct else 0
                total_auto += marks_obt
            else:
                needs_grading = True
            QuizAnswer.objects.create(
                submission=submission, question=question,
                answer=ans, marks_obtained=marks_obt, is_correct=is_correct
            )
        if not needs_grading:
            submission.total_marks = total_auto
            submission.is_graded = True
            submission.save()
            Marks.objects.create(
                student=student, faculty=quiz.faculty,
                subject=quiz.subject, category='quiz',
                marks_obtained=total_auto, total_marks=quiz.total_marks,
                description=quiz.title[:50]
            )
        messages.success(request, f'Quiz submitted! {"Marks: " + str(total_auto) + "/" + str(quiz.total_marks) if not needs_grading else "Awaiting teacher review."}')
        return redirect('student:quizzes')

    questions = quiz.questions.all()
    context = {'student': student, 'quiz': quiz, 'questions': questions}
    return render(request, 'student/take_quiz.html', context)


@student_required
def notes(request):
    student = get_student(request)
    branch = student.branch
    subject_ids = Subject.objects.filter(branch=branch).values_list('id', flat=True) if branch else []
    subject_filter = request.GET.get('subject', '')

    all_notes = Note.objects.filter(subject__in=subject_ids).order_by('-uploaded_at')
    if subject_filter:
        all_notes = all_notes.filter(subject_id=subject_filter)

    subjects = Subject.objects.filter(branch=branch) if branch else []
    context = {'student': student, 'notes': all_notes, 'subjects': subjects, 'subject_filter': subject_filter}
    return render(request, 'student/notes.html', context)


@student_required
def my_marks(request):
    student = get_student(request)
    all_marks = Marks.objects.filter(student=student).order_by('-date')
    context = {'student': student, 'all_marks': all_marks}
    return render(request, 'student/marks.html', context)


@student_required
def my_rewards(request):
    student = get_student(request)
    rewards = student.rewards.all().order_by('-awarded_at')
    context = {'student': student, 'rewards': rewards}
    return render(request, 'student/rewards.html', context)


@student_required
def my_attendance(request):
    student = get_student(request)
    attendance = Attendance.objects.filter(student=student).order_by('-date')
    context = {'student': student, 'attendance': attendance}
    return render(request, 'student/attendance.html', context)


@student_required
def store(request):
    student = get_student(request)
    all_themes = Theme.objects.filter(is_default=False)
    owned = StudentTheme.objects.filter(student=student).values_list('theme_id', flat=True)
    inst = student.institution

    themes_with_status = []
    for t in all_themes:
        themes_with_status.append({'theme': t, 'owned': t.id in owned})

    context = {
        'student': student,
        'themes': themes_with_status,
        'upi_id': inst.upi_id,
        'institution': inst
    }
    return render(request, 'student/store.html', context)


@student_required
def apply_theme(request, theme_id):
    student = get_student(request)
    theme = get_object_or_404(Theme, id=theme_id)
    owned = StudentTheme.objects.filter(student=student, theme=theme).exists()

    if owned or theme.is_default:
        student.active_theme = theme
        student.save()
        messages.success(request, f'Theme "{theme.name}" applied!')
    else:
        messages.error(request, 'You need to purchase this theme first.')

    return redirect('student:store')


@student_required
def mark_theme_purchased(request, theme_id):
    """Mark theme as purchased (manual verification by institution)"""
    student = get_student(request)
    theme = get_object_or_404(Theme, id=theme_id)
    StudentTheme.objects.get_or_create(student=student, theme=theme)
    student.active_theme = theme
    student.save()
    messages.success(request, f'Theme "{theme.name}" unlocked and applied!')
    return redirect('student:store')


@student_required
def student_settings(request):
    student = get_student(request)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'profile':
            student.name = request.POST.get('name', student.name)
            student.email = request.POST.get('email', student.email)
            student.phone = request.POST.get('phone', student.phone)
            student.bio = request.POST.get('bio', student.bio)
            if request.FILES.get('profile_pic'):
                student.profile_pic = request.FILES['profile_pic']
            student.save()
            messages.success(request, 'Profile updated.')
        elif action == 'password':
            old_pw = request.POST.get('old_password')
            new_pw = request.POST.get('new_password')
            if request.user.check_password(old_pw):
                request.user.set_password(new_pw)
                request.user.save()
                messages.success(request, 'Password changed. Please login again.')
                return redirect('accounts:login')
            else:
                messages.error(request, 'Incorrect current password.')

    context = {'student': student}
    return render(request, 'student/settings.html', context)


@student_required
def mark_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', '/'))


# ═══════════════════════════════════════════════════════════════════════════════
# ANNOUNCEMENTS (student view)
# ═══════════════════════════════════════════════════════════════════════════════

@student_required
def announcements(request):
    from django.db.models import Q as DQ
    student = get_object_or_404(Student, user=request.user)
    ann = Announcement.objects.filter(
        institution=student.institution
    ).filter(
        DQ(target='all') |
        DQ(target='students') |
        DQ(target='section', section=student.section)
    ).distinct().order_by('-is_pinned', '-created_at')

    context = {'student': student, 'announcements': ann}
    return render(request, 'student/announcements.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# TIMETABLE (student view)
# ═══════════════════════════════════════════════════════════════════════════════

@student_required
def timetable(request):
    student = get_object_or_404(Student, user=request.user)
    slots = TimetableSlot.objects.filter(
        section=student.section
    ).select_related('subject', 'faculty').order_by('day', 'start_time') if student.section else []

    days = [(0,'Monday'),(1,'Tuesday'),(2,'Wednesday'),(3,'Thursday'),(4,'Friday'),(5,'Saturday')]
    slot_map = {d: [] for d, _ in days}
    for slot in slots:
        slot_map[slot.day].append(slot)
    slots_by_day = [(day_name, slot_map[day_num]) for day_num, day_name in days]

    context = {
        'student': student,
        'slots_by_day': slots_by_day,
    }
    return render(request, 'student/timetable.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# CALENDAR (student view)
# ═══════════════════════════════════════════════════════════════════════════════

@student_required
def calendar(request):
    from datetime import date, timedelta
    from collections import defaultdict
    from django.db.models import Q as DQ
    student = get_object_or_404(Student, user=request.user)
    today = date.today()

    events = CalendarEvent.objects.filter(
        institution=student.institution,
        start_date__gte=today - timedelta(days=7)
    ).filter(
        DQ(is_institution_wide=True) | DQ(section=student.section)
    ).order_by('start_date')

    grouped = defaultdict(list)
    for ev in events:
        grouped[ev.start_date.strftime('%B %Y')].append(ev)

    context = {
        'student': student,
        'grouped_events': dict(grouped),
        'today': today,
    }
    return render(request, 'student/calendar.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# LEAVE MANAGEMENT (student apply + view)
# ═══════════════════════════════════════════════════════════════════════════════

@student_required
def leave(request):
    student = get_object_or_404(Student, user=request.user)

    if request.method == 'POST':
        leave_type = request.POST.get('leave_type', 'personal')
        from_date = request.POST.get('from_date')
        to_date = request.POST.get('to_date')
        reason = request.POST.get('reason', '').strip()
        if from_date and to_date and reason:
            LeaveRequest.objects.create(
                student=student, leave_type=leave_type,
                from_date=from_date, to_date=to_date, reason=reason
            )
            messages.success(request, 'Leave request submitted successfully.')
        else:
            messages.error(request, 'Please fill all required fields.')
        return redirect('student:leave')

    my_leaves = LeaveRequest.objects.filter(student=student)
    context = {'student': student, 'leaves': my_leaves}
    return render(request, 'student/leave.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# SYLLABUS (student view — read-only progress)
# ═══════════════════════════════════════════════════════════════════════════════

@student_required
def syllabus(request):
    student = get_object_or_404(Student, user=request.user)

    # Group by subject
    topics_qs = SyllabusTopic.objects.filter(
        section=student.section
    ).select_related('subject', 'faculty').order_by('subject__name', 'order') if student.section else []

    # Group by subject
    from collections import defaultdict
    grouped = defaultdict(list)
    for t in topics_qs:
        grouped[t.subject].append(t)

    subjects_data = []
    for subject, topics in grouped.items():
        total = len(topics)
        covered = sum(1 for t in topics if t.is_covered)
        subjects_data.append({
            'subject': subject,
            'topics': topics,
            'total': total,
            'covered': covered,
            'progress': round((covered / total) * 100) if total > 0 else 0,
        })

    context = {'student': student, 'subjects_data': subjects_data}
    return render(request, 'student/syllabus.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# INTERNAL MARKS (student sees own calculated internal score)
# ═══════════════════════════════════════════════════════════════════════════════

@student_required
def internal_marks(request):
    import json
    from datetime import date, timedelta
    student = get_object_or_404(Student, user=request.user)

    results = []
    if student.section:
        weightages = InternalWeightage.objects.filter(section=student.section).select_related('subject')
        for w in weightages:
            calc = calculate_internal_marks(student, w.subject, w)
            results.append({'subject': w.subject, 'weightage': w, 'calc': calc})

    # Performance trend — marks over last 60 days
    today = date.today()
    trend_labels, trend_scores = [], []
    for i in range(59, -1, -1):
        d = today - timedelta(days=i)
        day_marks = Marks.objects.filter(student=student, date=d)
        if day_marks.exists():
            scores = [(m.marks_obtained / m.total_marks * 100) for m in day_marks if m.total_marks > 0]
            avg = round(sum(scores) / len(scores), 1) if scores else None
            if avg is not None:
                trend_labels.append(d.strftime('%b %d'))
                trend_scores.append(avg)

    context = {
        'student': student,
        'results': results,
        'trend_labels': json.dumps(trend_labels),
        'trend_scores': json.dumps(trend_scores),
    }
    return render(request, 'student/internal_marks.html', context)

@student_required
def report_card(request):
    import json
    from datetime import date
    student = get_object_or_404(Student, user=request.user)
    institution = student.institution

    # Attendance
    total_att = Attendance.objects.filter(student=student).count()
    present_att = Attendance.objects.filter(student=student, status='present').count()
    att_pct = round((present_att / total_att * 100), 1) if total_att > 0 else 0

    # Subject summaries
    from core.models import Marks as MarksModel
    subjects_with_marks = MarksModel.objects.filter(student=student).values_list('subject', flat=True).distinct()
    subject_summaries = []
    overall_scores = []

    for subj_id in subjects_with_marks:
        from core.models import Subject
        subj = Subject.objects.filter(id=subj_id).first()
        if not subj:
            continue
        marks_qs = MarksModel.objects.filter(student=student, subject=subj)
        scores = [(m.marks_obtained / m.total_marks * 100) for m in marks_qs if m.total_marks > 0]
        avg_pct = round(sum(scores) / len(scores), 1) if scores else 0
        overall_scores.append(avg_pct)

        # Grade
        if avg_pct >= 90: grade, grade_label = 'O', 'Outstanding'
        elif avg_pct >= 80: grade, grade_label = 'A+', 'Excellent'
        elif avg_pct >= 70: grade, grade_label = 'A', 'Very Good'
        elif avg_pct >= 60: grade, grade_label = 'B+', 'Good'
        elif avg_pct >= 50: grade, grade_label = 'B', 'Above Average'
        elif avg_pct >= 40: grade, grade_label = 'C', 'Average'
        else: grade, grade_label = 'F', 'Fail'

        # Internal marks
        weightage = InternalWeightage.objects.filter(subject=subj, section=student.section).first()
        internal = calculate_internal_marks(student, subj, weightage) if weightage else None

        subject_summaries.append({
            'subject': subj, 'avg_pct': avg_pct,
            'grade': grade, 'grade_label': grade_label, 'internal': internal,
        })

    overall_avg = round(sum(overall_scores) / len(overall_scores), 1) if overall_scores else 0
    if overall_avg >= 90: overall_grade, overall_grade_label = 'O', 'Outstanding'
    elif overall_avg >= 80: overall_grade, overall_grade_label = 'A+', 'Excellent'
    elif overall_avg >= 70: overall_grade, overall_grade_label = 'A', 'Very Good'
    elif overall_avg >= 60: overall_grade, overall_grade_label = 'B+', 'Good'
    elif overall_avg >= 50: overall_grade, overall_grade_label = 'B', 'Above Average'
    elif overall_avg >= 40: overall_grade, overall_grade_label = 'C', 'Average'
    else: overall_grade, overall_grade_label = 'F', 'Fail'

    rewards = student.rewards.all()

    # PDF generation
    if request.GET.get('pdf') == '1':
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib import colors
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import cm
            import io
            from django.http import HttpResponse

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=1.5*cm, bottomMargin=1.5*cm)
            styles = getSampleStyleSheet()
            story = []

            title_style = ParagraphStyle('title', fontSize=18, fontName='Helvetica-Bold', spaceAfter=4, alignment=1)
            sub_style = ParagraphStyle('sub', fontSize=10, fontName='Helvetica', spaceAfter=2, alignment=1, textColor=colors.grey)
            heading_style = ParagraphStyle('heading', fontSize=12, fontName='Helvetica-Bold', spaceAfter=6, spaceBefore=12)

            story.append(Paragraph('STUDYMATE', title_style))
            story.append(Paragraph(institution.name, sub_style))
            story.append(Paragraph('Student Report Card', ParagraphStyle('badge', fontSize=11, fontName='Helvetica-Bold', alignment=1, textColor=colors.HexColor('#F4A826'))))
            story.append(Spacer(1, 0.4*cm))

            info_data = [
                ['Student', student.name, 'ID', student.student_id],
                ['Branch', student.branch.name if student.branch else '—', 'Section', student.section.get_display_name() if student.section else '—'],
                ['Year Joined', str(student.year_joined), 'Generated', date.today().strftime('%d %b %Y')],
            ]
            info_table = Table(info_data, colWidths=[3*cm, 6*cm, 3*cm, 6*cm])
            info_table.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
                ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
                ('FONTNAME', (2,0), (2,-1), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
                ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F7F8FF')),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E8EAF6')),
                ('PADDING', (0,0), (-1,-1), 6),
            ]))
            story.append(info_table)
            story.append(Spacer(1, 0.4*cm))

            story.append(Paragraph('Attendance', heading_style))
            att_data = [['Total Classes', 'Present', 'Absent', 'Attendance %'],
                        [str(total_att), str(present_att), str(total_att - present_att), f'{att_pct}%']]
            att_table = Table(att_data, colWidths=[4.5*cm]*4)
            att_table.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1C1F4A')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E8EAF6')),
                ('PADDING', (0,0), (-1,-1), 6),
            ]))
            story.append(att_table)

            story.append(Paragraph('Academic Performance', heading_style))
            perf_data = [['Subject', 'Avg Score', 'Internal', 'Grade', 'Remarks']]
            for s in subject_summaries:
                internal_str = f"{s['internal']['final']}/{s['internal']['total_internal_marks']}" if s['internal'] and s['internal']['final'] is not None else '—'
                perf_data.append([s['subject'].name, f"{s['avg_pct']}%", internal_str, s['grade'], s['grade_label']])
            perf_data.append(['Overall', f'{overall_avg}%', '—', overall_grade, overall_grade_label])

            perf_table = Table(perf_data, colWidths=[5*cm, 3*cm, 3*cm, 2*cm, 5*cm])
            perf_table.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1C1F4A')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor('#F7F8FF')),
                ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E8EAF6')),
                ('PADDING', (0,0), (-1,-1), 6),
            ]))
            story.append(perf_table)

            if rewards.exists():
                story.append(Paragraph('Rewards & Badges', heading_style))
                reward_text = ', '.join([r.get_badge_type_display() + f' ({r.stars}⭐)' for r in rewards])
                story.append(Paragraph(reward_text, styles['Normal']))

            story.append(Spacer(1, 0.6*cm))
            story.append(Paragraph(f'Generated on {date.today().strftime("%d %B %Y")} · STUDYMATE – {institution.name}',
                ParagraphStyle('footer', fontSize=8, alignment=1, textColor=colors.grey)))

            doc.build(story)
            buffer.seek(0)
            response = HttpResponse(buffer, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="report_card_{student.student_id}.pdf"'
            return response
        except ImportError:
            messages.error(request, 'PDF generation requires reportlab. Run: pip install reportlab')

    context = {
        'student': student,
        'institution': institution,
        'total_att': total_att,
        'present_att': present_att,
        'att_pct': att_pct,
        'subject_summaries': subject_summaries,
        'overall_avg': overall_avg,
        'overall_grade': overall_grade,
        'overall_grade_label': overall_grade_label,
        'rewards': rewards,
        'generated_date': date.today().strftime('%d %B %Y'),
    }
    return render(request, 'student/report_card.html', context)

# ═══════════════════════════════════════════════════════════════════════════════
# AI FEATURES — STUDENT
# ═══════════════════════════════════════════════════════════════════════════════

import json as _json
from django.http import JsonResponse
from django.views.decorators.http import require_POST


@student_required
def ai_summarize_notes(request, note_id):
    """Feature 1 – AI Notes Summarizer."""
    from core.ai_utils import summarize_notes
    note = get_object_or_404(Note, id=note_id)
    student = get_student(request)
    # Ensure student has access to this note
    branch = student.branch
    if branch and note.subject and note.subject.branch != branch:
        return JsonResponse({'error': 'Access denied.'}, status=403)
    summary = summarize_notes(note.title, note.description or note.title)
    return JsonResponse({'summary': summary})


@student_required
def ai_study_chat(request):
    """Feature 2 – AI Study Chat (multi-turn)."""
    from core.ai_utils import chat_with_ai
    student = get_student(request)
    if request.method == 'POST':
        data = _json.loads(request.body)
        history = data.get('history', [])
        message = data.get('message', '').strip()
        subject_name = data.get('subject', '')
        if not message:
            return JsonResponse({'error': 'Empty message.'}, status=400)
        reply = chat_with_ai(history, message, subject_name)
        return JsonResponse({'reply': reply})
    # GET — render chat page
    student = get_student(request)
    branch = student.branch
    subjects = Subject.objects.filter(branch=branch) if branch else []
    context = {'student': student, 'subjects': subjects}
    return render(request, 'student/ai_study_chat.html', context)


@student_required
def ai_practice_quiz(request):
    """Feature 3 – AI Practice Quiz Generator."""
    from core.ai_utils import generate_practice_quiz
    student = get_student(request)
    branch = student.branch
    subjects = Subject.objects.filter(branch=branch) if branch else []

    if request.method == 'POST':
        note_id = request.POST.get('note_id')
        num_q = int(request.POST.get('num_questions', 5))
        note = get_object_or_404(Note, id=note_id)
        questions = generate_practice_quiz(
            note.description or note.title, note.subject.name, num_q
        )
        return JsonResponse({'questions': questions, 'note_title': note.title})

    notes = Note.objects.filter(subject__branch=branch).order_by('-uploaded_at') if branch else []
    context = {'student': student, 'notes': notes, 'subjects': subjects}
    return render(request, 'student/ai_practice_quiz.html', context)


@student_required
def ai_performance_analysis(request):
    """Feature 4 – AI Performance Analysis."""
    from core.ai_utils import analyze_student_performance
    from django.db.models import Sum
    student = get_student(request)
    marks_qs = Marks.objects.filter(student=student).select_related('subject')
    marks_data = [
        {'subject': m.subject.name if m.subject else 'Unknown',
         'obtained': m.marks_obtained, 'total': m.total_marks}
        for m in marks_qs
    ]
    att_pct = student.get_attendance_percent()
    rewards_count = student.rewards.count()
    branch = student.branch
    subject_ids = Subject.objects.filter(branch=branch).values_list('id', flat=True) if branch else []
    pending = Assignment.objects.filter(
        subject__in=subject_ids, is_active=True
    ).exclude(submissions__student=student).count()

    analysis = analyze_student_performance(
        student.name, marks_data, att_pct, rewards_count, pending
    )
    context = {
        'student': student,
        'analysis': analysis,
        'marks_data': marks_data,
        'att_pct': att_pct,
        'rewards_count': rewards_count,
        'pending': pending,
    }
    return render(request, 'student/ai_performance_analysis.html', context)
