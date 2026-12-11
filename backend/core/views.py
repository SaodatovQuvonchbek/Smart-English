from datetime import datetime, timedelta
import json
import os
from decimal import Decimal, ROUND_HALF_UP
import random

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema, OpenApiTypes

from .models import (Answer, Assessment, AssessmentQuestion, Attempt, Attendance, AuditLog, ContentVersion, Course,
                     DeviceSession, Enrollment, Lesson, LessonProgress, LiveSession,
                     Module, Notification, Question, Recommendation, RecommendationRule, SkillProfile,
                     StudyGroup, Submission, Track, User, VocabularyEntry)
from .permissions import CanManageContent, IsAdminRole, IsOwnerOrStaff, IsSuperAdmin, IsTeacherOrAbove
from .serializers import (AnswerInputSerializer, AssessmentQuestionSerializer, AssessmentSerializer, AttemptSerializer,
                          AssessmentQuestionWriteSerializer, AttendanceSerializer, CourseSerializer, EnrollmentSerializer, GradeSubmissionSerializer,
                          InstitutionRefreshSerializer, InstitutionTokenSerializer,
                          LessonProgressSerializer, LessonSerializer, LiveSessionSerializer,
                          ModuleSerializer, NotificationSerializer, ProvisionUserSerializer,
                          ContentVersionSerializer, QuestionSerializer, RecommendationSerializer, SkillProfileSerializer,
                          StudyGroupSerializer, SubmissionSerializer, TrackSerializer, VocabularyEntrySerializer,
                          UserProfileSerializer, UserPublicSerializer)

class LoginView(TokenObtainPairView):
    serializer_class=InstitutionTokenSerializer
    throttle_classes=[ScopedRateThrottle]
    throttle_scope='login'
    permission_classes=[AllowAny]

class RefreshView(TokenRefreshView):
    serializer_class=InstitutionRefreshSerializer
    permission_classes=[AllowAny]

class LogoutView(APIView):
    @extend_schema(request=OpenApiTypes.OBJECT,responses={200:OpenApiTypes.OBJECT})
    def post(self,request):
        sid=request.auth.get('sid') if request.auth else None
        if sid:
            DeviceSession.objects.filter(sid=sid,user=request.user,revoked_at__isnull=True).update(revoked_at=timezone.now())
        refresh=request.data.get('refresh')
        if refresh:
            try: RefreshToken(refresh).blacklist()
            except Exception: pass
        return Response({'detail':'Qurilma sessiyasi yopildi.'},status=status.HTTP_200_OK)

class MeView(APIView):
    @extend_schema(responses={200:UserPublicSerializer})
    def get(self,request): return Response(UserPublicSerializer(request.user).data)
    @extend_schema(request=UserProfileSerializer,responses={200:UserPublicSerializer})
    def patch(self,request):
        serializer=UserProfileSerializer(request.user,data=request.data,partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserPublicSerializer(request.user).data)

class AuditMixin:
    def audit(self,request,action,obj,metadata=None):
        if request.user.is_authenticated:
            AuditLog.objects.create(actor=request.user,action=action,object_type=obj.__class__.__name__,object_id=str(obj.pk),metadata=metadata or {},ip_address=request.META.get('REMOTE_ADDR'))
    def save_version(self,request,obj):
        content_type=obj.__class__.__name__
        previous=ContentVersion.objects.filter(content_type=content_type,object_id=str(obj.pk)).order_by('-version').first()
        version=(previous.version+1) if previous else 1
        serializer=self.get_serializer(obj)
        ContentVersion.objects.create(content_type=content_type,object_id=str(obj.pk),version=version,snapshot=dict(serializer.data),changed_by=request.user)
    def perform_destroy(self,instance):
        self.audit(self.request,f'{instance.__class__.__name__.lower()}.deleted',instance)
        instance.delete()

class UserViewSet(AuditMixin,viewsets.ModelViewSet):
    queryset=User.objects.all().order_by('last_name','first_name')
    filterset_fields=('role','is_active','region')
    search_fields=('username','first_name','last_name','email','phone')
    ordering_fields=('date_joined','last_name','username')
    def get_permissions(self): return [IsAdminRole()]
    def get_serializer_class(self): return ProvisionUserSerializer if self.action in ('create','update','partial_update') else UserPublicSerializer
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return User.objects.none()
        user=self.request.user
        qs=super().get_queryset()
        if user.role=='admin': qs=qs.exclude(role=User.Role.SUPER_ADMIN)
        return qs
    def perform_create(self,serializer):
        obj=serializer.save();self.audit(self.request,'user.created',obj,{'role':obj.role})
    def perform_update(self,serializer):
        obj=serializer.save();self.audit(self.request,'user.updated',obj)
    @action(detail=True,methods=['post'],permission_classes=[IsAdminRole])
    def deactivate(self,request,pk=None):
        obj=self.get_object()
        if obj==request.user: raise ValidationError('O‘zingizning akkauntingizni bloklay olmaysiz.')
        if obj.role==User.Role.SUPER_ADMIN and User.objects.filter(role=User.Role.SUPER_ADMIN,is_active=True).count()<=1:raise ValidationError('Oxirgi faol super administratorni bloklab bo‘lmaydi.')
        obj.is_active=False;obj.save(update_fields=['is_active'])
        DeviceSession.objects.filter(user=obj,revoked_at__isnull=True).update(revoked_at=timezone.now())
        self.audit(request,'user.deactivated',obj)
        return Response(UserPublicSerializer(obj).data)
    @action(detail=True,methods=['post'],permission_classes=[IsSuperAdmin])
    def set_role(self,request,pk=None):
        obj=self.get_object();role=request.data.get('role')
        if role not in User.Role.values: raise ValidationError({'role':'Noto‘g‘ri rol.'})
        if obj==request.user and role!=User.Role.SUPER_ADMIN:raise ValidationError('O‘zingizning super administrator rolingizni bekor qila olmaysiz.')
        if obj.role==User.Role.SUPER_ADMIN and role!=User.Role.SUPER_ADMIN and User.objects.filter(role=User.Role.SUPER_ADMIN,is_active=True).count()<=1:raise ValidationError('Oxirgi faol super administrator rolini o‘zgartirib bo‘lmaydi.')
        obj.role=role;obj.save(update_fields=['role']);self.audit(request,'user.role_changed',obj,{'role':role})
        return Response(UserPublicSerializer(obj).data)

