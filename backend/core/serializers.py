from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema_field

from .models import (Answer, Assessment, AssessmentQuestion, Attempt, Attendance, ContentVersion, Course, DeviceSession,
                     Enrollment, Lesson, LessonProgress, LiveSession, Module, Notification, Question,
                     Recommendation, SkillProfile, StudyGroup, Submission, Track, User, VocabularyEntry)

class InstitutionTokenSerializer(TokenObtainPairSerializer):
    default_error_messages = {'no_active_account': 'Login yoki parol noto‘g‘ri, yoxud akkaunt faol emas.'}
    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user
        request = self.context.get('request')
        label = (request.META.get('HTTP_USER_AGENT', 'Unknown device') if request else 'Unknown device')[:160]
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)
            active = DeviceSession.objects.filter(user=user, revoked_at__isnull=True)
            if active.count() >= 2:
                raise AuthenticationFailed('Bir akkauntda ko‘pi bilan 2 ta faol qurilma sessiyasi bo‘lishi mumkin.')
            session = DeviceSession.objects.create(user=user, label=label)
        refresh = RefreshToken(data['refresh'])
        refresh['sid'] = str(session.sid)
        data['refresh'] = str(refresh)
        data['access'] = str(refresh.access_token)
        data['device_session'] = str(session.sid)
        data['user'] = UserPublicSerializer(user).data
        return data

class InstitutionRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        token = RefreshToken(attrs['refresh'])
        sid = token.get('sid')
        if not sid or not DeviceSession.objects.filter(sid=sid, user_id=token.get('user_id'), revoked_at__isnull=True).exists():
            raise AuthenticationFailed('Qurilma sessiyasi faol emas. Qayta login qiling.')
        return super().validate(attrs)

class UserPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id','username','first_name','last_name','email','phone','role','preferred_language','region','age_group','is_active','date_joined')
        read_only_fields = fields

class UserProfileSerializer(serializers.ModelSerializer):
    """Narrow allowlist for a user's own profile; privilege fields are never writable."""
    class Meta:
        model = User
        fields = ('first_name','last_name','email','phone','preferred_language','region','age_group')

    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({key: 'Bu maydonni profil sozlamalaridan o‘zgartirib bo‘lmaydi.' for key in sorted(unknown)})
        return super().to_internal_value(data)

class ProvisionUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=12, validators=[validate_password])
    class Meta:
        model = User
        fields = ('id','username','password','first_name','last_name','email','phone','role','preferred_language','region','age_group')
        read_only_fields = ('id',)
    def validate_role(self, role):
        actor=self.context['request'].user
        if not actor.is_superuser and actor.role != User.Role.SUPER_ADMIN and role in (User.Role.ADMIN, User.Role.SUPER_ADMIN):
            raise PermissionDenied('Administrator rolini faqat super administrator bera oladi.')
        return role
    def create(self, validated_data):
        actor=self.context['request'].user
        return User.objects.create_user(**validated_data, provisioned_by=actor)
    def update(self, instance, validated_data):
        password=validated_data.pop('password',None)
        with transaction.atomic():
            for key,value in validated_data.items():setattr(instance,key,value)
            if password:instance.set_password(password)
            instance.save()
            if password:
                DeviceSession.objects.filter(user=instance,revoked_at__isnull=True).update(revoked_at=timezone.now())
        return instance

class TrackSerializer(serializers.ModelSerializer):
    class Meta: model=Track; fields='__all__'; read_only_fields=('id','created_at')

class EnrollmentSerializer(serializers.ModelSerializer):
    track_title = serializers.JSONField(source='track.title', read_only=True)
    class Meta: model=Enrollment; fields=('id','user','track','track_title','target_band','target_cefr','exam_date','is_primary','enrolled_at'); read_only_fields=('id','enrolled_at')
    def validate_user(self,user):
        if user.role!=User.Role.STUDENT:raise serializers.ValidationError('Enrollment faqat o‘quvchi akkauntiga beriladi.')
        return user
    def validate_track(self,track):
        if not track.is_active:raise serializers.ValidationError('Faol bo‘lmagan yo‘nalishga yangi enrollment berib bo‘lmaydi.')
        return track
    def get_fields(self):
        fields=super().get_fields()
        request=self.context.get('request')
        if request and getattr(request.user,'is_authenticated',False) and request.user.role not in ('admin','super_admin') and not request.user.is_superuser:fields['user'].read_only=True
        return fields

