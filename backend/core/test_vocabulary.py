from rest_framework import status
from rest_framework.test import APITestCase

from .models import User, VocabularyEntry


class VocabularyReviewApiTests(APITestCase):
    def setUp(self):
        self.student=User.objects.create_user(username='vocab.learner',password='Vocab-Learner-Password-01',role=User.Role.STUDENT)
        self.client.force_authenticate(self.student)

    def test_owned_vocabulary_and_spaced_review_schedule(self):
        created=self.client.post('/api/vocabulary/',{
            'word':'resilient',
            'meaning':{'uz':'bardoshli','ru':'устойчивый','en':'able to recover'},
            'example':{'en':'Children are resilient.'},
            'part_of_speech':'adjective',
        },format='json')
        self.assertEqual(created.status_code,status.HTTP_201_CREATED)
        entry_id=created.data['id']

        first=self.client.post(f'/api/vocabulary/{entry_id}/review/',{'quality':5},format='json')
        self.assertEqual(first.status_code,status.HTTP_200_OK)
        self.assertEqual(first.data['interval_days'],1)
        self.assertEqual(first.data['repetitions'],1)

        second=self.client.post(f'/api/vocabulary/{entry_id}/review/',{'quality':5},format='json')
        self.assertEqual(second.status_code,status.HTTP_200_OK)
        self.assertEqual(second.data['interval_days'],6)
        self.assertEqual(second.data['repetitions'],2)

    def test_invalid_review_quality_and_cross_user_access_are_rejected(self):
        entry=VocabularyEntry.objects.create(user=self.student,word='diligent',meaning={'uz':'tirishqoq'})
        invalid=self.client.post(f'/api/vocabulary/{entry.id}/review/',{'quality':6},format='json')
        self.assertEqual(invalid.status_code,status.HTTP_400_BAD_REQUEST)

        other=User.objects.create_user(username='other.vocab',password='Other-Vocab-Password-01',role=User.Role.STUDENT)
        self.client.force_authenticate(other)
        response=self.client.get(f'/api/vocabulary/{entry.id}/')
        self.assertEqual(response.status_code,status.HTTP_404_NOT_FOUND)

    def test_duplicate_words_are_case_insensitive_for_each_learner(self):
        VocabularyEntry.objects.create(user=self.student,word='resilient')
        duplicate=self.client.post('/api/vocabulary/',{'word':'RESILIENT','meaning':{'uz':'bardoshli'}},format='json')
        self.assertEqual(duplicate.status_code,status.HTTP_400_BAD_REQUEST)
