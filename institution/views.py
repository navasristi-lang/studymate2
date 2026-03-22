from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from core.notifications import notify_announcement
from django.db.models import Q, Count, Avg
from django.db import models as django_models
from core.models import (CustomUser, Institution, Stream, Branch, Subject,
                         Faculty, Student, Section, SectionFaculty,
                         Attendance, Marks, Assignment, Quiz,
                         TimetableSlot, Announcement, CalendarEvent,
                         SyllabusTopic, LeaveRequest, FacultyLeaveRequest,
                         InternalWeightage, Notification)
from core.utils import generate_student_id, generate_faculty_id, calculate_internal_marks
from datetime import datetime


def institution_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or request.user.user_type != 'institution':
            from django.contrib import messages
            messages.error(request, 'Access denied.')
            return redirect('accounts:login')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


@institution_required
def dashboard(request):
    inst = request.user.institution
    students = Student.objects.filter(institution=inst)
    faculty = Faculty.objects.filter(institution=inst)
    total_students = students.count()
    total_faculty = faculty.count()
    streams = Stream.objects.filter(institution=inst).count()
    branches = Branch.objects.filter(stream__institution=inst).count()
    total_sections = Section.objects.filter(institution=inst).count()
    recent_students = students.order_by('-created_at')[:5]
    recent_faculty = faculty.order_by('-created_at')[:5]
    branch_data = []
    for branch in Branch.objects.filter(stream__institution=inst):
        count = Student.objects.filter(branch=branch, institution=inst).count()
        branch_data.append({'branch': branch, 'count': count})
    context = {
        'institution': inst, 'total_students': total_students, 'total_faculty': total_faculty,
        'streams': streams, 'branches': branches, 'total_sections': total_sections,
        'recent_students': recent_students, 'recent_faculty': recent_faculty, 'branch_data': branch_data,
    }
    return render(request, 'institution/dashboard.html', context)


@institution_required
def add_stream(request):
    inst = request.user.institution
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip().upper()
        if name and code:
            if Stream.objects.filter(institution=inst, code=code).exists():
                messages.error(request, f'Stream with code {code} already exists.')
            else:
                Stream.objects.create(institution=inst, name=name, code=code)
                messages.success(request, f'Stream "{name}" added successfully.')
        else:
            messages.error(request, 'All fields are required.')
    return redirect('institution:manage_structure')


@institution_required
def add_branch(request):
    inst = request.user.institution
    if request.method == 'POST':
        stream_id = request.POST.get('stream_id')
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip().upper()
        stream = get_object_or_404(Stream, id=stream_id, institution=inst)
        if name and code:
            Branch.objects.create(stream=stream, name=name, code=code)
            messages.success(request, f'Branch "{name}" added.')
        else:
            messages.error(request, 'All fields are required.')
    return redirect('institution:manage_structure')


@institution_required
def add_subject(request):
    inst = request.user.institution
    if request.method == 'POST':
        branch_id = request.POST.get('branch_id')
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip().upper()
        branch = get_object_or_404(Branch, id=branch_id, stream__institution=inst)
        if name and code:
            Subject.objects.create(branch=branch, name=name, code=code)
            messages.success(request, f'Subject "{name}" added.')
        else:
            messages.error(request, 'All fields are required.')
    return redirect('institution:manage_structure')


@institution_required
def manage_structure(request):
    inst = request.user.institution
    streams = Stream.objects.filter(institution=inst).prefetch_related('branches__subjects')
    return render(request, 'institution/manage_structure.html', {'institution': inst, 'streams': streams})


@institution_required
def add_student(request):
    inst = request.user.institution
    streams = Stream.objects.filter(institution=inst).prefetch_related('branches')
    branches = Branch.objects.filter(stream__institution=inst)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        branch_id = request.POST.get('branch_id')
        year = request.POST.get('year', datetime.now().year)
        profile_pic = request.FILES.get('profile_pic')
        branch = get_object_or_404(Branch, id=branch_id, stream__institution=inst)
        stream = branch.stream
        student_id = generate_student_id(inst, stream.code, branch.code, int(year))
        user = CustomUser.objects.create_user(username=student_id, password='12345678',
                                               user_type='student', must_change_password=True)
        student = Student(user=user, institution=inst, student_id=student_id, name=name,
                          email=email, phone=phone, branch=branch, year_joined=int(year))
        if profile_pic:
            student.profile_pic = profile_pic
        student.save()
        messages.success(request, f'Student added! ID: {student_id} | Default Password: 12345678')
        return redirect('institution:students_list')
    context = {'institution': inst, 'streams': streams, 'branches': branches,
                'current_year': datetime.now().year}
    return render(request, 'institution/add_student.html', context)


@institution_required
def add_faculty(request):
    inst = request.user.institution
    streams = Stream.objects.filter(institution=inst).prefetch_related('branches__subjects')
    subjects = Subject.objects.filter(branch__stream__institution=inst)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        subject_id = request.POST.get('subject_id')
        stream_id = request.POST.get('stream_id')
        year = request.POST.get('year', datetime.now().year)
        profile_pic = request.FILES.get('profile_pic')
        subject = get_object_or_404(Subject, id=subject_id)
        stream = get_object_or_404(Stream, id=stream_id, institution=inst)
        faculty_id = generate_faculty_id(inst, stream.code, subject.code, int(year))
        user = CustomUser.objects.create_user(username=faculty_id, password='12345678',
                                               user_type='faculty', must_change_password=True)
        faculty = Faculty(user=user, institution=inst, faculty_id=faculty_id, name=name,
                          email=email, phone=phone, subject=subject, year_joined=int(year))
        if profile_pic:
            faculty.profile_pic = profile_pic
        faculty.save()
        messages.success(request, f'Faculty added! ID: {faculty_id} | Default Password: 12345678')
        return redirect('institution:faculty_list')
    context = {'institution': inst, 'streams': streams, 'subjects': subjects,
                'current_year': datetime.now().year}
    return render(request, 'institution/add_faculty.html', context)