class EnrollmentViewSet(viewsets.ModelViewSet):
    serializer_class=EnrollmentSerializer
    permission_classes=[IsAuthenticated]
    def get_permissions(self):return [IsAuthenticated()] if self.request.method in ('GET','HEAD','OPTIONS') else [IsAdminRole()]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Enrollment.objects.none()
        user=self.request.user
        if user.role in ('admin','super_admin') or user.is_superuser:return Enrollment.objects.select_related('user','track')
        if user.role=='teacher':return Enrollment.objects.filter(user__study_groups__teacher=user).select_related('user','track').distinct()
        return Enrollment.objects.filter(user=user).select_related('track')
    def perform_create(self,serializer):
        user=serializer.validated_data.get('user') if self.request.user.role in ('admin','super_admin') or self.request.user.is_superuser else self.request.user
        if serializer.validated_data.get('is_primary'):Enrollment.objects.filter(user=user,is_primary=True).update(is_primary=False)
        serializer.save(user=user)
    def perform_update(self,serializer):
        if serializer.validated_data.get('is_primary'):Enrollment.objects.filter(user=serializer.instance.user,is_primary=True).exclude(pk=serializer.instance.pk).update(is_primary=False)
        serializer.save()

class TrackViewSet(viewsets.ModelViewSet):
    serializer_class=TrackSerializer
    permission_classes=[IsAuthenticated]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Track.objects.none()
        if self.request.user.role in ('admin','super_admin') or self.request.user.is_superuser: return Track.objects.all()
        return Track.objects.filter(is_active=True)
    def get_permissions(self): return [IsAdminRole()]

class CourseViewSet(AuditMixin,viewsets.ModelViewSet):
    serializer_class=CourseSerializer
    permission_classes=[CanManageContent]
    filterset_fields=('track','status','level')
    search_fields=('slug',)
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Course.objects.none()
        qs=Course.objects.select_related('track','created_by').prefetch_related('modules')
        user=self.request.user
        if user.role in ('admin','super_admin') or user.is_superuser: return qs
        if user.role=='teacher': return qs.filter(Q(created_by=user)|Q(status=Course.Status.PUBLISHED))
        track_ids=user.enrollments.values_list('track_id',flat=True)
        return qs.filter(status=Course.Status.PUBLISHED,track_id__in=track_ids)
    def perform_create(self,serializer):
        if serializer.validated_data.get('status')==Course.Status.PUBLISHED:raise ValidationError({'status':'Kursni avval qoralama yarating, kontent qo‘shing, so‘ng nashr qiling.'})
        obj=serializer.save(created_by=self.request.user)
        if self.request.user.role=='teacher': obj.status=Course.Status.DRAFT;obj.save(update_fields=['status'])
        self.audit(self.request,'course.created',obj);self.save_version(self.request,obj)
    def perform_update(self,serializer):
        if self.request.user.role=='teacher' and serializer.instance.status!=Course.Status.DRAFT:raise PermissionDenied('Nashr qilingan yoki tekshiruvdagi kursni o‘qituvchi o‘zgartira olmaydi; administrator bilan bog‘laning.')
        next_status=serializer.validated_data.get('status',serializer.instance.status)
        if next_status==Course.Status.PUBLISHED and serializer.instance.status!=Course.Status.PUBLISHED:
            has_lessons=Lesson.objects.filter(module__course=serializer.instance,is_published=True).exists()
            has_assessments=Assessment.objects.filter(course=serializer.instance,published=True).exists()
            if not has_lessons and not has_assessments:raise ValidationError({'status':'Kursni nashr qilishdan oldin kamida bitta nashr qilingan dars yoki imtihon qo‘shing.'})
        obj=serializer.save()
        if self.request.user.role=='teacher':
            obj.status=Course.Status.DRAFT;obj.published_at=None;obj.save(update_fields=['status','published_at'])
        if obj.status==Course.Status.PUBLISHED and not obj.published_at:
            obj.published_at=timezone.now();obj.save(update_fields=['published_at'])
        self.audit(self.request,'course.updated',obj);self.save_version(self.request,obj)
    @action(detail=True,methods=['get'],permission_classes=[IsAuthenticated])
    def grades(self,request,pk=None):
        course=self.get_object();user=request.user
        if user.role in ('admin','super_admin') or user.is_superuser:
            learner_ids=Enrollment.objects.filter(track=course.track).values_list('user_id',flat=True)
        elif user.role=='teacher':
            learner_ids=course.track.groups.filter(teacher=user).values_list('students__id',flat=True)
        else:
            if not user.enrollments.filter(track=course.track).exists():raise PermissionDenied('Bu kurs bo‘yicha natijalarni ko‘rishga ruxsatingiz yo‘q.')
            learner_ids=[user.id]
        assessments=list(Assessment.objects.filter(Q(course=course)|Q(completion_lessons__module__course=course)).distinct())
        assessment_ids=[item.id for item in assessments]
        assessment_max=dict(AssessmentQuestion.objects.filter(assessment_id__in=assessment_ids).exclude(question__question_type__in=[Question.Type.ESSAY,Question.Type.SPEAKING]).values('assessment_id').annotate(max_score=Sum('question__points')).values_list('assessment_id','max_score'))
        attempts=Attempt.objects.filter(user_id__in=learner_ids,assessment_id__in=assessment_ids,status__in=[Attempt.Status.SUBMITTED,Attempt.Status.GRADED,Attempt.Status.EXPIRED]).select_related('assessment','user').order_by('user__last_name','user__first_name','assessment__created_at','submitted_at','id')
        learners=User.objects.filter(id__in=learner_ids).order_by('last_name','first_name','username')
        rows={learner.id:{'student_id':learner.id,'student_name':(f'{learner.first_name} {learner.last_name}'.strip() or learner.username),'username':learner.username,'grades':[]} for learner in learners}
        for attempt in attempts:
            student=rows.setdefault(attempt.user_id,{'student_id':attempt.user_id,'student_name':(f'{attempt.user.first_name} {attempt.user.last_name}'.strip() or attempt.user.username),'username':attempt.user.username,'grades':[]})
            max_score=assessment_max.get(attempt.assessment_id,Decimal('0'))
            percentage=(attempt.score/max_score*100).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP) if attempt.score is not None and max_score else None
            student['grades'].append({'attempt_id':attempt.id,'assessment_id':attempt.assessment_id,'assessment_title':attempt.assessment.title,'kind':attempt.assessment.kind,'status':attempt.status,'score':str(attempt.score) if attempt.score is not None else None,'max_score':str(max_score) if max_score else None,'percentage':str(percentage) if percentage is not None else None,'band_score':str(attempt.band_score) if attempt.band_score is not None else None,'cefr_level':attempt.cefr_level or None,'teacher_feedback':'','submitted_at':attempt.submitted_at.isoformat() if attempt.submitted_at else None})
        submissions=Submission.objects.filter(user_id__in=learner_ids,assessment_id__in=assessment_ids,status=Submission.Status.GRADED).select_related('assessment','user').order_by('user__last_name','user__first_name','graded_at','id')
        for submission in submissions:
            rubric=[Decimal(str(value)) for value in submission.rubric_scores.values()]
            if not rubric:continue
            average=sum(rubric)/len(rubric);band=(average*2).quantize(Decimal('1'),rounding=ROUND_HALF_UP)/2
            percentage=(band/Decimal('9')*100).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
            student=rows.setdefault(submission.user_id,{'student_id':submission.user_id,'student_name':(f'{submission.user.first_name} {submission.user.last_name}'.strip() or submission.user.username),'username':submission.user.username,'grades':[]})
            student['grades'].append({'attempt_id':f'submission-{submission.id}','assessment_id':submission.assessment_id,'assessment_title':submission.assessment.title,'kind':submission.kind,'status':submission.status,'score':str(band),'max_score':'9.0','percentage':str(percentage),'band_score':str(band),'cefr_level':None,'teacher_feedback':submission.teacher_feedback,'submitted_at':(submission.graded_at or submission.submitted_at).isoformat()})
        if user.role=='student':
            student=rows.get(user.id,{'student_id':user.id,'student_name':user.get_full_name() or user.username,'username':user.username,'grades':[]})
            rows=[student]
        else:
            rows=sorted(rows.values(),key=lambda item:(item['student_name'].casefold(),item['username'].casefold()))
        scored=[Decimal(item['percentage']) for student in rows for item in student['grades'] if item['percentage'] is not None]
        average=(sum(scored)/len(scored)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP) if scored else None
        return Response({'course':{'id':course.id,'title':course.title,'track_id':course.track_id,'track_title':course.track.title},'learners':rows,'summary':{'learner_count':len(rows),'attempt_count':sum(len(item['grades']) for item in rows),'average_score':str(average) if average is not None else None}})

