"""Source-driven feasibility audit only; no masking, labels or model execution."""
import collections
import json
from pathlib import Path
from autopilot_state import atomic_write,locked,now
from cuda_latency import digest
from lifemate.data import tools_from_catalog
planpath=Path('research/lifemate/v11-p-research53-plan.json');out=Path('outputs/v11-p/research53-masking-feasibility-01.json')
assert not planpath.exists() and not out.exists()
source={'url':'https://proceedings.iclr.cc/paper_files/paper/2025/file/d45e0bfb5a39477d56b55c0824200008-Paper-Conference.pdf',
 'authors':'Qiqiang Lin, Muning Wen and colleagues / OPPO, Shanghai Jiao Tong University, Iowa State University','year':2025,
 'title':'Robust Function-Calling for On-Device Language Model via Function Masking',
 'quote':'where there is little description available',
 'verified_sections':'4.1 method; AppendixD pp14 limitations, lines638-650; official ICLR proceedings opened2026-11-05',
 'finding':'Training-time name masking encourages description use. AppendixD explicitly warns of weaker learning on the same distribution and missing descriptions. Test-time obfuscation is a diagnostic, not a promised improvement.',
 'limits':'No Vietnamese LifeMate/Qwen3.5 gain established; paper masking ratio not transferred.'}
plan={'id':'P11-Research53','time':now(),'timebox_minutes':45,
 'question':'Is complete tool-and-argument masking even a valid cheap probe when the train catalog may lack parameter descriptions?',
 'trigger':'Research45:23/51missing toolnames already exposed in demos; retrieval absence alone does not explain residualwrongtool.',
 'source':source,'control':'Unmodified train catalog with names, types, descriptions, references, enums. No model control run.',
 'candidate':'Hypothetical full name masking only; do not transform or infer before description-coverage prerequisite.',
 'prerequisite':'Every masked function and top-level argument needs a nonempty supplied description. Missing descriptions invalidate this unqualified masking proposal before model spending; description presence alone is not proof of semantics completeness.',
 'registration_note':'Exploratory metadata counts147tools/246top-levelargs and167description keys were observed before this audit; this is a feasibility veto, not a blinded or tuned quality gate.',
 'data':'Train tool catalog only; no sample labels or heldout/public input.','status':'source-feasibility-audit'}
atomic_write(planpath,plan)
catalog=tools_from_catalog(Path('../../../Downloads/train+public_test'),'train')
rows=[]
for tool,schema in catalog.items():
 for key,prop in schema['parameters'].get('properties',{}).items():
  rows.append({'tool':tool,'parameter':key,'has_description':bool(str(prop.get('description','')).strip()),
               'type':prop.get('type'),'has_reference':bool(prop.get('x-ref')),'has_enum':'enum' in prop})
missing=[r for r in rows if not r['has_description']]
toolmissing=[name for name,value in catalog.items() if not str(value.get('description','')).strip()]
summary={'time':now(),'plan':str(planpath),'plan_sha256':digest(planpath),'script_sha256':digest(__file__),
 'source':source,'tool_count':len(catalog),'tool_missing_description':len(toolmissing),
 'top_level_parameters':len(rows),'parameter_missing_description':len(missing),
 'tools_with_missing_parameter_description':len({r['tool'] for r in missing}),
 'missing_types':dict(collections.Counter(r['type'] for r in missing)),
 'missing_with_reference':sum(r['has_reference'] for r in missing),'missing_with_enum':sum(r['has_enum'] for r in missing),
 'catalog_sha256':__import__('hashlib').sha256(json.dumps(catalog,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
 'decision':'do-not-queue-unqualified-full-masking' if missing or toolmissing else 'needs-semantic-completeness-review',
 'no_model_or_ToolEnv':True,'no_recipe_or_runtime_change':True,
 'limitation':'Rejects this incomplete all-name-masking proposal, not Hammer, function-only masking or future supervised approaches. No modelname sensitivity or score gain measured.'}
atomic_write(out.with_suffix('.details.json'),{'missing':missing,'missing_tool_descriptions':toolmissing})
atomic_write(out,summary)
with locked('research/lifemate/p-sources.jsonl'):
 with Path('research/lifemate/p-sources.jsonl').open('a') as f:f.write(json.dumps({'time':now(),'action':'primary_source_verified','query':plan['question'],'source':source,'plan':str(planpath),'failed_attempts':['arxivHTMLv3 returned404; used official ICLR paper','find fuzzy_pattern rejected; retried documented pattern']})+'\n')
print(json.dumps(summary,ensure_ascii=False))
