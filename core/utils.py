from datetime import datetime
from .models import Student, Faculty


def generate_student_id(institution, stream_code, branch_code, year=None):
    if year is None:
        year = datetime.now().year
    yy = str(year)[-2:]
    prefix = f"{yy}{stream_code}{branch_code}"

    existing_count = Student.objects.filter(
        institution=institution,
        student_id__startswith=prefix
    ).count()

    serial_num = existing_count + 1

    while True:
        letter_idx = (serial_num - 1) // 99
        num = ((serial_num - 1) % 99) + 1
        serial_letter = chr(65 + letter_idx)
        serial = f"{serial_letter}{num:02d}"
        candidate = f"{prefix}{serial}"

        from .models import CustomUser
        if not Student.objects.filter(student_id=candidate).exists() and \
           not CustomUser.objects.filter(username=candidate).exists():
            return candidate

        serial_num += 1


def generate_faculty_id(institution, stream_code, subject_code, year=None):
    if year is None:
        year = datetime.now().year
    yy = str(year)[-2:]
    prefix = f"{yy}{stream_code}{subject_code}"

    existing_count = Faculty.objects.filter(
        institution=institution,
        faculty_id__startswith=prefix
    ).count()

    serial_num = existing_count + 1

    while True:
        letter_idx = (serial_num - 1) // 99
        num = ((serial_num - 1) % 99) + 1
        serial_letter = chr(65 + letter_idx)
        serial = f"{serial_letter}{num:02d}"
        candidate = f"{prefix}{serial}"

        from .models import CustomUser
        if not Faculty.objects.filter(faculty_id=candidate).exists() and \
           not CustomUser.objects.filter(username=candidate).exists():
            return candidate

        serial_num += 1


def create_notification(user, title, message, link=''):
    from .models import Notification
    Notification.objects.create(
        user=user,
        title=title,
        message=message,
        link=link
    )


def calculate_internal_marks(student, subject, weightage):
    from core.models import Marks as MarksModel

    def avg_pct(category):
        qs = MarksModel.objects.filter(student=student, subject=subject, category=category)
        if not qs.exists():
            return None
        scores = [(m.marks_obtained / m.total_marks * 100) for m in qs if m.total_marks > 0]
        return round(sum(scores) / len(scores), 1) if scores else None

    categories = {
        'exam': avg_pct('exam'), 'quiz': avg_pct('quiz'),
        'assignment': avg_pct('assignment'), 'daily': avg_pct('daily'),
        'project': avg_pct('project'),
    }
    weights = {
        'exam': weightage.exam_weight, 'quiz': weightage.quiz_weight,
        'assignment': weightage.assignment_weight, 'daily': weightage.daily_weight,
        'project': weightage.project_weight,
    }
    total_weight_used = 0
    weighted_sum = 0
    for cat, pct in categories.items():
        if pct is not None:
            weighted_sum += (pct / 100) * weights[cat]
            total_weight_used += weights[cat]

    final = round((weighted_sum / total_weight_used) * weightage.total_internal_marks, 1) if total_weight_used > 0 else None
    return {'categories': categories, 'weights': weights, 'final': final, 'total_internal_marks': weightage.total_internal_marks}