@institution_required
def bulk_add_students(request):
    inst = request.user.institution
    streams = Stream.objects.filter(institution=inst).prefetch_related('branches')
    branches = Branch.objects.filter(stream__institution=inst)
    if request.method == 'POST':
        branch_id = request.POST.get('branch_id')
        year = request.POST.get('year', datetime.now().year)
        branch = get_object_or_404(Branch, id=branch_id, stream__institution=inst)
        stream = branch.stream
        names = request.POST.getlist('name[]')
        emails = request.POST.getlist('email[]')
        phones = request.POST.getlist('phone[]')
        added = []
        errors = []
        for i, name in enumerate(names):
            name = name.strip()
            if not name:
                continue
            email = emails[i].strip() if i < len(emails) else ''
            phone = phones[i].strip() if i < len(phones) else ''
            try:
                student_id = generate_student_id(inst, stream.code, branch.code, int(year))
                user = CustomUser.objects.create_user(username=student_id, password='12345678',
                                                       user_type='student', must_change_password=True)
                Student.objects.create(user=user, institution=inst, student_id=student_id,
                                       name=name, email=email, phone=phone, branch=branch, year_joined=int(year))
                added.append(student_id)
            except Exception as e:
                errors.append(f'Row {i+1} ({name}): {str(e)}')
        if added:
            messages.success(request, f'Added {len(added)} student(s)! IDs: {", ".join(added)} | Default password: 12345678')
        for err in errors:
            messages.error(request, err)
        return redirect('institution:students_list')
    context = {'institution': inst, 'streams': streams, 'branches': branches,
                'current_year': datetime.now().year, 'row_range': range(40)}
    return render(request, 'institution/bulk_add_students.html', context)


@institution_required
def bulk_add_faculty(request):
    inst = request.user.institution
    streams = Stream.objects.filter(institution=inst).prefetch_related('branches__subjects')
    subjects = Subject.objects.filter(branch__stream__institution=inst)
    if request.method == 'POST':
        stream_id = request.POST.get('stream_id')
        year = request.POST.get('year', datetime.now().year)
        stream = get_object_or_404(Stream, id=stream_id, institution=inst)
        names = request.POST.getlist('name[]')
        emails = request.POST.getlist('email[]')
        phones = request.POST.getlist('phone[]')
        subject_ids = request.POST.getlist('subject_id[]')
        added = []
        errors = []
        for i, name in enumerate(names):
            name = name.strip()
            if not name:
                continue
            email = emails[i].strip() if i < len(emails) else ''
            phone = phones[i].strip() if i < len(phones) else ''
            subject_id = subject_ids[i] if i < len(subject_ids) else ''
            if not subject_id:
                errors.append(f'Row {i+1} ({name}): Subject is required.')
                continue
            try:
                subject = get_object_or_404(Subject, id=subject_id)
                faculty_id = generate_faculty_id(inst, stream.code, subject.code, int(year))
                user = CustomUser.objects.create_user(username=faculty_id, password='12345678',
                                                       user_type='faculty', must_change_password=True)
                Faculty.objects.create(user=user, institution=inst, faculty_id=faculty_id,
                                       name=name, email=email, phone=phone, subject=subject, year_joined=int(year))
                added.append(f'{faculty_id} ({name})')
            except Exception as e:
                errors.append(f'Row {i+1} ({name}): {str(e)}')
        if added:
            messages.success(request, f'Added {len(added)} faculty! IDs: {", ".join(added)} | Default password: 12345678')
        for err in errors:
            messages.error(request, err)
        return redirect('institution:faculty_list')
    context = {'institution': inst, 'streams': streams, 'subjects': subjects,
                'current_year': datetime.now().year, 'row_range': range(8)}
    return render(request, 'institution/bulk_add_faculty.html', context)


@institution_required
def students_list(request):
    inst = request.user.institution
    search = request.GET.get('search', '')
    stream_filter = request.GET.get('stream', '')
    branch_filter = request.GET.get('branch', '')
    section_filter = request.GET.get('section', '')
    year_filter = request.GET.get('year', '')
    students = Student.objects.filter(institution=inst).select_related('branch', 'branch__stream', 'section')
    if search:
        students = students.filter(Q(name__icontains=search) | Q(student_id__icontains=search))
    if stream_filter:
        students = students.filter(branch__stream_id=stream_filter)
    if branch_filter:
        students = students.filter(branch_id=branch_filter)
    if section_filter:
        students = students.filter(section_id=section_filter)
    if year_filter:
        students = students.filter(year_joined=year_filter)
    streams = Stream.objects.filter(institution=inst)
    branches = Branch.objects.filter(stream__institution=inst)
    if stream_filter:
        branches = branches.filter(stream_id=stream_filter)
    sections = Section.objects.filter(institution=inst)
    if branch_filter:
        sections = sections.filter(branch_id=branch_filter)
    elif stream_filter:
        sections = sections.filter(branch__stream_id=stream_filter)
    years = Student.objects.filter(institution=inst).values_list('year_joined', flat=True).distinct().order_by('year_joined')
    context = {'institution': inst, 'students': students, 'streams': streams, 'branches': branches,
                'sections': sections, 'years': years, 'search': search, 'stream_filter': stream_filter,
                'branch_filter': branch_filter, 'section_filter': section_filter, 'year_filter': year_filter}
    return render(request, 'institution/students_list.html', context)


@institution_required
def faculty_list(request):
    inst = request.user.institution
    search = request.GET.get('search', '')
    faculty = Faculty.objects.filter(institution=inst).select_related('subject')
    if search:
        faculty = faculty.filter(Q(name__icontains=search) | Q(faculty_id__icontains=search))
    return render(request, 'institution/faculty_list.html', {'institution': inst, 'faculty': faculty, 'search': search})


@institution_required
def student_detail(request, student_id):
    inst = request.user.institution
    student = get_object_or_404(Student, student_id=student_id, institution=inst)
    attendance = Attendance.objects.filter(student=student).order_by('-date')[:20]
    marks = Marks.objects.filter(student=student).order_by('-date')[:10]
    rewards = student.rewards.all().order_by('-awarded_at')
    return render(request, 'institution/student_detail.html',
                  {'student': student, 'attendance': attendance, 'marks': marks, 'rewards': rewards})


