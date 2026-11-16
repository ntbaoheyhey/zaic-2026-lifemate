"""Supply the second pinned soup input to the unchanged inference exporter."""
import json
import sys
from pathlib import Path


def bake_with_second(settings, *, bake, locate, second_spec, inputs, destination):
    if 'soup' not in settings['fit_spec']:
        return bake(settings)
    second = second_spec(settings['fit_spec'])
    training = locate(inputs, second, flat_destination=destination)
    augmented = dict(settings, soup_training=str(training))
    return bake(augmented)


def main():
    import v22_release_qualify
    import v24_release_worker
    from v23_soup import second_spec
    from v208_g1_eval_worker import locate_training

    plan = json.loads(Path(sys.argv[sys.argv.index('--plan') + 1]).read_text())
    assert plan['mode'] == 'merge' and plan['training'] is False
    assert plan['job'].startswith('v27b-') and plan['session'] == 'V27'
    original = v22_release_qualify.bake

    def composed(settings):
        return bake_with_second(
            settings, bake=original, locate=locate_training, second_spec=second_spec,
            inputs=Path('/kaggle/input'),
            destination=Path('/kaggle/temp') / (plan['job'] + '-second-training'))

    v22_release_qualify.bake = composed
    try:
        v24_release_worker.main()
    finally:
        v22_release_qualify.bake = original
    if 'soup' in plan['spec']:
        result_path = Path('/kaggle/working/merge-result.json')
        result = json.loads(result_path.read_text())
        receipt = json.loads(Path('/kaggle/working/release/package/models/llm/merge-receipt.json').read_text())
        assert receipt['embedding']['soup'] == {
            'method': 'uniform-merged-weights', 'coefficients': plan['spec']['soup']['coefficients']}
        second = second_spec(plan['spec'])
        result['provenance']['soup_second'] = second
        from v23_soup import parent_specs
        result['provenance']['soup_parents'] = parent_specs(plan['spec'])
        result['provenance']['soup_coefficients'] = plan['spec']['soup']['coefficients']
        v24_release_worker.write_json(result_path, result)


if __name__ == '__main__':
    main()
