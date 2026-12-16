"""Funções protegidas do Meus Pregões: rodar ANTES de publicar (python3 tests/protegidas.py).
Se alguma falhar, NÃO publicar: alguma coisa que o João usa sumiu."""
import json, sys, time, os
from playwright.sync_api import sync_playwright
APP = 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
t = int(time.time() * 1000)
P = lambda **k: dict(dict(cidadeUf='Tibagi/PR', plataforma='BLL', status='Analisando', viagens=1, pedagio=0, createdAt=t, updatedAt=t, deleted=False), **k)
I = lambda **k: dict(dict(unidade='Un', frete=0, margem=None, semLance=False, alternativas=[], createdAt=t, updatedAt=t, deleted=False), **k)
st = {'version': 1, 'config': {'margemPadrao': 0.4, 'consumo': 10, 'combustivel': 6.5, 'desgaste': 0.3},
      'pregoes': [P(id='p1', numero='1/2026', orgao='Prefeitura Municipal de Teste', km=200, obs='Ligar antes', exigencias='SICAF e CND estadual', sessao='2099-01-10T09:00', prazoPropostas='2099-01-10T08:00'),
                  P(id='p2', numero='2/2026', orgao='Prefeitura Municipal de Semkm', km=None)],
      'itens': [I(id='a', pregaoId='p1', itemEdital='01', descricao='Item com lance', qtd=100, custo=5, teto=10, lanceFinal=8,
                  alternativas=[{'loja': 'Loja X', 'link': 'https://x.com/p', 'custo': 50, 'emb': 10, 'frete': 0, 'usar': False}]),
                I(id='b', pregaoId='p1', itemEdital='02', descricao='Item sem lance', qtd=10, custo=20, teto=30, revisar='Conferir isto'),
                I(id='c', pregaoId='p1', itemEdital='03', descricao='Lance acima do teto', qtd=5, custo=5, teto=9, lanceFinal=27),
                I(id='d', pregaoId='p2', itemEdital='01', descricao='Item de pregão sem km', qtd=5, custo=5, teto=9)]}
