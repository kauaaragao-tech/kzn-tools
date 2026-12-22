const $ = s => document.querySelector(s)
const cards = []           // cada link colado
let conf = null, polling = false, lastQ = 1080, lastType = 'video'
try { lastQ = +localStorage.kznQ || 1080; lastType = localStorage.kznType || 'video' } catch {}

const X = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13"/></svg>'
const OK = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="12" fill="#e4111d"/><path d="M7 12.4l3.4 3.4L17 9" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
const LADDER = [[2160, '4K'], [1440, '2K'], [1080, 'Full HD'], [720, 'HD'], [480, 'SD']]

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))
const mb = b => !b ? '' : b > 1e9 ? (b / 1e9).toFixed(1).replace('.', ',') + ' GB' : b > 1e6 ? Math.round(b / 1e6) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' KB'
const clock = s => { s = Math.round(s); const h = s / 3600 | 0, m = (s % 3600) / 60 | 0, x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}` }

async function api(path, body) {
  let r
  try {
    r = await fetch('/api/' + path, body === undefined ? {} : { method: 'POST', headers: { 'X-KZN': window.KZN }, body: JSON.stringify(body) })
  } catch { throw { error: 'O KZN Tools foi fechado. Abra o aplicativo de novo.' } }
  const j = await r.json().catch(() => ({ error: 'Resposta inesperada.' }))
  if (j.reload) location.reload()
  if (!r.ok) throw j
  return j
}

/* ---------- colar e buscar ---------- */
const links = t => [...new Set((t.match(/https?:\/\/[^\s<>"']+/g) || t.match(/(?:www\.)?(?:youtube\.com|youtu\.be|instagram\.com|pinterest\.[a-z.]+|pin\.it)\/[^\s<>"']+/g) || [])
  .map(u => u.replace(/[),.;]+$/, '')).map(u => /^https?:/.test(u) ? u : 'https://' + u))]

function add(text) {
  const found = links(text)
  const urls = found.length ? found : text.trim() ? [text.trim()] : []
  if (!urls.length) { shake($('#form')); return $('#url').focus() }
  document.body.classList.remove('idle')
  $('#url').value = ''
  for (const url of urls.slice(0, 30).reverse()) {
    const c = { key: Math.random().toString(36).slice(2), url, st: 'wait' }
    cards.unshift(c)
    const li = document.createElement('li')
    li.dataset.key = c.key
    $('#list').prepend(li)
    look(c)
    play(li, [{ opacity: 0, transform: 'translateY(-34px) scale(.97)' }, { opacity: 1, transform: 'none' }], { duration: 480 })
  }
}

let running = 0; const queue = []
function look(c) {                      // no máximo 3 buscas ao mesmo tempo
  c.st = 'wait'; draw(c); queue.push(c); next()
}
async function next() {
  if (running >= 3 || !queue.length) return
  const c = queue.shift(); running++
  try {
    c.d = await api('analyze', { url: c.url })
    c.st = 'ready'
    if (c.d.kind === 'video') {
      const t = c.d.tiers
      c.type = lastType === 'audio' && c.d.audio || !t.length ? 'audio' : 'video'
      c.q = (t.find(x => x.q <= lastQ) || t[t.length - 1] || {}).q
      c.aext = 'mp3'
    } else c.sel = new Set(c.d.items.map((_, i) => i))
    c.iext = 'png'
  } catch (e) { c.st = 'fail'; c.err = e }
  running--; draw(c); next()
}

$('#form').onsubmit = e => { e.preventDefault(); add($('#url').value) }
addEventListener('paste', e => {
  if ($('#settings').open) return
  const t = e.clipboardData.getData('text')
  if (links(t).length) { e.preventDefault(); go('link').then(() => add(t)) }
})
addEventListener('dragover', e => e.preventDefault())
addEventListener('drop', e => { e.preventDefault(); const t = e.dataTransfer.getData('text/uri-list') || e.dataTransfer.getData('text'); if (links(t).length) go('link').then(() => add(t)) })

/* ---------- desenho ---------- */
const seg = (name, opts, cls = '', label = '') => `<div class="seg ${cls}" role="group" aria-label="${label}">` + opts.map(o =>
  `<button type="button" data-set="${name}" data-v="${o.v}" aria-pressed="${!!o.on}" ${o.off ? 'disabled' : ''}><span>${o.t}${o.s ? `<small>${o.s}</small>` : ''}</span></button>`).join('') + '<i class="pill"></i></div>'

/* a marcação branca desliza da opção antiga para a nova */
const spot = g => { const b = g.querySelector('[aria-pressed=true]'); return b && { x: b.offsetLeft, y: b.offsetTop, w: b.offsetWidth, h: b.offsetHeight } }
const frame = r => ({ transform: `translate(${r.x}px,${r.y}px)`, width: r.w + 'px', height: r.h + 'px' })
const pills = (root, old = {}) => root.querySelectorAll('.seg').forEach(g => {
  const p = g.querySelector('.pill'), to = spot(g), was = old[g.querySelector('button').dataset.set]
  p.hidden = !to; if (!to) return
  Object.assign(p.style, frame(to))
  if (was && (was.x !== to.x || was.y !== to.y)) play(p, [frame(was), frame(to)], { duration: 340 })
})
addEventListener('resize', () => pills(document))

function draw(c) {
  const li = document.querySelector(`[data-key="${c.key}"]`)
  if (!li) return
  const act = document.activeElement, tall = li.offsetHeight, stage = c.st + (c.job?.state || '')
  const old = {}; li.querySelectorAll('.seg').forEach(g => { old[g.querySelector('button').dataset.set] = spot(g) })
  const keep = li.contains(act) && act.dataset.set ? `[data-set="${act.dataset.set}"][data-v="${act.dataset.v}"]` : null
  const close = `<button class="x" data-do="remove" aria-label="Tirar da lista">${X}</button>`
  if (c.st === 'wait') {
    li.className = 'card slim'
    li.innerHTML = `<div class="wait"><span class="spin"></span><div>${conf?.engine.updating ? 'Atualizando os motores, só um instante' : 'Buscando'}<div class="dim">${esc(c.url)}</div></div></div>${close}`
  } else if (c.st === 'fail') {
    li.className = 'card slim'
    li.innerHTML = `<div class="info"><div><div class="err">${esc(c.err.error)}</div><div class="dim">${esc(c.url)}</div></div>
      <div class="act">${c.err.action ? '<button class="red small" data-do="settings">Abrir ajustes</button>' : ''}<button class="soft" data-do="retry">Tentar de novo</button></div></div>${close}`
  } else c.d.kind === 'video' ? drawVideo(c, li, close) : drawGallery(c, li, close)
  pills(li, old)
  if (stage !== c.stage) {              // mudou de etapa: o cartão se ajusta e mostra o que aconteceu
    if (c.stage && tall && li.offsetHeight !== tall) play(li, [{ height: tall + 'px', overflow: 'hidden' }, { height: li.offsetHeight + 'px', overflow: 'hidden' }], { duration: 460 })
    if (c.stage === 'wait' && c.st === 'ready') li.querySelectorAll('.pic,.info>*').forEach((x, i) => play(x, [{ opacity: 0, transform: 'translateY(12px)' }, { opacity: 1, transform: 'none' }], { duration: 420, delay: i * 45, fill: 'backwards' }))
    if (stage === 'fail' || c.job?.state === 'error') shake(li)
    li.classList.toggle('fresh', c.job?.state === 'done')
    li.classList.toggle('begin', c.job?.state === 'queued')
    c.stage = stage
  }
  if (keep) li.querySelector(keep)?.focus()
  tileText()
  batch()
}

const head = d => `<div><h3>${esc(d.title)}</h3><p class="by">${esc([d.author, d.site].filter(Boolean).join(', no '))}</p></div>`

function drawVideo(c, li, close) {
  const d = c.d, t = d.tiers, cur = t.find(x => x.q === c.q), tall = t[0] && t[0].h > t[0].w
  let opts = ''
  if (c.type === 'video') {
    const known = LADDER.map(([q, l]) => ({ q, l, x: t.find(y => y.q === q) }))
    for (const x of t) if (!known.some(k => k.q === x.q)) known.push({ q: x.q, l: x.label, x })
    const list = known.filter(k => k.x || k.q >= 1080)
    opts = seg('q', list.map(k => ({ v: k.q, t: k.l, on: k.q === c.q, off: !k.x, s: k.x ? (k.x.w && k.x.h ? `${k.x.w} × ${k.x.h}` : 'tamanho original') : 'não tem' })), 'q', 'Qualidade')
  } else if (c.type === 'audio') opts = seg('aext', [{ v: 'mp3', t: 'MP3', s: '320 kbps', on: c.aext === 'mp3' }, { v: 'wav', t: 'WAV', s: 'sem compressão', on: c.aext === 'wav' }], '', 'Formato')
  else opts = seg('iext', [{ v: 'png', t: 'PNG', on: c.iext === 'png' }, { v: 'jpg', t: 'JPG', on: c.iext === 'jpg' }], '', 'Formato')
  const label = c.type === 'video' ? `Baixar MP4${cur && cur.q ? ' em ' + cur.label : ''}` : `Baixar ${(c.type === 'audio' ? c.aext : c.iext).toUpperCase()}`
  const conv = cur && !cur.h264 && conf?.settings.compat
  const side = c.type === 'video' && cur ? [mb(cur.size) && 'cerca de ' + mb(cur.size), conv && 'converte para H.264 no fim'].filter(Boolean).join(', ') : ''
  li.className = 'card'
  li.innerHTML = `<div class="pic ${tall ? 'tall' : ''} ${d.items[0].thumb ? '' : 'none'}">${d.items[0].thumb ? `<img src="/api/thumb/${d.id}/0" alt="">` : ''}${d.duration ? `<span class="time">${clock(d.duration)}</span>` : ''}</div>
    <div class="info">${head(d)}
    ${c.job ? '' : seg('type', [{ v: 'video', t: 'Vídeo', on: c.type === 'video', off: !t.length }, { v: 'audio', t: 'Áudio', on: c.type === 'audio', off: !d.audio }, { v: 'image', t: 'Capa', on: c.type === 'image', off: !d.items[0].thumb }], '', 'O que baixar') + opts}
    <div class="act">${foot(c, label, side)}</div></div>${close}`
}

function drawGallery(c, li, close) {
  const d = c.d, n = c.sel.size, many = d.items.length > 1
  const imgs = d.items.some((x, i) => x.type === 'image' && c.sel.has(i))
  const top = li.querySelector('.cells')?.scrollTop
  li.className = 'card gal'
  li.innerHTML = `<div class="info">${head(d)}
    <div class="cells" role="group" aria-label="Itens do post">${d.items.map((x, i) => `<button type="button" class="cell" data-set="sel" data-v="${i}" aria-pressed="${c.sel.has(i)}" aria-label="${x.type === 'video' ? 'Vídeo' : 'Imagem'} ${i + 1}" ${c.job ? 'disabled' : ''}>
      ${x.thumb ? `<img src="/api/thumb/${d.id}/${i}" alt="" loading="lazy">` : ''}${OK}<em>${x.type === 'video' ? 'Vídeo' : x.w ? `${x.w} × ${x.h}` : 'Imagem'}</em></button>`).join('')}</div>
    ${imgs && !c.job ? seg('iext', [{ v: 'png', t: 'PNG', on: c.iext === 'png' }, { v: 'jpg', t: 'JPG', on: c.iext === 'jpg' }], 'short', 'Formato das imagens') : ''}
    <div class="act">${foot(c, !many ? `Baixar ${imgs ? c.iext.toUpperCase() : 'MP4'}` : n === d.items.length ? `Baixar os ${n}` : n === 1 ? 'Baixar 1 item' : `Baixar ${n} itens`, many && !c.job ? 'Clique nas imagens para escolher quais baixar.' : '', !n)}</div></div>${close}`
  if (top) li.querySelector('.cells').scrollTop = top
}

function foot(c, label, side, off) {
  const j = c.job
  if (!j) return `<button class="red" data-do="download" ${off ? 'disabled' : ''}>${esc(label)}</button>${side ? `<span class="dim">${esc(side)}</span>` : ''}`
  if (j.state === 'done') return `<div class="done">${OK}<div><b>${esc(j.name)}</b><span class="dim">${esc([j.detail, mb(j.size)].filter(Boolean).join(', '))}</span></div></div>
    <button class="soft" data-do="reveal">Mostrar na pasta</button><button class="soft" data-do="again">Baixar outro formato</button>`
  if (j.state === 'error') return `<div class="err">${esc(j.error)}</div>${j.action ? '<button class="red small" data-do="settings">Abrir ajustes</button>' : ''}<button class="soft" data-do="again">Tentar de novo</button>`
  return `<div class="bar" style="--p:${j.pct / 100}"><i></i><span class="ph">${esc(phase(j))}</span><b>${Math.floor(j.pct)}%</b></div><button class="soft" data-do="cancel">Cancelar</button>`
}
const phase = j => j.phase + (j.speed ? `, ${mb(j.speed)}/s` : '') + (j.eta > 2 ? `, falta ${clock(j.eta)}` : '')

/* no hub, a peça avisa o que está baixando */
function tileText() {
  const n = cards.filter(c => ['queued', 'running'].includes(c.job?.state)).length, el = $('#tileText')
  const t = n ? `${n === 1 ? '1 download' : n + ' downloads'} em andamento` : el.dataset.text
  if (el.textContent !== t) el.textContent = t
}

function batch() {
  const r = cards.filter(c => c.st === 'ready' && !c.job && (!c.sel || c.sel.size))
  $('#batch').hidden = r.length < 2
  $('#batchText').textContent = `${r.length} links prontos`
}

/* ---------- ações ---------- */
$('#list').onclick = async e => {
  const b = e.target.closest('button'); if (!b) return
  const c = cards.find(x => x.key === b.closest('li').dataset.key); if (!c) return
  const { set, v } = b.dataset
  if (set) {
    if (set === 'sel') { const i = +v; c.sel.has(i) ? c.sel.delete(i) : c.sel.add(i) }
    else if (set === 'q') { c.q = lastQ = +v }
    else { c[set] = v; if (set === 'type' && v !== 'image') lastType = v }
    try { localStorage.kznQ = lastQ; localStorage.kznType = lastType } catch {}
    draw(c)
    if (set === 'sel') play(document.querySelector(`[data-key="${c.key}"] [data-set=sel][data-v="${v}"]`), [{ transform: 'scale(.94)' }, { transform: 'none' }], { duration: 380, easing: SPRING })
    return
  }
  switch (b.dataset.do) {
    case 'remove':
      if (c.job && ['queued', 'running'].includes(c.job.state)) api('cancel', { job: c.job.id }).catch(() => {})
      cards.splice(cards.indexOf(c), 1); if (queue.includes(c)) queue.splice(queue.indexOf(c), 1)
      { const li = b.closest('li'), end = () => { li.remove(); if (!cards.length) document.body.classList.add('idle') }
        li.removeAttribute('data-key')
        const a = play(li, [{ height: li.offsetHeight + 'px', opacity: 1, overflow: 'hidden' }, { height: 0, opacity: 0, paddingTop: 0, paddingBottom: 0, marginBottom: '-14px', transform: 'scale(.97)', overflow: 'hidden' }], { duration: 280, easing: 'ease-in-out' })
        a ? a.onfinish = end : end() }
      batch(); tileText()
      $('#url').focus(); break
    case 'retry': look(c); break
    case 'settings': openSettings(); break
    case 'download': download(c); break
    case 'cancel': b.disabled = true; api('cancel', { job: c.job.id }).catch(() => {}); break
    case 'reveal': api('reveal', { job: c.job.id }).catch(x => { c.job = { ...c.job, state: 'error', error: x.error }; draw(c) }); break
    case 'again': c.job = null; draw(c)
  }
}
$('#batchGo').onclick = () => cards.filter(c => c.st === 'ready' && !c.job && (!c.sel || c.sel.size)).reverse().forEach(download)

async function download(c) {
  const ext = c.d.kind === 'video' && c.type === 'audio' ? c.aext : c.iext
  c.job = { state: 'queued', phase: 'Na fila', pct: 0 }; draw(c)
  try {
    const r = await api('download', { id: c.d.id, type: c.type, quality: c.q, ext, items: c.sel && [...c.sel].sort((a, b) => a - b) })
    c.job.id = r.job; poll()
  } catch (e) { c.job = { state: 'error', error: e.error, action: e.action }; draw(c) }
}

async function poll() {
  if (polling) return
  polling = true
  const live = () => cards.filter(c => c.job?.id && ['queued', 'running'].includes(c.job.state))
  while (live().length) {
    let all
    try { all = await api('jobs') } catch (e) { live().forEach(c => { c.job = { state: 'error', error: e.error }; draw(c) }); break }
    for (const c of live()) {
      const j = all[c.job.id]; if (!j) continue
      const same = j.state === c.job.state || ['queued', 'running'].includes(j.state)
      c.job = j
      if (j.state === 'cancelled') { c.job = null; draw(c); continue }
      const bar = document.querySelector(`[data-key="${c.key}"] .bar`)
      if (same && bar) {               // só mexe na barra, sem redesenhar o cartão
        bar.style.setProperty('--p', j.pct / 100)
        bar.querySelector('.ph').textContent = phase(j); bar.querySelector('b').textContent = Math.floor(j.pct) + '%'
      } else draw(c)
    }
    await new Promise(r => setTimeout(r, 500))
  }
  polling = false
}

/* ---------- ajustes ---------- */
function fill(s) { conf = s; $('#version').textContent = 'Versão ' + s.app.version; $('#folder').value = s.settings.folder; $('#browser').value = s.settings.browser; $('#compat').checked = s.settings.compat }
async function openSettings() { try { fill(await api('state')) } catch {} $('#setMsg').textContent = ''; $('#settings').showModal() }
const ACTS = { settings: openSettings, folder: () => api('reveal', {}).catch(() => {}), hub: () => go('hub') }
document.querySelectorAll('[data-act]').forEach(b => { b.onclick = () => ACTS[b.dataset.act]() })
addEventListener('keydown', e => { if (e.key === 'Escape' && !$('#settings').open && document.body.dataset.view !== 'hub' && !$('#url').value) go('hub') })
$('#settings').onclick = e => { if (e.target === e.currentTarget) e.currentTarget.close() }
$('#pick').onclick = async () => { try { const s = await api('pick-folder', {}); conf = s; $('#folder').value = s.settings.folder } catch (e) { $('#setMsg').textContent = e.error } }
$('#settings form').onsubmit = e => { e.preventDefault(); $('#save').click() }
$('#save').onclick = async () => {
  try {
    fill(await api('settings', { folder: $('#folder').value, browser: $('#browser').value, compat: $('#compat').checked }))
    $('#settings').close()
    for (const c of cards) { if (c.st === 'fail' && c.err.action) look(c); else if (c.job?.state === 'error' && c.job.action) { c.job = null; draw(c) } else if (c.st === 'ready' && !c.job) draw(c) }
  } catch (e) { $('#setMsg').textContent = e.error }
}
async function update(engines) {
  if (!$('#settings').open) await openSettings()
  const b = $('#update'), m = $('#setMsg'); b.disabled = true; m.textContent = 'Atualizando. Leva até um minuto.'
  try {
    await api('update', { engines })
    for (let i = 0; i < 120; i++) { await new Promise(r => setTimeout(r, 1000)); let s; try { s = await api('state') } catch { continue }
      if (!s.engine.ready) continue
      if (s.engine.failed) throw { error: 'Não consegui atualizar agora. Confira a internet e tente de novo.' }
      return location.reload() }
    m.textContent = 'Atualizado. Abra o KZN Tools de novo.'
  } catch (e) { m.textContent = e.error }
  b.disabled = false
}
$('#update').onclick = () => update(true)
$('#newsGo').onclick = () => update(false)

const beat = () => api('state').then(s => { const was = conf?.engine.updating; conf = s; $('#news').hidden = !s.app.new; if (was !== s.engine.updating) cards.filter(c => c.st === 'wait').forEach(draw) }).catch(() => {})
beat(); setTimeout(beat, 1500); setTimeout(beat, 8000); setInterval(beat, 45000)