class ModuleViewSet(viewsets.ModelViewSet):
    serializer_class=ModuleSerializer
    permission_classes=[CanManageContent]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Module.objects.none()
        qs=Module.objects.select_related('course')
        course_id=self.request.query_params.get('course')
        if course_id: qs=qs.filter(course_id=course_id)
        user=self.request.user
        if user.role=='student': qs=qs.filter(course__status=Course.Status.PUBLISHED,course__track__enrollments__user=user)
        elif user.role=='teacher': qs=qs.filter(Q(course__created_by=user)|Q(course__status=Course.Status.PUBLISHED))
        return qs.distinct()
    def perform_create(self,serializer):
        course=serializer.validated_data['course']
        if self.request.user.role=='teacher' and (course.created_by_id!=self.request.user.id or course.status!=Course.Status.DRAFT):raise PermissionDenied('Faqat o‘zingizning qoralama kursingizga modul qo‘sha olasiz.')
        serializer.save()
    def perform_update(self,serializer):
        next_course=serializer.validated_data.get('course',serializer.instance.course)
        if self.request.user.role=='teacher' and (serializer.instance.course.created_by_id!=self.request.user.id or next_course.created_by_id!=self.request.user.id or serializer.instance.course.status!=Course.Status.DRAFT or next_course.status!=Course.Status.DRAFT):raise PermissionDenied('Faqat o‘zingizning qoralama kurs tarkibini tahrirlashingiz mumkin.')
        serializer.save()

class LessonViewSet(AuditMixin,viewsets.ModelViewSet):
    serializer_class=LessonSerializer
    permission_classes=[CanManageContent]
    filterset_fields=('skill','level','kind','module')
    search_fields=('title',)
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Lesson.objects.none()
        qs=Lesson.objects.select_related('module__course','module__course__track').prefetch_related('materials')
        user=self.request.user
        if user.role=='student': qs=qs.filter(is_published=True,module__course__status=Course.Status.PUBLISHED,module__course__track__enrollments__user=user)
        elif user.role=='teacher': qs=qs.filter(Q(module__course__created_by=user)|Q(is_published=True))
        return qs.distinct()
    def perform_create(self,serializer):
        if self.request.user.role=='teacher' and (serializer.validated_data['module'].course.created_by_id!=self.request.user.id or serializer.validated_data['module'].course.status!=Course.Status.DRAFT):raise PermissionDenied('Faqat o‘zingizning qoralama kursingizga qoralama dars qo‘sha olasiz.')
        obj=serializer.save()
        if self.request.user.role=='teacher': obj.is_published=False;obj.save(update_fields=['is_published'])
        self.audit(self.request,'lesson.created',obj);self.save_version(self.request,obj)
    def perform_update(self,serializer):
        current_course=serializer.instance.module.course
        next_module=serializer.validated_data.get('module',serializer.instance.module)
        if self.request.user.role=='teacher' and (current_course.created_by_id!=self.request.user.id or next_module.course.created_by_id!=self.request.user.id or current_course.status!=Course.Status.DRAFT or next_module.course.status!=Course.Status.DRAFT):raise PermissionDenied('Faqat o‘zingizning qoralama kurs tarkibidagi darsni tahrirlashingiz mumkin.')
        obj=serializer.save()
        if self.request.user.role=='teacher' and obj.is_published:obj.is_published=False;obj.save(update_fields=['is_published'])
        self.audit(self.request,'lesson.updated',obj);self.save_version(self.request,obj)
    @action(detail=True,methods=['post'],permission_classes=[IsAuthenticated])
    def progress(self,request,pk=None):
        lesson=self.get_object()
        p,created=LessonProgress.objects.get_or_create(user=request.user,lesson=lesson)
        serializer=LessonProgressSerializer(p,data=request.data,partial=True,context={'request':request})
        serializer.is_valid(raise_exception=True)
        p=serializer.save()
        assessment=lesson.completion_assessment
        passed=assessment is None
        if assessment:
            for attempt in Attempt.objects.filter(user=request.user,assessment=assessment,status__in=[Attempt.Status.SUBMITTED,Attempt.Status.GRADED]):
                percentage=attempt.section_state.get('percentage')
                if percentage is not None and Decimal(str(percentage))>=assessment.passing_score_percentage:
                    passed=True;break
        if p.video_percent>=90 and passed and not p.completed:
            p.completed=True;p.completed_at=timezone.now();p.save(update_fields=['completed','completed_at'])
        if p.completed:
            Recommendation.objects.filter(user=request.user,lesson=lesson,status=Recommendation.Status.OPEN).update(status=Recommendation.Status.CLOSED,closed_at=timezone.now())
        return Response(LessonProgressSerializer(p).data)

