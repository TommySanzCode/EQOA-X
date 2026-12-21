"""Save bounded static source evidence for startup readiness and frame cadence."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
FROZEN=ROOT/'native_prototype/front_end_fidelity'
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    groups=[('SETUP',0x400000,FROZEN/'source_work/decompiled_callbacks',
             [0x401000,0x401658,0x414770,0x4148b8,0x414fd8]),
            ('SUPPORT',0x800000,ROOT/'decompiled/client_engine',
             [0x804700,0x8047c0,0x8047f8,0x81c420,0x81c4e8,0x81c6d0])]
    evidence=[];parts=[]
    for module,base,folder,addresses in groups:
        source=(folder/'decompiled.c').read_text(encoding='utf-8')
        table={}
        for row in (folder/'functions.tsv').read_text(encoding='utf-8').splitlines():
            values=row.split('\t')
            try:table[int(values[0],16)]=(values[1],int(values[2]))
            except (ValueError,IndexError):continue
        rawpath=ROOT/'module_research/recovered_AUT'/f'{module}.REL';raw=rawpath.read_bytes()
        for addr in addresses:
            name,size=table[addr];offset=addr-base;data=raw[offset:offset+size]
            assert len(data)==size
            marker=f'/* ===== {addr:08x} '
            begin=source.index(marker);end=source.find('/* ===== ',begin+len(marker))
            if end<0:end=len(source)
            part=source[begin:end].rstrip()+'\n'
            parts.append(part)
            evidence.append({'module':module,'analysis_address':hex(addr),'rel_offset':hex(offset),
                             'name':name,'bytes':size,'sha256':sha(data),'bytes_hex':data.hex(),
                             'rel_sha256':sha(raw),'pseudocode_sha256':sha(part.encode())})
    (HERE/'platform_source.c').write_text('/* Static evidence only; never compiled or executed. */\n\n'+'\n'.join(parts),encoding='utf-8')
    report={'scope':'Static readiness / timing evidence; no original execution', 'functions':evidence,
            'facts':{'logical_viewport':[640,448], 'initial_pad_vblank_samples':30,
                     'ready_initial':False,'ready_requires':'McErr/message progression plus VIMemCardStatus()==0',
                     'after_endscene_timer_delta':18,'timer_increment':2,'timer_mode_hex':'0x5c1',
                     'timer_target_hex':'0x493e','flip_waits_vblank':True},
            'limits':'Xbox centered640x448-in640x480 presentation and millisecond scheduling are target mappings. '
                     'Source timer register settings are preserved as evidence; actual source/target cadence was not measured.'}
    vendor_files=('lib/usb/libusbohci_xbox/usbh_xbox.c','lib/usb/libusbohci_xbox/xid_driver.c',
                  'lib/usb/libusbohci_xbox/xid_driver.h','lib/usb/libusbohci/src_core/ohci.c',
                  'lib/usb/libusbohci/src_core/hub.c','lib/xboxkrnl/xboxkrnl.h')
    report['installed_xid_callback_model']={
        'files':{name:sha((ROOT/'vendor/nxdk'/name).read_bytes()) for name in vendor_files},
        'completion':'usbh_xbox ISR queues a KDPC; dpcRoutine calls OHCI_IRQHandler; OHCI invokes UTR func',
        'disconnect':'hub polling invokes driver disconnect; XID cancels and frees UTRs before user disconnect callback then device recycling',
        'platform_guard':'Short selected-device/UID/validity publication transitions are guarded at DPC level on the single-processor Xbox',
        'runtime_observed':False}
    (HERE/'platform_source.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'functions':len(evidence),'source_bytes':sum(v['bytes'] for v in evidence)},indent=2))
if __name__=='__main__':main()
