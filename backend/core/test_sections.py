from rest_framework import status
from rest_framework.test import APITestCase
from .models import Assessment, AssessmentQuestion, Enrollment, Question, Track, User

class TimedSectionTests(APITestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='mock.user',password='LongMockPassword-01',role=User.Role.STUDENT)
        self.track=Track.objects.create(slug='cefr-multilevel',kind=Track.Kind.CEFR,title={'uz':'CEFR Multilevel'})
        Enrollment.objects.create(user=self.user,track=self.track,is_primary=True)
        self.test=Assessment.objects.create(track=self.track,title={'uz':'CEFR sinovi'},kind=Assessment.Kind.MOCK,duration_minutes=12,published=True,sections=[{'key':'listening','name':'Listening','duration_minutes':5},{'key':'reading','name':'Reading','duration_minutes':5}],cefr_cut_scores={'A1':0,'A2':25,'B1':45,'B2':65,'C1':85})
        self.q1=Question.objects.create(skill='listening',question_type=Question.Type.SINGLE,prompt={'en':'Audio question'},answer_key={'value':'A'},options=['A','B'],is_approved=True)
        self.q2=Question.objects.create(skill='reading',question_type=Question.Type.TFG,prompt={'en':'Text question'},answer_key={'value':'TRUE'},is_approved=True)
        AssessmentQuestion.objects.create(assessment=self.test,question=self.q1,order=1,section='listening')
        AssessmentQuestion.objects.create(assessment=self.test,question=self.q2,order=2,section='reading')
        self.client.force_authenticate(self.user)

    def test_in_progress_attempt_can_be_resumed_with_saved_answers(self):
        started=self.client.post(f'/api/assessments/{self.test.id}/start/',{},format='json')
        attempt_id=started.data['attempt']['id']
        self.client.post(f'/api/attempts/{attempt_id}/save_answer/',{'question_id':self.q1.id,'response':{'value':'A'}},format='json')
        resumed=self.client.get(f'/api/attempts/{attempt_id}/resume/')
        self.assertEqual(resumed.status_code,status.HTTP_200_OK)
        self.assertEqual(resumed.data['questions'][0]['section'],'listening')
        saved=next(answer for answer in resumed.data['attempt']['answers'] if answer['question_id']==self.q1.id)
        self.assertEqual(saved['response'],{'value':'A'})
        self.assertEqual(len(resumed.data['sections']),2)

    def test_sections_are_ordered_and_cannot_be_revisited(self):
        started=self.client.post(f'/api/assessments/{self.test.id}/start/',{},format='json')
        self.assertEqual(started.status_code,status.HTTP_201_CREATED)
        attempt=started.data['attempt']['id']
        early=self.client.post(f'/api/attempts/{attempt}/save_answer/',{'question_id':self.q2.id,'response':{'value':'TRUE'}},format='json')
        self.assertEqual(early.status_code,status.HTTP_400_BAD_REQUEST)
        self.client.post(f'/api/attempts/{attempt}/save_answer/',{'question_id':self.q1.id,'response':{'value':'A'}},format='json')
        advance=self.client.post(f'/api/attempts/{attempt}/advance_section/',{},format='json')
        self.assertEqual(advance.status_code,status.HTTP_200_OK)
        self.assertEqual(advance.data['current_section'],1)
        self.assertEqual([question['section'] for question in advance.data['questions']],['reading'])
        backwards=self.client.post(f'/api/attempts/{attempt}/save_answer/',{'question_id':self.q1.id,'response':{'value':'B'}},format='json')
        self.assertEqual(backwards.status_code,status.HTTP_400_BAD_REQUEST)
        allowed=self.client.post(f'/api/attempts/{attempt}/save_answer/',{'question_id':self.q2.id,'response':{'value':'TRUE'}},format='json')
        self.assertEqual(allowed.status_code,status.HTTP_200_OK)
        final=self.client.post(f'/api/attempts/{attempt}/submit/',{},format='json')
        self.assertEqual(final.status_code,status.HTTP_200_OK)
        self.assertEqual(final.data['cefr_level'],'C1')
