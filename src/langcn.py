#!/usr/bin/env python3
"""Textes chinois inatteignables quand la langue (XDATA 9122) est forcée à 1 (anglais).
Preuve : depuis chaque référence, remontée de tous les prédécesseurs ; si un seul chemin évite une branche « chinois »,
ou si une instruction n'a pas de prédécesseur connu, le texte est gardé. usage: langcn.py [image]"""
import sys,re
import fwmap
L3={0x02,0x12,0x10,0x20,0x30,0x43,0x53,0x63,0x75,0x85,0x90,0xb4,0xb5,0xd5}|set(range(0xb6,0xc0))
L2={0x05,0x15,0x24,0x25,0x34,0x35,0x40,0x42,0x44,0x45,0x50,0x52,0x54,0x55,0x60,0x62,0x64,0x65,0x70,0x72,0x74,0x80,0x82,0x86,0x87,0x92,0x94,0x95,0xa0,0xa2,0xa6,0xa7,0xb0,0xb2,0xc0,0xc2,0xc5,0xd0,0xd2,0xe5,0xf5,0x76,0x77}|set(range(0x78,0x80))|set(range(0x88,0x90))|set(range(0xa8,0xb0))|set(range(0xd8,0xe0))|set(range(1,256,16))|set(range(0x11,256,32))|set(range(1,256,32))
def ln(o): return 3 if o in L3 else 2 if o in L2 else 1
def han(t): return any('\u4e00'<=c<='\u9fff' for c in t)
class Img:
    def __init__(s,d):
        s.K={q:fwmap.flat(d,q) for q in range(3,22)}; s.G={}
    def graph(s,q):
        if q in s.G: return s.G[q]
        k=s.K[q]; a=0x4000; P={}; I=set(); call=set(); lang={}
        while a<0xfffd:
            o=k[a]; n=ln(o); I.add(a); nx=a+n; r=lambda x:x-256 if x>127 else x; t=[]
            if o==0x80: t=[nx+r(k[a+1])]
            elif o==0x02: t=[k[a+1]<<8|k[a+2]]
            elif o in(0x22,0x32,0x73): t=[]
            elif o&0x1f==1: t=[nx&0xf800|(o>>5)<<8|k[a+1]]
            else:
                t=[nx]
                if o in(0x40,0x50,0x60,0x70) or 0xd8<=o<=0xdf: t.append(nx+r(k[a+1]))
                elif o in(0x10,0x20,0x30,0xb4,0xb5,0xd5) or 0xb6<=o<=0xbf: t.append(nx+r(k[a+2]))
            if o==0x12: call.add(k[a+1]<<8|k[a+2])
            for x in t: P.setdefault(x,set()).add((a,'n' if x==nx else 'j'))
            a=nx
        # arêtes mortes avec 9122 = 1
        for m in re.finditer(rb'\x90\x91\x22\xe0',k[0x4000:]):
            a=m.start()+0x4004
            if k[a]==0xb4: lang[a]='n' if k[a+1]!=1 else 'j'; continue          # CJNE A,#v : suite = égal
            if k[a]!=0x64:
                b=a
                while k[b] in(0x7a,0x7b,0x79): b+=2
                if k[b]!=0x64: continue
                a=b
            v=k[a+1]; b=a+2
            while k[b] in(0x7a,0x7b,0x79): b+=2
            if k[b] in(0x60,0x70): lang[b]={(0x60,True):'n',(0x60,False):'j',(0x70,True):'j',(0x70,False):'n'}[k[b],v==1]
        # autres points d'entrée : tables d'aiguillage rangées après l'appel (adresse + valeur, fin 0000 + défaut)...
        ent=set(call)
        for m in re.finditer(rb'[\x02\x12](\x29\xc2|\x29\xe8|\x2a\x15)',k[0x4000:]):
            n={0x29c2:3,0x29e8:4,0x2a15:6}[int.from_bytes(m[1],'big')]; b=m.start()+0x4003
            while k[b]|k[b+1] and b<0xfff0: ent.add(k[b]<<8|k[b+1]); b+=n
            ent.add(k[b+2]<<8|k[b+3])
        # ... et relais inter-banques du commun : MOV DPTR,#cible ; LJMP routine (MOV BB,PSBANK ; MOV PSBANK,#banque)
        c=s.K[3]
        for p in range(0x1000,0x3ff8):
            if c[p]==0x90 and c[p+3]==0x02:
                t=c[p+4]<<8|c[p+5]
                if c[t:t+5]==b'\x85\x96\xbb\x75\x96' and c[t+5]!=q: continue
                ent.add(c[p+1]<<8|c[p+2])
        s.G[q]=(P,I,ent,lang); return s.G[q]
    def dead(s,q,x):
        """vrai si l'adresse x n'est atteignable que par une branche chinoise"""
        if q==3 and x<0x4000: return False
        P,I,ent,lang=s.graph(q)
        if x not in I: return False
        seen=set(); st=[x]
        while st:
            a=st.pop()
            if a in seen: continue
            seen.add(a)
            if a in ent or a not in P or len(seen)>4000: s.last=a; return False
            for p,e in P[a]:
                if lang.get(p)==e: continue
                st.append(p)
        return True
    def texts(s,q):
        k=s.K[q]
        for m in re.finditer(rb'(?<=\x00)[\x09\x0a\x0d\x20-\x7e\xe2-\xef\x80-\xbf]{3,}(?=\x00)',k[0x4000:]):
            try: t=m.group().decode('utf-8')
            except UnicodeDecodeError: continue
            if han(t) and all(ord(c)<128 or '\u3000'<=c<='\u9fff' or '\uff00'<=c<='\uffef' for c in t): yield m.start()+0x4000,t
    def scan(s):
        """[(banque, adresse, longueur, texte, raison de garder ou None)]"""
        k3=s.K[3]; out=[]
        i=k3.index(b'\x8c\x30\x8e',0x6439); cn=k3[i+2:i+2+633]                       # table chinoise (init 8C30)
        for q in s.K:
            for a,t in s.texts(q):
                ptr=bytes([0x81+q,a>>8,a&255]); why=None; n=0
                for p,k in s.K.items():
                    for m in re.finditer(re.escape(bytes([0x7a,a>>8,0x79,a&255])),k if p==3 else k[0x4000:]):
                        x=m.start()+(0 if p==3 else 0x4000); y=x; tag=None
                        while y>x-24 and tag is None:
                            y-=1
                            if k[y]==0x7b and (y in s.graph(p)[1] or y<0x4000): tag=k[y+1]
                        if tag is not None and tag!=0x81+q: continue
                        n+=1
                        if not s.dead(p,x): why='réf %d:%04X via %04X'%(p,x,getattr(s,'last',0))
                init=[m.start()+0x6439 for m in re.finditer(re.escape(ptr),k3[0x6439:0x7200])]
                for x in init:
                    n+=1
                    if not i<=x<i+2+len(cn): why='table hors chinois 3:%04X'%x
                if not n: why='sans référence trouvée'
                out.append((q,a,len(t.encode()),t,why))
        return out
if __name__=='__main__':
    r=Img(open(sys.argv[1],'rb').read()).scan()
    for q in sorted({x[0] for x in r}):
        A=[x for x in r if x[0]==q and not x[4]]; B=[x for x in r if x[0]==q and x[4]]
        print('banque %d : %d textes effaçables (%d o), %d gardés (%d o)'%(q,len(A),sum(x[2] for x in A),len(B),sum(x[2] for x in B)))
        for _,a,n,t,w in B: print('   %04X %4d %s | %s'%(a,n,w,t.strip()[:60].replace('\n','~')))
    print('total effaçable',sum(x[2] for x in r if not x[4]),'gardé',sum(x[2] for x in r if x[4]))
