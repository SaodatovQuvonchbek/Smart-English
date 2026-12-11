from django.urls import reverse
from rest_framework.test import APITestCase
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status

from .models import (Assessment, AssessmentQuestion, Attempt, Course, DeviceSession,
                    Enrollment, LiveSession, Module, Question, Recommendation, StudyGroup, Submission, Track, User)

class AuthAndRoleTests(APITestCase):
    def setUp(self):
        self.student=User.objects.create_user(username='student.one',password='Correct-Horse-Battery-01',role=User.Role.STUDENT)
        self.admin=User.objects.create_user(username='academy.admin',password='Correct-Horse-Battery-02',role=User.Role.ADMIN)
        self.super_admin=User.objects.create_user(username='root.admin',password='Correct-Horse-Battery-03',role=User.Role.SUPER_ADMIN)

    def login(self,username,password):
        return self.client.post('/api/auth/token/',{'username':username,'password':password},format='json')

    def test_only_two_device_sessions_are_allowed_and_logout_revokes(self):
        first=self.login('student.one','Correct-Horse-Battery-01')
        second=self.login('student.one','Correct-Horse-Battery-01')
        third=self.login('student.one','Correct-Horse-Battery-01')
        self.assertEqual(first.status_code,status.HTTP_200_OK)
        self.assertEqual(second.status_code,status.HTTP_200_OK)
        self.assertEqual(third.status_code,status.HTTP_401_UNAUTHORIZED)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+first.data['access'])
        me=self.client.get('/api/me/')
        self.assertEqual(me.status_code,status.HTTP_200_OK)
        logout=self.client.post('/api/auth/logout/',{'refresh':first.data['refresh']},format='json')
        self.assertEqual(logout.status_code,status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/me/').status_code,status.HTTP_401_UNAUTHORIZED)

    def test_refresh_rotation_keeps_the_device_session_bound(self):
        login=self.login('student.one','Correct-Horse-Battery-01')
        refreshed=self.client.post('/api/auth/refresh/',{'refresh':login.data['refresh']},format='json')
        self.assertEqual(refreshed.status_code,status.HTTP_200_OK)
        self.assertIn('refresh',refreshed.data)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+refreshed.data['access'])
        self.assertEqual(self.client.get('/api/me/').status_code,status.HTTP_200_OK)
        old_refresh=self.client.post('/api/auth/refresh/',{'refresh':login.data['refresh']},format='json')
        self.assertEqual(old_refresh.status_code,status.HTTP_401_UNAUTHORIZED)

    def test_admin_assigns_track_enrollment_to_provisioned_learner(self):
        track=Track.objects.create(slug='staff-assigned-track',kind=Track.Kind.IELTS_GENERAL,title={'uz':'IELTS General'})
        self.client.force_authenticate(self.admin)
        response=self.client.post('/api/enrollments/',{'user':self.student.id,'track':track.id,'is_primary':True,'target_band':'6.5'},format='json')
        self.assertEqual(response.status_code,status.HTTP_201_CREATED)
        self.assertEqual(response.data['user'],self.student.id)
        self.assertEqual(response.data['track'],track.id)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get('/api/courses/').status_code,status.HTTP_200_OK)

    def test_user_creation_is_admin_provisioned_and_role_protected(self):
        self.client.force_authenticate(self.student)
        blocked=self.client.post('/api/users/',{'username':'self.signup','password':'Long-Enough-Pass-123','role':'student'},format='json')
        self.assertEqual(blocked.status_code,status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.admin)
        created=self.client.post('/api/users/',{'username':'invited.user','password':'Long-Enough-Pass-123','role':'student','first_name':'Invited'},format='json')
        self.assertEqual(created.status_code,status.HTTP_201_CREATED)
        denied_role=self.client.post('/api/users/',{'username':'bad.admin','password':'Long-Enough-Pass-123','role':'super_admin'},format='json')
        self.assertEqual(denied_role.status_code,status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.super_admin)
        allowed_role=self.client.post('/api/users/',{'username':'new.admin','password':'Long-Enough-Pass-123','role':'admin'},format='json')
        self.assertEqual(allowed_role.status_code,status.HTTP_201_CREATED)

    def test_self_profile_rejects_privilege_fields_and_validates_language(self):
        self.client.force_authenticate(self.student)
        forbidden=self.client.patch('/api/me/',{'first_name':'Learner','role':'admin','is_staff':True},format='json')
        self.assertEqual(forbidden.status_code,status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.student.role,User.Role.STUDENT)
        invalid_language=self.client.patch('/api/me/',{'preferred_language':'xx'},format='json')
        self.assertEqual(invalid_language.status_code,status.HTTP_400_BAD_REQUEST)
        updated=self.client.patch('/api/me/',{'first_name':'Dilnoza','preferred_language':'ru'},format='json')
        self.assertEqual(updated.status_code,status.HTTP_200_OK)
        self.assertEqual(updated.data['first_name'],'Dilnoza')
        self.assertEqual(updated.data['preferred_language'],'ru')
        self.assertEqual(updated.data['role'],User.Role.STUDENT)

    def test_admin_password_reset_revokes_target_device_sessions(self):
        login=self.login('student.one','Correct-Horse-Battery-01')
        self.assertEqual(login.status_code,status.HTTP_200_OK)
        session=DeviceSession.objects.get(user=self.student,revoked_at__isnull=True)
        self.client.force_authenticate(self.admin)
        changed=self.client.patch(f'/api/users/{self.student.id}/',{'password':'New-Strong-Password-01'},format='json')
        self.assertEqual(changed.status_code,status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertIsNotNone(session.revoked_at)
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+login.data['access'])
        self.assertEqual(self.client.get('/api/me/').status_code,status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.login('student.one','New-Strong-Password-01').status_code,status.HTTP_200_OK)

    def test_group_roster_is_scoped_to_the_assigned_teacher(self):
        from .models import StudyGroup, Track
        track=Track.objects.create(slug='group-roster-track',kind=Track.Kind.CEFR,title={'uz':'CEFR'})
        teacher=User.objects.create_user(username='roster.teacher',password='Roster-Teacher-Pass-01',role=User.Role.TEACHER)
        other_teacher=User.objects.create_user(username='other.teacher',password='Other-Teacher-Pass-01',role=User.Role.TEACHER)
        group=StudyGroup.objects.create(name='My group',track=track,teacher=teacher)
        group.students.add(self.student)
        self.client.force_authenticate(teacher)
        roster=self.client.get(f'/api/groups/{group.id}/roster/')
        self.assertEqual(roster.status_code,status.HTTP_200_OK)
        self.assertEqual(roster.data['students'][0]['id'],self.student.id)
        self.assertNotIn('email',roster.data['students'][0])
        unrelated=StudyGroup.objects.create(name='Other group',track=track,teacher=other_teacher)
        self.assertEqual(self.client.get(f'/api/groups/{unrelated.id}/roster/').status_code,status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(f'/api/groups/{group.id}/roster/').status_code,status.HTTP_403_FORBIDDEN)