class AssessmentViewSet(AuditMixin,viewsets.ModelViewSet):
    serializer_class=AssessmentSerializer
    permission_classes=[CanManageContent]
    filterset_fields=('track','kind','published')
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Assessment.objects.none()
        qs=Assessment.objects.prefetch_related('items__question').order_by('id')
        user=self.request.user
        if user.role=='student': qs=qs.filter(published=True,track__enrollments__user=user)
        elif user.role=='teacher': qs=qs.filter(Q(created_by=user)|Q(published=True))
        return qs.distinct()
    def perform_create(self,serializer):
        obj=serializer.save(created_by=self.request.user)
        if self.request.user.role=='teacher':obj.published=False;obj.save(update_fields=['published'])
        self.audit(self.request,'assessment.created',obj);self.save_version(self.request,obj)
    def perform_update(self,serializer):
        if self.request.user.role=='teacher' and serializer.instance.published:raise PermissionDenied('Nashr qilingan testni o‘qituvchi tahrirlay olmaydi.')
        obj=serializer.save()
        if self.request.user.role=='teacher' and obj.published:obj.published=False;obj.save(update_fields=['published'])
        self.audit(self.request,'assessment.updated',obj);self.save_version(self.request,obj)
    @action(detail=True,methods=['post'],permission_classes=[IsAuthenticated])
    def start(self,request,pk=None):
        assessment=self.get_object()
        with transaction.atomic():
            assessment=Assessment.objects.select_for_update().get(pk=assessment.pk)
            count=Attempt.objects.filter(user=request.user,assessment=assessment).count()
            if count>=assessment.max_attempts: raise ValidationError('Urinishlar limiti tugagan.')
            started_at=timezone.now()
            deadline=started_at+timedelta(minutes=assessment.duration_minutes)
            sections=assessment.sections or []
            first_duration=int((sections[0].get('duration_minutes') or assessment.duration_minutes)) if sections else assessment.duration_minutes
            section_deadline=min(deadline,started_at+timedelta(minutes=first_duration))
            attempt=Attempt.objects.create(user=request.user,assessment=assessment,started_at=started_at,section_state={'current_section':0,'started_at':started_at.isoformat(),'deadline':deadline.isoformat(),'section_deadline':section_deadline.isoformat()})
            items=list(assessment.items.filter(question__is_approved=True).select_related('question'))
            if not items:raise ValidationError('Imtihonda tasdiqlangan savollar topilmadi.')
            if sections:
                section_keys=[str(section.get('key') or section.get('name') or index) for index,section in enumerate(sections)]
                assigned={item.section for item in items}
                if set(section_keys)!=assigned or any(not any(item.section==key for item in items) for key in section_keys):raise ValidationError('Har bir bo‘limda kamida bitta tasdiqlangan savol bo‘lishi va barcha savollar bo‘limga biriktirilishi kerak.')
            if assessment.randomize_questions: random.shuffle(items)
            for index,item in enumerate(items): Answer.objects.create(attempt=attempt,question=item.question,response={})
        questions=[{'section':item.section,'order':position,**QuestionSerializer(item.question,context={'request':request}).data} for position,item in enumerate(items)]
        return Response({'attempt':AttemptSerializer(attempt,context={'request':request}).data,'questions':questions,'sections':sections,'autosave_seconds':10},status=201)

class QuestionViewSet(AuditMixin,viewsets.ModelViewSet):
    serializer_class=QuestionSerializer
    permission_classes=[IsTeacherOrAbove]
    filterset_fields=('skill','question_type','difficulty','is_approved')
    search_fields=('skill',)
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Question.objects.none()
        user=self.request.user
        qs=Question.objects.all()
        if user.role in ('admin','super_admin') or user.is_superuser:return qs
        if user.role=='teacher':
            if self.request.method in ('GET','HEAD','OPTIONS'):return qs.filter(Q(created_by=user)|Q(is_approved=True))
            return qs.filter(created_by=user,is_approved=False)
        return Question.objects.none()
    def perform_create(self,serializer):
        obj=serializer.save(created_by=self.request.user,is_approved=self.request.user.role in ('admin','super_admin') or self.request.user.is_superuser)
        self.audit(self.request,'question.created',obj);self.save_version(self.request,obj)
    def perform_update(self,serializer):
        obj=serializer.save()
        if self.request.user.role=='teacher' and obj.is_approved:obj.is_approved=False;obj.save(update_fields=['is_approved'])
        self.audit(self.request,'question.updated',obj);self.save_version(self.request,obj)
    def perform_destroy(self,instance):
        self.audit(self.request,'question.deleted',instance)
        instance.delete()
    @action(detail=True,methods=['post'],permission_classes=[IsAdminRole])
    def approve(self,request,pk=None):
        question=self.get_object();question.is_approved=True;question.save(update_fields=['is_approved']);self.audit(request,'question.approved',question);self.save_version(request,question);return Response(self.get_serializer(question).data)

class AssessmentQuestionViewSet(viewsets.ModelViewSet):
    serializer_class=AssessmentQuestionWriteSerializer
    permission_classes=[IsTeacherOrAbove]
    filterset_fields=('assessment',)
    def get_serializer_class(self):
        return AssessmentQuestionSerializer if self.action in ('list','retrieve') else AssessmentQuestionWriteSerializer
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return AssessmentQuestion.objects.none()
        user=self.request.user;qs=AssessmentQuestion.objects.select_related('assessment','question')
        if user.role in ('admin','super_admin') or user.is_superuser:return qs
        if user.role=='teacher':
            if self.request.method in ('GET','HEAD','OPTIONS'):return qs.filter(Q(assessment__created_by=user)|Q(assessment__published=True))
            return qs.filter(assessment__created_by=user,assessment__published=False)
        return qs.none()
    def perform_create(self,serializer):
        assessment=serializer.validated_data['assessment']
        if self.request.user.role=='teacher' and (assessment.created_by_id!=self.request.user.id or assessment.published):raise PermissionDenied('Faqat o‘zingiz yaratgan qoralama testni tahrirlashingiz mumkin.')
        serializer.save()
    def perform_update(self,serializer):
        assessment=serializer.instance.assessment
        next_assessment=serializer.validated_data.get('assessment',assessment)
        if self.request.user.role=='teacher' and (assessment.created_by_id!=self.request.user.id or assessment.published or next_assessment.created_by_id!=self.request.user.id or next_assessment.published):raise PermissionDenied('Faqat o‘zingiz yaratgan qoralama testni tahrirlashingiz mumkin.')
        serializer.save()

class AttemptViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=AttemptSerializer
    permission_classes=[IsAuthenticated,IsOwnerOrStaff]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Attempt.objects.none()
        user=self.request.user;qs=Attempt.objects.select_related('assessment','user').prefetch_related('answers__question').order_by('-started_at','-id')
        if user.role in ('admin','super_admin') or user.is_superuser:return qs
        if user.role=='teacher':
            student_ids=user.teaching_groups.values_list('students__id',flat=True)
            return qs.filter(Q(user=user)|Q(user_id__in=student_ids)).distinct()
        return qs.filter(user=user)
    @action(detail=True,methods=['get'])
    def resume(self,request,pk=None):
        attempt=self.get_object()
        if attempt.status!=Attempt.Status.IN_PROGRESS:raise ValidationError('Faqat davom etayotgan urinishni qayta ochish mumkin.')
        sections=attempt.assessment.sections or [];idx=int(attempt.section_state.get('current_section',0))
        if sections and idx>=len(sections):raise ValidationError('Imtihon bo‘limi holati noto‘g‘ri.')
        items=AssessmentQuestion.objects.filter(assessment=attempt.assessment,question__is_approved=True).select_related('question').order_by('order')
        if sections:
            section=sections[idx];section_key=str(section.get('key') or section.get('name') or idx);items=items.filter(section=section_key)
        questions=[{'section':item.section,'order':position,**QuestionSerializer(item.question,context={'request':request}).data} for position,item in enumerate(items)]
        return Response({'attempt':AttemptSerializer(attempt,context={'request':request}).data,'questions':questions,'sections':sections,'autosave_seconds':10})
    @action(detail=True,methods=['post'])
    def save_answer(self,request,pk=None):
        attempt=self.get_object()
        if attempt.status!=Attempt.Status.IN_PROGRESS: raise ValidationError('Topshirilgan urinishni o‘zgartirib bo‘lmaydi.')
        deadline=attempt.section_state.get('section_deadline') or attempt.section_state.get('deadline')
        if deadline and timezone.now()>=datetime.fromisoformat(deadline):
            raise ValidationError('Bo‘lim vaqti tugagan; yangi javob yuborib bo‘lmaydi.')
        serializer=AnswerInputSerializer(data=request.data);serializer.is_valid(raise_exception=True)
        answer=attempt.answers.filter(question_id=serializer.validated_data['question_id']).first()
        if not answer: raise ValidationError('Savol ushbu urinishga tegishli emas.')
        sections=attempt.assessment.sections or []
        if sections:
            idx=int(attempt.section_state.get('current_section',0))
            if idx>=len(sections):raise ValidationError('Imtihon bo‘limlari tugagan.')
            config=sections[idx];item=AssessmentQuestion.objects.filter(assessment=attempt.assessment,question=answer.question).first()
            section_key=str(config.get('key') or config.get('name') or idx)
            if not item or item.section!=section_key:raise ValidationError('Bu savol joriy bo‘limga tegishli emas.')
        answer.response=serializer.validated_data['response'];answer.save(update_fields=['response','updated_at'])
        attempt.autosave_version+=1;attempt.save(update_fields=['autosave_version'])
        return Response({'saved':True,'version':attempt.autosave_version,'saved_at':timezone.now()})
    @action(detail=True,methods=['post'])
    def advance_section(self,request,pk=None):
        attempt=self.get_object();sections=attempt.assessment.sections or []
        if attempt.status!=Attempt.Status.IN_PROGRESS:raise ValidationError('Urinish allaqachon yopilgan.')
        if not sections:raise ValidationError('Bu test bo‘limlarga ajratilmagan.')
        idx=int(attempt.section_state.get('current_section',0));now=timezone.now()
        if idx>=len(sections)-1:raise ValidationError('Oxirgi bo‘limdasiz; imtihonni topshiring.')
        overall=attempt.section_state.get('deadline')
        if overall and now>=datetime.fromisoformat(overall):raise ValidationError('Imtihonning umumiy vaqti tugagan; topshirish amalini bajaring.')
        section_deadline=attempt.section_state.get('section_deadline')
        section_expired=section_deadline and now>=datetime.fromisoformat(section_deadline)
        current=sections[idx]
        current_key=str(current.get('key') or current.get('name') or idx)
        questions=AssessmentQuestion.objects.filter(assessment=attempt.assessment,section=current_key).values_list('question_id',flat=True)
        if not section_expired:
            section_answers=list(attempt.answers.filter(question_id__in=questions).values_list('response',flat=True))
            if len(section_answers)!=len(questions) or any(value in ({},None,'',[]) for value in section_answers):
                raise ValidationError('Bo‘limdagi barcha savollarga javob bering yoki taymer tugashini kuting.')
        next_index=idx+1;next_section=sections[next_index]
        duration=int(next_section.get('duration_minutes') or attempt.assessment.duration_minutes)
        next_deadline=min(datetime.fromisoformat(overall),now+timedelta(minutes=duration)) if overall else now+timedelta(minutes=duration)
        state={**attempt.section_state,'current_section':next_index,'section_deadline':next_deadline.isoformat(),'last_section_advanced_at':now.isoformat()}
        attempt.section_state=state;attempt.save(update_fields=['section_state'])
        next_key=str(next_section.get('key') or next_section.get('name') or next_index)
        next_items=AssessmentQuestion.objects.filter(assessment=attempt.assessment,section=next_key).select_related('question').order_by('order')
        questions=[{'section':item.section,'order':position,**QuestionSerializer(item.question,context={'request':request}).data} for position,item in enumerate(next_items)]
        return Response({'current_section':next_index,'section':next_section,'questions':questions,'section_deadline':next_deadline,'overall_deadline':overall,'back_navigation_allowed':False})
    @action(detail=True,methods=['post'])
    def submit(self,request,pk=None):
        attempt=self.get_object()
        if attempt.status!=Attempt.Status.IN_PROGRESS: raise ValidationError('Urinish allaqachon yopilgan.')
        sections=attempt.assessment.sections or []
        overall=attempt.section_state.get('deadline')
        timed_out=bool(overall and timezone.now()>=datetime.fromisoformat(overall))
        if sections and int(attempt.section_state.get('current_section',0))<len(sections)-1 and not timed_out:
            raise ValidationError('Imtihonni faqat oxirgi bo‘limdan topshirish mumkin.')
        with transaction.atomic():
            answers=list(attempt.answers.select_related('question'))
            score=Decimal('0');max_score=Decimal('0');buckets={}
            for answer in answers:
                q=answer.question
                is_auto=q.question_type not in (Question.Type.ESSAY,Question.Type.SPEAKING)
                if not is_auto: continue
                max_score+=q.points
                expected=q.answer_key.get('value',q.answer_key)
                actual=answer.response.get('value',answer.response) if isinstance(answer.response,dict) else answer.response
                correct=_normalise(actual)==_normalise(expected)
                answer.is_correct=correct;answer.points_awarded=q.points if correct else Decimal('0');answer.save(update_fields=['is_correct','points_awarded','updated_at'])
                score+=answer.points_awarded
                key=(q.skill,q.question_type)
                bucket=buckets.setdefault(key,[0,0])
                bucket[1]+=1;bucket[0]+=int(correct)
            attempt.score=score
            deadline=attempt.section_state.get('deadline')
            attempt.status=Attempt.Status.EXPIRED if deadline and timezone.now()>=datetime.fromisoformat(deadline) else Attempt.Status.SUBMITTED
            attempt.submitted_at=timezone.now()
            percentage=(score/max_score*100) if max_score else Decimal('0')
            attempt.section_state={**attempt.section_state,'percentage':float(percentage)}
            if attempt.assessment.band_cut_scores:
                attempt.band_score=_band_from_thresholds(percentage,attempt.assessment.band_cut_scores)
            if attempt.assessment.cefr_cut_scores:
                attempt.cefr_level=_cefr_from_thresholds(percentage,attempt.assessment.cefr_cut_scores)
            attempt.save(update_fields=['score','status','submitted_at','section_state','band_score','cefr_level'])
            for (skill,qtype),(right,total) in buckets.items():
                accuracy=Decimal(right*100/total)
                profile,_=SkillProfile.objects.get_or_create(user=attempt.user,skill=skill)
                profile.accuracy=accuracy;profile.save(update_fields=['accuracy','updated_at'])
                rule=RecommendationRule.objects.filter(is_active=True).order_by('id').first()
                threshold=rule.accuracy_threshold if rule else Decimal('60')
                repeat_attempts=rule.repeat_attempts if rule else 3
                if accuracy<threshold:
                    lesson=_find_weakness_lesson(skill,qtype)
                    Recommendation.objects.get_or_create(user=attempt.user,skill=skill,question_type=qtype,status=Recommendation.Status.OPEN,defaults={'lesson':lesson,'reason':f'{qtype}: {accuracy:.0f}% natija — belgilangan {threshold:.0f}% chegarasidan past.'})
                recent=list(Attempt.objects.filter(user=attempt.user,assessment__track=attempt.assessment.track,status__in=[Attempt.Status.SUBMITTED,Attempt.Status.GRADED,Attempt.Status.EXPIRED]).order_by('-submitted_at').values_list('id',flat=True)[:repeat_attempts])
                if len(recent)==repeat_attempts and all(Answer.objects.filter(attempt_id=recent_id,question__skill=skill,question__question_type=qtype,is_correct=False).exists() for recent_id in recent):
                    for teacher_id in attempt.user.study_groups.values_list('teacher_id',flat=True).distinct():
                        signal=f'repeated:{attempt.user_id}:{skill}:{qtype}'
                        if not Notification.objects.filter(user_id=teacher_id,channel='teacher_alert',body__signal_key=signal,read_at__isnull=True).exists():
                            Notification.objects.create(user_id=teacher_id,channel='teacher_alert',title={'uz':'Takrorlanuvchi xato','ru':'Повторяющаяся ошибка','en':'Repeated error'},body={'uz':f"{attempt.user.get_full_name() or attempt.user.username}: {qtype} bo‘yicha oxirgi {repeat_attempts} urinishda takroriy xato.",'signal_key':signal,'student_id':attempt.user_id,'skill':skill,'question_type':qtype})
            enrollment=attempt.user.enrollments.filter(track=attempt.assessment.track).first()
            rule=RecommendationRule.objects.filter(is_active=True).order_by('id').first()
            if enrollment and enrollment.target_band is not None and attempt.band_score is not None and rule and enrollment.target_band-attempt.band_score>=rule.band_gap_threshold:
                weakest=SkillProfile.objects.filter(user=attempt.user,accuracy__isnull=False).order_by('accuracy').first()
                weak_skill=weakest.skill if weakest else 'overall'
                lesson=_find_weakness_lesson(weak_skill,'target_band_gap') if weakest else None
                Recommendation.objects.get_or_create(user=attempt.user,skill=weak_skill,question_type='target_band_gap',status=Recommendation.Status.OPEN,defaults={'lesson':lesson,'reason':f"Joriy band {attempt.band_score} maqsad {enrollment.target_band} dan {enrollment.target_band-attempt.band_score} past."})
        return Response(AttemptSerializer(attempt,context={'request':request}).data)

