from core.utils import calculate_internal_marks
from core.notifications import notify_absence, notify_result
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Avg, Count
from core.models import (Faculty, Student, Assignment, AssignmentSubmission,
                         Note, Quiz, QuizQuestion, QuizSubmission, QuizAnswer,
                         Attendance, Doubt, DoubtReply, Marks, Reward, Branch,
                         Subject, Notification, Section,
                         TimetableSlot, Announcement, CalendarEvent,
                         SyllabusTopic, LeaveRequest, FacultyLeaveRequest,
                         InternalWeightage)
from datetime import date, datetime


def faculty_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or request.user.user_type != 'faculty':
            messages.error(request, 'Access denied.')
            return redirect('accounts:login')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


def get_faculty(request):
    return get_object_or_404(Faculty, user=request.user)


def get_section_students(faculty):
    sections = faculty.sections.all()
    if sections.exists():
        return Student.objects.filter(section__in=sections, institution=faculty.institution)
    return Student.objects.none()


def get_selected_section(request, faculty):
    all_sections = faculty.sections.all().order_by('branch__name', 'year', 'semester', 'name')
    selected_section = None
    section_id = request.GET.get('section') or request.POST.get('section_filter')
    if section_id:
        selected_section = all_sections.filter(id=section_id).first()
    if not selected_section and all_sections.exists():
        selected_section = all_sections.first()
    if selected_section:
        students = Student.objects.filter(section=selected_section, institution=faculty.institution)
    else:
        students = Student.objects.none()
    return selected_section, students, all_sections


