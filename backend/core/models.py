import uuid
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'student', 'O‘quvchi'
        TEACHER = 'teacher', 'O‘qituvchi'
        ADMIN = 'admin', 'Administrator'
        SUPER_ADMIN = 'super_admin', 'Super administrator'
    class Language(models.TextChoices):
        UZ = 'uz', 'O‘zbekcha'
        RU = 'ru', 'Русский'
        EN = 'en', 'English'
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT, db_index=True)
    phone = models.CharField(max_length=24, blank=True)
    preferred_language = models.CharField(max_length=5, choices=Language.choices, default=Language.UZ)
    region = models.CharField(max_length=80, blank=True)
    age_group = models.CharField(max_length=24, blank=True)
    provisioned_by = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='provisioned_users')
    created_at = models.DateTimeField(auto_now_add=True)

class DeviceSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='device_sessions')
    sid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    label = models.CharField(max_length=160, blank=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ['-last_seen_at']
    @property
    def active(self): return self.revoked_at is None

class Track(models.Model):
    class Kind(models.TextChoices):
        IELTS_ACADEMIC = 'ielts_academic', 'IELTS Academic'
        IELTS_GENERAL = 'ielts_general', 'IELTS General Training'
        CEFR = 'cefr', 'CEFR / Multilevel'
        ICAO = 'icao', 'Aviation English / ICAO'
    slug = models.SlugField(max_length=64, unique=True)
    kind = models.CharField(max_length=24, choices=Kind.choices, unique=True)
    title = models.JSONField(default=dict)
    description = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.slug

class StudyGroup(models.Model):
    name = models.CharField(max_length=120, unique=True)
    track = models.ForeignKey(Track, on_delete=models.PROTECT, related_name='groups')
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='teaching_groups', limit_choices_to={'role': User.Role.TEACHER})
    students = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='study_groups', blank=True, limit_choices_to={'role': User.Role.STUDENT})
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name

class Enrollment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='enrollments')
    track = models.ForeignKey(Track, on_delete=models.PROTECT, related_name='enrollments')
    target_band = models.DecimalField(max_digits=2, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(9)])
    target_cefr = models.CharField(max_length=2, blank=True)
    exam_date = models.DateField(null=True, blank=True)
    is_primary = models.BooleanField(default=False)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'track'], name='unique_user_track_enrollment')]

class Course(models.Model):
    class Status(models.TextChoices): DRAFT='draft','Qoralama'; REVIEW='review','Tekshiruvda'; PUBLISHED='published','Nashr qilingan'; ARCHIVED='archived','Arxivlangan'
    track = models.ForeignKey(Track, on_delete=models.PROTECT, related_name='courses')
    slug = models.SlugField(max_length=180, unique=True)
    title = models.JSONField(default=dict)
    description = models.JSONField(default=dict, blank=True)
    level = models.CharField(max_length=8, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='created_courses')
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: ordering=['slug']

class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='modules')
    title = models.JSONField(default=dict)
    skill = models.CharField(max_length=16, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering=['order']; constraints=[models.UniqueConstraint(fields=['course','order'],name='unique_module_order')]

class Lesson(models.Model):
    class Kind(models.TextChoices): VIDEO='video','Video'; TEXT='text','Matn'; PDF='pdf','Fayl'; AUDIO='audio','Audio'; EXERCISE='exercise','Mashq'; LIVE_RECORDING='live_recording','Live yozuvi'
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name='lessons')
    title = models.JSONField(default=dict)
    objective = models.JSONField(default=dict, blank=True)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.TEXT)
    skill = models.CharField(max_length=16, blank=True, db_index=True)
    level = models.CharField(max_length=8, blank=True)
    duration_minutes = models.PositiveSmallIntegerField(default=10)
    order = models.PositiveSmallIntegerField(default=0)
    transcript = models.JSONField(default=dict, blank=True)
    subtitles = models.JSONField(default=dict, blank=True)
    weakness_tags = models.JSONField(default=list, blank=True)
    completion_assessment = models.ForeignKey('Assessment', null=True, blank=True, on_delete=models.SET_NULL, related_name='completion_lessons')
    is_published = models.BooleanField(default=False, db_index=True)
    free_preview = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['module__order','order']; constraints=[models.UniqueConstraint(fields=['module','order'],name='unique_lesson_order')]

