"""Build a network-free portable report from verified 06f JSON and local assets."""
import json
from pathlib import Path
from report_graphics import BUILDS,check,read,digest

SOURCE=Path(__file__).parent/'field_report'
BUILD=BUILDS/'Build-06f'


def compact(report):
    motion=report['motion']
    coverage={key:motion['coverage'][key] for key in ('outside','all','menus_and_loading')}
    display={k:report['fixed']['display'][k] for k in ('154','155')}
    for item in display.values():
        check(len(item['cameras'])==14 and all(len(c['strips'])==2 for c in item['cameras']),
              'Missing display samples')
    check(not motion['unmeasured_poll_gaps'] and not coverage['all']['errors'],'Invalid coverage')
    return dict(images=report['images'],fixed=dict(display=display,images=report['fixed']['images'],
                regions=report['fixed']['regions']),motion=dict(coverage=coverage,
                **{k:motion[k] for k in ('walks','crossings','headings','areas')}),
                display=dict(groups=report['display']['groups']),release=report['package'])


def page(result):
    root=BUILD/'Test-Results'
    check(len(result['images'])==30,'Missing photos')
    for i,img in enumerate(result['images']):
        check(img['file']==f'view-{i:02d}.png' and digest(root/img['file'])==img['sha256'],'Changed photo')
    out=(SOURCE/'page.html').read_text(encoding='utf-8')
    parts={'__STYLE__':'page.css','__APP__':'main.js','__READER__':'session.js'}
    for k,file in parts.items():
        check(out.count(k)==1,'Missing part '+k)
        out=out.replace(k,(SOURCE/file).read_text(encoding='utf-8'))
    encoded=json.dumps(compact(result),allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    check(out.count('__DATA__')==1,'Unexpected template')
    page=out.replace('__DATA__',encoded)
    check(not any(x in page for x in ('https://','http://','fetch(','WebSocket','localStorage',
              'sessionStorage','sendBeacon','C:\\',Path.home().name.casefold(),'10.0.2.2')),'Unexpected outside dependency')
    return page


if __name__=='__main__':
    out=BUILD/'Test-Results/index.html'
    result=read(out.with_name('graphics.json'))
    raw=page(result)
    out.write_text(raw,encoding='utf-8',newline='\n')
    check(raw==out.read_text(encoding='utf-8'),'Page did not save')
    print('Saved',len(raw),'characters',out)
