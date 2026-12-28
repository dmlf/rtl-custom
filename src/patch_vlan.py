#!/usr/bin/env python3
"""Voie 3 : filtre VLAN d'admin pour POE-2G04210GSMX V1.9.1 (hors ligne, ne flashe rien).
usage: patch_vlan.py image_origine image_patchee
Refuse toute image autre que l'originale attendue."""
import sys,struct,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fwmap
SRC='ed05b309b8ba98a38037e4d30ed656448b41505a854ba9ed46c24cc99d9b944b'
BANK=3; ORG=0xFE10
TBL_IP,TBL_ARP=0x9602,0x9606            # entrées (adresse, ethertype) de la table de saut
CASE_IP,CASE_ARP,RET0=0x9616,0x97A5,0x9898
LD3,LD3X,LDB=0x28FF,0x2928,0x2469       # bibliothèque Keil : charge pointeur / octet
PBUF,RXVID,CFG=0x800D,0xB2C2,0x7397     # CFG = cache config 0x7386 + 0x11 (champ MAC inutilisé)

def w(v): return bytes([v>>8,v&255])
class A:
    def __init__(s,org): s.o=org; s.b=bytearray(); s.l={}; s.f=[]; s.lst=[]
    def e(s,h,txt=''): s.lst.append((s.o+len(s.b),len(h)//1 if isinstance(h,bytes) else len(bytes.fromhex(h)),txt)); s.b+=h if isinstance(h,bytes) else bytes.fromhex(h)
    def L(s,n): s.l[n]=s.o+len(s.b); s.lst.append((s.o+len(s.b),0,n+':'))
    def rel(s,op,n,txt): s.e(bytes.fromhex(op)+b'\0',txt+' '+n); s.f.append((len(s.b)-1,n,'r'))
    def abs(s,op,n,txt): s.e(bytes([op])+b'\0\0',txt+' '+n); s.f.append((len(s.b)-2,n,'a'))
    def done(s):
        for p,n,k in s.f:
            t=s.l[n]
            if k=='a': s.b[p:p+2]=w(t)
            else:
                d=t-(s.o+p+1); assert -128<=d<=127,n; s.b[p]=d&255
        return bytes(s.b)
def code():
    a=A(ORG); lcall=lambda t,c: a.e(b'\x12'+w(t),'LCALL %04X  ; %s'%(t,c)); dptr=lambda t,c: a.e(b'\x90'+w(t),'MOV DPTR,#%04X ; %s'%(t,c))
    def add(n): a.e('e9','MOV A,R1'); a.e(bytes([0x24,n]),'ADD A,#%02X'%n); a.e('f9','MOV R1,A'); a.e('e4','CLR A'); a.e('3a','ADDC A,R2'); a.e('fa','MOV R2,A')
    a.L('hook_ip')
    dptr(PBUF,'pointeur pbuf'); lcall(LD3,'R3:R2:R1 = pbuf'); add(0x0E); lcall(LD3X,'= début de trame (tags retirés)')
    add(0x17); lcall(LDB,'A = protocole IPv4 (14+9)')
    a.e('6402','XRL A,#02    ; IGMP'); a.rel('60','ip_ok','JZ')
    a.abs(0x12,'check','LCALL'); a.rel('40','drop','JC')
    a.L('ip_ok'); a.e(b'\x02'+w(CASE_IP),'LJMP %04X  ; suite IPv4 d\'origine'%CASE_IP)
    a.L('hook_arp'); a.abs(0x12,'check','LCALL'); a.rel('40','drop','JC')
    a.e(b'\x02'+w(CASE_ARP),'LJMP %04X  ; suite ARP d\'origine'%CASE_ARP)
    a.L('drop'); a.e(b'\x02'+w(RET0),'LJMP %04X  ; return 0 (trame consommée)'%RET0)
    a.L('check')   # C=1 : jeter
    dptr(CFG,"'M','V',vid_h,vid_l,~vid_h,~vid_l")
    a.e('e0','MOVX A,@DPTR'); a.e('644d',"XRL A,#'M'"); a.rel('70','pass','JNZ')
    a.e('a3','INC DPTR'); a.e('e0','MOVX A,@DPTR'); a.e('6456',"XRL A,#'V'"); a.rel('70','pass','JNZ')
    a.e('a3','INC DPTR'); a.e('e0','MOVX A,@DPTR'); a.e('fe','MOV R6,A')
    a.e('a3','INC DPTR'); a.e('e0','MOVX A,@DPTR'); a.e('ff','MOV R7,A')
    for r,n in (('6e','R6'),('6f','R7')):
        a.e('a3','INC DPTR'); a.e('e0','MOVX A,@DPTR'); a.e('f4','CPL A'); a.e(r,'XRL A,'+n); a.rel('70','pass','JNZ')
    a.e('ee','MOV A,R6'); a.e('54f0','ANL A,#F0'); a.rel('70','pass','JNZ')       # > 4095
    a.e('ee','MOV A,R6'); a.e('4f','ORL A,R7'); a.rel('60','pass','JZ')           # 0 = désactivé
    a.e('ee','MOV A,R6'); a.e('640f','XRL A,#0F'); a.rel('70','cmp','JNZ')
    a.e('ef','MOV A,R7'); a.e('f4','CPL A'); a.rel('60','pass','JZ')              # 4095 réservé
    a.L('cmp'); dptr(RXVID,'VLAN reçu')
    a.e('e0','MOVX A,@DPTR'); a.e('6e','XRL A,R6'); a.rel('70','bad','JNZ')
    a.e('a3','INC DPTR'); a.e('e0','MOVX A,@DPTR'); a.e('6f','XRL A,R7'); a.rel('60','pass','JZ')
    a.L('bad'); dptr(RXVID,"les émissions restent dans le VLAN d'admin")
    a.e('ee','MOV A,R6'); a.e('f0','MOVX @DPTR,A'); a.e('a3','INC DPTR'); a.e('ef','MOV A,R7'); a.e('f0','MOVX @DPTR,A')
    a.e('d3','SETB C'); a.e('22','RET')
    a.L('pass'); a.e('c3','CLR C'); a.e('22','RET')
    return a,a.done()
def fix_sums(b):
    n=struct.unpack('>I',b[4:8])[0]; assert 20+n==len(b)
    pay=bytearray(b[20:]); pay[0x4012-20:0x4012]=b'\xff'*20
    b[12:16]=struct.pack('>I',sum(pay)&0xffffffff)
    b[8:12]=b'\0'*4; b[8:12]=struct.pack('>I',sum(b[:20]))
    b[0x4012:0x4026]=b[:20]
def patch(src):
    b=bytearray(src); a,c=code(); log=[]
    def put(cpu,old,new,why):
        f=fwmap.off(BANK,cpu); assert b[f:f+len(old)]==old,(hex(cpu),b[f:f+len(old)].hex()); b[f:f+len(new)]=new; log.append((f,cpu,old,new,why))
    put(TBL_IP,w(CASE_IP)+w(0x0800),w(a.l['hook_ip'])+w(0x0800),'table : IPv4')
    put(TBL_ARP,w(CASE_ARP)+w(0x0806),w(a.l['hook_arp'])+w(0x0806),'table : ARP')
    put(ORG,b'\0'*len(c),c,'code du filtre (était : remplissage 00)')
    fix_sums(b); return bytes(b),log,a
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read(); assert hashlib.sha256(d).hexdigest()==SRC,'image inattendue'
    t=bytearray(d); fix_sums(t); assert bytes(t)==d; print('contrôle : recalcul des sommes sur l\'original = identique')
    o,log,a=patch(d); open(sys.argv[2],'wb').write(o)
    for f,c,x,y,why in log: print('file 0x%05x  CPU %d:%04X  %s\n   avant %s\n   après %s'%(f,BANK,c,why,x.hex(' ') if len(x)<9 else '00 x %d'%len(x),y.hex(' ')))
    print('en-tête avant',d[:20].hex(' ')); print('en-tête après',o[:20].hex(' '),'(recopié à 0x4012)')
    diff=[i for i in range(len(d)) if d[i]!=o[i]]; print('octets différents :',len(diff))
    print('SHA-256',hashlib.sha256(o).hexdigest())
    print('--- listing')
    for ad,n,txt in a.lst: print(('%04X  %-9s '%(ad,a.b[ad-ORG:ad-ORG+n].hex()) if n else '')+txt)
