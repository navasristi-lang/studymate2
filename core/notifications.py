from django.core.mail import send_mail, send_mass_mail
from django.conf import settings


# ─── ABSENCE ALERT ───────────────────────────────────────────────────────────

def send_absence_alert_email(student, consecutive_days):
    if not student.email:
        return
    subject = f"⚠️ Attendance Alert — {student.name}"
    message = f"""Dear {student.name},

This is an automated alert from STUDYMATE — {student.institution.name}.

You have been marked ABSENT for {consecutive_days} consecutive days.

Your attendance may fall below the required 75% threshold if this continues.
Please contact your teacher or apply for leave through the portal.

Login: http://127.0.0.1:8000/student/attendance/

— STUDYMATE Team
{student.institution.name}
"""
    try:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [student.email])
        print(f"[EMAIL] Absence alert sent to {student.email}")
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")


def send_absence_alert_whatsapp(student, consecutive_days):
    if not student.phone:
        return
    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message = (
            f"⚠️ *STUDYMATE Attendance Alert*\n\n"
            f"Hi {student.name},\n\n"
            f"You have been absent for *{consecutive_days} consecutive days*.\n"
            f"Your attendance is at risk of falling below 75%.\n\n"
            f"Please login to STUDYMATE or contact your institution.\n\n"
            f"— {student.institution.name}"
        )
        client.messages.create(
            body=message,
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f'whatsapp:+91{student.phone}'
        )
        print(f"[WHATSAPP] Absence alert sent to {student.phone}")
    except Exception as e:
        print(f"[WHATSAPP ERROR] {e}")


def notify_absence(student, consecutive_days):
    send_absence_alert_email(student, consecutive_days)
    send_absence_alert_whatsapp(student, consecutive_days)


# ─── ASSIGNMENT REMINDER ─────────────────────────────────────────────────────

def send_assignment_reminder_email(student, assignment):
    if not student.email:
        return
    subject = f"📝 Assignment Due Tomorrow — {assignment.title}"
    message = f"""Dear {student.name},

Reminder from STUDYMATE — {student.institution.name}:

Assignment  : {assignment.title}
Subject     : {assignment.subject.name}
Due Date    : {assignment.due_date.strftime('%d %B %Y, %I:%M %p')}

Please submit before the deadline.
Login: http://127.0.0.1:8000/student/assignments/

— STUDYMATE Team
{student.institution.name}
"""
    try:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [student.email])
        print(f"[EMAIL] Assignment reminder sent to {student.email}")
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")


def send_assignment_reminder_whatsapp(student, assignment):
    if not student.phone:
        return
    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message = (
            f"📝 *STUDYMATE Assignment Reminder*\n\n"
            f"Hi {student.name},\n\n"
            f"Your assignment is due *tomorrow*!\n\n"
            f"*{assignment.title}*\n"
            f"Subject: {assignment.subject.name}\n"
            f"Due: {assignment.due_date.strftime('%d %b %Y, %I:%M %p')}\n\n"
            f"Login to submit: http://127.0.0.1:8000\n\n"
            f"— {student.institution.name}"
        )
        client.messages.create(
            body=message,
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f'whatsapp:+91{student.phone}'
        )
        print(f"[WHATSAPP] Assignment reminder sent to {student.phone}")
    except Exception as e:
        print(f"[WHATSAPP ERROR] {e}")


def notify_assignment_due(student, assignment):
    send_assignment_reminder_email(student, assignment)
    send_assignment_reminder_whatsapp(student, assignment)


# ─── ANNOUNCEMENT NOTIFICATION ───────────────────────────────────────────────

