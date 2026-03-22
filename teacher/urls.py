from django.urls import path
from . import views

app_name = 'teacher'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('assignments/', views.assignments, name='assignments'),
    path('assignments/<int:pk>/', views.assignment_detail, name='assignment_detail'),
    path('doubts/', views.doubts, name='doubts'),
    path('quizzes/', views.quizzes, name='quizzes'),
    path('quizzes/<int:pk>/', views.quiz_detail, name='quiz_detail'),
    path('notes/', views.notes, name='notes'),
    path('attendance/', views.attendance, name='attendance'),
    path('marks/', views.marks, name='marks'),
    path('rewards/', views.rewards, name='rewards'),
    path('settings/', views.teacher_settings, name='settings'),
    path('notifications/read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('announcements/', views.announcements, name='announcements'),
    path('timetable/', views.timetable, name='timetable'),
    path('calendar/', views.calendar, name='calendar'),
    # Batch 2
    path('syllabus/', views.syllabus, name='syllabus'),
    path('leave/', views.leave_requests, name='leave_requests'),
    path('at-risk/', views.at_risk, name='at_risk'),
    # Batch 3
    path('internal-marks/', views.internal_marks, name='internal_marks'),
    path('attendance-analytics/', views.attendance_analytics, name='attendance_analytics'),
    # AI Features
    path('ai/generate-quiz-questions/', views.ai_generate_quiz_questions, name='ai_generate_quiz_questions'),
    path('ai/grade-assignment/<int:submission_id>/', views.ai_grade_assignment, name='ai_grade_assignment'),
    path('ai/student-analysis/<str:student_id>/', views.ai_student_analysis, name='ai_student_analysis'),
    path('ai/suggest-reward/<str:student_id>/', views.ai_suggest_reward, name='ai_suggest_reward'),
    path('my-leave/', views.my_leaves, name='my_leaves'),
]