def _band_from_thresholds(percentage, table):
    eligible=[]
    for threshold,band in table.items():
        try:
            if percentage>=Decimal(str(threshold)):eligible.append((Decimal(str(threshold)),Decimal(str(band))))
        except Exception:continue
    return max(eligible,key=lambda item:item[0])[1] if eligible else None

def _cefr_from_thresholds(percentage, table):
    eligible=[]
    for level,threshold in table.items():
        try:
            if percentage>=Decimal(str(threshold)):eligible.append((Decimal(str(threshold)),str(level)))
        except Exception:continue
    return max(eligible,key=lambda item:item[0])[1] if eligible else ''

def _normalise(value):
    if isinstance(value,str):return ' '.join(value.strip().casefold().split())
    if isinstance(value,list):return sorted((_normalise(x) for x in value),key=lambda item:json.dumps(item,ensure_ascii=False,sort_keys=True,default=str))
    if isinstance(value,dict):return {k:_normalise(v) for k,v in sorted(value.items())}
    return value

def _find_weakness_lesson(skill,qtype):
    for lesson in Lesson.objects.filter(is_published=True,skill=skill).select_related('module__course'):
        tags=[str(x).casefold() for x in (lesson.weakness_tags or [])]
        if qtype.casefold() in tags or skill.casefold() in tags:return lesson
    return None

