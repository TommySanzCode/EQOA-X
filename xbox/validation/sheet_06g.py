"""Create a local results page with the checked Xbox captures beside it."""
import json
from pathlib import Path
from report_graphics import BUILDS,check,read,digest

SOURCE=Path(__file__).parent/'field_report'
BUILD=BUILDS/'Build-06g'


def compact(report):
    motion=report['motion']
    coverage={k:motion['coverage'][k] for k in ('outside','all','menus_and_loading')}
    check(not motion['unmeasured_poll_gaps'] and not coverage['all']['errors'],'Missing frames')
    for test in report['fixed']['display'].values():
        check(len(test['cameras'])==14 and test['steps']==560 and
              all(len(c['strips'])==2 for c in test['cameras']),'Incomplete timing data')
    return dict(images=report['images'],fixed=report['fixed'],mixed=report['mixed'],repair=report['repair'],
                motion=dict(coverage=coverage,**{k:motion[k] for k in ('walks','crossings','headings','areas')}),
                display=dict(groups=report['display']['groups']),release=report['package'],
                traffic=report['traffic']['movement']['moving'])


def page(result):
    root=BUILD/'Test-Results'
    check(len(result['images'])==58 and len(result['repair']['images'])==9,'Missing photos')
    for i,img in enumerate(result['images']):
        check(img['file']==f'view-{i:02d}.png' and digest(root/img['file'])==img['sha256'],'Changed photo')
    for i,img in enumerate(result['repair']['images']):
        for side in ('before','after'):
            check(img[side]==f'repair-{i}-{side}.png' and digest(root/img[side])==img[side+'_hash'],
                  'Unexpected repair image')
    out=(SOURCE/'page_06g.html').read_text(encoding='utf-8')
    for k,file in {'__STYLE__':'page.css','__READER__':'session.js','__APP__':'main_06g.js'}.items():
        check(out.count(k)==1,'Missing '+k)
        out=out.replace(k,(SOURCE/file).read_text(encoding='utf-8'))
    encoded=json.dumps(compact(result),allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    check(out.count('__DATA__')==1,'Unexpected template')
    assembled=out.replace('__DATA__',encoded)
    check(not any(x in assembled for x in ('https://','http://','fetch(','WebSocket','localStorage',
              'sessionStorage','sendBeacon','C:\\',Path.home().name.casefold(),'10.0.2.2')),'Unexpected outside dependency')
    return assembled


if __name__=='__main__':
    out=BUILD/'Test-Results/index.html'
    result=read(out.with_name('graphics.json'))
    raw=page(result)
    out.write_text(raw,encoding='utf-8',newline='\n')
    check(raw==out.read_text(encoding='utf-8'),'Page verification failed')
    print('Saved',len(raw),'characters',out)
