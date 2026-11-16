import copy
import json
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import c_generate_synth as generate
import c_synth_scenarios as scenarios
import c_synth_total_budget as budget
from synthlib import CATALOG, write_rows
from validate_synth import worker
from v19_program_tasks import blueprints
phrases = [
    '{action}. Trước khi làm, kiểm tra xem {availability} không, với tổng tiền không quá {budget} đồng nha. Phải được cả hai mới làm.',
    '{action}. Nhưng xem trước giùm mình: phải {availability} và tổng tối đa {budget} đồng; thiếu một điều thì thôi nhé.',
    '{action}. À khoan, coi giá với tình trạng trước đã. Chỉ làm nếu {availability} và tổng không hơn {budget} đồng nghen.',
    '{action}. Mình đặt hai điều kiện: {availability}, với cả tổng bằng hoặc dưới {budget} đồng. Tra thấy đủ cả hai thì mới làm nha.',
    '{action}. Nhớ kiểm tra trước, {availability} mà tổng trong {budget} đồng thì mới được; hổng đủ hai ý thì giữ nguyên.',
    '{action}. Mà còn phải {availability} nữa, tổng tiền cũng không được vượt {budget} đồng. Xem cả hai trước giúp mình.',
    '{action}. Coi giùm trước khi thực hiện: {availability} với tổng nhiều nhất {budget} đồng thì làm, không được một ý cũng bỏ qua nghen.',
    '{action}. Mình chỉ đồng ý nếu {availability} và tổng tiền từ {budget} đồng trở xuống. Tra trước giùm, ngoài trường hợp đó đừng làm.',
    '{action}. Xem giá và tình trạng hiện tại nhé, nếu {availability} và tổng không quá {budget} đồng mới thực hiện, không thì giữ nguyên.',
    '{action}. Ờ, chỉ khi cả hai đều đúng: {availability}, tổng bằng {budget} đồng hoặc ít hơn. Kiểm tra rồi mới làm nha.',
    '{action}. Trước hết tra giá và khả năng đáp ứng. Mình cần {availability}, tổng cũng không hơn {budget} đồng; được cả hai mới tiếp tục.',
    '{action}. Nhưng trước hết coi {availability} không. Chỉ khi được điều đó mà tổng tiền không vượt {budget} đồng mới làm, còn không thì thôi hết nhé.',
    '{action}. Này, kiểm tra hai điều trước giùm: {availability} với tổng tối đa {budget} đồng. Đủ cả hai mới làm, thiếu thì giữ nguyên nha.',
    '{action}. Mình hổng muốn chi quá {budget} đồng cho phần này, mà còn phải {availability} nữa. Coi cả hai trước, không đạt thì thôi nghen.',
    '{action}. Chỉ làm sau khi xem thấy {availability} và tổng trong mức {budget} đồng nha. Giá bằng mức đó vẫn được, thiếu điều kiện kia thì thôi.',
    '{action}. À, điều kiện là {availability}, với tổng không quá {budget} đồng. Tra trước đã, đạt đồng thời mới thực hiện, chỉ một ý thì thôi.',
    '{action}. Coi giá và tình trạng trước nhé. Phải {availability}, tổng tiền cũng không hơn {budget} đồng; hễ một điều không đúng thì dừng.',
    '{action}. Mình cần {availability} và cả phần đó nhiều nhất {budget} đồng. Kiểm tra trước giùm, chưa đủ hai điều thì đừng làm.',
    '{action}. Nếu tra xong thấy {availability}, tổng cũng bằng hoặc thấp hơn {budget} đồng thì làm nha. Không được một trong hai thì bỏ qua.',
    '{action}. Ờ, kiểm tra rồi hãy thực hiện: phải {availability} và tổng tiền tối đa {budget} đồng. Một điều thiếu cũng thôi, giữ nguyên giúp mình.',
]
path = Path('work/c-synth/c24-banks')
for p in path.glob('*.yaml'):
    bank = json.loads(p.read_text())
    if 'budget_availability' in bank:
        bank['budget_availability']['phrases'] = phrases
        bank['budget_availability']['logic_words'] += ['thực', 'hiện', 'đồng', 'ý', 'tiếp', 'tục']
        p.write_text(json.dumps(bank, ensure_ascii=False, indent=2)+'\n')
banks = scenarios.banks_at(path)
templates = blueprints(CATALOG)
original = generate.load_rows(Path('work/c-synth/c24-pilot/sources.jsonl'))
confusions = json.loads((generate.PACK/'asr_confusions.json').read_text())
rows=[]
repaired=[]
for old in original:
    if old['meta'].get('condition_kind') != 'inclusive_budget_and_availability':
        rows.append(old)
        continue
    seed = old['meta']['seed']
    row = budget.make_row(CATALOG, banks, old['meta']['app'], old['id'], seed, templates, with_availability=True)
    scenarios.enrich_context(row, CATALOG, banks, seed)
    for key in ['environment','label','state_hash_final','context']:
        assert row[key] == old[key], (old['id'],key)
    if old.get('audio_text_asr'):
        generate.safe_noise(row, confusions, seed)
    result = worker((row,'teammate'))
    assert result['pass'], result
    rows.append(row)
    repaired.append(old['id'])
out = Path('work/c-synth/c24-pilot-wording')
out.mkdir(exist_ok=False)
write_rows(out/'sources.jsonl',rows)
generate.save(out/'repair.json', {'time':generate.now(),'sources':len(rows),'wording_only_repaired':repaired,'original_sha256':generate.sha('work/c-synth/c24-pilot/sources.jsonl'),'sources_sha256':generate.sha(out/'sources.jsonl'),'state_label_context_unchanged':True,'replay':'PASS'})
print('Repaired',len(repaired),'standalone action clauses; state and labels unchanged')
for row in rows:
    if row['id'] in repaired[:3]: print(row['audio_text'])
