import json
import mimetypes
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen

from celery import shared_task

from .models import AuditLog, Submission

def _transcribe(submission):
    if submission.text_response:return submission.text_response
    endpoint=os.getenv('AI_SPEECH_TO_TEXT_URL','').strip()
    if not endpoint or not submission.audio_file:return ''
    boundary='----SmartEnglish'+os.urandom(12).hex()
    filename=os.path.basename(submission.audio_file.name).replace(chr(34),'').replace(chr(13),'').replace(chr(10),'')
    mime=mimetypes.guess_type(filename)[0] or 'application/octet-stream'
    submission.audio_file.open('rb')
    try:binary=submission.audio_file.read(100*1024*1024+1)
    finally:submission.audio_file.close()
    if len(binary)>100*1024*1024:raise ValueError('audio_too_large')
    crlf=bytes([13,10])
    header=(f'--{boundary}{chr(13)}{chr(10)}Content-Disposition: form-data; name="file"; filename="{filename}"{chr(13)}{chr(10)}Content-Type: {mime}{chr(13)}{chr(10)}{chr(13)}{chr(10)}').encode()
    body=header+binary+crlf+f'--{boundary}--{chr(13)}{chr(10)}'.encode()
    request=Request(endpoint,data=body,headers={'Content-Type':f'multipart/form-data; boundary={boundary}'},method='POST')
    with urlopen(request,timeout=int(os.getenv('AI_TIMEOUT_SECONDS','20'))) as response:
        result=json.loads(response.read(1024*1024).decode('utf-8'))
    return str(result.get('text',''))[:100000]

@shared_task(bind=True,autoretry_for=(TimeoutError,ConnectionError),retry_backoff=True,max_retries=2)
def evaluate_submission(self,submission_id):
    """Optional advisory-only scoring through a school-operated private endpoint."""
    submission=Submission.objects.select_related('user').get(pk=submission_id)
    url=os.getenv('AI_SCORING_URL','').strip()
    if os.getenv('AI_ENABLED','0')!='1' or not url:
        return {'status':'disabled'}
    payload={
        'kind':submission.kind,
        'response':_transcribe(submission),
        'rubric':['task_response','coherence_and_cohesion','lexical_resource','grammatical_range_and_accuracy'] if submission.kind=='writing' else ['fluency_and_coherence','lexical_resource','grammar','pronunciation'],
        'advisory_only':True,
    }
    try:
        if not payload['response']:
            submission.ai_preliminary={'available':False,'advisory_only':True,'error_code':'transcription_not_configured'}
            submission.status=Submission.Status.PENDING
            submission.save(update_fields=['ai_preliminary','status'])
            return {'status':'unavailable','submission_id':submission.pk}
        request=Request(url,data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'},method='POST')
        with urlopen(request,timeout=int(os.getenv('AI_TIMEOUT_SECONDS','20'))) as response:
            result=json.loads(response.read(1024*1024).decode('utf-8'))
        scores=result.get('rubric_scores',{})
        if not isinstance(scores,dict) or not scores:raise ValueError('invalid rubric result')
        normalized={}
        for key,value in scores.items():
            score=float(value)
            if score<0 or score>9:raise ValueError('rubric score outside valid range')
            normalized[str(key)]=score
        submission.ai_preliminary={
            'available':True,'advisory_only':True,'rubric_scores':normalized,
            'feedback':str(result.get('feedback',''))[:10000],
            'model':str(result.get('model','school-local-model'))[:120],
            'scored_at':datetime.now(timezone.utc).isoformat(),
        }
        submission.status=Submission.Status.PENDING
        submission.save(update_fields=['ai_preliminary','status'])
        AuditLog.objects.create(actor=None,action='submission.ai_preliminary',object_type='Submission',object_id=str(submission.pk),metadata={'model':submission.ai_preliminary['model']})
        return {'status':'complete','submission_id':submission.pk}
    except Exception as exc:
        submission.ai_preliminary={'available':False,'advisory_only':True,'error_code':type(exc).__name__,'retrying':self.request.retries<self.max_retries}
        submission.save(update_fields=['ai_preliminary'])
        if isinstance(exc,(TimeoutError,ConnectionError)):raise
        return {'status':'unavailable','submission_id':submission.pk}