class SubmissionViewSet(viewsets.ModelViewSet):
    serializer_class=SubmissionSerializer
    permission_classes=[IsAuthenticated,IsOwnerOrStaff]
    http_method_names=['get','post','head','options']
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Submission.objects.none()
        user=self.request.user;qs=Submission.objects.select_related('user','teacher','assessment').order_by('-submitted_at','-id')
        if user.role in ('admin','super_admin') or user.is_superuser:return qs
        if user.role=='teacher':
            student_ids=user.teaching_groups.values_list('students__id',flat=True)
            return qs.filter(Q(user=user)|Q(user_id__in=student_ids)).distinct()
        return qs.filter(user=user)
    def perform_create(self,serializer):
        obj=serializer.save()
        AuditLog.objects.create(actor=self.request.user,action='submission.created',object_type='Submission',object_id=str(obj.pk))
        if os.getenv('AI_ENABLED','0')=='1' and os.getenv('AI_SCORING_URL','').strip():
            obj.status=Submission.Status.AI_REVIEW;obj.save(update_fields=['status'])
            from .tasks import evaluate_submission
            evaluate_submission.delay(obj.pk)
    @action(detail=True,methods=['post'],permission_classes=[IsTeacherOrAbove])
    def grade(self,request,pk=None):
        submission=self.get_object()
        if request.user.role=='teacher' and not request.user.teaching_groups.filter(students=submission.user).exists():raise PermissionDenied('Bu o‘quvchi sizning guruhingizga biriktirilmagan.')
        from .serializers import GradeSubmissionSerializer
        serializer=GradeSubmissionSerializer(data=request.data);serializer.is_valid(raise_exception=True)
        submission.rubric_scores=serializer.validated_data['rubric_scores'];submission.teacher_feedback=serializer.validated_data['teacher_feedback'];submission.teacher=request.user;submission.status=Submission.Status.GRADED;submission.graded_at=timezone.now();submission.save()
        if submission.rubric_scores:
            skill='writing' if submission.kind==Submission.Kind.WRITING else 'speaking'
            average=sum(Decimal(str(value)) for value in submission.rubric_scores.values())/len(submission.rubric_scores)
            rounded=(average*2).quantize(Decimal('1'),rounding=ROUND_HALF_UP)/2
            profile,_=SkillProfile.objects.get_or_create(user=submission.user,skill=skill)
            profile.band_score=rounded;profile.save(update_fields=['band_score','updated_at'])
        AuditLog.objects.create(actor=request.user,action='submission.graded',object_type='Submission',object_id=str(submission.pk),metadata={'rubric':submission.rubric_scores})
        return Response(self.get_serializer(submission).data)

class GroupViewSet(viewsets.ModelViewSet):
    serializer_class=StudyGroupSerializer
    permission_classes=[IsTeacherOrAbove]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return StudyGroup.objects.none()
        user=self.request.user
        if user.role in ('admin','super_admin') or user.is_superuser:return StudyGroup.objects.select_related('teacher','track').prefetch_related('students')
        return user.teaching_groups.select_related('teacher','track').prefetch_related('students')
    def perform_create(self,serializer):
        if self.request.user.role=='teacher':serializer.save(teacher=self.request.user)
        else:serializer.save()
    def perform_update(self,serializer):
        if self.request.user.role=='teacher' and serializer.instance.teacher_id!=self.request.user.id:raise PermissionDenied('Faqat o‘zingizning guruhlaringizni tahrirlashingiz mumkin.')
        if self.request.user.role=='teacher':serializer.save(teacher=self.request.user)
        else:serializer.save()

    @action(detail=True,methods=['get'])
    def roster(self,request,pk=None):
        group=self.get_object()
        students=group.students.filter(is_active=True).order_by('last_name','first_name','username')
        return Response({'group_id':group.id,'students':[{'id':student.id,'username':student.username,'full_name':student.get_full_name() or student.username,'preferred_language':student.preferred_language} for student in students]})

class RecommendationViewSet(viewsets.ModelViewSet):
    serializer_class=RecommendationSerializer
    http_method_names=['get','patch','head','options']
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Recommendation.objects.none()
        user=self.request.user
        if user.role in ('admin','super_admin') or user.is_superuser:return Recommendation.objects.select_related('user','lesson')
        if user.role=='teacher':return Recommendation.objects.filter(user__study_groups__teacher=user).select_related('user','lesson').distinct()
        return Recommendation.objects.filter(user=user).select_related('lesson')
    def perform_update(self,serializer):
        obj=serializer.save()
        if obj.status==Recommendation.Status.CLOSED:obj.closed_at=timezone.now();obj.save(update_fields=['closed_at'])

class VocabularyEntryViewSet(viewsets.ModelViewSet):
    serializer_class=VocabularyEntrySerializer
    permission_classes=[IsAuthenticated]
    http_method_names=['get','post','patch','delete','head','options']
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return VocabularyEntry.objects.none()
        return VocabularyEntry.objects.filter(user=self.request.user).order_by('due_at','word','id')
    def perform_create(self,serializer):serializer.save(user=self.request.user)
    @action(detail=True,methods=['post'])
    def review(self,request,pk=None):
        raw=request.data.get('quality')
        if isinstance(raw,float) and not raw.is_integer():raise ValidationError({'quality':'Sifat 0 va 5 oralig‘ida butun son bo‘lishi kerak.'})
        try:quality=int(raw)
        except (TypeError,ValueError):raise ValidationError({'quality':'Sifat 0 dan 5 oralig‘ida butun son bo‘lishi kerak.'})
        if isinstance(raw,bool) or not 0<=quality<=5:raise ValidationError({'quality':'Sifat 0 va 5 oralig‘ida bo‘lishi kerak.'})
        with transaction.atomic():
            entry=VocabularyEntry.objects.select_for_update().get(pk=self.get_object().pk,user=request.user)
            ease=Decimal(str(entry.ease_factor))+(Decimal('0.1')-Decimal(5-quality)*(Decimal('0.08')+Decimal(5-quality)*Decimal('0.02')))
            entry.ease_factor=max(Decimal('1.30'),ease).quantize(Decimal('0.01'))
            if quality<3:
                entry.repetitions=0;entry.interval_days=1
            elif entry.repetitions==0:
                entry.repetitions=1;entry.interval_days=1
            elif entry.repetitions==1:
                entry.repetitions=2;entry.interval_days=6
            else:
                entry.repetitions+=1;entry.interval_days=max(1,round(entry.interval_days*float(entry.ease_factor)))
            now=timezone.now();entry.last_reviewed_at=now;entry.due_at=now+timedelta(days=entry.interval_days)
            entry.save(update_fields=['ease_factor','repetitions','interval_days','last_reviewed_at','due_at'])
        return Response(self.get_serializer(entry).data)

class ContentVersionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=ContentVersionSerializer
    permission_classes=[IsTeacherOrAbove]
    filterset_fields=('content_type','object_id')
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return ContentVersion.objects.none()
        user=self.request.user;qs=ContentVersion.objects.select_related('changed_by')
        if user.role in ('admin','super_admin') or user.is_superuser:return qs
        if user.role=='teacher':
            course_ids=[str(pk) for pk in Course.objects.filter(created_by=user).values_list('id',flat=True)]
            lesson_ids=[str(pk) for pk in Lesson.objects.filter(module__course__created_by=user).values_list('id',flat=True)]
            assessment_ids=[str(pk) for pk in Assessment.objects.filter(created_by=user).values_list('id',flat=True)]
            question_ids=[str(pk) for pk in Question.objects.filter(created_by=user).values_list('id',flat=True)]
            owned=(Q(content_type='Course',object_id__in=course_ids)|Q(content_type='Lesson',object_id__in=lesson_ids)|Q(content_type='Assessment',object_id__in=assessment_ids)|Q(content_type='Question',object_id__in=question_ids))
            return qs.filter(owned)
        return qs.none()

