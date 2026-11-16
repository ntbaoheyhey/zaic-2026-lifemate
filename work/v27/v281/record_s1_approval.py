"""Record the explicit current-chat approval for the exact prepared S1 plan."""
from s1_space import OUT, IMAGES, CONTAINERS, CACHES
from common import now, sha, write

pin = '45364e8a770e04db9d0f065aed4ecbee2ed406875cc89a86fed10fc14a294f00'
assert sha(OUT/'plan.json') == pin
write(OUT/'approval.json', {
    'time':now().isoformat(), 'source':'Explicit asynchronous user reply in this chat',
    'question_id':'call_5ea00521d27b45aca570967ff87c8996',
    'explicit_user_answer':'Cho phép đúng phạm vi trên (khuyến nghị)',
    'plan_sha256':pin, 'approved_images':IMAGES, 'approved_containers':CONTAINERS,
    'approved_cache_ids':CACHES, 'reclaim_already_free_blocks':True,
    'other_deletion_authorized':False,
})
print('Exact S1 cleanup approval recorded; no objects deleted by this recorder.')
