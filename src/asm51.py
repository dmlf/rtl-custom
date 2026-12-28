#!/usr/bin/env python3
"""Petit assembleur 8051 deux passes (texte -> octets), pour tools/build_fw.py. Nombres en hexadécimal.
Directives : `nom:` étiquette, `db 01 02`, `ds "texte"` (échappements Python, terminé par 0), `=nom valeur`."""
import re
SFR=dict(ACC=0xe0,B=0xf0,DPL=0x82,DPH=0x83)
def asm(src,org,sym=()):
    L=dict(sym)
    for final in (0,1):
        pc=org; out=bytearray(); lst=[]
        def val(x):
            m=re.fullmatch(r'([<>]?)(.+)',x); h,x=m.groups()
            if re.fullmatch(r"'.'",x): v=ord(x[1])
            elif x in L: v=L[x]
            elif re.fullmatch(r'[0-9A-Fa-f]+',x): v=int(x,16)
            elif final: raise ValueError('symbole inconnu '+x)
            else: v=org
            return v>>8 if h=='>' else v&255 if h=='<' else v
        def w(v): return [v>>8&255,v&255]
        for raw in src.splitlines():
            m=re.match(r'\s*ds\s+"(.*)"\s*$',raw)
            if m: b=list(m.group(1).encode().decode('unicode_escape').encode('latin1'))+[0]; ln='ds'
            else:
                ln=raw.split(';')[0].strip()
                if not ln: continue
                if ln[0]=='=': k,v=ln[1:].split(); L[k]=val(v); continue
                if ln.endswith(':'): L[ln[:-1]]=pc; lst.append((pc,b'',ln)); continue
                op,_,r=ln.partition(' '); a=[x.strip() for x in r.split(',')] if r else []; op=op.lower()
                def rel(n,x):
                    d=val(x)-(pc+n)
                    if final and not -128<=d<=127: raise ValueError('saut trop long '+ln)
                    return d&255
                R=lambda x: int(x[1]) if re.fullmatch(r'R[0-7]',x) else None
                im=lambda x: val(x[1:]) if x[0]=='#' else None
                def byte(x):
                    v=im(x)
                    if final and not 0<=v<=255: raise ValueError('octet '+ln)
                    return v&255
                if op=='db': b=[int(x,16) for x in r.split()]
                elif op in('ljmp','lcall'): b=[2 if op=='ljmp' else 0x12]+w(val(a[0]))
                elif op in('ret','nop'): b=[0x22 if op=='ret' else 0]
                elif op in('jz','jnz','jc','jnc','sjmp'): b=[dict(jz=0x60,jnz=0x70,jc=0x40,jnc=0x50,sjmp=0x80)[op],rel(2,a[0])]
                elif op=='cjne': b=[0xb4 if a[0]=='A' else 0xb8+R(a[0]),byte(a[1]),rel(3,a[2])]
                elif op=='djnz': b=[0xd8+R(a[0]),rel(2,a[1])]
                elif op=='movx': b=[0xe0 if a[0]=='A' else 0xf0]
                elif op in('push','pop'): b=[0xc0 if op=='push' else 0xd0, R(a[0]) if R(a[0]) is not None else SFR[a[0]]]
                elif op=='inc': b=[0xa3 if a[0]=='DPTR' else 4 if a[0]=='A' else 8+R(a[0])]
                elif op=='dec': b=[0x14 if a[0]=='A' else 0x18+R(a[0])]
                elif op in('clr','cpl','setb'): b=[{'clrA':0xe4,'clrC':0xc3,'cplA':0xf4,'setbC':0xd3}[op+a[0]]]
                elif op=='mul': b=[0xa4]
                elif op in('add','addc','subb','orl','anl','xrl'):
                    k=dict(add=2,addc=3,orl=4,anl=5,xrl=6,subb=9)[op]<<4
                    b=[k|4,byte(a[1])] if a[1][0]=='#' else [k|8|R(a[1])] if R(a[1]) is not None else [k|5,SFR[a[1]]]
                elif op=='mov':
                    d,s=a
                    if d=='DPTR': b=[0x90]+w(im(s))
                    elif d=='A': b=[0x74,byte(s)] if s[0]=='#' else [0xe8+R(s)] if R(s) is not None else [0xe5,SFR[s]]
                    elif d in SFR: b=[0x75,SFR[d],byte(s)] if s[0]=='#' else [0xf5,SFR[d]]
                    elif s=='A': b=[0xf8+R(d)]
                    elif s[0]=='#': b=[0x78+R(d),byte(s)]
                    else: b=[0xa8+R(d),R(s)]     # Rn,Rm par adresse directe : banque de registres 0
                else: raise ValueError(raw)
            lst.append((pc,bytes(b),ln if ln!='ds' else raw.strip()[:70])); out+=bytes(b); pc+=len(b)
    return bytes(out),L,lst