@institution_required
def track_attendance(request):
    inst = request.user.institution
    branch_id = request.GET.get('branch', '')
    subject_id = request.GET.get('subject', '')
    date_filter = request.GET.get('date', '')
    attendance_records = Attendance.objects.filter(student__institution=inst).select_related('student', 'subject', 'faculty')
    if branch_id:
        attendance_records = attendance_records.filter(student__branch_id=branch_id)
    if subject_id:
        attendance_records = attendance_records.filter(subject_id=subject_id)
    if date_filter:
        attendance_records = attendance_records.filter(date=date_filter)
    branches = Branch.objects.filter(stream__institution=inst)
    subjects = Subject.objects.filter(branch__stream__institution=inst)
    context = {'institution': inst, 'attendance_records': attendance_records.order_by('-date')[:100],
                'branches': branches, 'subjects': subjects}
    return render(request, 'institution/track_attendance.html', context)


@institution_required
def institution_settings(request):
    inst = request.user.institution
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'profile':
            inst.name = request.POST.get('name', inst.name)
            inst.email = request.POST.get('email', inst.email)
            inst.phone = request.POST.get('phone', inst.phone)
            inst.address = request.POST.get('address', inst.address)
            inst.upi_id = request.POST.get('upi_id', inst.upi_id)
            if request.FILES.get('logo'):
                inst.logo = request.FILES['logo']
            inst.save()
            messages.success(request, 'Institution profile updated.')
    return render(request, 'institution/settings.html', {'institution': inst})


# ─── SECTIONS ─────────────────────────────────────────────────────────────────

@institution_required
def sections_list(request):
    inst = request.user.institution
    sections = Section.objects.filter(institution=inst).select_related('branch', 'branch__stream').prefetch_related('students', 'faculty')
    branches = Branch.objects.filter(stream__institution=inst)
    return render(request, 'institution/sections_list.html', {'institution': inst, 'sections': sections, 'branches': branches})


@institution_required
def add_section(request):
    inst = request.user.institution
    if request.method == 'POST':
        branch_id = request.POST.get('branch_id')
        name = request.POST.get('name', '').strip().upper()
        year = request.POST.get('year')
        semester = request.POST.get('semester')
        branch = get_object_or_404(Branch, id=branch_id, stream__institution=inst)
        if name and year and semester:
            if Section.objects.filter(branch=branch, year=year, semester=semester, name=name).exists():
                messages.error(request, f'Section {name} already exists for that year/semester.')
            else:
                Section.objects.create(institution=inst, branch=branch, name=name, year=int(year), semester=int(semester))
                messages.success(request, f'Section {branch.code}-Y{year}S{semester}-{name} created.')
        else:
            messages.error(request, 'All fields are required.')
    return redirect('institution:sections_list')


@institution_required
def section_detail(request, section_id):
    inst = request.user.institution
    section = get_object_or_404(Section, id=section_id, institution=inst)
    assigned_faculty = section.faculty.all()
    assigned_students = section.students.all()
    available_faculty = Faculty.objects.filter(institution=inst).exclude(id__in=assigned_faculty.values_list('id', flat=True))
    available_students = Student.objects.filter(institution=inst, branch=section.branch).filter(
        django_models.Q(section__isnull=True) | django_models.Q(section=section)
    ).exclude(id__in=assigned_students.values_list('id', flat=True))
    context = {'institution': inst, 'section': section, 'assigned_faculty': assigned_faculty,
                'assigned_students': assigned_students, 'available_faculty': available_faculty,
                'available_students': available_students}
    return render(request, 'institution/section_detail.html', context)


@institution_required
def assign_faculty_to_section(request, section_id):
    inst = request.user.institution
    section = get_object_or_404(Section, id=section_id, institution=inst)
    if request.method == 'POST':
        faculty_id = request.POST.get('faculty_id')
        faculty = get_object_or_404(Faculty, id=faculty_id, institution=inst)
        _, created = SectionFaculty.objects.get_or_create(section=section, faculty=faculty)
        if created:
            messages.success(request, f'{faculty.name} assigned to {section}.')
        else:
            messages.info(request, f'{faculty.name} is already in this section.')
    return redirect('institution:section_detail', section_id=section_id)


@institution_required
def remove_faculty_from_section(request, section_id, faculty_id):
    inst = request.user.institution
    section = get_object_or_404(Section, id=section_id, institution=inst)
    faculty = get_object_or_404(Faculty, id=faculty_id, institution=inst)
    SectionFaculty.objects.filter(section=section, faculty=faculty).delete()
    messages.success(request, f'{faculty.name} removed from section.')
    return redirect('institution:section_detail', section_id=section_id)


@institution_required
def assign_student_to_section(request, section_id):
    inst = request.user.institution
    section = get_object_or_404(Section, id=section_id, institution=inst)
    if request.method == 'POST':
        student_id = request.POST.get('student_id')
        student = get_object_or_404(Student, student_id=student_id, institution=inst)
        if student.section and student.section != section:
            messages.error(request, f'{student.name} is already in section {student.section}. Remove them first.')
        else:
            student.section = section
            student.save()
            messages.success(request, f'{student.name} assigned to {section}.')
    return redirect('institution:section_detail', section_id=section_id)


@institution_required
def remove_student_from_section(request, section_id, student_id):
    inst = request.user.institution
    section = get_object_or_404(Section, id=section_id, institution=inst)
    student = get_object_or_404(Student, student_id=student_id, institution=inst, section=section)
    student.section = None
    student.save()
    messages.success(request, f'{student.name} removed from section.')
    return redirect('institution:section_detail', section_id=section_id)


# ─── DELETE / EDIT ────────────────────────────────────────────────────────────

@institution_required
def delete_stream(request, stream_id):
    inst = request.user.institution
    stream = get_object_or_404(Stream, id=stream_id, institution=inst)
    name = stream.name
    stream.delete()
    messages.success(request, f'Stream "{name}" deleted.')
    return redirect('institution:manage_structure')


