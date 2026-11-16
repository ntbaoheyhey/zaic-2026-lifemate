"""Exact historical private group-sharing function with current imports."""
import copy
from datetime import datetime
from zoneinfo import ZoneInfo

from kagglesdk.security.types.iam_service import (
 GetIamPolicyRequest,
 SetIamPolicyRequest,
)
from share_records import metadata, principals

from lifemate.run_io import atomic_json

now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
def share(api,owner,kind,ref,receipt_path):
 with api.build_kaggle_client() as c:
  m=metadata(c,{'kind':kind,'ref':ref});assert m['isPrivate']
  req=GetIamPolicyRequest.from_dict({'resourceId':{'type':'KAGGLE_RESOURCE_TYPE_'+kind.upper(),'id':m['id']}})
  before=c.security.iam_client.get_iam_policy(req).to_dict()
  assert before['owner']['user']['avatar']['userName']==owner
  bindings=copy.deepcopy(before.get('bindings',[]))
  editor=next((b for b in bindings if b['role']=='CANONICAL_ROLE_EDITOR'),None)
  if editor is None:
   editor={'role':'CANONICAL_ROLE_EDITOR','members':[]};bindings.append(editor)
  if not any(x.get('group',{}).get('id')==5572999 for x in editor.get('members',[])):
   editor.setdefault('members',[]).append({'group':{'id':5572999}})
   c.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId':req.to_dict()['resourceId'],'policy':{'bindings':bindings}}))
  after=c.security.iam_client.get_iam_policy(req).to_dict()
  assert principals(before)<=principals(after) and before['owner']==after['owner']
  assert metadata(c,{'kind':kind,'ref':ref})['isPrivate']
  assert any(x.get('group',{}).get('id')==5572999 for b in after['bindings'] if b['role']=='CANONICAL_ROLE_EDITOR' for x in b.get('members',[]))
 atomic_json(receipt_path,{'private':True,'group_editor_verified':True,'time':now().isoformat(),'ref':ref})
