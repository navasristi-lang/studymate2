from django.urls import path
from . import views

app_name = 'institution'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('students/', views.students_list, name='students_list'),
    path('students/add/', views.add_student, name='add_student'),
    path('students/bulk-add/', views.bulk_add_students, name='bulk_add_students'),
    path('students/<str:student_id>/', views.student_detail, name='student_detail'),
    path('students/<str:student_id>/edit/', views.edit_student, name='edit_student'),
    path('students/<str:student_id>/delete/', views.delete_student, name='delete_student'),
    path('faculty/', views.faculty_list, name='faculty_list'),
    path('faculty/add/', views.add_faculty, name='add_faculty'),
    path('faculty/bulk-add/', views.bulk_add_faculty, name='bulk_add_faculty'),
    path('faculty/<int:faculty_id>/edit/', views.edit_faculty, name='edit_faculty'),
    path('faculty/<int:faculty_id>/delete/', views.delete_faculty, name='delete_faculty'),
    path('structure/', views.manage_structure, name='manage_structure'),
    path('structure/stream/add/', views.add_stream, name='add_stream'),
    path('structure/stream/<int:stream_id>/delete/', views.delete_stream, name='delete_stream'),
    path('structure/branch/add/', views.add_branch, name='add_branch'),
    path('structure/branch/<int:branch_id>/delete/', views.delete_branch, name='delete_branch'),
    path('structure/subject/add/', views.add_subject, name='add_subject'),
    path('structure/subject/<int:subject_id>/delete/', views.delete_subject, name='delete_subject'),
    path('attendance/', views.track_attendance, name='track_attendance'),
    path('settings/', views.institution_settings, name='settings'),
    # Section management
    path('sections/', views.sections_list, name='sections_list'),
    path('sections/add/', views.add_section, name='add_section'),
    path('sections/<int:section_id>/', views.section_detail, name='section_detail'),
    path('sections/<int:section_id>/delete/', views.delete_section, name='delete_section'),
    path('sections/<int:section_id>/assign-faculty/', views.assign_faculty_to_section, name='assign_faculty_to_section'),
    path('sections/<int:section_id>/remove-faculty/<int:faculty_id>/', views.remove_faculty_from_section, name='remove_faculty_from_section'),
    path('sections/<int:section_id>/assign-student/', views.assign_student_to_section, name='assign_student_to_section'),
    path('sections/<int:section_id>/remove-student/<str:student_id>/', views.remove_student_from_section, name='remove_student_from_section'),
    # Batch 1 features
    path('timetable/', views.timetable, name='timetable'),
    path('announcements/', views.announcements, name='announcements'),
    path('calendar/', views.calendar, name='calendar'),
    # Batch 2
    path('at-risk/', views.at_risk, name='at_risk'),
    # Batch 3
    path('internal-weightage/', views.internal_weightage, name='internal_weightage'),
    path('report-card/<str:student_id>/', views.report_card, name='report_card'),
    path('attendance-analytics/', views.attendance_analytics, name='attendance_analytics'),
    # Leave Management
    path('leaves/', views.manage_leaves, name='manage_leaves'),
    # AI Features
    path('ai/write-announcement/', views.ai_write_announcement, name='ai_write_announcement'),
    path('ai/leave-advisor/<int:leave_id>/', views.ai_leave_advisor, name='ai_leave_advisor'),
]
