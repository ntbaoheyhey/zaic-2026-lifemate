from pathlib import Path
import base64,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
parent=json.loads((ROOT/'outputs/kaggle/v26a-g1d-final-public-01/launch/plan.local.json').read_text())
soup=base64.b64decode(parent['files']['scripts/v23_soup.py']).decode()
soup=soup.replace('def second_spec(spec):','def legacy_second_spec(spec):',1)
position=soup.index('\ndef merge_soup(')
soup=soup[:position]+'''
def parent_specs(spec):
    import json
    soup = spec.get("soup", {})
    if "additional" not in soup:
        return [{k:v for k,v in spec.items() if k != "soup"}, legacy_second_spec(spec)]
    if set(soup) != {"method", "coefficients", "second", "additional"}:
        raise ValueError("Unexpected v281 soup fields")
    parents = [{k:v for k,v in spec.items() if k != "soup"}, soup["second"], *soup["additional"]]
    count = len(parents)
    if (count not in (2,4,5) or soup["method"] != "uniform-merged-weights"
            or soup["coefficients"] != [1.0/count]*count or spec.get("alpha") != 1.0
            or spec.get("inference_transform") != "untied-merge-cache-i10"):
        raise ValueError("Require one registered uniform 2/4/5 checkpoint soup")
    identities=[]
    for parent in parents:
        if not isinstance(parent,dict) or "soup" in parent:
            raise ValueError("No nested soup")
        for key in ("base_sha256", "asr_sha256", "evaluation_manifest_sha256", "controller", "alpha", "inference_transform"):
            if key not in spec or parent.get(key) != spec[key]:
                raise ValueError("Mismatched base, ASR, panel or inference settings")
        if not parent.get("adapter_sha256") or not parent.get("checkpoint_record_sha256"):
            raise ValueError("Each retained parent must bind exact checkpoint bytes")
        identities.append(json.dumps([parent.get("job"),parent["adapter_sha256"],parent["checkpoint_record_sha256"]],sort_keys=True))
    if len(set(identities)) != count:
        raise ValueError("Duplicate checkpoint")
    return parents


def second_spec(spec):
    return parent_specs(spec)[1]


def copy_uniform(destination, values):
    import torch
    if len(values) not in (2,4,5) or any(v.shape != destination.shape or v.dtype != torch.float16 for v in values):
        raise ValueError("Mismatched uniform soup tensors")
    total=torch.zeros_like(destination,dtype=torch.float32)
    for value in values:
        if not torch.isfinite(value).all():
            raise ValueError("Nonfinite soup parent")
        total.add_(value.float())
    result=(total/len(values)).to(destination.dtype)
    if not torch.isfinite(result).all():
        raise ValueError("Nonfinite uniform result")
    destination.copy_(result)

''' + soup[position:]
soup=soup.replace('    from wiseft_audio import copy_soup\n','')
soup=soup.replace('    model.load_adapter(adapter, adapter_name="soup_second", is_trainable=False)\n    names = ("default", "soup_second")', '''    adapters = list(adapter) if isinstance(adapter,(list,tuple)) else [adapter]
    if len(adapters) not in (1,3,4):
        raise ValueError("Require exactly2/4/5 parents")
    names = ["default"] + ["soup_"+str(i) for i in range(1,len(adapters)+1)]
    for name,path in zip(names[1:],adapters,strict=True):
        model.load_adapter(path, adapter_name=name, is_trainable=False)''')
soup=soup.replace('copy_soup(weight[row, col], *merged, chunk_elements=chunk_elements)','copy_uniform(weight[row, col], merged)')
assert 'copy_soup' not in soup
(HERE/'runtime/v23_soup.py').write_text(soup)
evaluate=base64.b64decode(parent['files']['scripts/v20_g1_evaluate.py']).decode()
needle='            model = merge_soup(model, soup_adapter)'
assert evaluate.count(needle)==1
evaluate=evaluate.replace(needle,'''            from v23_soup import parent_specs
            from v208_g1_eval_worker import locate_training
            import os
            adapters = [soup_adapter]
            for index, extra in enumerate(parent_specs(spec)[2:]):
                extra_training = locate_training(
                    "/kaggle/input", extra,
                    flat_destination=Path(settings["soup_training"]).parent / ("v281-extra-"+str(os.getpid())+"-"+str(index)))
                extra_adapter, _ = verify_fit_checkpoint(extra_training, settings["model"], extra)
                adapters.append(extra_adapter)
            model = merge_soup(model, adapters)''')
evaluate=evaluate.replace('"coefficients": [0.5, 0.5],','"coefficients": spec["soup"]["coefficients"],')
(HERE/'runtime/v20_g1_evaluate.py').write_text(evaluate)
for path in (HERE/'runtime').glob('*.py'): compile(path.read_text(),str(path),'exec')
print('Prepared scoped public/export merge sources; parent inference/controller code otherwise unchanged')
