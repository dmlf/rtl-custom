#!/usr/bin/env python3
"""Vraie correspondance fichier <-> CPU du firmware OEM RTL8372.
common : CPU 0x1000-0x3fff = file 0x14 + (cpu-0x1000)   (CPU 0x0000-0x0fff : chargeur, absent de l'image)
flash  : flash F >= 0x1c000 = file 0x3012 + (F-0x1c000) ; 2e en-tête OEM en flash 0x1d000 (file 0x4012, 0x14 o)
banque : PSBANK=p, CPU 0x4000-0xffff = flash (p-1)*0xc000 + cpu   (testé sur les stubs par `check`)
usage: fwmap.py flat image psbank sortie   |  fwmap.py off psbank cpu  |  fwmap.py check image
"""
import sys
def off(p,c):
    if c<0x4000: return 0x14+c-0x1000 if 0x1000<=c<0x3ffe else None
    F=(p-1)*0xc000+c; f=0x3012+F-0x1c000
    return f if f>=0x3012 else None
def flat(d,p):
    o=bytearray(b'\xff'*0x10000)
    for c in range(0x1000,0x10000):
        f=off(p,c)
        if f is not None and f<len(d): o[c]=d[f]
    return bytes(o)
def stubs(d):
    """stubs MOV DPTR,#cible / LJMP trampoline ; trampoline = MOV BBh,PSBANK ; MOV PSBANK,#p"""
    c=flat(d,3)[:0x4000]; r=[]
    for i in range(0x1000,0x3ffa):
        if c[i]==0x90 and c[i+3]==2:
            t=c[i+4]<<8|c[i+5]
            if c[t:t+5]==b'\x85\x96\xbb\x75\x96': r.append((i,c[t+5],c[i+1]<<8|c[i+2]))
    return r
def check(d):
    for delta in (0,1,2):
        ok=n=0
        for a,p,t in stubs(d):
            f=off(p+1-delta,t); n+=1
            if f and f<len(d) and (d[f-1] in(0x22,) or d[f-3]==2 or d[f-2]==0x80 or t==0x4000): ok+=1
        print('flash=(p-%d)*0xc000+cpu : %d/%d cibles précédées de RET/LJMP/SJMP'%(delta,ok,n))
if __name__=='__main__':
    if sys.argv[1]=='check': check(open(sys.argv[2],'rb').read()); sys.exit()
    if sys.argv[1]=='flat': open(sys.argv[4],'wb').write(flat(open(sys.argv[2],'rb').read(),int(sys.argv[3],0)))
    else: print(hex(off(int(sys.argv[2],0),int(sys.argv[3],16))))
