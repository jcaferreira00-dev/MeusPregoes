# Dados no IndexedDB (v1.198.0): migra do localStorage sem perder nada, grava na hora, junta a reserva e não fica preso ao limite de ~5 MB.
import json, sys, glob, os, functools, threading, http.server
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from _dados import LER
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=os.getcwd()))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d/' % srv.server_address[1]
ok = True
def chk(n, c):
    global ok; print(('OK   ' if c else 'FALHA'), n); ok = ok and bool(c)
st = {'version': 1, 'config': {'updatedAt': 5, 'empresa': {'nome': 'Empresa Teste'}}, 'pregoes': [], 'itens': []}
for f in glob.glob('buscas/meus-pregoes-*.json'):
    j = json.load(open(f, encoding='utf-8')); st['pregoes'] += j.get('pregoes', []); st['itens'] += j.get('itens', [])
for k in ('pregoes', 'itens'):
    seen = set(); st[k] = [x for x in st[k] if not (x['id'] in seen or seen.add(x['id']))]
N = [len(st['pregoes']), len(st['itens'])]
CONTA = "()=>[window.__app.store.full().pregoes.length, window.__app.store.full().itens.length]"
ITEM = "(id)=>window.__app.store.full().itens.find(i=>i.id===id)"
LS = "()=>localStorage.getItem('mp.state.v1')"
alvo, outro = st['itens'][0]['id'], st['itens'][1]['id']
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    for h in ['**/gstatic.com/**', '**/api.bcb.gov.br/**']: pg.route(h, lambda r: r.abort())
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    def abre():
        pg.wait_for_function('()=>window.__app && window.__app.store', timeout=15000); pg.wait_for_timeout(300)
    pg.goto(BASE + 'manifest.webmanifest')
    pg.evaluate("(s)=>localStorage.setItem('mp.state.v1', s)", json.dumps(st))
    pg.goto(BASE + 'index.html'); abre()
    chk('migrou: todos os pregões e itens presentes', pg.evaluate(CONTA) == N)
    chk('localStorage liberado depois de conferir', pg.evaluate(LS) is None)
    d = json.loads(pg.evaluate(LER))
    chk('IndexedDB tem tudo, inclusive os dados da empresa', [len(d['pregoes']), len(d['itens'])] == N and d['config']['empresa']['nome'] == 'Empresa Teste')
    copia = pg.evaluate("()=>new Promise(ok=>{const r=indexedDB.open('mp.dados',1);r.onsuccess=()=>{const g=r.result.transaction('kv').objectStore('kv').get('mp.state.v1.antes');g.onsuccess=()=>{r.result.close();ok(!!(g.result&&g.result.raw))}}})")
    chk('ficou a cópia do formato antigo', copia)
    # grava e recarrega imediatamente
    pg.evaluate("(id)=>{ window.__app.store.patchItem(id, i=>{ i.obs='GRAVA-E-FECHA'; }); location.reload(); }", alvo)
    pg.wait_for_timeout(1200); abre()
    chk('alteração seguida de recarregar não se perde', pg.evaluate(ITEM, alvo)['obs'] == 'GRAVA-E-FECHA')
    # versão antiga / reserva gravou no localStorage: junta sem perder o que é mais novo aqui
    velho = json.loads(json.dumps(st)); velho['itens'][1]['obs'] = 'DA-RESERVA'; velho['itens'][1]['updatedAt'] = 9999999999999
    pg.evaluate("(s)=>localStorage.setItem('mp.state.v1', s)", json.dumps(velho)); pg.reload(); abre()
    chk('junta o registro mais novo da reserva', pg.evaluate(ITEM, outro)['obs'] == 'DA-RESERVA')
    chk('mantém o registro mais novo do IndexedDB', pg.evaluate(ITEM, alvo)['obs'] == 'GRAVA-E-FECHA')
    chk('reserva liberada e nada duplicado', pg.evaluate(LS) is None and pg.evaluate(CONTA) == N)
    # bem acima do limite do localStorage
    pg.evaluate("(id)=>window.__app.store.patchItem(id, i=>{ i.descEdital='x'.repeat(8e6); })", alvo); pg.reload(); abre()
    chk('guarda bloco maior que o limite do localStorage', len(pg.evaluate(ITEM, alvo)['descEdital']) == 8000000)
    # conexão derrubada (iPhone em segundo plano): reabre e grava
    pg.evaluate("""(id)=>{ const o=IDBDatabase.prototype.transaction; let f=true; IDBDatabase.prototype.transaction=function(){ if(f){ f=false; throw new DOMException('caiu','InvalidStateError'); } return o.apply(this,arguments); }; window.__app.store.patchItem(id, i=>{ i.obs='REABRIU'; }); }""", alvo)
    pg.wait_for_timeout(600); pg.reload(); abre()
    chk('conexão derrubada: grava mesmo assim', pg.evaluate(ITEM, alvo)['obs'] == 'REABRIU')
    # IndexedDB recusando gravar: reserva no localStorage e junta depois
    pg.evaluate("""(id)=>{ IDBObjectStore.prototype.put=function(){ throw new DOMException('cheio','QuotaExceededError'); }; window.__app.store.patchItem(id, i=>{ i.obs='NA-RESERVA'; }); }""", alvo)
    pg.wait_for_timeout(2500)
    chk('gravação recusada vai para a reserva', pg.evaluate(LS) is not None)
    pg.reload(); abre()
    chk('reserva volta para o IndexedDB na abertura seguinte', pg.evaluate(ITEM, alvo)['obs'] == 'NA-RESERVA' and pg.evaluate(LS) is None)
    pg.goto(BASE + 'depurador/index.html'); pg.wait_for_timeout(2500)
    pg.goto(BASE + 'concorrentes/index.html'); pg.wait_for_timeout(1500)
    chk('sem erro de JavaScript', not errs); errs and print(errs[:3])
    b.close()
srv.shutdown()
print('TUDO OK' if ok else 'COM FALHAS'); sys.exit(0 if ok else 1)