class CourseSerializer(serializers.ModelSerializer):
    class Meta: model=Course; fields='__all__'; read_only_fields=('id','created_by','published_at','created_at','updated_at')

class ModuleSerializer(serializers.ModelSerializer):
    class Meta: model=Module; fields='__all__'; read_only_fields=('id',)

class LessonProgressSerializer(serializers.ModelSerializer):
    class Meta: model=LessonProgress; fields=('id','lesson','video_percent','last_position_seconds','completed','completed_at','updated_at'); read_only_fields=('id','completed','completed_at','updated_at')
    def validate(self, attrs):
        if attrs.get('video_percent',0)>100: raise serializers.ValidationError('Video foizi 100 dan oshmasligi kerak.')
        return attrs

class LessonSerializer(serializers.ModelSerializer):
    progress = serializers.SerializerMethodField()
    materials = serializers.SerializerMethodField()
    class Meta: model=Lesson; fields=('id','module','title','objective','kind','skill','level','duration_minutes','order','transcript','subtitles','weakness_tags','completion_assessment','is_published','free_preview','progress','materials'); read_only_fields=('id',)
    @extend_schema_field(serializers.JSONField())
    def get_progress(self,obj):
        user=self.context['request'].user
        p=LessonProgress.objects.filter(user=user,lesson=obj).first()
        return LessonProgressSerializer(p).data if p else None
    @extend_schema_field(serializers.JSONField())
    def get_materials(self,obj):
        return [{'id':m.id,'label':m.label,'downloadable':m.downloadable,'file':m.file.url if m.file and m.downloadable else None,'external_url':m.external_url or None} for m in obj.materials.all()]

class QuestionSerializer(serializers.ModelSerializer):
    class Meta: model=Question; fields='__all__'; read_only_fields=('id','created_by','is_approved','created_at')
    def to_representation(self, instance):
        data=super().to_representation(instance)
        user=self.context['request'].user
        if not(user.is_superuser or user.role in ('teacher','admin','super_admin')):
            data.pop('answer_key',None)
            data.pop('explanation',None)
        return data

class AssessmentQuestionSerializer(serializers.ModelSerializer):
    question = QuestionSerializer(read_only=True)
    class Meta: model=AssessmentQuestion; fields=('id','question','order','section')

class AssessmentQuestionWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model=AssessmentQuestion
        fields=('id','assessment','question','order','section')
        read_only_fields=('id',)

