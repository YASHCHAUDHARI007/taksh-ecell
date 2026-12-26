// Scroll-driven flight through the hall: 120 rendered frames drawn on a canvas.
const COUNT = 120
const flight = document.querySelector('.flight')
const canvas = flight.querySelector('canvas')
const ctx = canvas.getContext('2d')
const caps = [...flight.querySelectorAll('.cap')]
const clamp = (x) => Math.min(1, Math.max(0, x))

// With reduced motion the page keeps its plain layout: one picture, then the captions.
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) start()

function start() {
  flight.classList.add('live')
  const tall = matchMedia('(max-aspect-ratio: 1/1)')
  let frames = []
  let shown = 0
  let drawn = ''

  // Coarse to fine, so the whole flight works early and then gets smoother.
  async function load() {
    const mine = (frames = new Array(COUNT))
    const folder = tall.matches ? 'tall' : 'wide'
    const order = []
    for (const step of [16, 8, 4, 2, 1])
      for (let i = 0; i < COUNT; i += step) if (!order.includes(i)) order.push(i)
    const next = async () => {
      while (order.length && mine === frames) {
        const i = order.shift()
        const img = new Image()
        img.src = `/flight/${folder}/${String(i + 1).padStart(3, '0')}.webp`
        try {
          await img.decode()
          mine[i] = img
          drawn = ''
        } catch {
          // A missing frame is skipped; its neighbour is drawn instead.
        }
      }
    }
    await Promise.all(Array.from({ length: 6 }, next))
  }

  const nearest = (i) => {
    for (let d = 0; d < COUNT; d++) {
      if (frames[i - d]) return frames[i - d]
      if (frames[i + d]) return frames[i + d]
    }
  }

  function cover(img, alpha) {
    const s = Math.max(canvas.width / img.naturalWidth, canvas.height / img.naturalHeight)
    const w = img.naturalWidth * s
    const h = img.naturalHeight * s
    ctx.globalAlpha = alpha
    ctx.drawImage(img, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h)
  }

  function resize() {
    const dpr = Math.min(devicePixelRatio, 2)
    canvas.width = canvas.clientWidth * dpr
    canvas.height = canvas.clientHeight * dpr
    drawn = ''
  }

  let before = 0
  function tick(now) {
    requestAnimationFrame(tick)
    const box = flight.getBoundingClientRect()
    const dt = Math.min((now - before) / 1000, 0.1)
    before = now
    if (box.bottom < 0) return
    const goal = clamp(-box.top / (box.height - innerHeight))
    shown += (goal - shown) * (1 - Math.exp(-dt * 9))
    if (Math.abs(goal - shown) < 0.0002) shown = goal

    for (const cap of caps) cap.classList.toggle('on', shown >= +cap.dataset.from && shown < +cap.dataset.to)

    const at = shown * (COUNT - 1)
    const key = at.toFixed(2)
    if (key === drawn) return
    const i = Math.floor(at)
    const a = nearest(i)
    if (!a) return
    cover(a, 1)
    if (frames[i] && frames[i + 1]) cover(frames[i + 1], at - i)
    drawn = key
  }

  resize()
  load()
  addEventListener('resize', resize)
  tall.addEventListener('change', load)
  requestAnimationFrame(tick)
}
