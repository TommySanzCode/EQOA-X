"""Generate a multi-resolution Windows icon from the two strokes of the X."""
from pathlib import Path
from struct import pack
from zlib import compress, crc32


def pixel(x, y):
    # Rounded square. The slot on each side separates the interlocking strokes.
    if max(abs(x)-10, 0)**2+max(abs(y)-10, 0)**2 > 5.5**2:
        return 0,0,0,0
    if abs(y)<9.5 and abs(x)<10.5:
        if abs(x+y*.84)<3.3:
            return 185,232,126,255
        if abs(x-y*.84)<3.3 and abs(x+y*.84)>5:
            return 241,249,237,255
    return 25,37,32,255


def chunk(kind, data):
    return pack('>I',len(data))+kind+data+pack('>I',crc32(kind+data))


def png(size):
    raw=bytearray()
    n=max(2,128//size)
    scale=32/(size*n)
    for y in range(size):
        raw.append(0)
        for x in range(size):
            samples=[pixel((x*n+i+.5)*scale-16,(y*n+j+.5)*scale-16) for j in range(n) for i in range(n)]
            count=sum(a!=0 for _,_,_,a in samples)
            raw.extend(round(sum(c)/max(count,1)) for c in list(zip(*samples))[:3])
            raw.append(round(count*255/(n*n)))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',pack('>IIBBBBB',size,size,8,6,0,0,0))
            +chunk(b'IDAT',compress(raw,9))+chunk(b'IEND',b''))


def main():
    sizes=(16,20,24,32,40,48,64,128,256)
    entries=bytearray(pack('<HHH',0,1,len(sizes)))
    images=bytearray()
    for size in sizes:
        image=png(size)
        entries+=pack('<BBBBHHII',size%256,size%256,0,0,1,32,len(image),6+len(sizes)*16+len(images))
        images+=image
    Path(__file__).with_name('eqoax.ico').write_bytes(entries+images)


if __name__=='__main__':
    main()
