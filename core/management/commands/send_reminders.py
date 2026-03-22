from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from core.models import Assignment, Student, AssignmentSubmission
from core.notifications import notify_assignment_due


class Command(BaseCommand):
    help = 'Send assignment due-tomorrow reminders to students'

    def handle(self, *args, **kwargs):
        tomorrow = timezone.now().date() + timedelta(days=1)

        assignments = Assignment.objects.filter(
            due_date__date=tomorrow
        ).select_related('subject', 'faculty')

        count = 0
        for assignment in assignments:
            sections = assignment.faculty.sections.all()
            students = Student.objects.filter(section__in=sections)

            for student in students:
                already_submitted = AssignmentSubmission.objects.filter(
                    student=student, assignment=assignment
                ).exists()

                if not already_submitted:
                    notify_assignment_due(student, assignment)
                    count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Sent {count} reminders for {assignments.count()} assignments due tomorrow'
            )
        )