from common import HERE
p=HERE/'finish_required_queue.py';s=p.read_text();s=s.replace("if now().hour>=15:","if now().hour>=15 or (key=='s84' and (now().hour,now().minute)>=(14,53)):").replace("'not_launched':'15:00cutoff'","'not_launched':'15:00cutoff or insufficient time for optional public/export pair'")
p.write_text(s)
