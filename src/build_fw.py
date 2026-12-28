#!/usr/bin/env python3
"""Construit l'image RTL Custom à partir du firmware officiel POE-2G04210GSMX V1.9.1.
usage: build_fw.py image_origine image_sortie [-l]     (hors ligne ; -l : listing)
Refuse toute autre source, contrôle chaque octet « avant » et l'absence de recouvrement."""
import sys,hashlib,gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fwmap,langcn,patch_vlan as V
from asm51 import asm
w=V.w
VERSION='1.9.1_custom6'  # texte affiché par info.cgi (23 caractères au plus : tampons de 24 octets, zéro final compris)
DATE='Dec 28 2026'         # date affichée : 11 caractères, comme l'original
RAMVID=0xBF00        # 2 octets d'XDATA sans aucune référence : VLAN de la dernière trame TCP/80 acceptée
LIB="""
=LD3 28FF        ; R3:R2:R1 <- [DPTR]
=ST3 291F        ; [DPTR] <- R3:R2:R1
=ST4 28D6        ; [DPTR] <- R4..R7
=LDB 2469        ; A <- *(R3:R2:R1)
=STRCMP 2C04
=REQ 813C
=CFG 7397
=RAMVID BF00
"""
# --- PSBANK 3 : filtre (voie 3) + mémorisation du VLAN des trames web acceptées
FILTER=LIB+"""
hook_ip:
  mov DPTR,#800D
  lcall LD3
  mov A,R1
  add A,#0E
  mov R1,A
  clr A
  addc A,R2
  mov R2,A
  lcall 2928       ; début de trame, tags retirés
  mov A,R1
  add A,#17
  mov R1,A
  clr A
  addc A,R2
  mov R2,A
  lcall LDB        ; protocole IPv4
  xrl A,#02
  jz ip_ok         ; IGMP : jamais filtré
  lcall check
  jc drop
  lcall LDB
  xrl A,#06
  jnz ip_ok
  lcall next0D     ; port TCP destination (en-tête IP de 20 octets)
  lcall LDB
  jnz ip_ok
  lcall next
  lcall LDB
  xrl A,#50
  jnz ip_ok
  mov DPTR,#B2C2
  movx A,@DPTR
  mov R6,A
  inc DPTR
  movx A,@DPTR
  mov DPTR,#RAMVID
  xch_store:
  mov R7,A
  mov A,R6
  movx @DPTR,A
  inc DPTR
  mov A,R7
  movx @DPTR,A
ip_ok:
  ljmp 9616
hook_arp:
  lcall check
  jc drop
  ljmp 97A5
drop:
  ljmp 9898
next:
  mov A,#01
  sjmp nx
next0D:
  mov A,#0D
nx:
  add A,R1
  mov R1,A
  clr A
  addc A,R2
  mov R2,A
  ret
check:             ; C=1 : jeter
"""
# --- PSBANK 6 : deux crochets dans les chaînes de comparaison d'URL
def disp(n,back,target): return f"""
{n}:
  mov DPTR,#803B
  lcall LD3
  mov A,R1
  add A,#08
  mov R1,A
  clr A
  addc A,R2
  mov R0,R1
  mov R4,A
  mov R5,R3
  mov R3,#87
  mov R2,#>url
  mov R1,#<url
  lcall STRCMP
  mov A,R7
  jnz {n}_no
  mov DPTR,#803B
  lcall LD3
  mov DPTR,#{target}
  ljmp 116C        ; trampoline vers PSBANK 12
{n}_no:
  mov DPTR,#803B   ; les 6 octets d'origine déplacés
  lcall LD3
  ljmp {back}
"""
# --- PSBANK 7 : le bloc de menu est envoyé en deux morceaux, avec la nouvelle ligne au milieu
def menu(cuts,items):
    """bloc d'origine découpé aux positions `cuts`, une ligne ajoutée à chaque coupure"""
    def seg(ptr,ln,tag='86'):
        h,l=(('%02X'%(ptr>>8),'%02X'%(ptr&255)) if isinstance(ptr,int) else ('>'+ptr,'<'+ptr))
        return f"""
  mov DPTR,#841B
  mov R3,#{tag}
  mov R2,#{h}
  mov R1,#{l}
  lcall ST3
  mov R6,#{ln>>8:02X}
  mov R7,#{ln&255:02X}
  lcall send
"""
    def block(base,n,cuts):
        t='';a=0
        for k,c in enumerate(cuts): t+=seg(base+a,c-a)+seg('item%d'%k,len(items[k]),'88'); a=c
        return t+seg(base+a,n-a)+"  ret\n"
    return LIB+"""
menu_hook:
"""+block(0xD26A,0xD23,cuts)+"""send:
  clr A
  mov R5,A
  mov R4,A
  mov DPTR,#841E
  lcall ST4
  mov DPTR,#8135   ; requête, variable de la fonction de menu d'origine
  lcall LD3
  ljmp 4788
"""+''.join('item%d:\n  db %s 00\n'%(k,t.hex(' ')) for k,t in enumerate(items))
# --- PSBANK 12 : page et traitement du formulaire (mêmes variables que la page EEE, donc même place dans l'arbre d'appels)
PAGE=("<html><head><title>Management VLAN</title><link rel=\"stylesheet\" type=\"text/css\" href=\"/style.css\"></head>\\n"
"<body><center><fieldset><legend>Management VLAN</legend>\\n"
"<form method=\"post\" action=\"/mvlan.cgi\"><br><table border=\"1\">\\n"
"<tr><th width=\"260\">Management VLAN ID (0 = disabled)</th><td width=\"150\"><input type=\"text\" name=\"mvid\" size=\"6\" maxlength=\"4\" value=\"%d\"></td></tr>\\n"
"<tr><th>You are connected through VLAN</th><td>%d</td></tr></table>\\n"
"<p>Web, SNMP, ping and ARP from any other VLAN will be ignored by the switch.<br>\\n"
"Only the VLAN you are connected through can be selected.<br>\\n"
"Effective immediately, but lost at power-off until you use Tools &gt; Save.</p>\\n"
"<input type=\"submit\" value=\"   Apply   \"></form></fieldset></center></body></html>\\n")
def web(): return LIB+"""
cgi:
  mov DPTR,#8135
  lcall ST3
  mov DPTR,#82E6   ; nom du champ
  mov R3,#8D
  mov R2,#>s_name
  mov R1,#<s_name
  lcall ST3
  mov DPTR,#82E9   ; où rendre le pointeur de la valeur
  mov R3,#01
  mov R2,#81
  mov R1,#38
  lcall ST3
  lcall ldreq
  lcall 1949
  mov DPTR,#8138
  lcall LD3
  mov A,R1
  orl A,R2
  orl A,R3
  jz bad
  mov R6,#00       ; R6:R7 = valeur, R5 = nombre de chiffres
  mov R7,#00
  mov R5,#00
digit:
  lcall LDB
  jz end
  add A,#D0
  jnc bad          ; < '0'
  mov R4,A
  clr C
  subb A,#0A
  jnc bad          ; > '9'
  inc R5
  mov A,R5
  clr C
  subb A,#05
  jnc bad          ; plus de 4 chiffres
  mov A,R7         ; valeur = valeur*10 + chiffre
  mov B,#0A
  mul AB
  add A,R4
  mov R7,A
  clr A
  addc A,B
  mov R4,A
  mov A,R6
  mov B,#0A
  mul AB
  add A,R4
  mov R6,A
  inc R1
  mov A,R1
  jnz digit
  inc R2
  sjmp digit
bad:
  mov R2,#>s_bad
  mov R1,#<s_bad
  sjmp error
end:
  mov A,R5
  jz bad           ; vide
  clr C            ; <= 4094
  mov A,R7
  subb A,#FF
  mov A,R6
  subb A,#0F
  jnc bad
  mov DPTR,#CFG    ; champ occupé par autre chose que notre signature : ne pas l'écraser
  movx A,@DPTR
  mov R4,A
  inc DPTR
  movx A,@DPTR
  mov R5,A
  orl A,R4
  jz field_ok
  mov A,R4
  xrl A,#'M'
  jnz busy
  mov A,R5
  xrl A,#'V'
  jnz busy
field_ok:
  mov A,R6
  orl A,R7
  jz clear
  mov DPTR,#RAMVID ; seul le VLAN d'où vient cette connexion est accepté
  movx A,@DPTR
  xrl A,R6
  jnz refuse
  inc DPTR
  movx A,@DPTR
  xrl A,R7
  jnz refuse
  mov DPTR,#CFG
  mov A,#'M'
  movx @DPTR,A
  inc DPTR
  mov A,#'V'
  movx @DPTR,A
  inc DPTR
  mov A,R6
  movx @DPTR,A
  inc DPTR
  mov A,R7
  movx @DPTR,A
  inc DPTR
  mov A,R6
  cpl A
  movx @DPTR,A
  inc DPTR
  mov A,R7
  cpl A
  movx @DPTR,A
  sjmp show
clear:
  mov DPTR,#CFG
  mov R7,#06
  clr A
clr1:
  movx @DPTR,A
  inc DPTR
  djnz R7,clr1
show:
  lcall ldreq
  ljmp page
busy:
  mov R2,#>s_busy
  mov R1,#<s_busy
  sjmp error
refuse:
  mov R2,#>s_ref
  mov R1,#<s_ref
error:
  mov R3,#8D
  mov DPTR,#82E6
  lcall ST3
  lcall ldreq
  lcall 1817       ; page d'erreur d'origine
  ljmp ret0
ldreq:
  mov DPTR,#8135
  ljmp LD3
page:
  mov DPTR,#REQ
  lcall ST3
  lcall 194F       ; début de réponse
  lcall ldr2
  clr A
  mov R7,#C8       ; 200
  mov R6,A
  mov R5,A
  mov R4,A
  lcall 195B
  mov R3,#8D
  mov R2,#>s_type
  mov R1,#<s_type
  mov DPTR,#83EA
  lcall ST3
  lcall ldr2
  lcall 1961       ; en-tête HTTP
  mov R6,#00       ; valeur affichée : 0 si le champ n'est pas valide
  mov R7,#00
  mov DPTR,#CFG
  movx A,@DPTR
  xrl A,#'M'
  jnz val
  inc DPTR
  movx A,@DPTR
  xrl A,#'V'
  jnz val
  inc DPTR
  movx A,@DPTR
  mov R4,A
  inc DPTR
  movx A,@DPTR
  mov R5,A
  inc DPTR
  movx A,@DPTR
  cpl A
  xrl A,R4
  jnz val
  inc DPTR
  movx A,@DPTR
  cpl A
  xrl A,R5
  jnz val
  mov A,R4
  mov R6,A
  mov A,R5
  mov R7,A
val:
  mov DPTR,#83ED
  mov A,R6
  movx @DPTR,A
  inc DPTR
  mov A,R7
  movx @DPTR,A
  mov DPTR,#RAMVID
  movx A,@DPTR
  mov R6,A
  inc DPTR
  movx A,@DPTR
  mov R7,A
  mov DPTR,#83EF
  mov A,R6
  movx @DPTR,A
  inc DPTR
  mov A,R7
  movx @DPTR,A
  mov R3,#8D
  mov R2,#>s_page
  mov R1,#<s_page
  mov DPTR,#83EA
  lcall ST3
  lcall ldr2
  lcall 196D       ; printf vers le client
  lcall ldr2
  lcall 1955       ; fin de réponse
ret0:
  clr A
  mov R7,A
  mov R6,A
  mov R5,A
  mov R4,A
  ret
ldr2:
  mov DPTR,#REQ
  ljmp LD3
s_name:
  ds "mvid"
s_type:
  ds "Content-Type: text/html"
s_bad:
  ds "Invalid VLAN ID (0 to 4094)."
s_ref:
  ds "Refused: select the VLAN you are connected through."
s_busy:
  ds "Refused: configuration field already in use."
s_page:
  ds "%s"
""" % PAGE
# --- PSBANK 6 : une ligne « Connected through VLAN » ajoutée à la fin du tableau de info.cgi,
#     juste avant </table> (émis en 6:46BC). Hook dans l'espace libre de la banque 6, pas de trampoline.
INFO=LIB+"""
info_vlan:
  mov DPTR,#83EA       ; pointeur de fragment = notre ligne
  mov R3,#87
  mov R2,#>row
  mov R1,#<row
  lcall ST3
  mov DPTR,#RAMVID     ; VLAN d'arrivée -> argument %d (83ED, 2 octets)
  movx A,@DPTR
  mov R6,A
  inc DPTR
  movx A,@DPTR
  mov R7,A
  mov DPTR,#83ED
  mov A,R6
  movx @DPTR,A
  inc DPTR
  mov A,R7
  movx @DPTR,A
  mov DPTR,#8135
  lcall LD3
  lcall 196D
  mov DPTR,#83EA       ; durée de fonctionnement : compteur 32 bits B1AF, incrémenté chaque seconde en 5:4227
  mov R3,#87
  mov R2,#>rowup
  mov R1,#<rowup
  lcall ST3
  mov DPTR,#B1AF
  lcall 281B
  mov DPTR,#83ED
  lcall ST4
  mov DPTR,#8135
  lcall LD3
  lcall 196D
  mov R3,#85           ; réinstalle le pointeur </table> déplacé, puis reprend le code d'origine
  mov R2,#6B
  mov R1,#35
  ljmp 46C2
row:
  ds "  <tr>\\n    <th>Connected through VLAN</th>\\n    <td>%d</td>\\n  </tr>\\n"
rowup:
  ds "  <tr>\\n    <th>Uptime</th>\\n    <td><script>t=new Date(%lu*1e3);document.write((t/864e5|0)+'d '+t.toISOString().substr(11,8))</script></td>\\n  </tr>\\n"
"""
# --- interface : feuille de style neuve, bandeau des ports sans image, connexion assortie
WEB=Path(__file__).resolve().parent.parent/'web'
PANEL={0x6E3A:'\n',0x6E53:'\n',0x6E71:'\n',0x6ED0:'<link rel=stylesheet href=/style.css>',0x6EF6:'\n',0x6F3B:'\n',0x6F56:'\n',
 0x6F60:'<div class=top>\n',0x6F86:'<div class=logo>\n',0x6FD7:'<b class=lg><i></i>RTL <span>Custom</span></b></div>\n',
 0x7043:'<div class=pp>\n',0x70B4:'<div class=pp>\n',0x7125:'<div>\n',0x7146:'<table>\n',0x71AD:'\t<tr>\n',0x71C3:'\n',0x71EF:'\n',0x721E:'\n',
 0x7245:'\t<tr>\n',0x726B:'\n',0x73DE:'<div>\n',0x7413:'<table>\n',0x747A:'    <tr>\n',0x7654:'<div>\n'}