falhas, erros = [], []
def ok(cond, nome):
    print(('OK   ' if cond else 'FALHA') + ' ' + nome)
    if not cond: falhas.append(nome)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1500, 'height': 950})
    for h in ['**/gstatic.com/**', '**/nominatim.openstreetmap.org/**', '**/router.project-osrm.org/**']: pg.route(h, lambda r: r.abort())
    pg.on('pageerror', lambda e: erros.append(str(e)))
    pg.goto(APP); pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s)}", json.dumps(st))
    for vw in [(1500, 950), (960, 1000), (390, 844)]:
        pg.set_viewport_size({'width': vw[0], 'height': vw[1]})
        for tab in ['painel', 'pregoes', 'itens', 'acomp', 'pdf', 'config']:
            pg.evaluate("(t)=>localStorage.setItem('mp.ui',JSON.stringify({tab:t}))", tab); pg.reload(); pg.wait_for_timeout(500)
    pg.set_viewport_size({'width': 1500, 'height': 950})
    pg.evaluate("()=>localStorage.setItem('mp.ui',JSON.stringify({tab:'painel'}))"); pg.reload(); pg.wait_for_timeout(800)
    ok('Informar km da entrega' in pg.inner_text('#main'), 'Painel: pendência de pregão sem km')
    pg.evaluate("()=>localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))"); pg.reload(); pg.wait_for_timeout(800)
    txt = pg.inner_text('#main')
    ok('Sem km da entrega' in txt, 'Cartão do pregão: etiqueta sem km')
    ok('para revisar' in txt, 'Cartão do pregão: itens para revisar')
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(800)
    A = lambda i: pg.inner_text(f'article.icard[data-id={i}]')
    a, bb, c = A('a'), A('b'), A('c')
    ok('MEU LUCRO NO LANCE' in a.upper(), 'Item com lance: destaque "Meu lucro no lance"')
    ok('GANHANDO SÓ ESTE' in a.upper() and 'edital total' not in a.lower() and 'Mín. total' not in a, 'Item: cartão limpo (lucro ganhando só este, sem edital total/mínimo total)')
    pg.evaluate("()=>document.querySelector('article.icard[data-id=a] [data-act=item-det]').click()"); pg.wait_for_timeout(300)
    dt = pg.inner_text('.det-dlg')
    ok('sem prejuízo' in dt.lower() and 'Edital total' in dt and 'Mínimo total' in dt and 'Viagem' in dt and 'Custo unit. final' in dt, 'Item: botão de detalhes dos custos e lucros (sem prejuízo, edital total, mínimo total, viagem)')
    pg.evaluate("()=>document.querySelector('[data-det-fechar]').click()")
    ok('Posso baixar do teto' in a and 'Lucro no lance' in a, 'Item: "Posso baixar do teto" e "Lucro" no cartão')
    ok('pelo teto' not in a.lower(), 'Item com lance: sem "lucro pelo teto"')
    ok('VALOR MÍNIMO P/ PROPOSTA' in bb.upper(), 'Item sem lance: destaque "Valor mínimo p/ proposta"')
    ok('REVISAR' in bb.upper() and pg.query_selector('article.icard[data-id=b] [data-act=item-revisado]') is not None, 'Item: alerta Revisar com botão Revisado')
    ok('ACIMA do teto' in c, 'Item: lance acima do teto em vermelho')
    ok(pg.query_selector('article.icard[data-id=a] a.comprar-btn[aria-label*="Loja X"]') is not None and 'Comprar' in a, 'Item: botão Comprar (loja no balão; decisão F31 de 04/11/2026)')
    pg.evaluate("()=>document.querySelector('[data-act=editar-item][data-id=a]').click()"); pg.wait_for_timeout(900)
    f = pg.inner_text('.sheet')
    ok('MEU LUCRO NO LANCE' in f.upper() and 'sem prejuízo' in f and 'no total' in f, 'Janela do item: destaque + total se ganhar só este')
    pg.evaluate("()=>{const d=document.querySelector('.sheet .calc-det'); if(d) d.open=true;}")
    f = pg.inner_text('.sheet')
    ok('Posso baixar do teto' in f and 'Lucro no lance' in f, 'Janela do item: posso baixar + lucro (recolhidos em "Ver cálculos", decisão de 09/11/2026)')
    ok(pg.query_selector('.sheet #locBtn') is not None and pg.query_selector('.sheet [name=margem][type=hidden]') is not None, 'Janela do item: GPS do local de entrega e margem do item só no dado (margem padrão na Config)')
    ok('anúncio de 10 un.' in f and 'Abrir' in f, 'Janela do item: opção com unidades no anúncio e botão Abrir')
    ok(not pg.evaluate("()=>document.querySelector('[name=custo]').readOnly"), 'Janela do item: custo nunca travado')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    pg.evaluate("()=>localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))"); pg.reload(); pg.wait_for_timeout(800)
    pg.click('[data-act=novo-pregao]'); pg.wait_for_timeout(700)
    pg.fill('[name=numero]', '99/2026'); pg.fill('[name=orgao]', 'Teste'); pg.fill('[name=km]', '')
    pg.click('.sheet button[type=submit]'); pg.wait_for_timeout(600)
    salvo = any(x['numero'] == '99/2026' for x in json.loads(pg.evaluate("()=>localStorage.getItem('mp.state.v1')"))['pregoes'])
    ok(not salvo, 'Cadastro do pregão: não salva sem km')
    ex = pg.evaluate("()=>{const p=window.__app.store.get().pregoes.find(x=>x.id==='p1');return [p.obs,p.exigencias]}")
    ok(ex[0] == 'Ligar antes\nExigências: SICAF e CND estadual' and not ex[1], 'Exigências juntadas às Observações (F82), sem perder o texto')
    pg.evaluate("()=>localStorage.setItem('mp.ui',JSON.stringify({tab:'painel'}))"); pg.reload(); pg.wait_for_timeout(800)
    pt = pg.evaluate("()=>document.querySelector('#main').textContent")  # v1.187.0: Análises recolhidas no PC (conteúdo existe, só fechado)
    ok(all(k.upper() in pt.upper() for k in ['LIMITE DO MEI', 'Saldo disponível', 'Comprometido', 'LUCRO GARANTIDO', 'Garantido depois do DAS', 'Ata sem empenho', 'DAS no ano', 'RESULTADO DAS PROPOSTAS', 'Margem dos ganhos', 'Em aberto', 'Encerrados', 'Livre']), 'Painel: limite do MEI, DAS, resultado e status continuam visíveis (Rodada 2)')
    ok(all(k.upper() in pt.upper() for k in ['LUCRO DAS VENDAS', 'Consolidado', 'Entregue · falta o Pix', 'Falta entregar']), 'Painel: Lucro das vendas (previsto x consolidado, v1.186.0)')
    # limite do MEI (10/11/2026, v1.151.0): ata de registro de preços ganha SEM empenho não compromete o limite; com empenho compromete; compra direta compromete
    lm = pg.evaluate("""()=>{const C=window.Core;const t=1;
      const P=(id,tp,extra)=>Object.assign({id,numero:id,orgao:'O',cidadeUf:'A/PR',status:'Aguardando empenho',tipoCompra:tp,km:10,viagens:1,createdAt:t,updatedAt:t,deleted:false},extra||{});
      const I=(id,pid)=>({id,pregaoId:pid,itemEdital:'01',descricao:'x',unidade:'Un',qtd:10,custo:5,teto:10,frete:0,ganhou:true,semLance:false,alternativas:[],createdAt:t,updatedAt:t,deleted:false});
      const st={version:1,config:{fatFora:0},pregoes:[P('a','SRP'),P('b','SRP',{empenhoData:'2026-11-01'}),P('c','Aquisição'),P('d','Aquisição',{status:'Analisando'})],itens:[I('ia','a'),I('ib','b'),I('ic','c'),I('id','d')]};
      st.itens[3].ganhou=undefined; st.pregoes.push(P('e','SRP',{empenhoData:'2026-11-01',empenhoValor:50})); st.itens.push(I('ie','e'));
      const R=C.computeAll(C.migrate?C.migrate(st):st); return [R.mei.ataSemEmp, R.mei.aFaturar, R.mei.nAta, R.mei.lucroN.analise>0];}""")
    ok(lm == [150, 250, 2, True], 'Limite do MEI: ata sem empenho fica fora do comprometido; com empenho e compra direta entram; empenho parcial (valor empenhado) compromete só o valor informado; análise não conta como ganho %s' % lm)
    rp = pg.evaluate("""()=>{const C=window.Core;const cfg={pdfPadrao:{desc:{tituloTexto:'ANEXO VELHO',blocos:[{titulo:'X',texto:'y'}]}},proposta:{},empresa:{}};
      const p={id:'z',numero:'9/2026',pagamentoDias:15,pdfOpts:{validade:90,prazoEntrega:'5 dias',desc:{tabela:true,tituloTexto:'EDITAL',blocos:[{titulo:'CL',texto:'t'}]},documentos:[{titulo:'D'}],anonima:true}};
      const o=C.resolverPdfOpts(p,cfg,'inicial'), f=C.resolverPdfOpts(p,cfg,'final');
      return [o.pagamento,o.validade,o.prazoEntrega,o.desc.tabela,o.desc.tituloTexto,o.documentos.length,o.desc.blocos.map(b=>b.titulo).join('|'),o.anonima,f.anonima];}""")
    ok(rp == ['15 dias', 90, '5 dias', False, 'PROPOSTA DE PREÇOS', 0, 'Preços|Custos trabalhistas (art. 63, § 1º)|Condições do edital|Produtos|Garantia|Entrega|Enquadramento|Representante legal', True, False], 'Proposta: modelo padrão para todos (só as condições do pregão valem; sem cláusulas/declarações do edital) %s' % rp)
    gr = pg.evaluate("""()=>{const C=window.Core;const g=(po)=>C.resolverPdfOpts({id:'g',numero:'1/2026',pdfOpts:po},{proposta:{},empresa:{}},'inicial').desc.blocos.find(b=>b.titulo==='Garantia').texto;
      return [g({garantia:'12 meses'}),g({})];}""")
    ok('garantia de 12 meses' in gr[0] and 'garantia legal' in gr[1], 'Proposta: campo Garantia do pregão (12 meses) e frase padrão quando vazio')
    ok('pdf-previa' in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'index.html'), encoding='utf-8').read(), 'Proposta: botão Visualizar (rascunho) existe')
    # sincronização com duas fontes: config mais nova com a empresa vazia não apaga os dados da empresa/bancários (05/11/2026)
    m = pg.evaluate("""()=>{const C=window.Core;
      const cheio={version:1,config:{updatedAt:1000,empresa:{nome:'EMPRESA TESTE',cnpj:'11.111.111/0001-11',banco:'208',conta:'123'}},pregoes:[],itens:[]};
      const vazio={version:1,config:{updatedAt:2000,selicPct:15,empresa:{nome:'',cnpj:'',banco:'',conta:''}},pregoes:[],itens:[]};
      const a=C.mergeState(cheio,vazio).config, b=C.mergeState(vazio,cheio).config;
      const st=C.createStore({getItem:()=>JSON.stringify(vazio),setItem:()=>{}},'x'); const gravou=st.mergeFrom(cheio);
      return [a.empresa.nome,a.empresa.banco,b.empresa.cnpj,b.empresa.conta,a.selicPct,gravou&&st.get().config.empresa.nome];}""")
    ok(m == ['EMPRESA TESTE', '208', '11.111.111/0001-11', '123', 15, 'EMPRESA TESTE'], 'Sincronização/importar backup: dados da empresa e bancários não somem e voltam de um backup antigo')
    u = pg.evaluate("""()=>{const s=window.__app.store; const d0=s.get().config.updatedAt; s.setConfigPath('selicEm','2099-01-01',{silent:true,semData:true}); return [d0, s.get().config.updatedAt];}""")
    ok(u[0] == u[1], 'Selic automática não muda a data da config')
    # Modo pregão (07/11/2026): botão só com status "Proposta enviada"; abre janela com piso e trava abaixo do piso
    stm = json.loads(json.dumps(st)); stm['pregoes'][0]['status'] = 'Proposta enviada'
    pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s);localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))}", json.dumps(stm)); pg.reload(); pg.wait_for_timeout(800)
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(700)
    btn = pg.query_selector('[data-act=modo-pregao]'); ok(btn is not None, 'Modo pregão: botão aparece com o pregão em Proposta enviada')
    if btn:
        with pg.expect_popup() as pi: btn.click()
        w = pi.value; w.wait_for_load_state(); w.wait_for_timeout(300)
        ok('Piso' in w.inner_text('#ca') and 'Teto' in w.inner_text('#ca'), 'Modo pregão: mostra teto e piso do item')
        w.fill('#ia', '0,50'); w.wait_for_timeout(100)
        ok('ABAIXO DO PISO' in w.inner_text('#ra').upper(), 'Modo pregão: lance abaixo do piso é recusado (prejuízo)')
        w.dispatch_event('#ia', 'change'); ok(w.input_value('#ia') != '0,5' and w.input_value('#ia') != '0,50', 'Modo pregão: ao sair do campo volta para o piso')
        ok(w.query_selector('#ca button[data-v]') is not None and w.query_selector('#ca button[data-f]') is not None, 'Modo pregão: botões Venci e Já foi em cada item')
        # caixa já preenchida (sem lance no cadastro = teto cortado em centavos) e triângulo só com muitas unidades
        ok(w.input_value('#ia') not in ('', None), 'Modo pregão: caixa do lance já vem preenchida (lance do cadastro ou teto)')
        ok(w.query_selector('#ca .rk') is not None, 'Modo pregão: triângulo de risco em item com 30 unidades ou mais (item a tem 100)')
        w.close()
    # fila da janela -> app: Venci grava o lance final e marca vencido; Já foi marca não ganho; '' reabre
    pg.evaluate("()=>{localStorage.setItem('mp.modo.fila',JSON.stringify([{k:'1',id:'a',res:'venci',lance:9.5},{k:'2',id:'b',res:'perdi',lance:null}]));window.dispatchEvent(new Event('focus'))}"); pg.wait_for_timeout(500)
    ra = pg.evaluate("()=>{const g=(i)=>window.__app.store.get().itens.find(x=>x.id===i);return [g('a').ganhou,g('a').lanceFinal,g('b').ganhou]}")
    ok(ra == [True, 9.5, False], 'Modo pregão: Venci grava lance final e vence; Já foi marca não ganho (proposta final só com vencidos) %s' % ra)
    pg.evaluate("()=>{localStorage.setItem('mp.modo.fila',JSON.stringify([{k:'3',id:'a',res:'',lance:null}]));window.dispatchEvent(new Event('focus'))}"); pg.wait_for_timeout(400)
    ok(pg.evaluate("()=>window.__app.store.get().itens.find(x=>x.id==='a').ganhou") is None, 'Modo pregão: Reabrir volta o item para aguardando')
    pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s)}", json.dumps(st)); pg.reload(); pg.wait_for_timeout(500)
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(600)
    ok(pg.query_selector('[data-act=modo-pregao]') is not None, 'Modo pregão: botão aparece em pregão viável de qualquer status ativo')
    std = json.loads(json.dumps(st))
    for _i in std['itens']:
        if _i['pregaoId'] == 'p1': _i['semLance'] = True
    pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s)}", json.dumps(std)); pg.reload(); pg.wait_for_timeout(500)
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(600)
    ok(pg.query_selector('[data-act=modo-pregao]') is None, 'Modo pregão: botão não aparece sem nenhum item na disputa')
    # Compras.gov (24/11/2026, v1.174.0): selo na etiqueta do cartão e UASG ao lado do tipo no topo do pregão; BLL com selo verde; outras plataformas com selo roxo e o nome
    stc = json.loads(json.dumps(st)); stc['pregoes'][0]['plataforma'] = 'Compras.gov.br'; stc['pregoes'][0]['uasg'] = '987763'
    pg.set_viewport_size({'width': 1500, 'height': 950})
    pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s);localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))}", json.dumps(stc)); pg.reload(); pg.wait_for_timeout(800)
    # v1.187.0 (pedido do João, 14/12/2026): o selo de plataforma saiu do cartão (poluía); fica no topo do pregão e no alerta "Pregão hoje"
    ok(pg.query_selector('[data-id=p1] .plat-tab') is None, 'Selo de plataforma não polui o cartão (v1.187.0)')
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(600)
    ok('UASG 987763' in pg.inner_text('.hero-tags') and 'Compras.gov' in pg.inner_text('.hero-tags'), 'Compras.gov: topo do pregão mostra UASG e selo ao lado do tipo')
    stb = json.loads(json.dumps(stc)); stb['pregoes'][0]['plataforma'] = 'BLL'; stb['pregoes'][0]['uasg'] = ''
    pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s);localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))}", json.dumps(stb)); pg.reload(); pg.wait_for_timeout(800)
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(600)
    ok('BLL' in pg.inner_text('.hero-tags'), 'Selo BLL no topo do pregão (sem UASG)')
    pg.evaluate("()=>localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))")
    stx = json.loads(json.dumps(stb)); stx['pregoes'][0]['plataforma'] = 'Licitanet'
    pg.evaluate("(s)=>{localStorage.setItem('mp.state.v1',s);localStorage.setItem('mp.ui',JSON.stringify({tab:'pregoes'}))}", json.dumps(stx)); pg.reload(); pg.wait_for_timeout(800)
    pg.evaluate("()=>document.querySelector('[data-act=abrir-pregao][data-id=p1]').click()"); pg.wait_for_timeout(600)
    ok('Licitanet' in pg.inner_text('.hero-tags'), 'Selo de outra plataforma mostra o nome dela no topo do pregão')
    b.close()
ok(not erros, 'Sem erro de JavaScript em nenhuma guia (PC, tela dividida e celular)' + ('' if not erros else ': ' + erros[0][:120]))
print('\n' + ('TUDO OK' if not falhas else str(len(falhas)) + ' FALHA(S): NÃO PUBLICAR'))
sys.exit(1 if falhas else 0)
