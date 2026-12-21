"""Run after the shared-code owner confirms final host/source review and freeze."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    units={'main':'main.cpp','xbox_pad':'xbox_pad.cpp','options':'../native/options.cpp',
           'ui_geometry':'../native/ui_geometry.cpp','renderer':'../native/renderer.cpp',
           'runtime':'../native/runtime.cpp','assets':'../assets/assets.cpp',
           'title_animation':'../../front_end_fidelity/native/title_animation.cpp'}
    paths=list((PROJECT/'native').glob('*.hpp'))+list((PROJECT/'native').glob('*.cpp'))
    paths+=[PROJECT/'assets/assets.hpp',PROJECT/'assets/assets.cpp',PROJECT/'assets/packed_assets.json']
    for name in ('title_animation.hpp','title_animation.cpp','title_animation_tables.hpp',
                 'title_input.hpp','title_layout.hpp','title_font_metrics.hpp','title_rng.hpp'):
        paths.append(PROJECT.parent/'front_end_fidelity/native'/name)
    for name in ('host_test/verification.json','tests/options_host/verification.json',
                 'asset_work/geometry_validation.json','asset_work/packed_verification.json',
                 'xbox/host_test/verification.json'):
        paths.append(PROJECT/name)
    inputs={}
    for path in paths:
        assert path.is_file(),str(path)
        # Include the immutable previous helpers by an explicit relative path.
        if path.is_relative_to(PROJECT):relative=path.relative_to(PROJECT).as_posix()
        else:relative='../front_end_fidelity/'+path.relative_to(PROJECT.parent/'front_end_fidelity').as_posix()
        inputs[relative]=sha(path)
    report={'build_id':'FRT1-20260911-A','host_tests_and_owner_review_complete':True,
            'independent_runtime_review_pending_at_build':False,
            'scope':'Root confirmed final shared source, host/visual checks and independent source reviews frozen. Controller mapping/XID publication review passed. No hardware validation.',
            'translation_units':units,'inputs':inputs}
    (HERE/'pins.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'pinned_inputs':len(inputs),'translation_units':len(units)},indent=2))
if __name__=='__main__':main()