@institution_required
def delete_branch(request, branch_id):
    inst = request.user.institution
    branch = get_object_or_404(Branch, id=branch_id, stream__institution=inst)
    name = branch.name
    branch.delete()
    messages.success(request, f'Branch "{name}" deleted.')
    return redirect('institution:manage_structure')


@institution_required
def delete_subject(request, subject_id):
    inst = request.user.institution
    subject = get_object_or_404(Subject, id=subject_id, branch__stream__institution=inst)
    name = subject.name
    subject.delete()
    messages.success(request, f'Subject "{name}" deleted.')
    return redirect('institution:manage_structure')


@institution_required
def delete_section(request, section_id):
    inst = request.user.institution
    section = get_object_or_404(Section, id=section_id, institution=inst)
    Student.objects.filter(section=section).update(section=None)
    name = str(section)
    section.delete()
    messages.success(request, f'Section "{name}" deleted.')
    return redirect('institution:sections_list')


@institution_required
def delete_student(request, student_id):
    inst = request.user.institution
    student = get_object_or_404(Student, student_id=student_id, institution=inst)
    name = student.name
    user = student.user
    student.delete()
    user.delete()
    messages.success(request, f'Student "{name}" deleted.')
    return redirect('institution:students_list')


@institution_required
def edit_student(request, student_id):
    inst = request.user.institution
    student = get_object_or_404(Student, student_id=student_id, institution=inst)
    branches = Branch.objects.filter(stream__institution=inst)
    sections = Section.objects.filter(institution=inst).select_related('branch')
    if request.method == 'POST':
        student.name = request.POST.get('name', student.name).strip()
        student.email = request.POST.get('email', student.email).strip()
        student.phone = request.POST.get('phone', student.phone).strip()
        student.bio = request.POST.get('bio', student.bio).strip()
        branch_id = request.POST.get('branch_id')
        if branch_id:
            student.branch = get_object_or_404(Branch, id=branch_id, stream__institution=inst)
        section_id = request.POST.get('section_id')
        student.section = get_object_or_404(Section, id=section_id, institution=inst) if section_id else None
        if request.FILES.get('profile_pic'):
            student.profile_pic = request.FILES['profile_pic']
        student.user.email = student.email
        student.user.save()
        student.save()
        messages.success(request, f'Student "{student.name}" updated.')
        return redirect('institution:student_detail', student_id=student.student_id)
    return render(request, 'institution/edit_student.html', {'student': student, 'branches': branches, 'sections': sections})


@institution_required
def delete_faculty(request, faculty_id):
    inst = request.user.institution
    faculty = get_object_or_404(Faculty, id=faculty_id, institution=inst)
    name = faculty.name
    user = faculty.user
    faculty.delete()
    user.delete()
    messages.success(request, f'Faculty "{name}" deleted.')
    return redirect('institution:faculty_list')