class AttendanceViewSet(viewsets.ModelViewSet):
    serializer_class=AttendanceSerializer
    permission_classes=[IsAuthenticated]
    http_method_names=['get','post','patch','head','options']
    def get_permissions(self):return [IsAuthenticated()] if self.action=='check_in' or self.request.method in ('GET','HEAD','OPTIONS') else [IsTeacherOrAbove()]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Attendance.objects.none()
        user=self.request.user;qs=Attendance.objects.select_related('session','user')
        if user.role in ('admin','super_admin') or user.is_superuser:return qs.order_by('-joined_at','-id')
        if user.role=='teacher':return qs.filter(session__group__teacher=user).order_by('-joined_at','-id')
        return qs.filter(user=user).order_by('-joined_at','-id')
    def perform_create(self,serializer):
        user=self.request.user;session=serializer.validated_data['session']
        if user.role=='student':
            if not session.group.students.filter(pk=user.pk).exists():raise PermissionDenied('Faqat o‘zingiz biriktirilgan guruh darsiga qatnashishingiz mumkin.')
            attendee=user
        elif user.role=='teacher':
            if session.group.teacher_id!=user.id:raise PermissionDenied('Faqat o‘zingizning guruhingiz davomatini kiritishingiz mumkin.')
            attendee=serializer.validated_data['user']
        else:attendee=serializer.validated_data['user']
        if attendee.role!=User.Role.STUDENT or not session.group.students.filter(pk=attendee.pk).exists():raise ValidationError({'user':'Davomat faqat shu guruhga biriktirilgan o‘quvchi uchun kiritiladi.'})
        serializer.save(user=attendee,joined_at=timezone.now())
    @action(detail=False,methods=['post'])
    def check_in(self,request):
        if request.user.role!=User.Role.STUDENT:raise PermissionDenied('Check-in faqat o‘quvchi akkaunti bilan bajariladi.')
        session_id=request.data.get('session')
        try:session=LiveSession.objects.select_related('group').get(pk=session_id)
        except (LiveSession.DoesNotExist,ValueError,TypeError):raise ValidationError({'session':'Jonli dars topilmadi.'})
        if not session.group.students.filter(pk=request.user.pk).exists():raise PermissionDenied('Faqat o‘zingiz biriktirilgan guruh darsiga qatnashishingiz mumkin.')
        now=timezone.now()
        if now>session.ends_at:raise ValidationError('Dars tugaganidan keyin check-in qilib bo‘lmaydi.')
        item,created=Attendance.objects.get_or_create(session=session,user=request.user,defaults={'joined_at':now,'status':'attended'})
        if not created and item.left_at is None:item.joined_at=now;item.status='attended';item.save(update_fields=['joined_at','status'])
        return Response(AttendanceSerializer(item,context={'request':request}).data,status=201 if created else 200)

class LiveSessionViewSet(viewsets.ModelViewSet):
    serializer_class=LiveSessionSerializer
    permission_classes=[IsTeacherOrAbove]
    def get_permissions(self):return [IsAuthenticated()] if self.request.method in ('GET','HEAD','OPTIONS') else [IsTeacherOrAbove()]
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return LiveSession.objects.none()
        user=self.request.user
        if user.role in ('admin','super_admin') or user.is_superuser:return LiveSession.objects.select_related('group','teacher').order_by('starts_at','id')
        if user.role=='teacher':return LiveSession.objects.filter(teacher=user).order_by('starts_at','id')
        return LiveSession.objects.filter(group__students=user).order_by('starts_at','id')
    def perform_create(self,serializer):serializer.save(teacher=self.request.user if self.request.user.role=='teacher' else serializer.validated_data['teacher'])
    def perform_update(self,serializer):
        if self.request.user.role=='teacher' and serializer.instance.teacher_id!=self.request.user.id:raise PermissionDenied('Faqat o‘zingizning jonli darslaringizni tahrirlashingiz mumkin.')
        if self.request.user.role=='teacher':serializer.save(teacher=self.request.user)
        else:serializer.save()

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=NotificationSerializer
    def get_queryset(self):
        if getattr(self,'swagger_fake_view',False):return Notification.objects.none()
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')
    @action(detail=True,methods=['post'])
    def mark_read(self,request,pk=None):
        item=self.get_object();item.read_at=timezone.now();item.save(update_fields=['read_at']);return Response({'read':True})

class DashboardView(APIView):
    @extend_schema(responses={200:OpenApiTypes.OBJECT})
    def get(self,request):
        user=request.user
        if user.role in ('admin','super_admin') or user.is_superuser:
            return Response({'role':user.role,'learners':User.objects.filter(role='student',is_active=True).count(),'active_courses':Course.objects.filter(status='published').count(),'pending_submissions':Submission.objects.filter(status='pending').count(),'at_risk':User.objects.filter(role='student',last_login__lt=timezone.now()-timedelta(days=7)).count()})
        if user.role=='teacher':
            ids=user.teaching_groups.values_list('students__id',flat=True)
            return Response({'role':user.role,'groups':user.teaching_groups.count(),'learners':User.objects.filter(id__in=ids).distinct().count(),'pending_submissions':Submission.objects.filter(user_id__in=ids,status='pending').count(),'upcoming_live':LiveSession.objects.filter(teacher=user,starts_at__gte=timezone.now()).count()})
        return Response({'role':user.role,'enrollments':EnrollmentSerializer(user.enrollments.select_related('track'),many=True).data,'skills':SkillProfileSerializer(user.skill_profiles.all(),many=True).data,'open_recommendations':RecommendationSerializer(user.recommendations.filter(status='open').select_related('lesson'),many=True).data,'recent_attempts':AttemptSerializer(user.attempts.order_by('-started_at')[:5],many=True,context={'request':request}).data,'completed_lessons':user.lesson_progress.filter(completed=True).count(),'total_lessons':Lesson.objects.filter(is_published=True,module__course__track__enrollments__user=user).distinct().count()})

class HealthView(APIView):
    permission_classes=[AllowAny]
    authentication_classes=[]
    @extend_schema(responses={200:OpenApiTypes.OBJECT})
    def get(self,request):return Response({'status':'ok','service':'smart-english-api','time':timezone.now()})
