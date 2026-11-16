import copy,json,re,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
LOCKED={'báo','nhắc','cảnh','thông'}
def altered_alert(row):
 if not row.get('audio_text_asr') or not any(x['name']=='stocks.set_price_alert' for x in row['label']['tool_calls']):return False
 clean=Counter(re.findall(r'\w+',row['audio_text'].casefold()));noisy=Counter(re.findall(r'\w+',row['audio_text_asr'].casefold()))
 return any(clean[w]!=noisy[w] for w in LOCKED)
def repair(src,dst):
 rows=c.load_rows(src); removed=[]
 for row in rows:
  if altered_alert(row):
   removed.append(row['id']);row.pop('audio_text_asr');row['meta'].pop('noise',None)
 c.write_rows(dst,rows)
 report={'time':c.now(),'source_sha256':c.sha(src),'corrected_sha256':c.sha(dst),'sources':len(rows),'removed_noisy_views':removed,'noisy_views_remaining':sum('audio_text_asr' in r for r in rows),'clean_text_environment_and_labels':'unchanged','reason':'Alert/notification intent tokens changed in the noisy view; retain the clean source only.'}
 c.save(dst.with_suffix('.repair.json'),report);print(json.dumps(report))
if __name__=='__main__':repair(Path(sys.argv[1]),Path(sys.argv[2]))
