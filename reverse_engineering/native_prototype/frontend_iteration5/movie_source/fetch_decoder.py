"""Fetch the public libmpeg2 release from VideoLAN; keep it local and pinned."""
from pathlib import Path,PurePosixPath
import hashlib,io,json,tarfile,urllib.request
HERE=Path(__file__).resolve().parent
URL='https://download.videolan.org/contrib/libmpeg2/libmpeg2-0.5.1.tar.gz'
def main():
    archive=HERE/'libmpeg2-0.5.1.tar.gz'
    if archive.exists():data=archive.read_bytes()
    else:
        with urllib.request.urlopen(URL,timeout=30) as response:data=response.read(2*1024*1024)
        assert len(data)==524776,'Unexpected upstream archive length'
        archive.write_bytes(data)
    root=HERE/'decoder_vendor';root.mkdir(exist_ok=True);records={}
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
        for member in tar.getmembers():
            path=PurePosixPath(member.name)
            assert not path.is_absolute() and '..' not in path.parts and path.parts[0]=='libmpeg2-0.5.1'
            target=root.joinpath(*path.parts).resolve();assert target.is_relative_to(root.resolve())
            if member.isdir():target.mkdir(parents=True,exist_ok=True);continue
            assert member.isfile() and member.size<2*1024*1024,'Only bounded regular source files are accepted'
            payload=tar.extractfile(member).read();assert len(payload)==member.size
            target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists():assert target.read_bytes()==payload,'Existing upstream file changed'
            else:target.write_bytes(payload)
            records[str(path)]={'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
    report={'upstream_home':'https://libmpeg2.sourceforge.io/','download':URL,'archive_bytes':len(data),'archive_sha256':hashlib.sha256(data).hexdigest(),'files':records,'executed_upstream_scripts':False}
    (HERE/'decoder_download.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='files'}))
if __name__=='__main__':main()