for a,c in ((0x7298,'r u'),(0x72E1,'r'),(0x732A,'r l'),(0x737B,'r l'),(0x74BC,'f u'),(0x752B,'f'),(0x759C,'f l'),(0x75F2,'f l')): PANEL[a]='\t\t<td><i class="%s"></i></td>\n'%c
def english(src,put):
    """anglais seul : langue forcée, sélecteur retiré, textes chinois traduits ou effacés (preuve : tools/langcn.py)"""
    put(13,0x8CC2,bytes.fromhex('efb40108'),bytes.fromhex('7f018000'),'langue : toujours 1 (anglais), quel que soit le réglage enregistré ou envoyé')
    put(9,0x94F4,bytes.fromhex('7032'),b'\0\0','connexion : libellés anglais'); put(9,0x958C,bytes.fromhex('7069'),bytes.fromhex('8069'),'connexion : pas de choix de langue')
    put(9,0x9607,bytes.fromhex('7020'),b'\0\0','connexion : bouton Login et language=EN')
    TR={(9,0xA00E):'\t\t<div id="div_name">Username <input id=inname type="text" name="username"></div>\n',
        (9,0xA063):'\t\t<div id="div_pwd">Password <input id=inpwd type="password" name="password"></div>\n',
        (9,0xA0C2):'\t\t<input type="hidden" name="language" value="EN">\n',(9,0xA126):'\n',
        (9,0xA204):'\t\t<input id="div_lgi" type="button" onclick="formSubmit()" value=" Login ">\n',
        (9,0xA404):'\t\t<div id=div_tip style="color:red">Factory login</div>\n',
        (5,0xC148):'\t\t<li><a href="#" class=inactive1>Factory</a>\n',(11,0xEBE2):'Auto',
        (19,0x75A2):"    if (confirm('Change the time settings?')) {\n"}
    for (q,a),t in TR.items():
        f=fwmap.off(q,a); n=src.index(0,f)-f; t=t.encode(); assert src[f-1]==0 and len(t)<=n,(hex(a),n,len(t)); put(q,a,src[f:f+n],t+bytes(n-len(t)),'texte traduit')
    f=fwmap.off(9,0xA484); put(9,0xA484,src[f:f+0x56A],bytes(0x56A),'ancien script de connexion effacé (copie modifiée en 9:B800)')
    tot=0
    for q,a,n,t,why in langcn.Img(src).scan():
        if why: assert (q,a) in TR or (q,a)==(9,0xA484),(q,hex(a),why); continue
        put(q,a,t.encode(),bytes(n),'texte chinois effacé'); tot+=n
    assert tot>11000
