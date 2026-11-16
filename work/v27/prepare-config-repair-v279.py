"""Create distinct corrected checkers, preserving the failed and prepared originals."""
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
here = repo / 'work/v27/checker'


def replace(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after)


text = (here / 's2-k3-import-v279.py').read_text()
text = replace(text, 'from zoneinfo import ZoneInfo',
               'from zoneinfo import ZoneInfo\nfrom archive_config_v279 import bound_config, verify_loaded_config')
text = replace(text, "request,built,producer,raw,k5 = [load(p) for p in required]",
               "request,built,producer,raw,k5 = [load(p) for p in required]\nconfig_path = repo/'work/v27/archive-config-v279/S2-config.json'\narchive_config = bound_config(config_path, raw)\nfailed_log = repo/'work/v27/checker/s2-k3-import-v279-0510.log'\nassert \"KeyError: 'rootfs'\" in failed_log.read_text()")
text = replace(text, "assert not any(p.exists() for p in (k3_path,k3_log,load_log)), 'Preserve prior checker attempt; diagnose before retry'",
               "assert all(p.exists() for p in (k3_path,k3_log,load_log)), 'Require retained successful K3/load evidence; do not repeat them'")
start = text.index("tool = repo/'research/lifemate/tools/check_portal_tar.py'")
end = text.index("image = json.loads(subprocess.check_output", start)
text = text[:start] + "checked = load(k3_path)\nassert checked['verdict'] == 'PASS' and not checked['errors'] and Path(checked['archive']).resolve() == archive\nassert 'Loaded image ID: ' + built['image_id'] in load_log.read_text()\n" + text[end:]
text = replace(text, "assert image['RootFS']['Layers'] == raw['image_config']['rootfs']['diff_ids']\nassert image['Config'] == raw['image_config']['config']",
               'verify_loaded_config(image, archive_config)')
text = replace(text, "'free_gib_before_load':free,'script_sha256':sha(Path(__file__))",
               "'free_gib_before_load':None,'free_gib_at_postload_review':free,\n          'load_admission':'Original invocation enforced95GiB immediately before successful load; numeric observation not retained.',\n          'archive_config':str(config_path.relative_to(repo)),'archive_config_sha256':sha(config_path),\n          'original_failed_log_sha256':sha(failed_log),'successful_load_repeated':False,\n          'script_sha256':sha(Path(__file__))")
target = here / 's2-k3-postload-v279-r02.py'
with target.open('x') as stream:
    stream.write(text)

text = (here / 's2-content-v279.py').read_text()
text = replace(text, 'from zoneinfo import ZoneInfo',
               'from zoneinfo import ZoneInfo\nfrom archive_config_v279 import bound_config')
text = replace(text, 'and old_emails == new_emails):',
               "and old_emails == new_emails and bool(old_emails)\n              and sum(old_emails.values()) == previous_config[0]['text_match_counts']['email']\n              and sum(new_emails.values()) == candidate['text_match_counts']['email']\n              and candidate['path'] == raw['manifest']['Config']\n              and previous_config[0]['path'] == previous['manifest']['Config']):")
text = replace(text, 'raw, imported, static, s1b, prior, s1, classification = [load(p) for p in required]',
               "raw, imported, static, s1b, prior, s1, classification = [load(p) for p in required]\n    config_path = REPO / 'work/v27/archive-config-v279/S2-config.json'\n    prior_config_path = REPO / 'work/v27/archive-config-v279/S1b-config.json'\n    raw = {**raw, 'image_config': bound_config(config_path, raw)}\n    prior = {**prior, 'image_config': bound_config(prior_config_path, prior)}\n    assert imported['archive_config_sha256'] == sha(config_path)")
text = replace(text, 'evidence = {str(p.relative_to(REPO)): sha(p) for p in required}',
               'evidence = {str(p.relative_to(REPO)): sha(p) for p in required}\n    evidence.update({str(p.relative_to(REPO)): sha(p) for p in (config_path, prior_config_path)})')
with (here / 's2-content-v279r.py').open('x') as stream:
    stream.write(text)

text = (here / 's2-final-v279.py').read_text()
text = replace(text, 'from zoneinfo import ZoneInfo',
               'from zoneinfo import ZoneInfo\nfrom archive_config_v279 import bound_config, verify_loaded_config')
text = replace(text, "'raw': croot / 'v27C-S2-tar-independent-raw.json',",
               "'raw': croot / 'v27C-S2-tar-independent-raw.json',\n        'archive_config': REPO / 'work/v27/archive-config-v279/S2-config.json',")
text = replace(text, "raw, archive, built = records['raw'], records['archive'], records['built']",
               "raw, archive, built = records['raw'], records['archive'], records['built']\n    archive_config = bound_config(required['archive_config'], raw)\n    assert records['import']['archive_config_sha256'] == sha(required['archive_config'])")
text = replace(text, "assert image['Config'] == loaded['Config'] == raw['image_config']['config']\n    assert image['RootFS']['Layers'] == loaded['RootFS']['Layers'] == raw['image_config']['rootfs']['diff_ids']",
               "verify_loaded_config(image, archive_config)\n    verify_loaded_config(loaded, archive_config)")
with (here / 's2-final-v279r.py').open('x') as stream:
    stream.write(text)
print('Prepared separate post-load continuation, content and C4 scripts; no artifact approved.')