class AssessmentWorkflowTests(APITestCase):
    def setUp(self):
        self.student=User.objects.create_user(username='learner',password='Learner-Password-01',role=User.Role.STUDENT)
        self.track=Track.objects.create(slug='ielts-academic',kind=Track.Kind.IELTS_ACADEMIC,title={'uz':'IELTS Academic','en':'IELTS Academic'})
        Enrollment.objects.create(user=self.student,track=self.track,is_primary=True)
        self.assessment=Assessment.objects.create(track=self.track,title={'uz':'Diagnostika'},kind=Assessment.Kind.PRACTICE,published=True,band_cut_scores={'0':'1.0','50':'5.0','80':'7.0'},max_attempts=2)
        self.q1=Question.objects.create(skill='reading',question_type=Question.Type.SINGLE,prompt={'en':'Choose'},options=[{'id':'A','label':'Alpha'},{'id':'B','label':'Beta'}],answer_key={'value':'B'},weakness_tags=['matching'],is_approved=True)
        self.q2=Question.objects.create(skill='reading',question_type=Question.Type.TFG,prompt={'en':'True or false'},answer_key={'value':'TRUE'},weakness_tags=['true_false_ng'],is_approved=True)
        AssessmentQuestion.objects.create(assessment=self.assessment,question=self.q1,order=1)
        AssessmentQuestion.objects.create(assessment=self.assessment,question=self.q2,order=2)
        self.client.force_authenticate(self.student)

    def test_question_answer_key_is_not_returned_and_attempt_autosaves_scores(self):
        catalog=self.client.get('/api/assessments/')
        self.assertEqual(catalog.status_code,status.HTTP_200_OK)
        self.assertNotIn('items',catalog.data['results'][0])
        started=self.client.post(f'/api/assessments/{self.assessment.id}/start/',{},format='json')
        self.assertEqual(started.status_code,status.HTTP_201_CREATED)
        self.assertEqual(len(started.data['questions']),2)
        for question in started.data['questions']:
            self.assertNotIn('answer_key',question)
        attempt_id=started.data['attempt']['id']
        saved=self.client.post(f'/api/attempts/{attempt_id}/save_answer/',{'question_id':self.q1.id,'response':{'value':'B'}},format='json')
        self.assertEqual(saved.status_code,status.HTTP_200_OK)
        self.client.post(f'/api/attempts/{attempt_id}/save_answer/',{'question_id':self.q2.id,'response':{'value':'FALSE'}},format='json')
        result=self.client.post(f'/api/attempts/{attempt_id}/submit/',{},format='json')
        self.assertEqual(result.status_code,status.HTTP_200_OK)
        self.assertEqual(result.data['score'],'1.00')
        self.assertEqual(result.data['status'],'submitted')
        answer_result=next(item for item in result.data['answers'] if item['question_id']==self.q1.id)
        self.assertEqual(answer_result['correct_answer'],{'value':'B'})
        self.assertEqual(answer_result['is_correct'],True)
        self.assertTrue(Recommendation.objects.filter(user=self.student,skill='reading',status='open').exists())
        self.assertEqual(self.client.post(f'/api/attempts/{attempt_id}/submit/',{},format='json').status_code,status.HTTP_400_BAD_REQUEST)

    def test_student_only_sees_published_enrolled_courses(self):
        published=Course.objects.create(track=self.track,slug='published',title={'en':'Published'},status=Course.Status.PUBLISHED)
        Course.objects.create(track=self.track,slug='draft',title={'en':'Draft'},status=Course.Status.DRAFT)
        response=self.client.get('/api/courses/')
        self.assertEqual(response.status_code,status.HTTP_200_OK)
        ids=[item['id'] for item in response.data['results']]
        self.assertEqual(ids,[published.id])

    def test_student_cannot_create_enrollment_or_edit_published_question(self):
        enrollment=self.client.post('/api/enrollments/',{'track':self.track.id,'is_primary':True},format='json')
        self.assertEqual(enrollment.status_code,status.HTTP_403_FORBIDDEN)
        teacher=User.objects.create_user(username='teacher.one',password='Teacher-Password-01',role=User.Role.TEACHER)
        self.client.force_authenticate(teacher)
        blocked=self.client.patch(f'/api/question-bank/{self.q1.id}/',{'prompt':{'en':'Tampered'}},format='json')
        self.assertEqual(blocked.status_code,status.HTTP_404_NOT_FOUND)

    def test_admin_must_add_approved_question_before_publishing_course_assessment(self):
        admin=User.objects.create_user(username='test.admin',password='Admin-Password-Test-01',role=User.Role.ADMIN)
        course=Course.objects.create(track=self.track,slug='publishing-course',title={'uz':'Nashr kursi'})
        assessment=Assessment.objects.create(track=self.track,course=course,title={'uz':'1-modul testi'},published=False)
        self.client.force_authenticate(admin)
        empty_course=self.client.patch(f'/api/courses/{course.id}/',{'status':'published'},format='json')
        self.assertEqual(empty_course.status_code,status.HTTP_400_BAD_REQUEST)
        blocked=self.client.patch(f'/api/assessments/{assessment.id}/',{'published':True},format='json')
        self.assertEqual(blocked.status_code,status.HTTP_400_BAD_REQUEST)
        AssessmentQuestion.objects.create(assessment=assessment,question=self.q1,order=1)
        allowed=self.client.patch(f'/api/assessments/{assessment.id}/',{'published':True},format='json')
        self.assertEqual(allowed.status_code,status.HTTP_200_OK)
        self.assertTrue(allowed.data['published'])
        course_published=self.client.patch(f'/api/courses/{course.id}/',{'status':'published'},format='json')
        self.assertEqual(course_published.status_code,status.HTTP_200_OK)
        another_track=Track.objects.create(slug='cefr-b2',kind=Track.Kind.CEFR,title={'uz':'Multilevel'})
        other_course=Course.objects.create(track=another_track,slug='other-track-course',title={'uz':'Boshqa yo‘nalish'})
        mismatch=self.client.patch(f'/api/assessments/{assessment.id}/',{'course':other_course.id},format='json')
        self.assertEqual(mismatch.status_code,status.HTTP_400_BAD_REQUEST)

    def test_course_grades_are_scoped_and_percentage_is_normalized(self):
        course=Course.objects.create(track=self.track,slug='scorebook-course',title={'uz':'IELTS kursi'},status=Course.Status.PUBLISHED)
        self.assessment.course=course;self.assessment.save(update_fields=['course'])
        Attempt.objects.create(user=self.student,assessment=self.assessment,status=Attempt.Status.SUBMITTED,score=Decimal('1'),band_score=Decimal('5.0'),submitted_at=timezone.now())
        Submission.objects.create(user=self.student,assessment=self.assessment,kind=Submission.Kind.WRITING,status=Submission.Status.GRADED,rubric_scores={'task_response':'6.0','coherence_and_cohesion':'6.5'},teacher_feedback='Aniq misollar bilan boyiting.',graded_at=timezone.now())
        other=User.objects.create_user(username='other.learner',password='Other-Learner-Password-01',role=User.Role.STUDENT)
        Enrollment.objects.create(user=other,track=self.track)
        Attempt.objects.create(user=other,assessment=self.assessment,status=Attempt.Status.SUBMITTED,score=Decimal('2'),band_score=Decimal('7.0'),submitted_at=timezone.now())
        response=self.client.get(f'/api/courses/{course.id}/grades/')
        self.assertEqual(response.status_code,status.HTTP_200_OK)
        self.assertEqual(response.data['summary']['learner_count'],1)
        self.assertEqual(response.data['learners'][0]['student_id'],self.student.id)
        self.assertEqual(response.data['learners'][0]['grades'][0]['percentage'],'50.00')
        writing_grade=next(item for item in response.data['learners'][0]['grades'] if item['kind']=='writing')
        self.assertEqual(writing_grade['band_score'],'6.5')
        self.assertEqual(writing_grade['teacher_feedback'],'Aniq misollar bilan boyiting.')
        teacher=User.objects.create_user(username='score.teacher',password='Score-Teacher-Password-01',role=User.Role.TEACHER)
        group=StudyGroup.objects.create(name='Score group',track=self.track,teacher=teacher);group.students.add(self.student)
        self.client.force_authenticate(teacher)
        teacher_report=self.client.get(f'/api/courses/{course.id}/grades/')
        self.assertEqual(teacher_report.status_code,status.HTTP_200_OK)
        self.assertEqual([row['student_id'] for row in teacher_report.data['learners']],[self.student.id])

    def test_live_session_checkin_is_self_only_and_idempotent(self):
        teacher=User.objects.create_user(username='session.teacher',password='Teacher-Session-01',role=User.Role.TEACHER)
        group=StudyGroup.objects.create(name='Reading group',track=self.track,teacher=teacher)
        group.students.add(self.student)
        now=timezone.now()
        session=LiveSession.objects.create(title='Reading live',group=group,teacher=teacher,starts_at=now-timedelta(minutes=5),ends_at=now+timedelta(minutes=40))
        first=self.client.post('/api/attendance/check_in/',{'session':session.id},format='json')
        second=self.client.post('/api/attendance/check_in/',{'session':session.id},format='json')
        self.assertEqual(first.status_code,status.HTTP_201_CREATED)
        self.assertEqual(second.status_code,status.HTTP_200_OK)
        self.assertEqual(first.data['user'],self.student.id)
        self.assertEqual(session.attendance.count(),1)
        self.client.force_authenticate(teacher)
        teacher_denied=self.client.post('/api/attendance/check_in/',{'session':session.id},format='json')
        self.assertEqual(teacher_denied.status_code,status.HTTP_403_FORBIDDEN)
        outsider=User.objects.create_user(username='outsider',password='Outsider-Password-01',role=User.Role.STUDENT)
        self.client.force_authenticate(outsider)
        denied=self.client.post('/api/attendance/check_in/',{'session':session.id},format='json')
        self.assertEqual(denied.status_code,status.HTTP_403_FORBIDDEN)
        self.assertEqual(session.attendance.count(),1)

    def test_lesson_completion_requires_passing_completion_assessment(self):
        course=Course.objects.create(track=self.track,slug='completion-test-course',title={'en':'Completion test'},status=Course.Status.PUBLISHED)
        module=Module.objects.create(course=course,title={'en':'Reading'})
        from .models import Lesson
        lesson=Lesson.objects.create(module=module,title={'en':'Assessment lesson'},completion_assessment=self.assessment,is_published=True)
        first=self.client.post(f'/api/lessons/{lesson.id}/progress/',{'video_percent':100},format='json')
        self.assertEqual(first.status_code,status.HTTP_200_OK)
        self.assertFalse(first.data['completed'])
        Attempt.objects.create(user=self.student,assessment=self.assessment,status=Attempt.Status.SUBMITTED,score=Decimal('1'),section_state={'percentage':75},submitted_at=timezone.now())
        passed=self.client.post(f'/api/lessons/{lesson.id}/progress/',{'video_percent':100},format='json')
        self.assertTrue(passed.data['completed'])

    def test_student_can_save_progress_for_an_enrolled_published_lesson(self):
        course=Course.objects.create(track=self.track,slug='progress-course',title={'en':'Progress'},status=Course.Status.PUBLISHED)
        module=Module.objects.create(course=course,title={'en':'Reading'})
        from .models import Lesson
        lesson=Lesson.objects.create(module=module,title={'en':'Reading lesson'},is_published=True)
        response=self.client.post(f'/api/lessons/{lesson.id}/progress/',{'video_percent':45,'last_position_seconds':90},format='json')
        self.assertEqual(response.status_code,status.HTTP_200_OK)
        self.assertEqual(response.data['video_percent'],45)
        completed=self.client.post(f'/api/lessons/{lesson.id}/progress/',{'video_percent':100},format='json')
        self.assertEqual(completed.status_code,status.HTTP_200_OK)
        self.assertTrue(completed.data['completed'])

    def test_speaking_upload_checks_audio_signature_not_just_extension(self):
        upload=SimpleUploadedFile('voice.wav',b'not actually a wave file',content_type='audio/wav')
        response=self.client.post('/api/submissions/',{'kind':'speaking','audio_file':upload},format='multipart')
        self.assertEqual(response.status_code,status.HTTP_400_BAD_REQUEST)
        self.assertIn('audio_file',response.data)
