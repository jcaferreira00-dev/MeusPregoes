# Os dados do app ficam no IndexedDB (v1.198.0): semear = apagar o banco e pôr no localStorage, que o app migra ao recarregar.
SEMEAR = """async (s) => { await new Promise((ok) => { const r = indexedDB.deleteDatabase('mp.dados'); r.onsuccess = r.onerror = r.onblocked = () => ok(); }); if (s) localStorage.setItem('mp.state.v1', s); }"""
# lê o que está gravado no aparelho (texto JSON)
LER = """() => new Promise((ok) => { const r = indexedDB.open('mp.dados', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => { const db = r.result; const g = db.transaction('kv').objectStore('kv').get('mp.state.v1'); g.onsuccess = () => { db.close(); ok(g.result ? JSON.stringify(g.result) : null); }; }; })"""