def send_announcement_email(announcement, recipients):
    subject = f"📢 {announcement.title} — {announcement.institution.name}"
    message = f"""New Announcement from {announcement.institution.name}:

{announcement.title}
{'─' * 50}
{announcement.body}

Login to view: http://127.0.0.1:8000/student/announcements/

— STUDYMATE Team
{announcement.institution.name}
"""
    emails = [r.email for r in recipients if r.email]
    if not emails:
        return
    try:
        messages_tuple = tuple(
            (subject, message, settings.DEFAULT_FROM_EMAIL, [email])
            for email in emails
        )
        send_mass_mail(messages_tuple, fail_silently=True)
        print(f"[EMAIL] Announcement sent to {len(emails)} recipients")
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")


def send_announcement_whatsapp(announcement, recipients):
    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message = (
            f"📢 *{announcement.institution.name}*\n\n"
            f"*{announcement.title}*\n\n"
            f"{announcement.body[:300]}{'...' if len(announcement.body) > 300 else ''}\n\n"
            f"Login: http://127.0.0.1:8000\n\n"
            f"— STUDYMATE"
        )
        phones = [r.phone for r in recipients if r.phone]
        for phone in phones:
            try:
                client.messages.create(
                    body=message,
                    from_=settings.TWILIO_WHATSAPP_FROM,
                    to=f'whatsapp:+91{phone}'
                )
            except Exception as e:
                print(f"[WHATSAPP ERROR] {phone}: {e}")
        print(f"[WHATSAPP] Announcement sent to {len(phones)} recipients")
    except Exception as e:
        print(f"[WHATSAPP ERROR] {e}")


def notify_announcement(announcement, recipients):
    send_announcement_email(announcement, recipients)
    send_announcement_whatsapp(announcement, recipients)


# ─── RESULT / MARKS PUBLISHED ────────────────────────────────────────────────

def send_result_email(student, subject_name, marks_obtained, total_marks, category):
    if not student.email:
        return
    percentage = round((marks_obtained / total_marks) * 100, 1) if total_marks > 0 else 0
    if percentage >= 75:
        status = "✅ Good Performance"
    elif percentage >= 50:
        status = "⚠️ Average Performance"
    else:
        status = "❌ Needs Improvement"

    email_subject = f"📊 Result Published — {subject_name} | {category.title()}"
    message = f"""Dear {student.name},

Your result has been published on STUDYMATE — {student.institution.name}:

Subject     : {subject_name}
Category    : {category.title()}
Marks       : {marks_obtained} / {total_marks}
Percentage  : {percentage}%
Status      : {status}

Login to view: http://127.0.0.1:8000/student/marks/

— STUDYMATE Team
{student.institution.name}
"""
    try:
        send_mail(email_subject, message, settings.DEFAULT_FROM_EMAIL, [student.email])
        print(f"[EMAIL] Result notification sent to {student.email}")
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")


def send_result_whatsapp(student, subject_name, marks_obtained, total_marks, category):
    if not student.phone:
        return
    percentage = round((marks_obtained / total_marks) * 100, 1) if total_marks > 0 else 0
    if percentage >= 75:
        status = "✅ Good Performance"
    elif percentage >= 50:
        status = "⚠️ Average"
    else:
        status = "❌ Needs Improvement"
    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message = (
            f"📊 *STUDYMATE Result Published*\n\n"
            f"Hi {student.name},\n\n"
            f"Subject: *{subject_name}*\n"
            f"Category: {category.title()}\n"
            f"Marks: *{marks_obtained}/{total_marks}* ({percentage}%)\n"
            f"Status: {status}\n\n"
            f"Login: http://127.0.0.1:8000\n\n"
            f"— {student.institution.name}"
        )
        client.messages.create(
            body=message,
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f'whatsapp:+91{student.phone}'
        )
        print(f"[WHATSAPP] Result notification sent to {student.phone}")
    except Exception as e:
        print(f"[WHATSAPP ERROR] {e}")


def notify_result(student, subject_name, marks_obtained, total_marks, category):
    send_result_email(student, subject_name, marks_obtained, total_marks, category)
    send_result_whatsapp(student, subject_name, marks_obtained, total_marks, category)