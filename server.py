import os, json, secrets, threading, time, copy, math, itertools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from collections import Counter
ROOT=Path(__file__).parent
LOCK=threading.RLock(); ROOMS={}; RNG=secrets.SystemRandom(); MAX=1_000_000_000 # centimes fictifs
RED={1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36}
RANKS='23456789TJQKA'; SUITS='SHDC'; NAMES=['Carte haute','Paire','Deux paires','Brelan','Quinte','Couleur','Full','Carré','Quinte flush']
def require(ok,msg='Action non autorisée.'):
    if not ok: raise ValueError(msg)
def integer(v,lo,hi):
    require(type(v) is int and lo<=v<=hi,'Montant ou paramètre invalide.'); return v
def deck(n=1):
    d=[r+s for _ in range(n) for r in RANKS for s in SUITS]; RNG.shuffle(d); return d
def total(cs):
    n=sum(11 if c[0]=='A' else 10 if c[0] in 'TJQK' else int(c[0]) for c in cs); a=sum(c[0]=='A' for c in cs)
    while n>21 and a:n-=10;a-=1
    return n,a>0
def natural(h):return not h['split'] and len(h['cards'])==2 and total(h['cards'])[0]==21
def newhand(b,c=None,split=False,aces=False):return {'bet':b,'cards':c or [],'split':split,'aces':aces,'done':False,'result':'','net':0}
def evaluate(cs):
    def five(c):
        v=sorted([RANKS.index(x[0])+2 for x in c],reverse=True); g=sorted(Counter(v).items(),key=lambda x:(x[1],x[0]),reverse=True)
        f=len({x[1] for x in c})==1; s=(v[0] if len(g)==5 and v[0]-v[-1]==4 else 5 if v==[14,5,4,3,2] else 0)
        if f and s:return (8,s)
        if g[0][1]==4:return (7,g[0][0],g[1][0])
        if g[0][1]==3 and g[1][1]==2:return (6,g[0][0],g[1][0])
        if f:return (5,*v)
        if s:return (4,s)
        if g[0][1]==3:return (3,*[x[0] for x in g])
        if g[0][1]==2 and g[1][1]==2:return (2,*[x[0] for x in g])
        if g[0][1]==2:return (1,*[x[0] for x in g])
        return (0,*v)
    return max(five(c) for c in itertools.combinations(cs,5))
def rpay(k,n):
    if k.startswith('n'):return 36 if int(k[1:])==n else 0
    if n==0:return 0
    if k=='red':return 2 if n in RED else 0
    if k=='black':return 2 if n not in RED else 0
    if k=='even':return 2 if n%2==0 else 0
    if k=='odd':return 2 if n%2 else 0
    if k=='low':return 2 if n<=18 else 0
    if k=='high':return 2 if n>=19 else 0
    if k.startswith('d'):return 3 if (n-1)//12+1==int(k[1:]) else 0
    if k.startswith('c'):return 3 if (n-1)%3+1==int(k[1:]) else 0
    return 0
BET_KEYS={f'n{i}' for i in range(37)}|{'red','black','even','odd','low','high','d1','d2','d3','c1','c2','c3'}
def new_game(g):
    if g=='bj':return {'phase':'bet','bets':{},'shoe':deck(6),'dealer':[],'hands':{},'insurance':{},'turn':None,'hi':0,'round':0,'msg':'Placez vos mises.','h17':False,'reveal':False}
    if g=='ru':return {'phase':'bet','bets':{},'number':None,'history':[],'round':0,'net':{}}
    if g=='m':return {'phase':'ready','boards':{}}
    if g=='pk':return {'phase':'ready','button':None,'round':0,'board':[],'bb':5000,'msg':'Le créateur lance la main.'}
def bj_finish(r):
    g=r['state']; d=total(g['dealer'])[0]; db=len(g['dealer'])==2 and d==21
    for i,hs in g['hands'].items():
        for h in hs:
            n=total(h['cards'])[0]; b=h['bet']; pay=0
            if n>21:label='Dépassé'
            elif natural(h):pay=b if db else 5*b//2; label='Égalité' if db else 'Blackjack'
            elif db:label='Perdu'
            elif d>21 or n>d:pay=b*2;label='Gagné'
            elif n==d:pay=b;label='Égalité'
            else:label='Perdu'
            r['players'][i]['balance']+=pay; h.update(result=label,net=pay-b,done=True)
    g.update(phase='end',reveal=True,turn=None,msg='Blackjack du croupier' if db else 'Le croupier dépasse 21' if d>21 else 'Manche terminée')