class LessonMaterial(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='materials')
    label = models.CharField(max_length=180)
    file = models.FileField(upload_to='lesson-materials/%Y/%m/', blank=True)
    external_url = models.URLField(blank=True)
    downloadable = models.BooleanField(default=False)
    order = models.PositiveSmallIntegerField(default=0)

class LessonProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='lesson_progress')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='learner_progress')
    video_percent = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])
    last_position_seconds = models.PositiveIntegerField(default=0)
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['user','lesson'],name='unique_user_lesson_progress')]

class Assessment(models.Model):
    class Kind(models.TextChoices): DIAGNOSTIC='diagnostic','Diagnostika'; PRACTICE='practice','Mashq'; MOCK='mock','Mock'; MINI='mini','Mini test'
    track = models.ForeignKey(Track, on_delete=models.PROTECT, related_name='assessments')
    course = models.ForeignKey('Course', null=True, blank=True, on_delete=models.SET_NULL, related_name='assessments')
    title = models.JSONField(default=dict)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.PRACTICE, db_index=True)
    duration_minutes = models.PositiveSmallIntegerField(default=30)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    passing_score_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=60, validators=[MinValueValidator(0),MaxValueValidator(100)])
    randomize_questions = models.BooleanField(default=True)
    sections = models.JSONField(default=list, blank=True)
    cefr_cut_scores = models.JSONField(default=dict, blank=True)
    band_cut_scores = models.JSONField(default=dict, blank=True)
    published = models.BooleanField(default=False, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

class Question(models.Model):
    class Type(models.TextChoices): SINGLE='single','Bir javob'; MULTI='multi','Ko‘p javob'; GAP='gap','Bo‘sh joy'; TFG='true_false_ng','True/False/Not Given'; YNNG='yes_no_ng','Yes/No/Not Given'; MATCH='matching','Moslashtirish'; SHORT='short','Qisqa javob'; ESSAY='essay','Esse'; SPEAKING='speaking','Speaking'; ORDER='ordering','So‘z tartibi'
    skill = models.CharField(max_length=16, db_index=True)
    question_type = models.CharField(max_length=20, choices=Type.choices, db_index=True)
    difficulty = models.CharField(max_length=8, blank=True)
    prompt = models.JSONField(default=dict)
    passage = models.JSONField(default=dict, blank=True)
    options = models.JSONField(default=list, blank=True)
    answer_key = models.JSONField(default=dict, blank=True)
    explanation = models.JSONField(default=dict, blank=True)
    topic_tags = models.JSONField(default=list, blank=True)
    weakness_tags = models.JSONField(default=list, blank=True)
    points = models.DecimalField(max_digits=5, decimal_places=2, default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

class AssessmentQuestion(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='items')
    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name='assessment_items')
    order = models.PositiveSmallIntegerField(default=0)
    section = models.CharField(max_length=32, blank=True)
    class Meta: ordering=['section','order']; constraints=[models.UniqueConstraint(fields=['assessment','question'],name='unique_assessment_question')]

class Attempt(models.Model):
    class Status(models.TextChoices): IN_PROGRESS='in_progress','Jarayonda'; SUBMITTED='submitted','Topshirilgan'; GRADED='graded','Baholangan'; EXPIRED='expired','Muddati tugagan'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='attempts')
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name='attempts')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)
    started_at = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    band_score = models.DecimalField(max_digits=2, decimal_places=1, null=True, blank=True)
    cefr_level = models.CharField(max_length=2, blank=True)
    section_state = models.JSONField(default=dict, blank=True)
    autosave_version = models.PositiveIntegerField(default=0)
    flagged_events = models.JSONField(default=list, blank=True)

class Answer(models.Model):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name='answers')
    response = models.JSONField(default=dict, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)
    points_awarded = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['attempt','question'],name='unique_attempt_answer')]

class Submission(models.Model):
    class Kind(models.TextChoices): WRITING='writing','Writing'; SPEAKING='speaking','Speaking'
    class Status(models.TextChoices): PENDING='pending','Kutilmoqda'; AI_REVIEW='ai_review','AI tahlilida'; GRADED='graded','Baholangan'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='submissions')
    assessment = models.ForeignKey(Assessment, null=True, blank=True, on_delete=models.SET_NULL, related_name='submissions')
    kind = models.CharField(max_length=12, choices=Kind.choices)
    text_response = models.TextField(blank=True)
    audio_file = models.FileField(upload_to='submissions/audio/%Y/%m/', blank=True)
    word_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    ai_preliminary = models.JSONField(default=dict, blank=True)
    rubric_scores = models.JSONField(default=dict, blank=True)
    teacher_feedback = models.TextField(blank=True)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='graded_submissions')
    submitted_at = models.DateTimeField(auto_now_add=True)
    graded_at = models.DateTimeField(null=True, blank=True)

