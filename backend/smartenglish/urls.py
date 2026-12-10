from pathlib import Path
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.static import serve
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from core.views import (AssessmentViewSet, AttemptViewSet, AttendanceViewSet, CourseViewSet, DashboardView,
                        EnrollmentViewSet, GroupViewSet, HealthView, LessonViewSet,
                        LiveSessionViewSet, LoginView, LogoutView, MeView, ModuleViewSet,
                        NotificationViewSet, RecommendationViewSet, RefreshView,
                        SubmissionViewSet, TrackViewSet, UserViewSet, VocabularyEntryViewSet,
                        QuestionViewSet, AssessmentQuestionViewSet, ContentVersionViewSet)

router=DefaultRouter()
router.register('users',UserViewSet,basename='user')
router.register('tracks',TrackViewSet,basename='track')
router.register('enrollments',EnrollmentViewSet,basename='enrollment')
router.register('courses',CourseViewSet,basename='course')
router.register('modules',ModuleViewSet,basename='module')
router.register('lessons',LessonViewSet,basename='lesson')
router.register('assessments',AssessmentViewSet,basename='assessment')
router.register('question-bank',QuestionViewSet,basename='question')
router.register('assessment-items',AssessmentQuestionViewSet,basename='assessment-item')
router.register('attempts',AttemptViewSet,basename='attempt')
router.register('submissions',SubmissionViewSet,basename='submission')
router.register('groups',GroupViewSet,basename='group')
router.register('recommendations',RecommendationViewSet,basename='recommendation')
router.register('content-versions',ContentVersionViewSet,basename='content-version')
router.register('live-sessions',LiveSessionViewSet,basename='live-session')
router.register('attendance',AttendanceViewSet,basename='attendance')
router.register('vocabulary',VocabularyEntryViewSet,basename='vocabulary')
router.register('notifications',NotificationViewSet,basename='notification')

urlpatterns=[
    path('health/',HealthView.as_view(),name='health'),
    path('admin/',admin.site.urls),
    path('api/auth/token/',LoginView.as_view(),name='token_obtain_pair'),
    path('api/auth/refresh/',RefreshView.as_view(),name='token_refresh'),
    path('api/auth/logout/',LogoutView.as_view(),name='logout'),
    path('api/me/',MeView.as_view(),name='me'),
    path('api/dashboard/',DashboardView.as_view(),name='dashboard'),
    path('api/',include(router.urls)),
    path('api/schema/',SpectacularAPIView.as_view(),name='schema'),
    path('api/docs/',SpectacularSwaggerView.as_view(url_name='schema'),name='swagger-ui'),
]

frontend_root=Path(settings.BASE_DIR).parent
frontend_assets=('index.html','app.js','api-client.js','styles.css','management.css','api-ui.css','ux-refresh.css','manifest.webmanifest','sw.js')
urlpatterns.extend(path(asset,serve,{'path':asset,'document_root':frontend_root}) for asset in frontend_assets)
urlpatterns.append(path('',serve,{'path':'index.html','document_root':frontend_root},name='frontend-home'))
