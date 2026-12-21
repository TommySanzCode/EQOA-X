"""Conditional object-image capacity for the exact original initial scene."""
from pathlib import Path
import collections,hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def main():
    scene_path=BASE/'scene_construction_contract/probe.json';metadata_path=BASE/'widget_factory_contract/metadata.json'
    scene=json.loads(scene_path.read_text());metadata=json.loads(metadata_path.read_text());classes={r['id']:r for r in metadata['classes']}
    mapping={0x1513b4:0x1c2d08,0x161d24:0x1c6400,0x166958:0x1c7478}
    counts=collections.Counter(mapping[n['factory']]for n in scene['nodes'])
    assert len(scene['nodes'])==44 and counts=={0x1c2d08:10,0x1c6400:10,0x1c7478:24}
    assert not any(p['key']==0x21 for n in scene['nodes']for p in n['properties'])
    core=classes[0x1c28b0];flag=[p for p in core['entries']if p['key']==0x21]
    assert len(flag)==1 and flag[0]['offset']==8 and flag[0]['has_default']==1 and flag[0]['default_bits']==0
    assert not any(p['offset']==8 for c in classes.values()if c['id']!=core['id']for p in c['entries'])
    counts[0x1c7478]+=counts[0x1c6400];counts[0x1c37d8]+=counts[0x1c6400]
    rows=[dict(class_id=cls,name=classes[cls]['name'],count=n,object_bytes=classes[cls]['object_bytes'],total_bytes=n*classes[cls]['object_bytes'])for cls,n in sorted(counts.items())]
    report=dict(scope='Conditional on all44 original scene creation requests and their20 private Button children completing. Excludes existing root, strings, fonts, callback nodes, tasks, animation, backing render buffers and global resources; this is not a measured native heap usage.',objects=sum(counts.values()),object_image_bytes=sum(r['total_bytes']for r in rows),classes=rows,source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(scene_path,metadata_path,Path(__file__),BASE/'factory_lifecycle_contract/original_children.py')})
    (HERE/'scene_bound.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(objects=report['objects'],object_image_bytes=report['object_image_bytes'])))
if __name__=='__main__':main()