def style(src,put,free):
    def text(p,cpu,new,why):             # chaîne terminée par 0, réécrite sur place (plus courte ou égale)
        f=fwmap.off(p,cpu); n=src.index(0,f)-f; new=new.encode(); assert src[f-1]==0 and len(new)<=n,(why,hex(cpu),n,len(new))
        put(p,cpu,src[f:f+n],new+bytes(n-len(new)),why)
    def load(n): b=(WEB/n).read_bytes(); assert 0 not in b; return b
    # fichiers texte en gzip, rangés à la place des originaux (banque 21) ; en-tête Content-Encoding ajouté
    gz=lambda b: gzip.compress(b,9,mtime=0)
    def orig(a,n): f=fwmap.off(21,a); return src[f:f+n]
    def asset(name,data,a,room,ptr,oldptr,cl,snd,oldn,head,oldhead):
        z=gz(data); n=len(z); h=lambda x:bytes([0x7b,0x96,0x7a,x>>8,0x79,x&255]); assert n<=room,(name,n,room)
        put(21,a,orig(a,room),z+bytes(room-n),name+' en gzip (%d -> %d octets)'%(len(data),n))
        put(7,ptr,h(oldptr),h(a),name+' : adresse') if a!=oldptr else None
        for x,b,c in ((cl[0],oldn>>8,n>>8),(cl[1],oldn&255,n&255)): put(7,x,bytes([0x74,b]),bytes([0x74,c]),name+' : Content-Length')
        put(7,snd,bytes([0x7f,oldn&255,0x7e,oldn>>8]),bytes([0x7f,n&255,0x7e,n>>8]),name+' : longueur envoyée')
        put(7,head,h(oldhead),h(HEAD[name]),name+' : en-tête gzip')
        return n
    ce=b'\r\nContent-Encoding: gzip\0'; hc=b'Content-Type: text/css'+ce; hj=b'Content-Type: application/x-javascript'+ce
    n=len(hc+hj); H0=0x4D49+0x1B5D-n                     # fin de la place libérée par md5.js
    HEAD={'style.css':H0,'md5.js':H0+len(hc)}
    put(21,H0,orig(H0,n),hc+hj,'en-têtes des fichiers en gzip')
    put(21,0x4093,orig(0x4093,0x458E-0x4093),bytes(0x458E-0x4093),'anciennes feuilles de style effacées')
    asset('style.css',load('style.css'),0x5600,H0-0x5600,0x72B2,0x4093,(0x7245,0x7249),0x72BF,0x284,0x7221,0x4000)
    # /xp_progress.js (jamais appelé par le firmware d'origine) devient /ui.js, rangé en banque 10
    f=fwmap.off(8,0xB102); assert src[f:f+16]==b'/xp_progress.js\0'; put(8,0xB102,src[f:f+15],b'/ui.js'+bytes(9),'URL /ui.js')
    put(21,0x458E,orig(0x458E,0x7B1),bytes(0x7B1),'xp_progress.js inutilisé, effacé')
    z=gz(load('ui.js')); n=len(z); put(10,0xA100,bytes(n),z,'ui.js en gzip (%d octets)'%n)
    put(7,0x730F,bytes.fromhex('7b967a45798e'),bytes([0x7b,0x8B,0x7a,0xA1,0x79,0]),'ui.js : adresse')
    for x,b,c in ((0x72EA,7,n>>8),(0x72EE,0xB1,n&255)): put(7,x,bytes([0x74,b]),bytes([0x74,c]),'ui.js : Content-Length')
    put(7,0x731C,bytes.fromhex('7fb17e07'),bytes([0x7f,n&255,0x7e,n>>8]),'ui.js : longueur envoyée')
    put(7,0x72C6,bytes([0x7b,0x96,0x7a,0x40,0x79,0x2a]),bytes([0x7b,0x96,0x7a,HEAD['md5.js']>>8,0x79,HEAD['md5.js']&255]),'ui.js : en-tête gzip')
    asset('md5.js',orig(0x4D49,0x1B5D),0x4D49,0x5600-0x4D49,0x73C6,0x4D49,(0x73A1,0x73A5),0x73D3,0x1B5D,0x737D,0x402A)
    put(7,0x7277,bytes.fromhex('b40138'),bytes.fromhex('803900'),'style.css : ignorer les couleurs personnalisées')
    for a,t in PANEL.items(): text(4,a,t,'bandeau des ports sans image')
    text(8,0x408B,'<frameset rows=88,*\n','bandeau moins haut')
    text(8,0x40A5,' border=0><frame name="panel-frame" frameborder=0 scrolling=no src=panel.cgi noresize>\n','cadres sans liseré')
    f=fwmap.off(5,0xC579); t=src[f:f+0x4E6]; i=t.index(b'<style'); j=t.index(b'</style>')+8
    put(5,0xC579+i,t[i:j],b'<link rel="stylesheet" type="text/css" href="/style.css"><script src="/ui.js" defer></script>'.ljust(j-i),'menu : feuille de style commune')
    put(7,0xA732,bytes.fromhex('6003'),b'\0\0','menu : ignorer les couleurs personnalisées')
    f=fwmap.off(9,0xA484); js=src[f:src.index(0,f)]; assert len(js)==0x56A
    i=js.index(b'function radio_ch_sel()'); j=js.index(b'function on_return('); js=js[:i]+js[j:]      # choix de langue retiré
    login=b'<style>\n'+load('login.css')+b'</style>\n'+js+b'\0'
    put(9,0xB800,bytes(len(login)),login,'connexion : style ajouté avant le script d\'origine')
    for a in (0x945B,0x9799): put(9,a,bytes.fromhex('7b8a7aa47984'),bytes.fromhex('7b8a7ab87900'),'connexion : adresse du script')
    n=len(login)-1
    for a in (0x9468,0x97A6): put(9,a,bytes.fromhex('7f6a7e05'),bytes([0x7f,n&255,0x7e,n>>8]),'connexion : longueur du script')
    for a in (0x9E31,0x9E9A,0xA328,0xA391): text(9,a,'<div id="log_image">\n','connexion : cadre')
    put(19,0x6480,b'Jun 25 2024',DATE.encode(),'date (copie de travail au démarrage)')
    put(3,0x6485,b'Jun 25 2024',DATE.encode(),'date affichée (table d\'initialisation, XDATA 6CC5)')
