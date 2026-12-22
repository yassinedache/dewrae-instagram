"""Publie sur Instagram ce qui est prévu dans plan.json (API officielle Meta, compte professionnel).
Réglages (variables) : IG_TOKEN (secret), MEDIA_BASE (adresse publique des fichiers), PUBLIER=oui pour publier vraiment. Sans PUBLIER=oui : essai à blanc.
Arrêt d'urgence : créer un fichier PAUSE. Jamais deux fois la même publication : etat.json + comparaison avec les légendes déjà en ligne."""
import json,os,sys,time,urllib.request,urllib.parse,urllib.error
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
ICI=os.path.dirname(os.path.abspath(__file__)); API='https://graph.instagram.com/v27.0/';  RETARD=timedelta(hours=20); MAX_PASSAGE=2; MAX_JOUR=12
try: NY=ZoneInfo('America/New_York')
except Exception: NY=timezone(timedelta(hours=-5))   # Windows sans fuseaux : heure d'hiver, valable jusqu'au 13 mars 2027
def appel(methode,chemin,**p):
    d=urllib.parse.urlencode({k:v for k,v in p.items() if v is not None}); u=API+chemin
    if methode=='GET' and d: u+='?'+d
    r=urllib.request.Request(u,data=d.encode() if methode=='POST' else None,method=methode,headers={'Authorization':'Bearer '+os.environ['IG_TOKEN']})
    try: return json.load(urllib.request.urlopen(r,timeout=90))
    except urllib.error.HTTPError as e: raise RuntimeError(f'{chemin.split("?")[0]} : {e.code} {e.read().decode()[:400]}') from None
def attendre(c):
    for _ in range(60):
        s=appel('GET',c,fields='status_code,status')
        if s.get('status_code')=='FINISHED': return
        if s.get('status_code') in ('ERROR','EXPIRED'): raise RuntimeError(str(s))
        time.sleep(6)
    raise RuntimeError('fichier trop long à préparer')
def publie(moi,e,appel=appel,attendre=attendre):
    b=os.environ['MEDIA_BASE'].rstrip('/')+'/'; u=lambda f:b+urllib.parse.quote(f); ia='true' if e['ia'] else None
    if e['type']=='IMAGE': c=appel('POST',moi+'/media',image_url=u(e['fichiers'][0]),caption=e['texte'],alt_text=e.get('alt') or None,is_ai_generated=ia)['id']
    elif e['type']=='CAROUSEL':
        L=[appel('POST',moi+'/media',image_url=u(f),is_carousel_item='true')['id'] for f in e['fichiers']]
        for x in L: attendre(x)
        c=appel('POST',moi+'/media',media_type='CAROUSEL',children=','.join(L),caption=e['texte'],is_ai_generated=ia)['id']
    else: c=appel('POST',moi+'/media',media_type='REELS',video_url=u(e['fichiers'][0]),caption=e['texte'],cover_url=u(e['couverture']) if e.get('couverture') else None,share_to_feed='false',is_ai_generated=ia)['id']
    attendre(c); return appel('POST',moi+'/media_publish',creation_id=c)['id']
def a_faire(plan,etat,mnt):
    A=[];rate=[]
    for e in plan:
        t=datetime.strptime(e['quand'],'%Y-%m-%d %H:%M').replace(tzinfo=NY)
        if e['id'] in etat or t>mnt: continue
        (A if mnt-t<=RETARD else rate).append(e)
    return A,rate
def main():
    if os.path.exists(ICI+'/PAUSE'): print('PAUSE : rien à faire'); return 0
    plan=json.load(open(ICI+'/plan.json',encoding='utf8')); f=ICI+'/etat.json'; etat=json.load(open(f,encoding='utf8')) if os.path.exists(f) else {}
    vrai=os.environ.get('PUBLIER')=='oui'; mnt=datetime.now(NY)
    if '--date' in sys.argv: vrai=False; mnt=datetime.strptime(sys.argv[sys.argv.index('--date')+1],'%Y-%m-%dT%H:%M').replace(tzinfo=NY)
    A,rate=a_faire(plan,etat,mnt)
    for e in rate: print('trop en retard, non publié :',e['id'],e['quand'])
    if not vrai:
        for e in A[:MAX_PASSAGE]: print('ESSAI :',e['id'],e['quand'],e['type'],e['fichiers'],'IA' if e['ia'] else '')
        print(len(A),'à publier maintenant (essai, rien envoyé)'); return 0
    if not A: print('rien à publier'); return 0
    if sum(datetime.fromisoformat(v['le'])>datetime.now(timezone.utc)-timedelta(hours=24) for v in etat.values())>=MAX_JOUR: print('limite du jour atteinte'); return 0
    moi=str(appel('GET','me',fields='user_id,username')['user_id']); ligne={(m.get('caption') or '').strip():m['id'] for m in appel('GET',moi+'/media',fields='id,caption',limit=50).get('data',[])}; code=0
    for e in A[:MAX_PASSAGE]:
        try:
            deja=ligne.get(e['texte'].strip()); i=deja or publie(moi,e)
            etat[e['id']]=dict(media=i,le=datetime.now(timezone.utc).isoformat(timespec='seconds')); json.dump(etat,open(f,'w',encoding='utf8'),indent=1); print('déjà en ligne' if deja else 'publié',e['id'])
        except Exception as x: print('ERREUR',e['id'],x); code=1   # la suivante passe quand même ; celle-ci sera retentée au prochain passage
    return code
if __name__=='__main__': sys.exit(main())