@faculty_required
def dashboard(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    sections = faculty.sections.all()
    students = get_section_students(faculty)
    total_students = students.count()
    today = date.today()
    today_present = Attendance.objects.filter(faculty=faculty, date=today, status='present').count()
    pending_assignments = AssignmentSubmission.objects.filter(
        assignment__faculty=faculty, is_graded=False
    ).count()
    unanswered_doubts = Doubt.objects.filter(
        subject=subject, is_answered=False, student__section__in=sections
    ).count() if subject and sections.exists() else 0
    recent_assignments = Assignment.objects.filter(faculty=faculty).order_by('-created_at')[:5]
    recent_doubts = Doubt.objects.filter(
        subject=subject, student__section__in=sections
    ).order_by('-created_at')[:5] if subject and sections.exists() else []
    recent_quizzes = Quiz.objects.filter(faculty=faculty).order_by('-created_at')[:4]
    notifications = Notification.objects.filter(user=request.user, is_read=False)[:5]
    context = {
        'faculty': faculty, 'sections': sections, 'total_students': total_students,
        'today_present': today_present, 'pending_assignments': pending_assignments,
        'unanswered_doubts': unanswered_doubts, 'recent_assignments': recent_assignments,
        'recent_doubts': recent_doubts, 'recent_quizzes': recent_quizzes,
        'notifications': notifications, 'today': today,
    }
    return render(request, 'teacher/dashboard.html', context)


@faculty_required
def assignments(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    branch = subject.branch if subject else None
    selected_section, students, all_sections = get_selected_section(request, faculty)
    all_assignments = Assignment.objects.filter(faculty=faculty).order_by('-created_at')
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            title = request.POST.get('title', '').strip()
            description = request.POST.get('description', '').strip()
            due_date = request.POST.get('due_date')
            max_marks = request.POST.get('max_marks', 10)
            attachment = request.FILES.get('attachment')
            if title and description and due_date:
                a = Assignment(faculty=faculty, subject=subject, branch=branch,
                               title=title, description=description, due_date=due_date,
                               max_marks=int(max_marks))
                if attachment:
                    a.attachment = attachment
                a.save()
                for s in students:
                    Notification.objects.create(
                        user=s.user, title=f'New Assignment: {title}',
                        message=f'{faculty.name} posted a new assignment in {subject.name}',
                        link='/student/assignments/')
                messages.success(request, f'Assignment "{title}" created!')
            else:
                messages.error(request, 'Please fill all required fields.')
        redirect_url = f'/teacher/assignments/?section={selected_section.id}' if selected_section else '/teacher/assignments/'
        return redirect(redirect_url)
    context = {'faculty': faculty, 'assignments': all_assignments, 'subject': subject,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/assignments.html', context)


@faculty_required
def assignment_detail(request, pk):
    faculty = get_faculty(request)
    assignment = get_object_or_404(Assignment, pk=pk, faculty=faculty)
    submissions = AssignmentSubmission.objects.filter(assignment=assignment).select_related('student')
    if request.method == 'POST':
        submission_id = request.POST.get('submission_id')
        marks = request.POST.get('marks')
        feedback = request.POST.get('feedback', '')
        sub = get_object_or_404(AssignmentSubmission, id=submission_id)
        sub.marks_obtained = float(marks)
        sub.feedback = feedback
        sub.is_graded = True
        sub.save()
        Marks.objects.update_or_create(
            student=sub.student, faculty=faculty, subject=assignment.subject,
            category='assignment', description=assignment.title[:50],
            defaults={'marks_obtained': float(marks), 'total_marks': assignment.max_marks})
        Notification.objects.create(
            user=sub.student.user, title=f'Assignment Graded: {assignment.title}',
            message=f'You scored {marks}/{assignment.max_marks}. Feedback: {feedback}',
            link='/student/assignments/')
        messages.success(request, 'Marks saved.')
    context = {'faculty': faculty, 'assignment': assignment, 'submissions': submissions}
    return render(request, 'teacher/assignment_detail.html', context)


@faculty_required
def doubts(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    all_doubts = Doubt.objects.filter(
        subject=subject, student__section=selected_section
    ).order_by('-created_at') if subject and selected_section else []
    if request.method == 'POST':
        doubt_id = request.POST.get('doubt_id')
        reply_text = request.POST.get('reply', '').strip()
        if doubt_id and reply_text:
            doubt = get_object_or_404(Doubt, id=doubt_id, subject=subject)
            DoubtReply.objects.create(doubt=doubt, replied_by=request.user,
                                      reply=reply_text, is_faculty_reply=True)
            doubt.is_answered = True
            doubt.save()
            Notification.objects.create(
                user=doubt.student.user, title='Doubt Answered',
                message=f'{faculty.name} answered your doubt: {doubt.title}',
                link='/student/doubts/')
            messages.success(request, 'Reply posted.')
        redirect_url = f'/teacher/doubts/?section={selected_section.id}' if selected_section else '/teacher/doubts/'
        return redirect(redirect_url)
    context = {'faculty': faculty, 'doubts': all_doubts, 'subject': subject,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/doubts.html', context)


@faculty_required
def quizzes(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    branch = subject.branch if subject else None
    selected_section, students, all_sections = get_selected_section(request, faculty)
    all_quizzes = Quiz.objects.filter(faculty=faculty).order_by('-created_at')
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create_quiz':
            title = request.POST.get('title', '').strip()
            quiz_type = request.POST.get('quiz_type', 'mcq')
            due_date = request.POST.get('due_date')
            description = request.POST.get('description', '')
            if title and due_date:
                quiz = Quiz.objects.create(
                    faculty=faculty, subject=subject, branch=branch, title=title,
                    description=description, quiz_type=quiz_type, due_date=due_date)
                for s in students:
                    Notification.objects.create(
                        user=s.user, title=f'New Quiz: {title}',
                        message=f'{faculty.name} created a new quiz in {subject.name}',
                        link='/student/quizzes/')
                messages.success(request, f'Quiz "{title}" created! Now add questions.')
                return redirect('teacher:quiz_detail', pk=quiz.pk)
            else:
                messages.error(request, 'Title and due date are required.')
        redirect_url = f'/teacher/quizzes/?section={selected_section.id}' if selected_section else '/teacher/quizzes/'
        return redirect(redirect_url)
    context = {'faculty': faculty, 'quizzes': all_quizzes, 'subject': subject,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/quizzes.html', context)


@faculty_required
def quiz_detail(request, pk):
    faculty = get_faculty(request)
    quiz = get_object_or_404(Quiz, pk=pk, faculty=faculty)
    questions = quiz.questions.all()
    submissions = QuizSubmission.objects.filter(quiz=quiz).select_related('student')
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_question':
            q_type = request.POST.get('question_type', 'mcq')
            question = request.POST.get('question', '').strip()
            marks = int(request.POST.get('marks', 1))
            correct = request.POST.get('correct_answer', '').strip()
            if question and correct:
                qq = QuizQuestion(quiz=quiz, question_type=q_type, question=question,
                                  marks=marks, correct_answer=correct, order=questions.count() + 1)
                if q_type == 'mcq':
                    qq.option_a = request.POST.get('option_a', '')
                    qq.option_b = request.POST.get('option_b', '')
                    qq.option_c = request.POST.get('option_c', '')
                    qq.option_d = request.POST.get('option_d', '')
                qq.save()
                quiz.update_total_marks()
                messages.success(request, 'Question added.')
        elif action == 'grade_submission':
            sub_id = request.POST.get('submission_id')
            sub = get_object_or_404(QuizSubmission, id=sub_id)
            total = 0
            for answer in sub.answers.all():
                m = request.POST.get(f'marks_{answer.id}', 0)
                answer.marks_obtained = float(m)
                answer.save()
                total += float(m)
            sub.total_marks = total
            sub.is_graded = True
            sub.save()
            Marks.objects.create(student=sub.student, faculty=faculty, subject=quiz.subject,
                                  category='quiz', marks_obtained=total,
                                  total_marks=quiz.total_marks, description=quiz.title[:50])
            Notification.objects.create(user=sub.student.user, title=f'Quiz Graded: {quiz.title}',
                                         message=f'You scored {total}/{quiz.total_marks}.',
                                         link='/student/quizzes/')
            messages.success(request, 'Quiz graded.')
    context = {'faculty': faculty, 'quiz': quiz, 'questions': questions, 'submissions': submissions}
    return render(request, 'teacher/quiz_detail.html', context)


@faculty_required
def notes(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    branch = subject.branch if subject else None
    selected_section, students, all_sections = get_selected_section(request, faculty)
    all_notes = Note.objects.filter(faculty=faculty).order_by('-uploaded_at')
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '')
        file = request.FILES.get('file')
        if title and file:
            ext = file.name.split('.')[-1].lower()
            file_type = 'pdf' if ext == 'pdf' else 'ppt' if ext in ['ppt', 'pptx'] else 'other'
            Note.objects.create(faculty=faculty, subject=subject, branch=branch,
                                title=title, description=description, file=file, file_type=file_type)
            for s in students:
                Notification.objects.create(
                    user=s.user, title=f'New Notes: {title}',
                    message=f'{faculty.name} uploaded notes for {subject.name}',
                    link='/student/notes/')
            messages.success(request, f'Notes "{title}" uploaded!')
        else:
            messages.error(request, 'Title and file are required.')
        redirect_url = f'/teacher/notes/?section={selected_section.id}' if selected_section else '/teacher/notes/'
        return redirect(redirect_url)
    context = {'faculty': faculty, 'notes': all_notes, 'subject': subject,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/notes.html', context)


def check_consecutive_absences(student, faculty):
    recent = Attendance.objects.filter(student=student, faculty=faculty).order_by('-date')[:3]
    if len(recent) == 3 and all(r.status == 'absent' for r in recent):
        notify_absence(student, 3)


@faculty_required
def attendance(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    today = date.today()
    if request.method == 'POST':
        if not subject:
            messages.error(request, 'You have no subject assigned.')
            redirect_url = f'/teacher/attendance/?section={selected_section.id}' if selected_section else '/teacher/attendance/'
            return redirect(redirect_url)
        date_str = request.POST.get('date', str(today))
        att_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        for student in students:
            status = request.POST.get(f'status_{student.student_id}', 'absent')
            Attendance.objects.update_or_create(
                student=student, subject=subject, date=att_date,
                defaults={'faculty': faculty, 'status': status})
        messages.success(request, f'Attendance saved for {att_date}.')
        redirect_url = f'/teacher/attendance/?section={selected_section.id}' if selected_section else '/teacher/attendance/'
        return redirect(redirect_url)
    today_records = {}
    if subject and selected_section:
        for att in Attendance.objects.filter(faculty=faculty, subject=subject, date=today,
                                             student__section=selected_section):
            today_records[att.student_id] = att.status
    for student in students:
        student.today_status = today_records.get(student.id, '')
    already_marked = bool(today_records)
    recent_records = Attendance.objects.filter(
        faculty=faculty, subject=subject, student__section=selected_section
    ).values('date').annotate(
        present=Count('id', filter=Q(status='present')),
        absent=Count('id', filter=Q(status='absent'))
    ).order_by('-date')[:10] if subject and selected_section else []
    context = {'faculty': faculty, 'students': students, 'today': today,
                'already_marked': already_marked, 'recent_records': recent_records,
                'subject': subject, 'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/attendance.html', context)


@faculty_required
def marks(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    if request.method == 'POST':
        if not subject:
            messages.error(request, 'You have no subject assigned.')
            redirect_url = f'/teacher/marks/?section={selected_section.id}' if selected_section else '/teacher/marks/'
            return redirect(redirect_url)
        student_id = request.POST.get('student_id')
        category = request.POST.get('category', 'daily')
        marks_val = request.POST.get('marks')
        total = request.POST.get('total_marks', 10)
        description = request.POST.get('description', '')
        student = get_object_or_404(Student, student_id=student_id, institution=faculty.institution,
                                    section=selected_section)
        Marks.objects.create(student=student, faculty=faculty, subject=subject,
                              category=category, marks_obtained=float(marks_val),
                              total_marks=float(total), description=description)
        Notification.objects.create(
            user=student.user, title='Marks Updated',
            message=f'{faculty.name} recorded {marks_val}/{total} for {subject.name} ({category})',
            link='/student/marks/')
        messages.success(request, 'Marks recorded.')
        redirect_url = f'/teacher/marks/?section={selected_section.id}' if selected_section else '/teacher/marks/'
        return redirect(redirect_url)
    all_marks = Marks.objects.filter(faculty=faculty, subject=subject).order_by('-date')[:50] if subject else []
    context = {'faculty': faculty, 'students': students, 'all_marks': all_marks,
                'subject': subject, 'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/marks.html', context)


@faculty_required
def rewards(request):
    faculty = get_faculty(request)
    selected_section, students, all_sections = get_selected_section(request, faculty)
    if request.method == 'POST':
        student_id = request.POST.get('student_id')
        badge_type = request.POST.get('badge_type')
        stars = int(request.POST.get('stars', 1))
        message = request.POST.get('message', '')
        student = get_object_or_404(Student, student_id=student_id, institution=faculty.institution,
                                    section=selected_section)
        Reward.objects.create(student=student, faculty=faculty, badge_type=badge_type,
                               stars=stars, message=message)
        student.total_stars += stars
        student.save()
        Notification.objects.create(
            user=student.user, title='New Reward!',
            message=f'{faculty.name} awarded you: {dict(Reward.BADGE_TYPES).get(badge_type)} - {message}',
            link='/student/rewards/')
        messages.success(request, f'Reward given to {student.name}!')
        redirect_url = f'/teacher/rewards/?section={selected_section.id}' if selected_section else '/teacher/rewards/'
        return redirect(redirect_url)
    recent_rewards = Reward.objects.filter(faculty=faculty).order_by('-awarded_at')[:20]
    top_students = students.order_by('-total_stars')[:5] if students.exists() else []
    context = {'faculty': faculty, 'students': students, 'recent_rewards': recent_rewards,
                'badge_types': Reward.BADGE_TYPES, 'top_students': top_students,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/rewards.html', context)


@faculty_required
def teacher_settings(request):
    faculty = get_faculty(request)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'profile':
            faculty.name = request.POST.get('name', faculty.name)
            faculty.email = request.POST.get('email', faculty.email)
            faculty.phone = request.POST.get('phone', faculty.phone)
            faculty.bio = request.POST.get('bio', faculty.bio)
            if request.FILES.get('profile_pic'):
                faculty.profile_pic = request.FILES['profile_pic']
            faculty.save()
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
    return render(request, 'teacher/settings.html', {'faculty': faculty})


@faculty_required
def mark_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', '/'))


# ═══════════════════════════════════════════════════════════════════════════════
# ANNOUNCEMENTS
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def announcements(request):
    faculty = get_faculty(request)
    selected_section, students, all_sections = get_selected_section(request, faculty)
    sections = faculty.sections.all()
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        body = request.POST.get('body', '').strip()
        section_id = request.POST.get('section_filter') or request.POST.get('section_id')
        section_obj = sections.filter(id=section_id).first() if section_id else selected_section
        target = 'section' if section_obj else 'students'
        if title and body:
            Announcement.objects.create(institution=faculty.institution, created_by=request.user,
                                        title=title, body=body, target=target, section=section_obj)
            notify_sections = [section_obj] if section_obj else list(sections)
            for sec in notify_sections:
                for s in Student.objects.filter(section=sec):
                    Notification.objects.create(user=s.user, title=f'📢 {title}',
                                                message=body[:100], link='/student/announcements/')
            messages.success(request, f'Announcement "{title}" posted.')
        else:
            messages.error(request, 'Title and body are required.')
        redirect_url = f'/teacher/announcements/?section={section_obj.id}' if section_obj else '/teacher/announcements/'
        return redirect(redirect_url)
    from django.db.models import Q as DQ
    all_ann = Announcement.objects.filter(institution=faculty.institution).filter(
        DQ(target__in=['all', 'faculty']) | DQ(target='students') | DQ(section__in=sections)
    ).distinct().order_by('-is_pinned', '-created_at')
    if selected_section:
        all_ann = all_ann.filter(
            DQ(target__in=['all', 'faculty']) | DQ(target='students') | DQ(section=selected_section)
        ).distinct()
    context = {'faculty': faculty, 'announcements': all_ann, 'sections': sections,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/announcements.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# TIMETABLE
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def timetable(request):
    faculty = get_faculty(request)
    selected_section, students, all_sections = get_selected_section(request, faculty)
    slots = TimetableSlot.objects.filter(faculty=faculty).select_related(
        'subject', 'section').order_by('day', 'start_time')
    days = [(0,'Monday'),(1,'Tuesday'),(2,'Wednesday'),(3,'Thursday'),(4,'Friday'),(5,'Saturday')]
    slot_map = {d: [] for d, _ in days}
    for slot in slots:
        slot_map[slot.day].append(slot)
    slots_by_day = [(day_name, slot_map[day_num]) for day_num, day_name in days]
    context = {'faculty': faculty, 'slots_by_day': slots_by_day,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/timetable.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# CALENDAR
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def calendar(request):
    from datetime import date, timedelta
    from collections import defaultdict
    from django.db.models import Q as DQ
    faculty = get_faculty(request)
    sections = faculty.sections.all()
    today = date.today()
    events = CalendarEvent.objects.filter(
        institution=faculty.institution, start_date__gte=today - timedelta(days=7)
    ).filter(DQ(is_institution_wide=True) | DQ(section__in=sections)).order_by('start_date')
    grouped = defaultdict(list)
    for ev in events:
        grouped[ev.start_date.strftime('%B %Y')].append(ev)
    selected_section, students, all_sections = get_selected_section(request, faculty)
    context = {'faculty': faculty, 'grouped_events': dict(grouped), 'today': today,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/calendar.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# SYLLABUS TRACKER
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def syllabus(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_topic':
            title = request.POST.get('title', '').strip()
            description = request.POST.get('description', '').strip()
            if title and selected_section and subject:
                last_order = SyllabusTopic.objects.filter(
                    faculty=faculty, subject=subject, section=selected_section).count()
                SyllabusTopic.objects.create(faculty=faculty, subject=subject,
                                             section=selected_section, title=title,
                                             description=description, order=last_order + 1)
                messages.success(request, f'Topic "{title}" added.')
            else:
                messages.error(request, 'Title and section required.')
        elif action == 'toggle_covered':
            from datetime import date
            topic = get_object_or_404(SyllabusTopic, id=request.POST.get('topic_id'), faculty=faculty)
            topic.is_covered = not topic.is_covered
            topic.covered_date = date.today() if topic.is_covered else None
            topic.save()
        elif action == 'delete_topic':
            topic = get_object_or_404(SyllabusTopic, id=request.POST.get('topic_id'), faculty=faculty)
            topic.delete()
            messages.success(request, 'Topic removed.')
        redirect_url = f'/teacher/syllabus/?section={selected_section.id}' if selected_section else '/teacher/syllabus/'
        return redirect(redirect_url)
    topics = SyllabusTopic.objects.filter(
        faculty=faculty, subject=subject, section=selected_section
    ) if subject and selected_section else []
    total = len(topics) if hasattr(topics, '__len__') else topics.count() if topics else 0
    covered = sum(1 for t in topics if t.is_covered) if topics else 0
    progress = round((covered / total) * 100) if total > 0 else 0
    context = {'faculty': faculty, 'subject': subject, 'topics': topics, 'total': total,
                'covered': covered, 'progress': progress,
                'selected_section': selected_section, 'all_sections': all_sections}
    return render(request, 'teacher/syllabus.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# LEAVE MANAGEMENT — STUDENT LEAVE REQUESTS (teacher recommendation)
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def leave_requests(request):
    """
    Teacher reviews STUDENT leave requests.
    Teacher's decision is a RECOMMENDATION only —
    the institution makes the final approval/rejection.
    """
    from django.utils import timezone
    faculty = get_faculty(request)
    selected_section, students, all_sections = get_selected_section(request, faculty)

    if request.method == 'POST':
        action = request.POST.get('action')
        leave = get_object_or_404(
            LeaveRequest,
            id=request.POST.get('leave_id'),
            student__section=selected_section
        )
        teacher_note = request.POST.get('teacher_note', '').strip()

        if action == 'recommend_approve':
            leave.teacher_status = 'recommended_approve'
        elif action == 'recommend_reject':
            leave.teacher_status = 'recommended_reject'
        else:
            messages.error(request, 'Invalid action.')
            return redirect(f'/teacher/leave/?section={selected_section.id}' if selected_section else '/teacher/leave/')

        leave.reviewed_by = faculty
        leave.teacher_note = teacher_note
        leave.teacher_reviewed_at = timezone.now()
        leave.save()

        # Notify institution about teacher's recommendation
        try:
            inst_user = leave.student.institution.user
            Notification.objects.create(
                user=inst_user,
                title=f'Leave Recommendation: {leave.student.name}',
                message=(
                    f'{faculty.name} has {"recommended approval" if leave.teacher_status == "recommended_approve" else "recommended rejection"} '
                    f'for {leave.student.name}\'s leave ({leave.from_date} – {leave.to_date}). '
                    f'Awaiting your final decision.'
                ),
                link='/institution/leaves/'
            )
        except Exception:
            pass

        action_label = 'approval' if action == 'recommend_approve' else 'rejection'
        messages.success(request, f'Recommendation submitted — you recommended {action_label}. Institution will make the final decision.')
        redirect_url = f'/teacher/leave/?section={selected_section.id}' if selected_section else '/teacher/leave/'
        return redirect(redirect_url)

    leaves = LeaveRequest.objects.filter(
        student__section=selected_section
    ).select_related('student', 'reviewed_by').order_by('-created_at') if selected_section else []

    pending_count = sum(1 for l in leaves if l.teacher_status == 'pending') if leaves else 0

    context = {
        'faculty': faculty,
        'leaves': leaves,
        'pending_count': pending_count,
        'selected_section': selected_section,
        'all_sections': all_sections,
    }
    return render(request, 'teacher/leave_requests.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# LEAVE MANAGEMENT — TEACHER'S OWN LEAVE REQUESTS
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def my_leaves(request):
    """
    Teacher applies for their own leave.
    Institution approves or rejects it directly.
    """
    faculty = get_faculty(request)

    if request.method == 'POST':
        leave_type = request.POST.get('leave_type', 'personal')
        from_date  = request.POST.get('from_date')
        to_date    = request.POST.get('to_date')
        reason     = request.POST.get('reason', '').strip()

        if from_date and to_date and reason:
            leave = FacultyLeaveRequest.objects.create(
                faculty=faculty, leave_type=leave_type,
                from_date=from_date, to_date=to_date, reason=reason,
            )
            # Notify institution
            try:
                inst_user = faculty.institution.user
                Notification.objects.create(
                    user=inst_user,
                    title=f'Faculty Leave Request: {faculty.name}',
                    message=(
                        f'{faculty.name} has applied for {leave.get_leave_type_display()} leave '
                        f'from {leave.from_date} to {leave.to_date}. Awaiting your approval.'
                    ),
                    link='/institution/leaves/'
                )
            except Exception:
                pass
            messages.success(request, 'Your leave request has been submitted to the institution.')
        else:
            messages.error(request, 'Please fill all required fields.')
        return redirect('/teacher/my-leave/')

    my_leave_requests = FacultyLeaveRequest.objects.filter(faculty=faculty).order_by('-created_at')
    pending_count = my_leave_requests.filter(status='pending').count()

    context = {
        'faculty': faculty,
        'my_leaves': my_leave_requests,
        'pending_count': pending_count,
        'leave_types': FacultyLeaveRequest.LEAVE_TYPES,
    }
    return render(request, 'teacher/my_leaves.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# AT-RISK STUDENTS
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def at_risk(request):
    from django.db.models import Count, Q as DQ
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    at_risk_list = []
    for student in students:
        flags = []
        total_att = Attendance.objects.filter(student=student, faculty=faculty).count()
        if total_att > 0:
            present = Attendance.objects.filter(student=student, faculty=faculty, status='present').count()
            att_pct = round((present / total_att) * 100, 1)
            if att_pct < 75:
                flags.append({'type': 'attendance', 'label': f'Attendance {att_pct}%',
                              'severity': 'high' if att_pct < 60 else 'medium'})
        else:
            att_pct = None
        marks_qs = Marks.objects.filter(student=student, faculty=faculty)
        if marks_qs.exists():
            scores = [(m.marks_obtained / m.total_marks * 100) for m in marks_qs if m.total_marks > 0]
            avg_score = round(sum(scores) / len(scores), 1) if scores else None
            if avg_score is not None and avg_score < 50:
                flags.append({'type': 'marks', 'label': f'Avg score {avg_score}%',
                              'severity': 'high' if avg_score < 35 else 'medium'})
        else:
            avg_score = None
        total_assignments = Assignment.objects.filter(faculty=faculty).count()
        submitted = AssignmentSubmission.objects.filter(student=student, assignment__faculty=faculty).count()
        missing = total_assignments - submitted
        if missing > 0:
            flags.append({'type': 'assignments', 'label': f'{missing} missing assignment{"s" if missing > 1 else ""}',
                          'severity': 'medium'})
        if flags:
            at_risk_list.append({'student': student, 'flags': flags, 'att_pct': att_pct,
                                  'avg_score': avg_score,
                                  'severity': 'high' if any(f['severity'] == 'high' for f in flags) else 'medium'})
    at_risk_list.sort(key=lambda x: 0 if x['severity'] == 'high' else 1)
    context = {'faculty': faculty, 'at_risk_list': at_risk_list,
                'selected_section': selected_section, 'all_sections': all_sections,
                'total_students': students.count() if students else 0}
    return render(request, 'teacher/at_risk.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# INTERNAL MARKS CALCULATOR
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def internal_marks(request):
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    results = []
    weightage = None
    if subject and selected_section:
        weightage = InternalWeightage.objects.filter(subject=subject, section=selected_section).first()
        if weightage:
            for student in students:
                calc = calculate_internal_marks(student, subject, weightage)
                results.append({'student': student, 'calc': calc})
            results.sort(key=lambda x: x['calc']['final'] or 0, reverse=True)
    context = {'faculty': faculty, 'subject': subject, 'selected_section': selected_section,
                'all_sections': all_sections, 'weightage': weightage, 'results': results}
    return render(request, 'teacher/internal_marks.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# ATTENDANCE ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════

@faculty_required
def attendance_analytics(request):
    import json
    from datetime import date, timedelta
    faculty = get_faculty(request)
    subject = faculty.subject
    selected_section, students, all_sections = get_selected_section(request, faculty)
    today = date.today()
    student_stats = []
    for s in students:
        total = Attendance.objects.filter(student=s, faculty=faculty).count()
        present = Attendance.objects.filter(student=s, faculty=faculty, status='present').count()
        pct = round((present / total) * 100, 1) if total > 0 else 0
        student_stats.append({'student': s, 'total': total, 'present': present, 'pct': pct})
    student_stats.sort(key=lambda x: x['pct'])
    trend_labels, trend_present, trend_absent = [], [], []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        recs = Attendance.objects.filter(faculty=faculty, date=d)
        if selected_section:
            recs = recs.filter(student__section=selected_section)
        trend_labels.append(d.strftime('%b %d'))
        trend_present.append(recs.filter(status='present').count())
        trend_absent.append(recs.filter(status='absent').count())
    below_75 = [s for s in student_stats if s['pct'] < 75 and s['total'] > 0]
    above_90 = [s for s in student_stats if s['pct'] >= 90]
    context = {'faculty': faculty, 'subject': subject, 'selected_section': selected_section,
                'all_sections': all_sections, 'student_stats': student_stats,
                'below_75': below_75, 'above_90': above_90,
                'trend_labels': json.dumps(trend_labels),
                'trend_present': json.dumps(trend_present),
                'trend_absent': json.dumps(trend_absent), 'today': today}
    return render(request, 'teacher/attendance_analytics.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# AI FEATURES — TEACHER
# ═══════════════════════════════════════════════════════════════════════════════

import json as _json
from django.http import JsonResponse


def _extract_pdf_text(file_path):
    PdfReader = None
    try:
        from pypdf import PdfReader
    except ImportError:
        pass
    if PdfReader is None:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            pass
    if PdfReader is None:
        return None, 'pypdf is not installed. Run: pip install pypdf'
    try:
        reader = PdfReader(file_path)
        pages_text = []
        for page in reader.pages[:10]:
            t = page.extract_text()
            if t and t.strip():
                pages_text.append(t.strip())
        digital_text = "\n".join(pages_text).strip()
    except Exception as e:
        digital_text = ''
    if digital_text and len(digital_text) > 50:
        return digital_text, None
    try:
        from pdf2image import convert_from_path
        import pytesseract
        from PIL import Image
        images = convert_from_path(file_path, dpi=200, first_page=1, last_page=10)
        ocr_pages = []
        for img in images:
            page_text = pytesseract.image_to_string(img, lang='eng').strip()
            if page_text:
                ocr_pages.append(page_text)
        ocr_text = "\n\n".join(ocr_pages).strip()
        if ocr_text and len(ocr_text) > 30:
            return ocr_text, None
        return '(Scanned PDF — OCR found no readable text.)', None
    except ImportError:
        return None, 'Scanned PDF detected. Run: pip install pdf2image pytesseract pillow'
    except Exception as e:
        return None, f'OCR failed: {e}'


@faculty_required
def ai_generate_quiz_questions(request):
    from core.ai_utils import generate_quiz_questions, _extract_text_from_pdf
    if request.method == 'POST':
        data = _json.loads(request.body)
        note_id = data.get('note_id')
        num_q = int(data.get('num_questions', 5))
        q_type = data.get('question_type', 'mcq')
        note = get_object_or_404(Note, id=note_id)
        faculty = get_faculty(request)
        if note.faculty != faculty:
            return JsonResponse({'error': 'Access denied.'}, status=403)
        note_content = ''
        if note.file:
            file_path = note.file.path
            file_name = note.file.name.lower()
            if file_name.endswith('.pdf'):
                note_content = _extract_text_from_pdf(file_path)
            elif file_name.endswith('.txt'):
                try:
                    with open(file_path, 'r', errors='replace') as f:
                        note_content = f.read(5000)
                except Exception:
                    pass
            elif file_name.endswith(('.doc', '.docx')):
                try:
                    import docx as _docx
                    doc = _docx.Document(file_path)
                    note_content = '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
                except Exception:
                    pass
        if not note_content.strip():
            note_content = ''
        questions = generate_quiz_questions(note.title, note_content, num_q, q_type)
        return JsonResponse({'questions': questions})
    return JsonResponse({'error': 'POST required.'}, status=405)


@faculty_required
def ai_grade_assignment(request, submission_id):
    from core.ai_utils import grade_assignment
    faculty = get_faculty(request)
    submission = get_object_or_404(AssignmentSubmission, id=submission_id, assignment__faculty=faculty)
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required.'}, status=405)
    submission_text = submission.text_answer or ''
    if not submission_text and submission.file_submission:
        file_path = submission.file_submission.path
        file_name = submission.file_submission.name.lower()
        if file_name.endswith('.pdf'):
            text, error = _extract_pdf_text(file_path)
            if error:
                return JsonResponse({'suggested_marks': 0,
                                     'feedback': f'PDF could not be read. Error: {error}',
                                     'breakdown': 'No marks awarded.'})
            submission_text = text
        elif file_name.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp')):
            try:
                import pytesseract
                from PIL import Image
                img = Image.open(file_path)
                submission_text = pytesseract.image_to_string(img).strip() or '(No text extracted from image.)'
            except ImportError:
                submission_text = '(Image submitted. OCR not available.)'
            except Exception as e:
                submission_text = f'(Could not read image: {e})'
        else:
            try:
                with open(file_path, 'r', errors='replace') as f:
                    submission_text = f.read(3000)
            except Exception:
                submission_text = f'(File submitted: {submission.file_submission.name}. Could not read.)'
    if not submission_text:
        submission_text = '(No submission content found.)'
    result = grade_assignment(submission_text, submission.assignment.title,
                               submission.assignment.description, submission.assignment.max_marks)
    return JsonResponse(result)


@faculty_required
def ai_student_analysis(request, student_id):
    from core.ai_utils import analyze_student_performance_teacher
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required.'}, status=405)
    faculty = get_faculty(request)
    student = get_object_or_404(Student, student_id=student_id, institution=faculty.institution)
    marks_qs = Marks.objects.filter(student=student).select_related('subject')
    marks_data = [{'subject': m.subject.name if m.subject else 'Unknown',
                   'obtained': m.marks_obtained, 'total': m.total_marks} for m in marks_qs]
    att_pct = student.get_attendance_percent()
    total_assignments = Assignment.objects.filter(faculty=faculty).count()
    submitted = AssignmentSubmission.objects.filter(student=student, assignment__faculty=faculty).count()
    sub_rate = round((submitted / total_assignments * 100), 1) if total_assignments else 0
    analysis = analyze_student_performance_teacher(
        student.name, faculty.subject.name if faculty.subject else 'N/A',
        marks_data, att_pct, sub_rate)
    return JsonResponse({'analysis': analysis, 'student_name': student.name})


@faculty_required
def ai_suggest_reward(request, student_id):
    from core.ai_utils import suggest_reward
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required.'}, status=405)
    faculty = get_faculty(request)
    student = get_object_or_404(Student, student_id=student_id, institution=faculty.institution)
    marks_qs = Marks.objects.filter(student=student).select_related('subject')
    marks_data = [{'subject': m.subject.name if m.subject else 'Unknown',
                   'obtained': m.marks_obtained, 'total': m.total_marks} for m in marks_qs]
    recent_rewards = list(student.rewards.values_list('badge_type', flat=True)[:5])
    att_pct = student.get_attendance_percent()
    suggestion = suggest_reward(student.name, recent_rewards, marks_data, att_pct)
    return JsonResponse(suggestion)