class SkillProfile(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='skill_profiles')
    skill = models.CharField(max_length=16)
    band_score = models.DecimalField(max_digits=2, decimal_places=1, null=True, blank=True)
    cefr_level = models.CharField(max_length=2, blank=True)
    accuracy = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['user','skill'],name='unique_user_skill_profile')]

class Recommendation(models.Model):
    class Status(models.TextChoices): OPEN='open','Yangi'; IN_PROGRESS='in_progress','Jarayonda'; CLOSED='closed','Yopilgan'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recommendations')
    lesson = models.ForeignKey(Lesson, on_delete=models.SET_NULL, null=True, blank=True)
    reason = models.CharField(max_length=240)
    skill = models.CharField(max_length=16, blank=True)
    question_type = models.CharField(max_length=24, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

class VocabularyEntry(models.Model):
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='vocabulary_entries')
    word=models.CharField(max_length=120)
    meaning=models.JSONField(default=dict,blank=True)
    example=models.JSONField(default=dict,blank=True)
    part_of_speech=models.CharField(max_length=32,blank=True)
    source=models.CharField(max_length=120,blank=True)
    interval_days=models.PositiveSmallIntegerField(default=0)
    repetitions=models.PositiveSmallIntegerField(default=0)
    ease_factor=models.DecimalField(max_digits=4,decimal_places=2,default=2.50)
    due_at=models.DateTimeField(default=timezone.now,db_index=True)
    last_reviewed_at=models.DateTimeField(null=True,blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=['due_at','word','id']
        constraints=[models.UniqueConstraint(fields=['user','word'],name='unique_user_vocabulary_word')]

class RecommendationRule(models.Model):
    name = models.CharField(max_length=120, unique=True)
    accuracy_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=60, validators=[MinValueValidator(0),MaxValueValidator(100)])
    band_gap_threshold = models.DecimalField(max_digits=2, decimal_places=1, default=1.0, validators=[MinValueValidator(0),MaxValueValidator(9)])
    repeat_attempts = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1),MaxValueValidator(10)])
    is_active = models.BooleanField(default=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

class LiveSession(models.Model):
    title = models.CharField(max_length=180)
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name='live_sessions')
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='live_sessions')
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    meeting_url = models.URLField(blank=True)
    recording = models.FileField(upload_to='live-recordings/%Y/%m/', blank=True)
    state = models.CharField(max_length=16, default='scheduled')
    created_at = models.DateTimeField(auto_now_add=True)

class Attendance(models.Model):
    session = models.ForeignKey(LiveSession, on_delete=models.CASCADE, related_name='attendance')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, default='registered')
    class Meta: constraints=[models.UniqueConstraint(fields=['session','user'],name='unique_session_attendee')]

class PaymentPlan(models.Model):
    name = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='UZS')
    duration_days = models.PositiveSmallIntegerField(default=30)
    is_active = models.BooleanField(default=True)

class Payment(models.Model):
    class Status(models.TextChoices): PENDING='pending','Kutilmoqda'; PAID='paid','To‘langan'; FAILED='failed','Muvaffaqiyatsiz'; REFUNDED='refunded','Qaytarilgan'
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='payments')
    plan = models.ForeignKey(PaymentPlan, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='UZS')
    provider = models.CharField(max_length=24, blank=True)
    provider_reference = models.CharField(max_length=128, blank=True, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='audit_events')
    action = models.CharField(max_length=80, db_index=True)
    object_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    class Meta: ordering=['-created_at']

class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.JSONField(default=dict)
    body = models.JSONField(default=dict, blank=True)
    channel = models.CharField(max_length=12, default='in_app')
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Translation(models.Model):
    key = models.CharField(max_length=180, unique=True)
    uz = models.TextField(blank=True)
    ru = models.TextField(blank=True)
    en = models.TextField(blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

class ContentVersion(models.Model):
    content_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=64)
    version = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['content_type','object_id','version'],name='unique_content_version')]