def bj_advance(r):
    g=r['state']; ids=list(g['hands']);
    while g['pos']<len(ids):
        i=ids[g['pos']]; hs=g['hands'][i]
        if g['hi']>=len(hs):g['pos']+=1;g['hi']=0;continue
        h=hs[g['hi']]
        if len(h['cards'])==1:h['cards'].append(g['shoe'].pop())
        if h['aces'] or natural(h) or total(h['cards'])[0]>=21:h['done']=True
        if h['done']:g['hi']+=1;continue
        g['turn']=i;g['phase']='play';g['msg']='Au tour de '+r['players'][i]['name'];return
    if any(not natural(h) and total(h['cards'])[0]<=21 for hs in g['hands'].values() for h in hs):
        while True:
            t,s=total(g['dealer']);
            if t>17 or t==17 and not(g['h17'] and s):break
            g['dealer'].append(g['shoe'].pop())
    bj_finish(r)
def bj_check(r):
    g=r['state']; db=total(g['dealer'])[0]==21
    if db:
        for i,v in g['insurance'].items():r['players'][i]['balance']+=3*v
        bj_finish(r)
    else:g.update(pos=0,hi=0);bj_advance(r)
def bj_ins_next(r):
    g=r['state']; pending=g['ins_pending']
    if not pending:bj_check(r);return
    g['phase']='insurance';g['turn']=pending[0];g['msg']='Assurance : '+r['players'][pending[0]]['name']
