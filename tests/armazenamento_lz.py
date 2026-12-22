# Armazenamento compactado (v1.185.0): estado grande vira bloco LZ no aparelho, volta igual ao recarregar,
# cabe numa cota pequena (como o iPhone) e é gravado ao esconder o app.
import json, sys, glob, os
from playwright.sync_api import sync_playwright
APP = 'file://' + os.path.abspath('index.html')
ok = True
def chk(n, c):
    global ok; print(('OK   ' if c else 'FALHA'), n); ok = ok and c
st = {'version': 1, 'config': {}, 'pregoes': [], 'itens': []}
for f in glob.glob('buscas/meus-pregoes-*.json'):
    j = json.load(open(f, encoding='utf-8')); st['pregoes'] += j.get('pregoes', []); st['itens'] += j.get('itens', [])
for k in ('pregoes', 'itens'):
    seen = set(); st[k] = [x for x in st[k] if not (x['id'] in seen or seen.add(x['id']))]
LS = "()=>localStorage.getItem('mp.state.v1')"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.add_init_script("Object.defineProperty(window, 'indexedDB', {value: undefined, configurable: true})")   # sem IndexedDB: reserva
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(APP); pg.evaluate("(s)=>{localStorage.clear();localStorage.setItem('mp.state.v1',s)}", json.dumps(st)); pg.reload(); pg.wait_for_timeout(800)
    plano = len(pg.evaluate(LS)); print('  JSON puro:', plano, 'caracteres,', len(st['itens']), 'itens')
    # cota pequena, tipo iPhone: recusa gravar valor acima de 600 mil caracteres
    pg.evaluate("""()=>{ const o = Storage.prototype.setItem; window.__erros = 0; Storage.prototype.setItem = function(k, v){ if (k === 'mp.state.v1' && String(v).length > 600000) { window.__erros++; throw new DOMException('cheio', 'QuotaExceededError'); } return o.call(this, k, v); }; }""")
    alvo = st['itens'][0]['id']
    pg.evaluate("(id)=>{ window.__app.store.patchItem(id, (i)=>{ i.obs = 'MUDANCA-1'; }); }", alvo)
    raw = pg.evaluate(LS)
    chk('estado grande gravado compactado (marca no começo)', raw[0] == '\u0001')
    print('  compactado:', len(raw), 'caracteres (', round(plano / len(raw), 1), 'x menor )')
    chk('coube na cota pequena, sem erro de gravação', pg.evaluate('()=>window.__erros') == 0)
    # segunda alteração: fica esperando; ao esconder o app, grava
    pg.evaluate("(id)=>{ window.__app.store.patchItem(id, (i)=>{ i.obs = 'MUDANCA-2'; }); }", alvo)
    pg.evaluate("()=>{ Object.defineProperty(document, 'visibilityState', {value:'hidden', configurable:true}); document.dispatchEvent(new Event('visibilitychange')); }")
    pg.reload(); pg.wait_for_timeout(800)
    obs = pg.evaluate("(id)=>window.__app.store.full().itens.find(i=>i.id===id).obs", alvo)
    chk('ao esconder o app a última alteração foi gravada e volta ao reabrir', obs == 'MUDANCA-2')
    n = pg.evaluate("()=>[window.__app.store.full().pregoes.length, window.__app.store.full().itens.length]")
    chk('nenhum pregão nem item perdido', n == [len(st['pregoes']), len(st['itens'])])
    # compara tudo, campo a campo, com o original
    igual = pg.evaluate("""(orig)=>{ const f = window.__app.store.full(); const m = new Map(f.itens.map(i=>[i.id,i])); let dif = 0; for (const o of orig) { const x = m.get(o.id); if (!x) { dif++; continue; } for (const k of ['descEdital','alternativas','custo','qtd','teto']) if (JSON.stringify(x[k]) !== JSON.stringify(o[k])) dif++; } return dif; }""", [i for i in st['itens'] if i['id'] != alvo])
    chk('campos pesados (descEdital, alternativas, custo...) idênticos ao original', igual == 0)
    chk('sem erro de JavaScript', not errs)
    b.close()
print('TUDO OK' if ok else 'COM FALHAS'); sys.exit(0 if ok else 1)
