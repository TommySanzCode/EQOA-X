from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
FRT=HERE.parent/'frontend_iteration5'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
paths=[FRT/'xbox/test_observer.cpp',FRT/'xbox/test_observer.hpp',FRT/'xbox/main.cpp',FRT/'xbox/movie_xbox.cpp',FRT/'xbox/tests/observer_host/verification.json']
test=json.loads(paths[-1].read_text())
assert test['checks']==47 and test['mismatches']==0 and test['observer_bytes']==128
for p in paths[:2]:assert sha(p)==test['source_pins'][str(p)]
cpp=paths[0].read_text();main=paths[2].read_text();movie=paths[3].read_text()
assert 'observer_play' not in cpp and 'observer_play' not in main
assert 'ObsMemory]=play.memory_state?play.memory_state:r.memory_state;'in cpp
assert main.index('observer_ui(report,storage_report,')>main.index('const auto present=')
assert 'if(ok)observer_movie_frame(visible);'in movie
report={'reviewer':'fidelity_next','status':'passed for final native observer publishing','scope':'passive telemetry writes and call placement only; NT API changes reviewed separately',
 'inputs':{str(p):sha(p)for p in paths},'host_checks':47,'target_executed_by_reviewer':False,
 'findings':[],
 'resolved_review_points':['UI and Play now publish in one even-sequence transaction after presentation result','ObsMemory now includes current Play memory node with Options fallback'],
 'limits':['Observer is 128 bytes/32 words, including its own sequence and counters; instrumentation adds execution time.',
 'Each native observer call writes only its own volatile array; const report arguments remain read-only.',
 'Movie frame count records successful transport presentations, including non-visible/blank events; it is not a decoder-frame count.',
 'A source node transition can occur after drawing its previous node. Wait one more successful frame before asserting next-node screenshot pixels.',
 'Host adapter review separately found paused-odd-sequence capture retries and signed options/play fields; these fixes belong to harness agent and are not certified by this native-source review.']}
(HERE/'OBSERVER_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'host_checks':47,'findings':0}))