def bj_action(r,i,a,d):
    g=r['state']; p=r['players'][i]; host=i==r['host']; phase=g['phase']
    if a=='bet':require(phase=='bet');g['bets'][i]=integer(d.get('bet'),0,min(MAX,p['balance']))//100*100
    elif a=='deal':
        require(host and phase=='bet');require(any(g['bets'].values()),'Au moins une mise.')
        require(all(v<=r['players'][j]['balance'] for j,v in g['bets'].items()),'Solde insuffisant.')
        if len(g['shoe'])<156:g['shoe']=deck(6)
        g.update(hands={},dealer=[],insurance={},reveal=False,round=g['round']+1,pos=0,hi=0)
        for j in r['players']:
            b=g['bets'].get(j,0)
            if b:r['players'][j]['balance']-=b;g['hands'][j]=[newhand(b)]
        for _ in range(2):
            for hs in g['hands'].values():hs[0]['cards'].append(g['shoe'].pop())
            g['dealer'].append(g['shoe'].pop())
        if g['dealer'][0][0]=='A':g['ins_pending']=[j for j in g['hands'] if r['players'][j]['balance']>=g['bets'][j]//2];bj_ins_next(r)
        else:bj_check(r)
    elif a=='next':require(host and phase=='end');g.update(phase='bet',bets={},hands={},dealer=[],reveal=False,msg='Placez vos mises.')
    elif a in ('yes','no'):
        require(phase=='insurance' and g['turn']==i)
        if a=='yes':v=g['bets'][i]//2;require(p['balance']>=v);p['balance']-=v;g['insurance'][i]=v
        g['ins_pending'].pop(0);bj_ins_next(r)
    elif a in ('hit','stand','double','split'):
        require(phase=='play' and g['turn']==i);hs=g['hands'][i];h=hs[g['hi']];b=h['bet']
        if a=='hit':h['cards'].append(g['shoe'].pop())
        elif a=='stand':h['done']=True
        elif a=='double':require(len(h['cards'])==2 and p['balance']>=b and not h['aces']);p['balance']-=b;h['bet']*=2;h['cards'].append(g['shoe'].pop());h['done']=True
        else:
            require(len(h['cards'])==2 and len(hs)<4 and p['balance']>=b and not h['aces'] and total([h['cards'][0]])[0]==total([h['cards'][1]])[0]);p['balance']-=b; ac=h['cards'][0][0]=='A';hs[g['hi']:g['hi']+1]=[newhand(b,[c],True,ac) for c in h['cards']]
        bj_advance(r)
    else:raise ValueError('Action inconnue.')
def ru_action(r,i,a,d):
    g=r['state'];p=r['players'][i];phase=g['phase'];host=i==r['host']
    if a=='bet':
        require(phase=='bet');k=d.get('key');require(k in BET_KEYS);v=integer(d.get('amount'),1,MAX);b=g['bets'].setdefault(i,{});require(sum(b.values())+v<=min(MAX,p['balance']),'Solde insuffisant.');b[k]=b.get(k,0)+v
    elif a=='clear':require(phase=='bet');g['bets'][i]={}
    elif a=='remove':require(phase=='bet');g['bets'].setdefault(i,{}).pop(d.get('key'),None)
    elif a=='spin':
        require(host and phase=='bet');require(any(sum(b.values()) for b in g['bets'].values()),'Au moins une mise.');require(all(sum(b.values())<=r['players'][j]['balance'] for j,b in g['bets'].items()))
        n=RNG.randrange(37);g['net']={}
        for j,b in g['bets'].items():net=sum(v*(rpay(k,n)-1) for k,v in b.items());r['players'][j]['balance']+=net;g['net'][j]=net
        g.update(phase='end',number=n,round=g['round']+1,history=([n]+g['history'])[:15])
    elif a=='next':require(host and phase=='end');g.update(phase='bet',bets={})
    else:raise ValueError('Action inconnue.')
def m_ratio(b,k):return (99*math.comb(b['size']**2,k),100*math.comb(b['size']**2-b['bombs'],k)) if k else (1,1)
def m_pay(b):a,z=m_ratio(b,len(b['opened']));return b['stake']*a//z
def m_action(r,i,a,d):
    g=r['state'];p=r['players'][i];b=g['boards'].get(i,{});phase=b.get('phase','bet')
    if a=='start':
        require(phase!='play');s=integer(d.get('size'),5,10);require(s in (5,6,8,10));n=integer(d.get('bombs'),1,s*s-1);v=integer(d.get('bet'),1,min(MAX,p['balance']));p['balance']-=v;g['boards'][i]={'phase':'play','size':s,'bombs':n,'stake':v,'hidden':RNG.sample(range(s*s),n),'opened':[],'boom':None,'net':0}
    elif a=='tile':
        require(phase=='play');k=integer(d.get('tile'),0,b['size']**2-1);require(k not in b['opened']);
        if k in b['hidden']:b.update(phase='lost',boom=k,net=-b['stake'])
        else:
            b['opened'].append(k)
            if len(b['opened'])==b['size']**2-b['bombs']:pay=m_pay(b);p['balance']+=pay;b.update(phase='won',net=pay-b['stake'])
    elif a=='cash':require(phase=='play' and b['opened']);pay=m_pay(b);p['balance']+=pay;b.update(phase='won',net=pay-b['stake'])
    else:raise ValueError('Action inconnue.')
def pk_live(g):return [i for i,h in g['hands'].items() if not h['fold']]
def pk_able(r,i):return i in pk_live(r['state']) and r['players'][i]['balance']>0
def pk_next(r,i,pred):
    ids=list(r['players']);start=ids.index(i) if i in ids else -1
    return next((ids[(start+k)%len(ids)] for k in range(1,len(ids)+1) if pred(ids[(start+k)%len(ids)])),None)
def pk_post(r,i,v):
    p=r['players'][i];h=r['state']['hands'][i];v=min(v,p['balance']);p['balance']-=v;h['street']+=v;h['total']+=v

def pk_board(g):
    g['deck'].pop();g['board'] += [g['deck'].pop() for _ in range(3 if not g['board'] else 1)]
def pk_finish(r,show):
    g=r['state'];ls=pk_live(g);hs=g['hands'];g['pots']=[]
    if show:
        while len(g['board'])<5:pk_board(g)
        for i in ls:hs[i]['rank']=evaluate(hs[i]['cards']+g['board']);hs[i]['label']=NAMES[hs[i]['rank'][0]]
    prev=0
    for level in sorted(set(h['total'] for h in hs.values())-{0}):
        contrib=[i for i,h in hs.items() if h['total']>=level];amt=(level-prev)*len(contrib);prev=level;eligible=[i for i in contrib if i in ls]
        if len(contrib)==1 or not eligible:w=contrib
        elif not show:w=eligible
        else:best=max(hs[i]['rank'] for i in eligible);w=[i for i in eligible if hs[i]['rank']==best]
        ids=list(r['players']);start=ids.index(g['button']);w.sort(key=lambda i:(ids.index(i)-start-1)%len(ids));q,rem=divmod(amt,len(w))
        for j,i in enumerate(w):r['players'][i]['balance']+=q+(j<rem)
        g['pots'].append({'amount':amt,'winners':w,'refund':len(contrib)==1})
    g.update(phase='end',show=show,turn=None,net={i:r['players'][i]['balance']-v for i,v in g['before'].items()},msg='Abattage des cartes' if show else 'Tous les autres se sont couchés')
def pk_advance(r,from_i):
    g=r['state'];ls=pk_live(g)
    if len(ls)==1:pk_finish(r,False);return
    g['pending']=[i for i in g['pending'] if pk_able(r,i)];able=[i for i in ls if pk_able(r,i)]
    if not able or len(able)==1 and g['hands'][able[0]]['street']>=g['target']:pk_finish(r,True);return
    if not g['pending']:
        if len(g['board'])==5:pk_finish(r,True);return
        pk_board(g);g.update(target=0,last=g['bb'],pending=able)
        for h in g['hands'].values():h.update(street=0,acted=None)
        pk_advance(r,g['button']);return
    g['turn']=pk_next(r,from_i,lambda i:i in g['pending']);g['msg']='Au tour de '+r['players'][g['turn']]['name']
def pk_canraise(r,i):
    g=r['state'];h=g['hands'][i];return any(j!=i and pk_able(r,j) for j in pk_live(g)) and (h['acted'] is None or g['target']-h['acted']>=g['last']) and r['players'][i]['balance']>g['target']-h['street']
def pk_action(r,i,a,d):
    g=r['state'];p=r['players'][i];phase=g['phase']
    if a=='start':
        require(i==r['host'] and phase in ('ready','end'));ids=[j for j,q in r['players'].items() if q['balance']>0];require(len(ids)>=2,'Deux joueurs avec un solde sont nécessaires.');bb=integer(d.get('bb'),200,MAX)
        g.update(phase='play',bb=bb,board=[],round=g['round']+1,deck=deck(),before={j:q['balance'] for j,q in r['players'].items()},hands={j:{'cards':[],'fold':False,'street':0,'total':0,'acted':None} for j in ids},show=False)
        g['button']=pk_next(r,g['button'],lambda j:j in ids);g['sb']=g['button'] if len(ids)==2 else pk_next(r,g['button'],lambda j:j in ids);g['big']=pk_next(r,g['sb'],lambda j:j in ids);pk_post(r,g['sb'],bb//2);pk_post(r,g['big'],bb)
        j=g['button']
        for _ in range(2):
            for _ in ids:j=pk_next(r,j,lambda k:k in ids);g['hands'][j]['cards'].append(g['deck'].pop())
        g.update(target=bb,last=bb,pending=[j for j in ids if pk_able(r,j)]);pk_advance(r,g['big'])
    else:
        require(phase=='play' and g['turn']==i);h=g['hands'][i];call=max(0,g['target']-h['street'])
        if a=='fold':h['fold']=True
        elif a=='call':pk_post(r,i,call);h['acted']=g['target']
        elif a in ('raise','allin'):
            desired=h['street']+p['balance'] if a=='allin' else integer(d.get('amount'),1,h['street']+p['balance'])
            if desired<=g['target']:require(a=='allin');pk_post(r,i,call);h['acted']=g['target']
            else:
                require(pk_canraise(r,i),'Relance non autorisée.');inc=desired-g['target'];require(inc>=g['last'] or desired==h['street']+p['balance'],'Relance trop faible.');pk_post(r,i,desired-h['street']);g['target']=h['street'];h['acted']=g['target'];g['last']=max(g['last'],inc)
                g['pending']=list(set(g['pending'])|{j for j in pk_live(g) if j!=i and pk_able(r,j) and g['hands'][j]['street']<g['target']})
        else:raise ValueError('Action inconnue.')
        g['pending']=[j for j in g['pending'] if j!=i];pk_advance(r,i)
def idle(r):
    g=r['state'];return not g or (r['game']=='m' and all(b['phase']!='play' for b in g['boards'].values())) or (r['game']!='m' and g['phase'] in ('bet','ready','end'))
def public(r,i):
    g=r['state'];s=copy.deepcopy(g);game=r['game']
    if game=='bj':
        s.pop('shoe',None);s.pop('ins_pending',None)
        if not s['reveal'] and len(s['dealer'])>1:s['dealer'][1]='??'
        if g['phase']=='play' and g['turn']==i:
            h=g['hands'][i][g['hi']];s['canSplit']=len(h['cards'])==2 and len(g['hands'][i])<4 and not h['aces'] and r['players'][i]['balance']>=h['bet'] and total([h['cards'][0]])[0]==total([h['cards'][1]])[0]
    elif game=='m':
        s={'boards':{}}
        for j,b in g['boards'].items():
            if j!=i:s['boards'][j]={'phase':b['phase'],'count':len(b['opened'])};continue
            b=copy.deepcopy(b)
            if b['phase']=='play':b.pop('hidden',None)
            b['payout']=str(m_pay(b));s['boards'][j]=b
    elif game=='pk':
        s.pop('deck',None);s.pop('before',None)
        for j,h in s.get('hands',{}).items():
            if j!=i and not(g['phase']=='end' and g['show'] and not h['fold']):h['cards']=['??','??']
        if g['phase']=='play' and g['turn']==i:s['canRaise']=pk_canraise(r,i)
    # Amounts can exceed JS's exact integer range in Mines; encode all large integers as strings.
    def safe(v):
        if type(v) is int and abs(v)>9007199254740991:return str(v)
        if isinstance(v,dict):return {k:safe(x) for k,x in v.items()}
        if isinstance(v,(list,tuple)):return [safe(x) for x in v]
        return v
    return safe({'code':r['code'],'me':i,'host':r['host'],'players':r['players'],'game':game,'state':s,'version':r['version'],'idle':idle(r)})

def auth(d):
    r=ROOMS.get(str(d.get('code','')).upper());require(r is not None,'Salon introuvable.');i=r['tokens'].get(d.get('token'));require(i is not None,'Session invalide.');return r,i

def dispatch(path,d):
    if path in ('/api/create','/api/join'):
        name=str(d.get('name','')).strip()[:24];require(name,'Prénom requis.');token=secrets.token_urlsafe(32);i=secrets.token_hex(8)
        if path.endswith('create'):
            require(len(ROOMS)<500,'Serveur complet.');capital=integer(d.get('capital'),100,MAX);code=''.join(RNG.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
            while code in ROOMS:code=''.join(RNG.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
            r={'code':code,'host':i,'players':{},'tokens':{},'capital':capital,'game':'menu','state':{},'version':0,'updated':time.time()};ROOMS[code]=r
        else:
            r=ROOMS.get(str(d.get('code','')).upper());require(r is not None,'Salon introuvable.');require(len(r['players'])<8,'Salon complet.');require(idle(r),'Attendez la fin de la manche.')
        r['players'][i]={'name':name,'balance':r['capital']};r['tokens'][token]=i;r['version']+=1;r['updated']=time.time();return {'token':token,'code':r['code'],'state':public(r,i)}
    r,i=auth(d);r['updated']=time.time()
    if path=='/api/state':return public(r,i)
    require(path=='/api/action');a=d.get('action');require(isinstance(a,str))
    if a=='game':
        require(i==r['host'] and idle(r),'Seul le créateur peut changer de jeu entre les manches.');g=d.get('game');require(g in ('menu','bj','ru','m','pk'));r['game']=g;r['state']=new_game(g) if g!='menu' else {}
    else:
        require(r['game'] in ('bj','ru','m','pk'));require(d.get('game')==r['game'],'Le jeu a changé.');backup=copy.deepcopy((r['players'],r['state']))
        try: {'bj':bj_action,'ru':ru_action,'m':m_action,'pk':pk_action}[r['game']](r,i,a,d)
        except Exception:r['players'],r['state']=backup;raise
    r['version']+=1;return public(r,i)
class Handler(BaseHTTPRequestHandler):
    def reply(self,status,obj):
        b=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/health':return self.reply(200,{'ok':True})
        if path not in ('/','/index.html'):return self.reply(404,{'error':'Introuvable'})
        b=(ROOT/'index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_POST(self):
        try:
            n=int(self.headers.get('Content-Length','0'));require(0<n<20000);d=json.loads(self.rfile.read(n));require(isinstance(d,dict))
            with LOCK:
                for k in list(ROOMS):
                    if time.time()-ROOMS[k]['updated']>86400:del ROOMS[k]
                out=dispatch(urlparse(self.path).path,d)
            self.reply(200,out)
        except (ValueError,TypeError,KeyError,OverflowError) as e:self.reply(400,{'error':str(e) if isinstance(e,ValueError) else 'Requête invalide.'})
        except Exception as e: print('Erreur:',repr(e),flush=True);self.reply(500,{'error':'Erreur du serveur. Aucune action validée.'})
    def log_message(self,*args):pass
if __name__=='__main__':
    port=int(os.environ.get('PORT','8080'));print(f'Casino Royal Online : http://localhost:{port}',flush=True);ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
