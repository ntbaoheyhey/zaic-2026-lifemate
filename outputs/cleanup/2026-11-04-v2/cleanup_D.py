exec(open('outputs/cleanup/2026-11-04-v2/cleanup_fs.py').read().split('remote={')[0])
p=R/'outputs/release/pipeline-01/pipeline-01-chua-qua-cong-timeout.tar';meta=json.load(open(R/'outputs/release/pipeline-01/image.json'));drive='https://drive.google.com/drive/u/0/folders/1gzEEd6AIzdz_bvXdCaYz5IuFpnhHv7lO'
assert p.exists();why=check(p,exception=True)
if why:skip(rel(p),why);raise SystemExit(0)
for image_id in [meta['image_id'],meta['runtime_image_id']]:subprocess.run(['docker','image','inspect',image_id],check=True,stdout=subprocess.DEVNULL)
h=sha(p);expected=(R/'outputs/release/pipeline-01/SHA256SUMS').read_text().split()[0];assert h==expected
info={'folder_url':drive,'file_name':p.name,'sha256':h,'bytes':p.stat().st_size,'image_id':meta['image_id'],'backup_confirmation':'User confirmed Docker already uploaded to Drive and supplied this folder in chat','remote_hash_verified':False,'local_hash_verified':True,'confirmed_at':now(),'fallback_restore':'docker save -o '+rel(p)+' lifemate:pipeline-01-chua-qua-cong-timeout; image_id must match '+meta['image_id']}
(R/'outputs/release/pipeline-01/drive.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
size=delete_file(p,'D',drive+'/'+p.name,'User confirmed existing Drive backup and provided folder; local SHA256 matches release manifest; both Docker images inspected OK. Remote hash not independently checked.')
print('DELETED D',size/2**30,flush=True)
