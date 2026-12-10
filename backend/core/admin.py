from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import (Answer, Assessment, AssessmentQuestion, Attempt, Attendance, AuditLog, ContentVersion,
                     Course, DeviceSession, Enrollment, Lesson, LessonMaterial, LessonProgress,
                     LiveSession, Module, Notification, Payment, PaymentPlan, Question,
                     Recommendation, RecommendationRule, SkillProfile, StudyGroup, Submission, Track, Translation, User)

@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display=('username','first_name','last_name','role','is_active','last_login')
    list_filter=('role','is_active','preferred_language')
    search_fields=('username','first_name','last_name','email','phone')
    fieldsets=DjangoUserAdmin.fieldsets+(
        ('Smart English',{'fields':('role','phone','preferred_language','region','age_group','provisioned_by')}),
    )

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display=('slug','track','level','status','created_by','updated_at')
    list_filter=('status','track','level')
    search_fields=('slug',)

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display=('id','module','skill','kind','level','order','is_published')
    list_filter=('skill','kind','level','is_published')
    search_fields=('module__course__slug',)

@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display=('id','track','course','kind','duration_minutes','published','created_at')
    list_filter=('kind','track','course','published')

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display=('id','skill','question_type','difficulty','is_approved','created_at')
    list_filter=('skill','question_type','difficulty','is_approved')
    search_fields=('skill',)

@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display=('name','track','teacher','is_active')
    list_filter=('track','is_active')
    search_fields=('name',)

@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display=('id','user','kind','status','teacher','submitted_at','graded_at')
    list_filter=('kind','status')
    search_fields=('user__username','user__first_name','user__last_name')

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display=('created_at','actor','action','object_type','object_id','ip_address')
    list_filter=('action','object_type')
    search_fields=('actor__username','action','object_id')
    readonly_fields=('actor','action','object_type','object_id','metadata','ip_address','created_at')
    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False

for model in (Track,Enrollment,Module,LessonMaterial,LessonProgress,AssessmentQuestion,Attempt,Answer,
              SkillProfile,Recommendation,RecommendationRule,LiveSession,Attendance,PaymentPlan,Payment,Notification,
              DeviceSession,Translation,ContentVersion):
    admin.site.register(model)