@institution_required
def edit_faculty(request, faculty_id):
    inst = request.user.institution
    faculty = get_object_or_404(Faculty, id=faculty_id, institution=inst)
    subjects = Subject.objects.filter(branch__stream__institution=inst).select_related('branch')
    sections = Section.objects.filter(institution=inst).select_related('branch')
    if request.method == 'POST':
        faculty.name = request.POST.get('name', faculty.name).strip()
        faculty.email = request.POST.get('email', faculty.email).strip()
        faculty.phone = request.POST.get('phone', faculty.phone).strip()
        faculty.bio = request.POST.get('bio', faculty.bio).strip()
        subject_id = request.POST.get('subject_id')
        faculty.subject = get_object_or_404(Subject, id=subject_id, branch__stream__institution=inst) if subject_id else None
        if request.FILES.get('profile_pic'):
            faculty.profile_pic = request.FILES['profile_pic']
        faculty.user.email = faculty.email
        faculty.user.save()
        faculty.save()
        selected_section_ids = set(request.POST.getlist('section_ids'))
        current_section_ids = set(str(s.id) for s in faculty.sections.all())
        for sid in selected_section_ids - current_section_ids:
            section = Section.objects.filter(id=sid, institution=inst).first()
            if section:
                SectionFaculty.objects.get_or_create(section=section, faculty=faculty)
        for sid in current_section_ids - selected_section_ids:
            SectionFaculty.objects.filter(section_id=sid, faculty=faculty).delete()
        messages.success(request, f'Faculty "{faculty.name}" updated.')
        return redirect('institution:faculty_list')
    context = {'faculty': faculty, 'subjects': subjects, 'sections': sections,
                'faculty_section_ids': list(faculty.sections.values_list('id', flat=True))}
    return render(request, 'institution/edit_faculty.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# TIMETABLE
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def timetable(request):
    inst = request.user.institution
    sections = Section.objects.filter(institution=inst).select_related('branch')
    subjects = Subject.objects.filter(branch__stream__institution=inst).select_related('branch')
    faculty_qs = Faculty.objects.filter(institution=inst)
    section_id = request.GET.get('section') or request.POST.get('section_id')
    selected_section = sections.filter(id=section_id).first() if section_id else sections.first()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_slot':
            sec = get_object_or_404(Section, id=request.POST.get('section_id'), institution=inst)
            subject = get_object_or_404(Subject, id=request.POST.get('subject_id'), branch__stream__institution=inst)
            faculty_id = request.POST.get('faculty_id')
            day = request.POST.get('day')
            start = request.POST.get('start_time')
            end = request.POST.get('end_time')
            room = request.POST.get('room', '').strip()
            faculty_obj = Faculty.objects.filter(id=faculty_id, institution=inst).first() if faculty_id else None
            if day and start and end:
                TimetableSlot.objects.create(institution=inst, section=sec, subject=subject,
                                             faculty=faculty_obj, day=int(day), start_time=start, end_time=end, room=room)
                messages.success(request, 'Slot added.')
            else:
                messages.error(request, 'Day, start time and end time are required.')
            return redirect(f'/institution/timetable/?section={sec.id}')
        elif action == 'delete_slot':
            slot = get_object_or_404(TimetableSlot, id=request.POST.get('slot_id'), institution=inst)
            sec_id = slot.section_id
            slot.delete()
            messages.success(request, 'Slot removed.')
            return redirect(f'/institution/timetable/?section={sec_id}')
    days = [(0,'Monday'),(1,'Tuesday'),(2,'Wednesday'),(3,'Thursday'),(4,'Friday'),(5,'Saturday')]
    slots_by_day = []
    if selected_section:
        all_slots = TimetableSlot.objects.filter(institution=inst, section=selected_section).select_related('subject', 'faculty')
        slot_map = {d: [] for d, _ in days}
        for slot in all_slots:
            slot_map[slot.day].append(slot)
        slots_by_day = [(day_name, slot_map[day_num]) for day_num, day_name in days]
    context = {'institution': inst, 'sections': sections, 'subjects': subjects,
                'faculty_list': faculty_qs, 'selected_section': selected_section, 'slots_by_day': slots_by_day}
    return render(request, 'institution/timetable.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# ANNOUNCEMENTS
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def announcements(request):
    inst = request.user.institution
    sections = Section.objects.filter(institution=inst)
    all_announcements = Announcement.objects.filter(institution=inst).select_related('created_by', 'section')
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            title = request.POST.get('title', '').strip()
            body = request.POST.get('body', '').strip()
            target = request.POST.get('target', 'all')
            is_pinned = request.POST.get('is_pinned') == 'on'
            section_id = request.POST.get('section_id')
            section_obj = Section.objects.filter(id=section_id, institution=inst).first() if section_id else None
            if title and body:
                ann = Announcement.objects.create(institution=inst, created_by=request.user,
                                                  title=title, body=body, target=target,
                                                  is_pinned=is_pinned, section=section_obj)
                if target == 'all':
                    recipients = list(Student.objects.filter(institution=inst)) + list(Faculty.objects.filter(institution=inst))
                elif target == 'students':
                    recipients = list(Student.objects.filter(institution=inst))
                elif target == 'faculty':
                    recipients = list(Faculty.objects.filter(institution=inst))
                elif target == 'section' and section_obj:
                    recipients = list(Student.objects.filter(section=section_obj))
                else:
                    recipients = []
                if recipients:
                    notify_announcement(ann, recipients)
                if target in ('all', 'students'):
                    notify_students = Student.objects.filter(institution=inst)
                    if target == 'section' and section_obj:
                        notify_students = notify_students.filter(section=section_obj)
                    for s in notify_students:
                        Notification.objects.create(user=s.user, title=f'📢 {title}', message=body[:100], link='/student/announcements/')
                if target in ('all', 'faculty'):
                    for f in Faculty.objects.filter(institution=inst):
                        Notification.objects.create(user=f.user, title=f'📢 {title}', message=body[:100], link='/teacher/announcements/')
                messages.success(request, f'Announcement "{title}" posted.')
            else:
                messages.error(request, 'Title and body are required.')
        elif action == 'delete':
            ann = get_object_or_404(Announcement, id=request.POST.get('ann_id'), institution=inst)
            ann.delete()
            messages.success(request, 'Announcement deleted.')
        elif action == 'toggle_pin':
            ann = get_object_or_404(Announcement, id=request.POST.get('ann_id'), institution=inst)
            ann.is_pinned = not ann.is_pinned
            ann.save()
        return redirect('institution:announcements')
    context = {'institution': inst, 'announcements': all_announcements, 'sections': sections}
    return render(request, 'institution/announcements.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# CALENDAR
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def calendar(request):
    from datetime import date, timedelta
    from collections import defaultdict
    inst = request.user.institution
    sections = Section.objects.filter(institution=inst)
    today = date.today()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            title = request.POST.get('title', '').strip()
            description = request.POST.get('description', '').strip()
            event_type = request.POST.get('event_type', 'event')
            start_date = request.POST.get('start_date')
            end_date = request.POST.get('end_date') or None
            is_wide = request.POST.get('is_institution_wide') == 'on'
            section_id = request.POST.get('section_id')
            section_obj = Section.objects.filter(id=section_id, institution=inst).first() if section_id else None
            if title and start_date:
                CalendarEvent.objects.create(institution=inst, created_by=request.user, title=title,
                                             description=description, event_type=event_type,
                                             start_date=start_date, end_date=end_date,
                                             is_institution_wide=is_wide, section=section_obj)
                messages.success(request, f'Event "{title}" added.')
            else:
                messages.error(request, 'Title and start date are required.')
        elif action == 'delete':
            event = get_object_or_404(CalendarEvent, id=request.POST.get('event_id'), institution=inst)
            event.delete()
            messages.success(request, 'Event deleted.')
        return redirect('institution:calendar')
    events = CalendarEvent.objects.filter(institution=inst, start_date__gte=today - timedelta(days=7)).order_by('start_date')
    grouped = defaultdict(list)
    for ev in events:
        grouped[ev.start_date.strftime('%B %Y')].append(ev)
    context = {'institution': inst, 'grouped_events': dict(grouped), 'sections': sections,
                'today': today, 'event_types': CalendarEvent.EVENT_TYPES}
    return render(request, 'institution/calendar.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# AT-RISK STUDENTS
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def at_risk(request):
    inst = request.user.institution
    students = Student.objects.filter(institution=inst).select_related('branch', 'section')
    at_risk_list = []
    for student in students:
        flags = []
        total_att = Attendance.objects.filter(student=student).count()
        if total_att >= 5:
            present = Attendance.objects.filter(student=student, status='present').count()
            att_pct = round((present / total_att) * 100, 1)
            if att_pct < 75:
                flags.append({'type': 'attendance', 'label': f'Attendance {att_pct}%',
                              'severity': 'high' if att_pct < 60 else 'medium'})
        else:
            att_pct = None
        marks_qs = Marks.objects.filter(student=student)
        if marks_qs.exists():
            scores = [(m.marks_obtained / m.total_marks * 100) for m in marks_qs if m.total_marks > 0]
            avg_score = round(sum(scores) / len(scores), 1) if scores else None
            if avg_score is not None and avg_score < 50:
                flags.append({'type': 'marks', 'label': f'Avg score {avg_score}%',
                              'severity': 'high' if avg_score < 35 else 'medium'})
        else:
            avg_score = None
        if flags:
            at_risk_list.append({'student': student, 'flags': flags, 'att_pct': att_pct, 'avg_score': avg_score,
                                  'severity': 'high' if any(f['severity'] == 'high' for f in flags) else 'medium'})
    at_risk_list.sort(key=lambda x: 0 if x['severity'] == 'high' else 1)
    context = {'institution': inst, 'at_risk_list': at_risk_list, 'total_students': students.count(),
                'high_count': sum(1 for s in at_risk_list if s['severity'] == 'high'),
                'medium_count': sum(1 for s in at_risk_list if s['severity'] == 'medium')}
    return render(request, 'institution/at_risk.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# INTERNAL MARKS WEIGHTAGE
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def internal_weightage(request):
    inst = request.user.institution
    sections = Section.objects.filter(institution=inst).select_related('branch')
    subjects = Subject.objects.filter(branch__stream__institution=inst).select_related('branch')
    weightages = InternalWeightage.objects.filter(institution=inst).select_related('subject', 'section')
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'save':
            subject_id = request.POST.get('subject_id')
            section_id = request.POST.get('section_id')
            subject = get_object_or_404(Subject, id=subject_id, branch__stream__institution=inst)
            section = get_object_or_404(Section, id=section_id, institution=inst)
            InternalWeightage.objects.update_or_create(
                institution=inst, subject=subject, section=section,
                defaults={'exam_weight': float(request.POST.get('exam_weight', 40)),
                          'quiz_weight': float(request.POST.get('quiz_weight', 20)),
                          'assignment_weight': float(request.POST.get('assignment_weight', 20)),
                          'daily_weight': float(request.POST.get('daily_weight', 10)),
                          'project_weight': float(request.POST.get('project_weight', 10)),
                          'total_internal_marks': float(request.POST.get('total_internal_marks', 100))})
            messages.success(request, 'Weightage saved.')
        elif action == 'delete':
            w = get_object_or_404(InternalWeightage, id=request.POST.get('w_id'), institution=inst)
            w.delete()
            messages.success(request, 'Weightage deleted.')
        return redirect('institution:internal_weightage')
    context = {'institution': inst, 'sections': sections, 'subjects': subjects, 'weightages': weightages}
    return render(request, 'institution/internal_weightage.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# REPORT CARD
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def report_card(request, student_id):
    inst = request.user.institution
    student = get_object_or_404(Student, student_id=student_id, institution=inst)
    total_att = Attendance.objects.filter(student=student).count()
    present_att = Attendance.objects.filter(student=student, status='present').count()
    att_pct = round((present_att / total_att) * 100, 1) if total_att > 0 else 0
    marks_qs = Marks.objects.filter(student=student).select_related('subject')
    subjects_seen = set()
    subject_summaries = []
    for m in marks_qs:
        if m.subject_id not in subjects_seen:
            subjects_seen.add(m.subject_id)
            subject_marks = marks_qs.filter(subject=m.subject)
            scores = [(x.marks_obtained / x.total_marks * 100) for x in subject_marks if x.total_marks > 0]
            avg = round(sum(scores) / len(scores), 1) if scores else 0
            internal = None
            if student.section:
                w = InternalWeightage.objects.filter(subject=m.subject, section=student.section, institution=inst).first()
                if w:
                    internal = calculate_internal_marks(student, m.subject, w)
            subject_summaries.append({'subject': m.subject, 'avg_pct': avg, 'internal': internal, 'count': subject_marks.count()})

    def grade(pct):
        if pct >= 90: return 'O', 'Outstanding'
        if pct >= 80: return 'A+', 'Excellent'
        if pct >= 70: return 'A', 'Very Good'
        if pct >= 60: return 'B+', 'Good'
        if pct >= 50: return 'B', 'Above Average'
        if pct >= 40: return 'C', 'Average'
        return 'F', 'Fail'

    for s in subject_summaries:
        g, gl = grade(s['avg_pct'])
        s['grade'] = g
        s['grade_label'] = gl
    overall_avg = round(sum(s['avg_pct'] for s in subject_summaries) / len(subject_summaries), 1) if subject_summaries else 0
    overall_grade, overall_grade_label = grade(overall_avg)
    rewards = student.rewards.all().order_by('-awarded_at')[:6]
    context = {'institution': inst, 'student': student, 'att_pct': att_pct, 'total_att': total_att,
                'present_att': present_att, 'subject_summaries': subject_summaries,
                'overall_avg': overall_avg, 'overall_grade': overall_grade,
                'overall_grade_label': overall_grade_label, 'rewards': rewards,
                'generated_date': __import__('datetime').date.today()}
    if request.GET.get('pdf'):
        return _render_report_card_pdf(context, student)
    return render(request, 'institution/report_card.html', context)


def _render_report_card_pdf(context, student):
    from django.http import HttpResponse
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
        from reportlab.lib.enums import TA_CENTER
        import io
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=1.5*cm, bottomMargin=1.5*cm, leftMargin=2*cm, rightMargin=2*cm)
        styles = getSampleStyleSheet()
        PRIMARY = colors.HexColor('#1C1F4A')
        ACCENT = colors.HexColor('#F4A826')
        LIGHT = colors.HexColor('#F7F8FF')
        MUTED = colors.HexColor('#7B80A0')
        elements = []
        elements.append(Paragraph('STUDYMATE', ParagraphStyle('h', fontSize=22, textColor=PRIMARY, fontName='Helvetica-Bold', alignment=TA_CENTER, spaceAfter=4)))
        elements.append(Paragraph(context['institution'].name, ParagraphStyle('s', fontSize=10, textColor=MUTED, alignment=TA_CENTER, spaceAfter=2)))
        elements.append(Paragraph('Student Report Card', ParagraphStyle('rc', fontSize=13, textColor=ACCENT, fontName='Helvetica-Bold', alignment=TA_CENTER, spaceAfter=6)))
        elements.append(HRFlowable(width='100%', thickness=2, color=PRIMARY))
        elements.append(Spacer(1, 0.3*cm))
        info_data = [['Student Name', student.name, 'Student ID', student.student_id],
                     ['Branch', student.branch.name if student.branch else '—', 'Section', student.section.get_display_name() if student.section else '—'],
                     ['Year Joined', str(student.year_joined), 'Generated', str(context['generated_date'])]]
        info_table = Table(info_data, colWidths=[3.5*cm, 6*cm, 3.5*cm, 4*cm])
        info_table.setStyle(TableStyle([('FONTNAME', (0,0), (-1,-1), 'Helvetica'), ('FONTNAME', (0,0),(0,-1),'Helvetica-Bold'), ('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'), ('FONTSIZE',(0,0),(-1,-1),9), ('ROWBACKGROUNDS',(0,0),(-1,-1),[LIGHT,colors.white]), ('GRID',(0,0),(-1,-1),0.3,colors.HexColor('#E8EAF6')), ('PADDING',(0,0),(-1,-1),6)]))
        elements.append(info_table)
        elements.append(Spacer(1, 0.4*cm))
        att_data = [['Total Classes','Present','Absent','Attendance %'], [str(context['total_att']),str(context['present_att']),str(context['total_att']-context['present_att']),f"{context['att_pct']}%"]]
        att_table = Table(att_data, colWidths=[4.25*cm]*4)
        att_table.setStyle(TableStyle([('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),9),('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),colors.white),('ALIGN',(0,0),(-1,-1),'CENTER'),('GRID',(0,0),(-1,-1),0.5,colors.HexColor('#E8EAF6')),('PADDING',(0,0),(-1,-1),7)]))
        elements.append(att_table)
        elements.append(Spacer(1,0.4*cm))
        marks_data = [['Subject','Avg %','Grade','Remarks']]
        for s in context['subject_summaries']:
            marks_data.append([s['subject'].name, f"{s['avg_pct']}%", s['grade'], s['grade_label']])
        marks_table = Table(marks_data, colWidths=[6*cm, 3*cm, 2.5*cm, 5.5*cm])
        marks_table.setStyle(TableStyle([('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),9),('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),colors.white),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),('ALIGN',(1,0),(-1,-1),'CENTER'),('GRID',(0,0),(-1,-1),0.3,colors.HexColor('#E8EAF6')),('PADDING',(0,0),(-1,-1),6)]))
        elements.append(marks_table)
        elements.append(Spacer(1,0.6*cm))
        elements.append(HRFlowable(width='100%', thickness=1, color=colors.HexColor('#E8EAF6')))
        elements.append(Paragraph(f'Generated by STUDYMATE · {context["generated_date"]}', ParagraphStyle('footer', fontSize=8, textColor=MUTED, alignment=TA_CENTER, spaceBefore=6)))
        doc.build(elements)
        buf.seek(0)
        response = HttpResponse(buf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="report_card_{student.student_id}.pdf"'
        return response
    except ImportError:
        return HttpResponse('reportlab not installed. Run: pip install reportlab', status=500)


# ═══════════════════════════════════════════════════════════════════════════════
# ATTENDANCE ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def attendance_analytics(request):
    from collections import defaultdict
    import json
    from datetime import date, timedelta
    inst = request.user.institution
    sections = Section.objects.filter(institution=inst).select_related('branch')
    section_id = request.GET.get('section')
    selected_section = sections.filter(id=section_id).first() if section_id else sections.first()
    students = Student.objects.filter(institution=inst)
    if selected_section:
        students = students.filter(section=selected_section)
    student_stats = []
    for s in students:
        total = Attendance.objects.filter(student=s).count()
        present = Attendance.objects.filter(student=s, status='present').count()
        pct = round((present / total) * 100, 1) if total > 0 else 0
        student_stats.append({'student': s, 'total': total, 'present': present, 'pct': pct})
    student_stats.sort(key=lambda x: x['pct'])
    today = date.today()
    trend_labels, trend_present, trend_absent = [], [], []
    att_filter = {'student__institution': inst}
    if selected_section:
        att_filter['student__section'] = selected_section
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        recs = Attendance.objects.filter(date=d, **att_filter)
        trend_labels.append(d.strftime('%b %d'))
        trend_present.append(recs.filter(status='present').count())
        trend_absent.append(recs.filter(status='absent').count())
    section_comparison = []
    for sec in sections:
        total = Attendance.objects.filter(student__section=sec).count()
        present = Attendance.objects.filter(student__section=sec, status='present').count()
        pct = round((present / total) * 100, 1) if total > 0 else 0
        section_comparison.append({'section': sec, 'pct': pct, 'total': total})
    below_75 = [s for s in student_stats if s['pct'] < 75 and s['total'] > 0]
    above_90 = [s for s in student_stats if s['pct'] >= 90]
    context = {'institution': inst, 'sections': sections, 'selected_section': selected_section,
                'student_stats': student_stats, 'below_75': below_75, 'above_90': above_90,
                'trend_labels': json.dumps(trend_labels), 'trend_present': json.dumps(trend_present),
                'trend_absent': json.dumps(trend_absent), 'section_comparison': section_comparison,
                'section_labels': json.dumps([s['section'].get_display_name() for s in section_comparison]),
                'section_pcts': json.dumps([s['pct'] for s in section_comparison])}
    return render(request, 'institution/attendance_analytics.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# AI FEATURES — INSTITUTION
# ═══════════════════════════════════════════════════════════════════════════════

import json as _json
from django.http import JsonResponse


@institution_required
def ai_write_announcement(request):
    from core.ai_utils import write_announcement
    if request.method == 'POST':
        data = _json.loads(request.body)
        brief = data.get('brief', '').strip()
        target = data.get('target', 'all')
        if not brief:
            return JsonResponse({'error': 'Brief is required.'}, status=400)
        inst = request.user.institution
        result = write_announcement(brief, inst.name, target)
        return JsonResponse({'announcement': result})
    return JsonResponse({'error': 'POST required.'}, status=405)


@institution_required
def ai_leave_advisor(request, leave_id):
    from core.ai_utils import advise_on_leave
    inst = request.user.institution
    leave = get_object_or_404(LeaveRequest, id=leave_id, student__institution=inst)
    advice = advise_on_leave(leave.student.name, leave.get_leave_type_display(),
                              str(leave.from_date), str(leave.to_date), leave.reason,
                              leave.student.get_attendance_percent(), leave.get_days())
    return JsonResponse(advice)


# ═══════════════════════════════════════════════════════════════════════════════
# LEAVE MANAGEMENT — FINAL DECISIONS FOR STUDENTS + DIRECT FOR FACULTY
# ═══════════════════════════════════════════════════════════════════════════════

@institution_required
def manage_leaves(request):
    """
    Institution-level leave management:
      - Student leaves: institution makes the FINAL decision (overrides/confirms teacher recommendation)
      - Faculty leaves: institution approves/rejects directly
    """
    from django.utils import timezone
    inst = request.user.institution

    if request.method == 'POST':
        action     = request.POST.get('action')
        leave_type = request.POST.get('leave_type')   # 'student' or 'faculty'
        leave_id   = request.POST.get('leave_id')
        review_note = request.POST.get('review_note', '').strip()

        # ── Faculty leave ─────────────────────────────────────────────────────
        if leave_type == 'faculty':
            leave = get_object_or_404(FacultyLeaveRequest, id=leave_id, faculty__institution=inst)
            if action == 'approve':
                leave.status = 'approved'
            elif action == 'reject':
                leave.status = 'rejected'
            else:
                messages.error(request, 'Invalid action.')
                return redirect('institution:manage_leaves')
            leave.review_note = review_note
            leave.reviewed_at = timezone.now()
            leave.save()
            Notification.objects.create(
                user=leave.faculty.user,
                title=f'Leave Request {leave.get_status_display()}',
                message=(f'Your {leave.get_leave_type_display()} leave from {leave.from_date} '
                         f'to {leave.to_date} has been {leave.status} by the institution.'
                         f'{" Note: " + review_note if review_note else ""}'),
                link='/teacher/my-leave/'
            )
            messages.success(request, f'Faculty leave {leave.status}.')

        # ── Student leave (final decision) ────────────────────────────────────
        else:
            leave = get_object_or_404(LeaveRequest, id=leave_id, student__institution=inst)
            if action == 'approve':
                leave.status = 'approved'
            elif action == 'reject':
                leave.status = 'rejected'
            else:
                messages.error(request, 'Invalid action.')
                return redirect('institution:manage_leaves')
            leave.review_note = review_note
            leave.reviewed_at = timezone.now()
            leave.save()
            Notification.objects.create(
                user=leave.student.user,
                title=f'Leave Request {leave.get_status_display()} — Final Decision',
                message=(f'Your leave from {leave.from_date} to {leave.to_date} has been '
                         f'{"approved ✅" if leave.status == "approved" else "rejected ❌"} '
                         f'by the institution.'
                         f'{" Note: " + review_note if review_note else ""}'),
                link='/student/leave/'
            )
            messages.success(request, f'Student leave {leave.status}.')

        return redirect('institution:manage_leaves')

    # ── GET ───────────────────────────────────────────────────────────────────
    tab               = request.GET.get('tab', 'student')
    status_filter     = request.GET.get('status', 'pending')
    faculty_status_filter = request.GET.get('faculty_status', 'pending')
    branch_filter     = request.GET.get('branch', '')
    search_q          = request.GET.get('q', '')

    # Student leaves
    student_leaves_qs = LeaveRequest.objects.filter(
        student__institution=inst
    ).select_related('student', 'student__branch', 'reviewed_by').order_by('-created_at')
    if status_filter and status_filter != 'all':
        student_leaves_qs = student_leaves_qs.filter(status=status_filter)
    if branch_filter:
        student_leaves_qs = student_leaves_qs.filter(student__branch_id=branch_filter)
    if search_q:
        student_leaves_qs = student_leaves_qs.filter(student__name__icontains=search_q)

    # Faculty leaves
    faculty_leaves_qs = FacultyLeaveRequest.objects.filter(
        faculty__institution=inst
    ).select_related('faculty').order_by('-created_at')
    if faculty_status_filter and faculty_status_filter != 'all':
        faculty_leaves_qs = faculty_leaves_qs.filter(status=faculty_status_filter)
    if search_q:
        faculty_leaves_qs = faculty_leaves_qs.filter(faculty__name__icontains=search_q)

    branches = Branch.objects.filter(stream__institution=inst)

    student_pending  = LeaveRequest.objects.filter(student__institution=inst, status='pending').count()
    student_approved = LeaveRequest.objects.filter(student__institution=inst, status='approved').count()
    student_rejected = LeaveRequest.objects.filter(student__institution=inst, status='rejected').count()
    faculty_pending  = FacultyLeaveRequest.objects.filter(faculty__institution=inst, status='pending').count()
    faculty_approved = FacultyLeaveRequest.objects.filter(faculty__institution=inst, status='approved').count()
    faculty_rejected = FacultyLeaveRequest.objects.filter(faculty__institution=inst, status='rejected').count()

    context = {
        'institution': inst,
        'tab': tab,
        'leaves': student_leaves_qs,
        'faculty_leaves': faculty_leaves_qs,
        'branches': branches,
        'status_filter': status_filter,
        'faculty_status_filter': faculty_status_filter,
        'branch_filter': branch_filter,
        'search_q': search_q,
        'student_pending': student_pending,
        'student_approved': student_approved,
        'student_rejected': student_rejected,
        'faculty_pending': faculty_pending,
        'faculty_approved': faculty_approved,
        'faculty_rejected': faculty_rejected,
        # legacy keys
        'pending_count': student_pending,
        'approved_count': student_approved,
        'rejected_count': student_rejected,
    }
    return render(request, 'institution/manage_leaves.html', context)