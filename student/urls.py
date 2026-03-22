from django.urls import path
from . import views

app_name = 'student'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('assignments/', views.assignments, name='assignments'),
    path('doubts/', views.doubts, name='doubts'),
    path('quizzes/', views.quizzes, name='quizzes'),
    path('quizzes/<int:pk>/take/', views.take_quiz, name='take_quiz'),
    path('notes/', views.notes, name='notes'),
    path('marks/', views.my_marks, name='marks'),
    path('rewards/', views.my_rewards, name='rewards'),
    path('attendance/', views.my_attendance, name='attendance'),
    path('store/', views.store, name='store'),
    path('store/apply/<int:theme_id>/', views.apply_theme, name='apply_theme'),
    path('store/purchase/<int:theme_id>/', views.mark_theme_purchased, name='mark_theme_purchased'),
    path('settings/', views.student_settings, name='settings'),
    path('notifications/read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('announcements/', views.announcements, name='announcements'),
    path('timetable/', views.timetable, name='timetable'),
    path('calendar/', views.calendar, name='calendar'),
    # Batch 2
    path('leave/', views.leave, name='leave'),
    path('syllabus/', views.syllabus, name='syllabus'),
    # Batch 3
    path('internal-marks/', views.internal_marks, name='internal_marks'),
    path('report-card/', views.report_card, name='report_card'),
    # AI Features
    path('ai/summarize-notes/<int:note_id>/', views.ai_summarize_notes, name='ai_summarize_notes'),
    path('ai/study-chat/', views.ai_study_chat, name='ai_study_chat'),
    path('ai/practice-quiz/', views.ai_practice_quiz, name='ai_practice_quiz'),
    path('ai/performance/', views.ai_performance_analysis, name='ai_performance_analysis'),
]

