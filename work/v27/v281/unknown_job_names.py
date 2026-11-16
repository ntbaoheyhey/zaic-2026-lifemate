from common import HERE,load
for account,stamp in [('acc15','143621'),('acc14','144406')]:
 rows=load(HERE/(account+'-inventory-'+stamp+'.json'))['rows']
 print(account,[(r['ref'].split('/')[-1],r['status'],r.get('detail')) for r in rows if r['status'] not in ('COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED')])