class AssessmentSerializer(serializers.ModelSerializer):
    items=AssessmentQuestionSerializer(many=True,read_only=True)
    class Meta: model=Assessment; fields='__all__'; read_only_fields=('id','created_by','created_at')
    def to_representation(self,instance):
        data=super().to_representation(instance)
        user=self.context.get('request').user if self.context.get('request') else None
        if user and user.is_authenticated and user.role=='student':data.pop('items',None)
        return data
    def validate_sections(self,value):
        if not isinstance(value,list):raise serializers.ValidationError('sections maydoni ro‘yxat bo‘lishi kerak.')
        total=0;keys=set()
        for index,section in enumerate(value):
            if not isinstance(section,dict):raise serializers.ValidationError('Har bir bo‘lim obyekt bo‘lishi kerak.')
            key=str(section.get('key') or section.get('name') or index)
            if key in keys:raise serializers.ValidationError('Bo‘lim nomlari takrorlanmasligi kerak.')
            keys.add(key)
            try:minutes=int(section['duration_minutes'])
            except (KeyError,TypeError,ValueError):raise serializers.ValidationError('Har bir bo‘lim uchun duration_minutes kiriting.')
            if minutes<1 or minutes>240:raise serializers.ValidationError('Bo‘lim vaqti 1–240 daqiqa oralig‘ida bo‘lsin.')
            total+=minutes
        if total>240:raise serializers.ValidationError('Bo‘limlar umumiy vaqti 240 daqiqadan oshmasin.')
        return value
    def validate(self,attrs):
        sections=attrs.get('sections',self.instance.sections if self.instance else []) or []
        duration=attrs.get('duration_minutes',self.instance.duration_minutes if self.instance else 30)
        attempts=attrs.get('max_attempts',self.instance.max_attempts if self.instance else 3)
        if not 1<=duration<=240:raise serializers.ValidationError({'duration_minutes':'Imtihon davomiyligi 1–240 daqiqa oralig‘ida bo‘lsin.'})
        if not 1<=attempts<=20:raise serializers.ValidationError({'max_attempts':'Urinish limiti 1–20 oralig‘ida bo‘lsin.'})
        total=sum(int(section.get('duration_minutes',0)) for section in sections)
        if sections and total>duration:raise serializers.ValidationError({'sections':'Bo‘limlar vaqti imtihonning umumiy vaqtiga sig‘ishi kerak.'})
        course=attrs.get('course',self.instance.course if self.instance else None)
        track=attrs.get('track',self.instance.track if self.instance else None)
        if course and track and course.track_id!=track.id:raise serializers.ValidationError({'course':'Imtihon va kurs bir xil yo‘nalishda bo‘lishi kerak.'})
        published=attrs.get('published',self.instance.published if self.instance else False)
        if published:
            if not self.instance:raise serializers.ValidationError({'published':'Avval qoralama yarating, savollar qo‘shing, so‘ng nashr qiling.'})
            if not self.instance.items.filter(question__is_approved=True).exists():raise serializers.ValidationError({'published':'Nashr qilishdan oldin kamida bitta tasdiqlangan savol qo‘shing.'})
        return attrs
    def validate_cefr_cut_scores(self,value):
        levels={'A1','A2','B1','B2','C1','C2'}
        for level,threshold in value.items():
            if level not in levels or not 0<=float(threshold)<=100:raise serializers.ValidationError('CEFR chegaralari A1–C2 va 0–100 oralig‘idagi foiz bo‘lishi kerak.')
        return value
    def validate_band_cut_scores(self,value):
        for threshold,band in value.items():
            if not 0<=float(threshold)<=100 or not 0<=float(band)<=9 or (float(band)*2)%1:raise serializers.ValidationError('IELTS konversiya jadvalida foiz 0–100, band esa 0–9 oralig‘ida 0.5 qadamda bo‘lsin.')
        return value

class AttemptSerializer(serializers.ModelSerializer):
    answers=serializers.SerializerMethodField()
    assessment_title=serializers.JSONField(source='assessment.title',read_only=True)
    class Meta: model=Attempt; fields=('id','assessment','assessment_title','status','started_at','submitted_at','score','band_score','cefr_level','section_state','autosave_version','answers'); read_only_fields=('id','user','status','started_at','submitted_at','score','band_score','cefr_level','autosave_version')
    @extend_schema_field(serializers.JSONField())
    def get_answers(self,obj):
        visible=obj.status in ('submitted','graded','expired')
        sections=dict(AssessmentQuestion.objects.filter(assessment=obj.assessment).values_list('question_id','section'))
        results=[]
        for answer in obj.answers.select_related('question').order_by('id'):
            item={'question_id':answer.question_id,'section':sections.get(answer.question_id,''),'response':answer.response,'is_correct':answer.is_correct if visible else None,'points_awarded':answer.points_awarded if visible else None}
            if visible:item.update({'correct_answer':answer.question.answer_key,'explanation':answer.question.explanation})
            results.append(item)
        return results

class AnswerInputSerializer(serializers.Serializer):
    question_id=serializers.IntegerField()
    response=serializers.JSONField()
    def validate_response(self,value):
        import json
        if len(json.dumps(value,ensure_ascii=False))>10000:raise serializers.ValidationError('Javob 10 KB dan oshmasligi kerak.')
        return value

