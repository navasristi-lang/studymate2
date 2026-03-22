from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (CustomUser, Institution, Stream, Branch, Subject,
                     Faculty, Student, Section, SectionFaculty,
                     Assignment, AssignmentSubmission,
                     Note, Quiz, QuizQuestion, QuizSubmission, QuizAnswer,
                     Attendance, Doubt, DoubtReply, Marks, Reward, Theme,
                     StudentTheme, Notification)

admin.site.register(CustomUser, UserAdmin)
admin.site.register(Institution)
admin.site.register(Section)
admin.site.register(SectionFaculty)
admin.site.register(Stream)
admin.site.register(Branch)
admin.site.register(Subject)
admin.site.register(Faculty)
admin.site.register(Student)
admin.site.register(Assignment)
admin.site.register(AssignmentSubmission)
admin.site.register(Note)
admin.site.register(Quiz)
admin.site.register(QuizQuestion)
admin.site.register(QuizSubmission)
admin.site.register(QuizAnswer)
admin.site.register(Attendance)
admin.site.register(Doubt)
admin.site.register(DoubtReply)
admin.site.register(Marks)
admin.site.register(Reward)
admin.site.register(Theme)
admin.site.register(StudentTheme)
admin.site.register(Notification)

admin.site.site_header = "STUDYMATE Administration"
admin.site.site_title = "STUDYMATE"
admin.site.index_title = "STUDYMATE Admin Panel"