def build(src):
    assert hashlib.sha256(src).hexdigest()==V.SRC,'image inattendue'
    b=bytearray(src); used=[]; log=[]; listing=[]
    def put(p,cpu,old,new,why):
        assert len(old)==len(new); f=fwmap.off(p,cpu); e=f+len(new)
        assert cpu+len(new)<=0x10000 and src[f:e]==old,(why,hex(cpu),src[f:e][:16].hex())
        assert all(e<=s or f>=t for s,t in used+[(0,20),(0x4012,0x4026)]),'recouvrement : '+why
        used.append((f,e)); b[f:e]=new; log.append((f,p,cpu,old,new,why))
    def free(p,org,text,why):
        c,L,l=asm(text,org); put(p,org,b'\0'*len(c),c,why); listing.append((p,why,l)); return L
    # filtre : la routine `check` de la voie 3 est reprise telle quelle
    a,old=V.code(); chk=old[a.l['check']-V.ORG:]; assert not any(t=='a' for _,_,t in [x for x in a.f if x[0]>a.l['check']-V.ORG])
    c,L,l=asm(FILTER.replace('  xch_store:\n',''),V.ORG); c+=chk
    put(3,V.ORG,b'\0'*len(c),c,'filtre VLAN'); listing.append((3,'filtre VLAN',l+[(L['check'],chk,'check: voie 3, inchangé')]))
    put(3,V.TBL_IP,w(V.CASE_IP),w(L['hook_ip']),'aiguillage IPv4'); put(3,V.TBL_ARP,w(V.CASE_ARP),w(L['hook_arp']),'aiguillage ARP')
    assert len(DATE)==11 and 0<len(VERSION)<24 and VERSION.isascii() and VERSION.isprintable()
    W=free(12,0x79D0,web()+'s_ver:\n  ds "%s"\n'%VERSION,'page, CGI et texte de version')
    v=W['s_ver']; put(5,0xA972,bytes.fromhex('7b897aa9796b'),bytes([0x7b,0x8d,0x7a,v>>8,0x79,v&255]),'version : pointeur du texte par défaut')
    D=free(6,0xEF60,LIB+disp('get','B5B0','%04X'%W['page'])+disp('post','BEBE','%04X'%W['cgi'])+'url:\n  ds "/mvlan.cgi"\n','URL /mvlan.cgi')
    six=bytes.fromhex('90803b1228ff')
    put(6,0xB5AA,six,b'\2'+w(D['get'])+b'\0\0\0','aiguillage GET'); put(6,0xBEB8,six,b'\2'+w(D['post'])+b'\0\0\0','aiguillage POST')
    li=b'\t\t\t\t%s<li><a href="%s" class="leaf1" target="main-frame">%s</a> </li>\n'
    items=[li%(b'\t\t',b'mvlan.cgi',b'Management VLAN'),li%(b'',b'info.cgi?page=cable_diag',b'Cable Diagnostic')]
    def cuts(cpu,n):
        f=fwmap.off(5,cpu); t=src[f:f+n]; assert src[f+n]==0; o=[]
        for mark in (b'802.1Q VID</a> </li>\n',b'port.cgi?page=stats"'):
            assert t.count(mark)==1; e=t.index(b'\n',t.index(mark))+1; assert t[e:].lstrip(b'\t').startswith(b'</ul>'); o.append(e)
        return o
    M=free(7,0xF800,menu(cuts(0xD26A,0xD23),items),'lignes de menu')
    put(7,0xA927,bytes.fromhex('124788'),b'\x12'+w(M['menu_hook']),'appel du menu')
    N=free(6,0xF110,INFO,'lignes VLAN et durée dans info.cgi')
    style(src,put,free); english(src,put)
    put(6,0x46BC,bytes.fromhex('7b857a6b7935'),b'\2'+w(N['info_vlan'])+b'\0\0\0','info.cgi : hook avant </table>')
    V.fix_sums(b); return bytes(b),log,listing
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read(); t=bytearray(d); V.fix_sums(t); assert bytes(t)==d; print("contrôle : recalcul des sommes sur l'original = identique")
    o,log,lst=build(d); open(sys.argv[2],'wb').write(o)
    print('| Fichier | CPU | Octets | Avant | Après | Rôle |\n|---|---|---:|---|---|---|')
    for f,p,c,x,y,why in log: print('| 0x%05X | %d:%04X | %d | %s | %s | %s |'%(f,p,c,len(y),'`%s`'%x.hex(' ') if len(x)<9 else 'zéros','`%s`'%y.hex(' ') if len(y)<9 else 'code',why))
    print('en-tête avant',d[:20].hex(' ')); print('en-tête après',o[:20].hex(' '),'(recopié à 0x4012)')
    print('octets différents :',sum(x!=y for x,y in zip(d,o))); print('SHA-256',hashlib.sha256(o).hexdigest())
    if '-l' in sys.argv:
        for p,why,l in lst:
            print('--- PSBANK %d : %s'%(p,why))
            for a,c,t in l: print('%04X  %-12s %s'%(a,c.hex() if len(c)<5 else c[:4].hex()+'…',t))
