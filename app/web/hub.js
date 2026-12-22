/* Ferramentas do hub. Para lançar uma: troque "soon" por "view" e crie a <section id="..."> dela no index.html. */
const TOOLS = [
  { name: 'Baixar por link', text: 'Vídeo, áudio e imagem do YouTube, Instagram e Pinterest, até em 4K.', view: 'link' },
  { name: 'Mockup 3D', text: 'Sua arte em camisa e boné.', soon: true, icon: '<path d="M12 2.8l8 4.4v9.6l-8 4.4-8-4.4V7.2zM4.2 7.3L12 11.6l7.8-4.3M12 11.6v9.4"/>' },
  { name: 'Remover fundo', text: 'Recorte de pessoas e produtos.', soon: true, icon: '<circle cx="12" cy="8.5" r="3.7"/><path d="M4.8 20.5c.8-4 3.6-6 7.2-6s6.4 2 7.2 6" stroke-dasharray="2.6 3"/>' },
  { name: 'Adaptar formatos', text: 'Uma peça em feed, story e banner.', soon: true, icon: '<rect x="3" y="3.5" width="8" height="17" rx="1.8"/><rect x="14" y="3.5" width="7" height="7" rx="1.8"/><rect x="14" y="14" width="7" height="6.5" rx="1.8"/>' },
  { name: 'Converter arquivos', text: 'Troca de formato em lote.', soon: true, icon: '<path d="M4 8.5h15M15 4.5l4 4-4 4M20 15.5H5M9 11.5l-4 4 4 4"/>' },
  { name: 'Comprimir vídeo', text: 'Mais leve, sem perder qualidade visível.', soon: true, icon: '<path d="M12 2.5v6M9 6l3 3 3-3M12 21.5v-6M9 18l3-3 3 3M4 12h16"/>' }
]
const LOCK = '<svg class="lock" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="shackle" d="M8 11V7.5a4 4 0 0 1 8 0V11"/><rect x="5" y="11" width="14" height="10" rx="2.5" fill="currentColor"/></svg>'
const calm = matchMedia('(prefers-reduced-motion: reduce)')
const EASE = 'cubic-bezier(.16,1,.3,1)', SPRING = 'cubic-bezier(.3,1.7,.5,1)'
const play = (el, frames, opt) => calm.matches || !el?.animate ? null : el.animate(frames, { duration: 420, easing: EASE, ...opt })
const shake = el => play(el, [0, -7, 6, -4, 2, 0].map(x => ({ transform: `translateX(${x}px)` })), { duration: 360, easing: 'ease-out' })

document.querySelector('#tiles').innerHTML = TOOLS.map((t, i) => t.soon
  ? `<li><button class="tile soon" data-i="${i}" aria-disabled="true"><span class="top"><svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${t.icon}</svg>${LOCK}</span><span><b>${t.name}</b><small data-text="${t.text}">${t.text}</small></span></button></li>`
  : `<li class="main"><button class="tile open" data-i="${i}">
      <svg class="drop" viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="13" stroke-linecap="square" aria-hidden="true"><g class="arrow"><path d="M60 14v56"/><path d="M35 49l25 25 25-25" stroke-linejoin="miter"/></g><path d="M16 84v20h88V84"/></svg>
      <span><b>${t.name}</b><small id="tileText" data-text="${t.text}">${t.text}</small></span></button></li>`).join('')

/* Ao abrir o app, as peças chegam soltas e se encaixam, como no site do KZN. */
const away = [[-30, 0], [34, -22], [34, 6], [-26, 34], [0, 38], [30, 34]]
document.querySelectorAll('#tiles li').forEach((li, i) =>
  play(li, [{ transform: `translate(${away[i % 6][0]}px,${away[i % 6][1]}px)`, opacity: 0 }, { opacity: 1, offset: .4 }, { transform: 'none', opacity: 1 }], { duration: 760, delay: 60 + i * 35, fill: 'backwards' }))

/* A peça vermelha cresce até virar a tela da ferramenta, e volta para o lugar. */
function go(view) {
  const from = document.body.dataset.view
  if (from === view) return Promise.resolve()
  const swap = () => {
    for (const id of ['hub', ...TOOLS.filter(t => t.view).map(t => t.view)]) document.getElementById(id).hidden = id !== view
    document.body.dataset.view = view
    scrollTo(0, 0)
  }
  const focus = () => view === 'hub' ? document.querySelector(`.tile.open`)?.focus({ focusVisible: false }) : document.querySelector(`#${view} input`)?.focus()
  if (calm.matches || !document.startViewTransition) {
    swap(); focus()
    play(document.getElementById(view), [{ opacity: 0, transform: 'scale(.985)' }, { opacity: 1, transform: 'none' }], { duration: 300 })
    return Promise.resolve()
  }
  const t = document.startViewTransition(swap)
  t.finished.then(focus, focus)
  return t.updateCallbackDone
}

document.querySelector('#tiles').onclick = e => {
  const b = e.target.closest('.tile'); if (!b) return
  const t = TOOLS[b.dataset.i]
  if (t.view) return go(t.view)
  play(b.querySelector('.lock'), [0, -14, 12, -8, 5, 0].map(r => ({ transform: `rotate(${r}deg)` })), { duration: 460, easing: 'ease-out' })
  const s = b.querySelector('small'); clearTimeout(b.wait)
  const say = x => { s.textContent = x; play(s, [{ opacity: 0, transform: 'translateY(7px)' }, { opacity: 1, transform: 'none' }], { duration: 260 }) }
  if (s.textContent === s.dataset.text) say('Ainda em desenvolvimento.')
  b.wait = setTimeout(() => say(s.dataset.text), 1900)
}