class SubmissionSerializer(serializers.ModelSerializer):
    user_name=serializers.SerializerMethodField()
    class Meta: model=Submission; fields=('id','user','user_name','assessment','kind','text_response','audio_file','word_count','status','ai_preliminary','rubric_scores','teacher_feedback','teacher','submitted_at','graded_at'); read_only_fields=('id','user','user_name','word_count','status','ai_preliminary','rubric_scores','teacher','submitted_at','graded_at')
    @extend_schema_field(serializers.CharField())
    def get_user_name(self,obj): return obj.user.get_full_name() or obj.user.username
    def validate_text_response(self,value):
        if len(value)>100000:raise serializers.ValidationError('Matn javobi 100 000 belgidan oshmasligi kerak.')
        return value
    def validate(self,attrs):
        kind=attrs.get('kind',self.instance.kind if self.instance else None)
        text=attrs.get('text_response','')
        media=attrs.get('audio_file')
        assessment=attrs.get('assessment',self.instance.assessment if self.instance else None)
        request=self.context.get('request')
        if assessment and request and request.user.role=='student' and (not assessment.published or not request.user.enrollments.filter(track=assessment.track).exists()):raise serializers.ValidationError({'assessment':'Bu imtihonga yuborish uchun enrollment va nashr holati talab qilinadi.'})
        if kind==Submission.Kind.WRITING and not text.strip():raise serializers.ValidationError({'text_response':'Writing javobini kiriting.'})
        if kind==Submission.Kind.SPEAKING and not text.strip() and not media:raise serializers.ValidationError('Speaking uchun audio yoki matn javobi kerak.')
        if media and media.size>100*1024*1024:raise serializers.ValidationError({'audio_file':'Audio hajmi 100 MB dan oshmasligi kerak.'})
        if media:
            extension=media.name.rsplit('.',1)[-1].lower()
            if extension not in {'mp3','m4a','wav','ogg','webm'}:raise serializers.ValidationError({'audio_file':'Ruxsat berilgan formatlar: mp3, m4a, wav, ogg, webm.'})
            header=media.read(12)
            media.seek(0)
            signatures={
                'wav':header.startswith(b'RIFF') and header[8:12]==b'WAVE',
                'ogg':header.startswith(b'OggS'),
                'webm':header.startswith(bytes.fromhex('1a45dfa3')),
                'm4a':len(header)>=8 and header[4:8]==b'ftyp',
                'mp3':header.startswith(b'ID3') or (len(header)>=2 and header[0]==0xff and (header[1]&0xe0)==0xe0),
            }
            if not signatures[extension]:raise serializers.ValidationError({'audio_file':'Fayl kengaytmasi audio tarkibiga mos emas yoki format qo‘llanmaydi.'})
        return attrs
    def create(self,validated_data):
        request=self.context['request']
        validated_data['user']=request.user
        validated_data['word_count']=len(validated_data.get('text_response','').split())
        return super().create(validated_data)

class GradeSubmissionSerializer(serializers.Serializer):
    rubric_scores=serializers.DictField(child=serializers.DecimalField(max_digits=2,decimal_places=1,min_value=0,max_value=9))
    teacher_feedback=serializers.CharField(allow_blank=True,max_length=10000)
    def validate_rubric_scores(self,scores):
        if not scores:raise serializers.ValidationError('Kamida bitta rubric mezoni baholanishi kerak.')
        if any((score*2)%1 for score in scores.values()):raise serializers.ValidationError('IELTS rubric ballari 0.5 qadam bilan belgilanadi.')
        return scores

class SkillProfileSerializer(serializers.ModelSerializer):
    class Meta: model=SkillProfile; fields='__all__'; read_only_fields=('id','user','updated_at')

class RecommendationSerializer(serializers.ModelSerializer):
    lesson_title=serializers.JSONField(source='lesson.title',read_only=True)
    class Meta: model=Recommendation; fields=('id','lesson','lesson_title','reason','skill','question_type','status','created_at','closed_at'); read_only_fields=('id','user','created_at','closed_at')

class VocabularyEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model=VocabularyEntry
        fields=('id','word','meaning','example','part_of_speech','source','interval_days','repetitions','ease_factor','due_at','last_reviewed_at','created_at')
        read_only_fields=('id','interval_days','repetitions','ease_factor','due_at','last_reviewed_at','created_at')
    def validate_word(self,value):
        value=value.strip()
        request=self.context.get('request')
        qs=VocabularyEntry.objects.filter(user=request.user,word__iexact=value) if request and request.user.is_authenticated else VocabularyEntry.objects.none()
        if self.instance:qs=qs.exclude(pk=self.instance.pk)
        if qs.exists():raise serializers.ValidationError('Bu so‘z lug‘at daftaringizda allaqachon bor.')
        return value

class StudyGroupSerializer(serializers.ModelSerializer):
    teacher_name=serializers.CharField(source='teacher.get_full_name',read_only=True)
    student_count=serializers.IntegerField(source='students.count',read_only=True)
    class Meta: model=StudyGroup; fields=('id','name','track','teacher','teacher_name','students','student_count','starts_on','ends_on','is_active','created_at'); read_only_fields=('id','created_at')
    def get_fields(self):
        fields=super().get_fields();request=self.context.get('request')
        if request and getattr(request.user,'is_authenticated',False) and request.user.role=='teacher':fields['teacher'].read_only=True
        return fields
    def validate_teacher(self,value):
        if value.role!=User.Role.TEACHER:raise serializers.ValidationError('Guruh rahbari teacher rolida bo‘lishi kerak.')
        return value
    def validate_students(self,students):
        if any(student.role!=User.Role.STUDENT for student in students):raise serializers.ValidationError('Guruhga faqat o‘quvchi akkauntlari qo‘shiladi.')
        return students
    def validate(self,attrs):
        track=attrs.get('track',self.instance.track if self.instance else None)
        students=attrs.get('students')
        if students is not None and track and any(not student.enrollments.filter(track=track).exists() for student in students):raise serializers.ValidationError({'students':'O‘quvchilar tanlangan yo‘nalishga enrollment qilingan bo‘lishi kerak.'})
        return attrs

class AttendanceSerializer(serializers.ModelSerializer):
    student_name=serializers.CharField(source='user.get_full_name',read_only=True)
    class Meta: model=Attendance; fields=('id','session','user','student_name','joined_at','left_at','status'); read_only_fields=('id','joined_at','left_at')
    def get_fields(self):
        fields=super().get_fields();request=self.context.get('request')
        if self.instance and request and request.user.role not in ('admin','super_admin') and not request.user.is_superuser:
            fields['session'].read_only=True;fields['user'].read_only=True
        return fields
    def validate_status(self,value):
        if value not in {'registered','attended','late','absent','excused'}:raise serializers.ValidationError('Davomat holati noto‘g‘ri.')
        return value

class LiveSessionSerializer(serializers.ModelSerializer):
    class Meta: model=LiveSession; fields='__all__'; read_only_fields=('id','created_at')
    def get_fields(self):
        fields=super().get_fields();request=self.context.get('request')
        if request and getattr(request.user,'is_authenticated',False) and request.user.role=='teacher':fields['teacher'].read_only=True
        return fields
    def validate(self,attrs):
        group=attrs.get('group',self.instance.group if self.instance else None)
        request=self.context.get('request')
        if request and request.user.role=='teacher' and group and group.teacher_id!=request.user.id:raise serializers.ValidationError({'group':'Faqat o‘zingizning guruhingiz uchun dars ochishingiz mumkin.'})
        teacher=request.user if request and request.user.role=='teacher' else attrs.get('teacher',self.instance.teacher if self.instance else None)
        if teacher and teacher.role!=User.Role.TEACHER:raise serializers.ValidationError({'teacher':'Jonli dars o‘qituvchisi teacher rolida bo‘lishi kerak.'})
        return attrs

class NotificationSerializer(serializers.ModelSerializer):
    class Meta: model=Notification; fields='__all__'; read_only_fields=('id','user','created_at')

class ContentVersionSerializer(serializers.ModelSerializer):
    class Meta: model=ContentVersion; fields=('id','content_type','object_id','version','snapshot','changed_by','created_at')
