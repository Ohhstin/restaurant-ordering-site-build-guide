{
/* ---------- the menu ----------
   price is in cents. Each ingredient is [name, detail, x, y], where x and y are its
   position on the un-rotated plate photo, from 0 (left/top) to 1 (right/bottom). */
const DISHES = [
  { id: 'burrata', name: 'Burrata & Heirloom Tomato', course: 'To start', price: 1800,
    text: 'Cream-filled burrata, ripe heirloom tomatoes, basil oil and flaky sea salt.',
    parts: [
      ['Burrata', 'Cream-filled, served cold', 0.4519, 0.4615],
      ['Heirloom tomato', 'Red, gold and black', 0.7195, 0.4287],
      ['Basil', 'Picked to order', 0.3702, 0.3558],
      ['Basil oil', 'Pressed in-house', 0.5481, 0.7885],
    ] },
  { id: 'margherita', name: 'Pizza Margherita', course: 'From the wood oven', price: 1900,
    text: 'San Marzano tomato, fior di latte and basil on a blistered, slow-proofed crust.',
    parts: [
      ['48-hour crust', 'Blistered in the oven', 0.1962, 0.334],
      ['San Marzano', 'Crushed by hand', 0.5288, 0.387],
      ['Fior di latte', 'Torn, not grated', 0.4183, 0.6538],
      ['Basil', 'Added after baking', 0.625, 0.3606],
    ] },
  { id: 'tagliatelle', name: 'Tagliatelle al Ragù', course: 'Fresh pasta', price: 2400,
    text: 'Hand-cut egg tagliatelle, beef and pork ragù cooked for six hours, shaved Parmigiano.',
    parts: [
      ['Egg tagliatelle', 'Rolled this morning', 0.2981, 0.4231],
      ['Beef and pork ragù', 'Six hours on the stove', 0.5673, 0.5817],
      ['Parmigiano', 'Aged 24 months', 0.4183, 0.4519],
      ['Basil', 'Picked to order', 0.5385, 0.4567],
    ] },
  { id: 'risotto', name: 'Saffron Risotto & Scallops', course: 'Mains', price: 3200,
    text: 'Creamy saffron rice under six seared scallops, with brown butter and lemon zest.',
    parts: [
      ['Seared scallop', 'Two minutes a side', 0.6442, 0.4904],
      ['Saffron rice', 'Carnaroli, stirred slowly', 0.2788, 0.4135],
      ['Brown butter', 'With lemon zest', 0.7115, 0.6154],
      ['Pea shoots', 'Dressed in lemon', 0.4423, 0.6058],
    ] },
  { id: 'beet', name: 'Beet Carpaccio', course: 'To share', price: 1600,
    text: 'Thin-sliced red, golden and candy beets with goat’s curd, pistachio and young shoots.',
    parts: [
      ['Candy beet', 'Sliced raw', 0.7369, 0.3642],
      ['Golden beet', 'Roasted whole', 0.3201, 0.6594],
      ['Goat’s curd', 'Fresh and tangy', 0.476, 0.6154],
      ['Pistachio and shoots', 'For crunch', 0.5962, 0.4519],
    ] },
  { id: 'torta', name: 'Dark Chocolate Torta', course: 'Dessert', price: 1200,
    text: 'Bitter chocolate ganache in a cocoa crust, raspberries and cold crème fraîche.',
    parts: [
      ['Dark ganache', '70% chocolate', 0.3413, 0.4712],
      ['Raspberry', 'Whole and fresh', 0.5625, 0.4471],
      ['Crème fraîche', 'Cold and sharp', 0.7115, 0.6106],
      ['Hazelnut crumb', 'Toasted with cocoa', 0.6117, 0.729],
    ] },
];
const TAX_RATE = 0.08875;
const OPEN = 17 * 60, LAST = 22 * 60 + 45;        // pickup window, minutes after midnight
const PREP = 20;                                  // minutes until an ASAP order is ready
const SPIN = 7;                                   // degrees per second
const KEY = 'olmo-order-v1';

const $ = id => document.getElementById(id);
const byId = id => DISHES.find(d => d.id === id);
const money = cents => '$' + (cents / 100).toFixed(2);
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const stacked = matchMedia('(max-width: 899px)');
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

/* ---------- saved state ---------- */
let saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch {}
const cart = new Map();
for (const [id, n] of Array.isArray(saved.cart) ? saved.cart : [])
  if (byId(id) && Number.isInteger(n) && n > 0) cart.set(id, Math.min(n, 99));
let slot = saved.slot || 'asap';
$('customer').value = typeof saved.name === 'string' ? saved.name : '';
const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ cart: [...cart], slot, name: $('customer').value })); } catch {} };

/* ---------- plates: spinning and rolling ----------
   Every plate on stage has a position and an angle. While it travels, the angle follows
   the distance, so it rolls like a wheel instead of sliding. */
let index = 0, focus = false, spin = calm.matches ? 0 : SPIN, last = 0;
let plates = [];                                  // the last one is the current dish
const current = () => plates[plates.length - 1];
const ease = t => 1 - (1 - t) ** 3.4;

function addPlate(dish, from) {
  const img = el('img', { src: `images/${dish.id}.png`, alt: '', draggable: false });
  $('plates').append(img);
  const p = { img, angle: 0, x: from, from, to: 0, t: from ? 0 : 1, fade: 1 };
  plates.push(p); return p;
}
function radius() { return $('plates').offsetWidth * .4735; }
function draw(p) {
  const roll = p.x / radius() * 180 / Math.PI;
  const far = Math.min(1, Math.abs(p.x) / (travel() || 1));
  p.img.style.transform = `translate3d(${p.x}px,0,0) rotate(${p.angle + roll}deg) scale(${1 - .22 * far})`;
  p.img.style.opacity = (1 - far ** 1.6) * p.fade;
}
const travel = () => Math.min(innerWidth * .62, $('plates').offsetWidth * 1.35);

function frame(now) {
  const real = Math.min(.4, (now - last) / 1000 || 0), dt = Math.min(.05, real); last = now;
  const busy = focus || document.querySelector('dialog[open]');
  spin += ((busy || calm.matches ? 0 : SPIN) - spin) * (1 - Math.exp(-dt / (busy ? .07 : .5)));
  for (const p of [...plates]) {
    if (p.t < 1) {
      p.t = Math.min(1, p.t + real / .95);   // real time, so a slow phone drops frames instead of slowing down
      p.x = p.from + (p.to - p.from) * ease(p.t);
    }
    if (p === current()) p.angle += spin * dt;
    if (p.fade < 1) p.fade = Math.min(1, p.fade + real / .7);
    if (p.t === 1 && p !== current()) { p.img.remove(); plates.splice(plates.indexOf(p), 1); continue; }
    draw(p);
  }
  $('shadow').style.opacity = 1 - Math.min(1, Math.abs(current().x) / radius());
  requestAnimationFrame(frame);
}

function show(i, dir = Math.sign(i - index) || 1) {
  i = (i + DISHES.length) % DISHES.length;
  if (i === index && plates.length) return;
  hideParts();
  index = i;
  const dish = DISHES[i];
  if (plates.length && !calm.matches) {
    for (const p of plates) Object.assign(p, { from: p.x, to: -dir * travel(), t: 0 });
    addPlate(dish, dir * travel());
  } else {
    plates.forEach(p => p.img.remove()); plates = []; addPlate(dish, 0);
  }
  draw(current());
  render(dish);
  const near = new Image(); near.src = `images/${DISHES[(i + 1) % DISHES.length].id}.png`;
}
const step = d => show(index + d, d);

function render(dish) {
  $('name').setAttribute('aria-label', dish.name);
  $('name').replaceChildren(...dish.name.split(' ').flatMap((w, k) => {
    const i = el('i', { textContent: w }); i.style.animationDelay = k * 70 + 'ms';
    return [el('span', { ariaHidden: 'true' }, i), ' '];
  }));
  for (const [id, text] of [['course', dish.course], ['description', dish.text], ['price', money(dish.price)]]) {
    const n = $(id); n.textContent = text; n.classList.remove('swap'); void n.offsetWidth; n.classList.add('swap');
  }
  $('add').setAttribute('aria-label', `Add ${dish.name} to order`);
  $('position').textContent = `${index + 1} of ${DISHES.length}`;
  [...$('menu').children].forEach((b, k) => b.setAttribute('aria-current', k === index));
}

DISHES.forEach((d, i) => {
  const b = el('button', { type: 'button', onclick: () => show(i) },
    el('img', { src: `images/thumbs/${d.id}.png`, alt: '', width: 48, height: 48 }),
    el('span', {}, d.name, el('small', { className: 'num', textContent: money(d.price) })));
  $('menu').append(b);
});

/* ---------- ways to change dish ---------- */
$('prev').onclick = () => step(-1);
$('next').onclick = () => step(1);
const dialogOpen = () => document.querySelector('dialog[open]');
addEventListener('keydown', e => {
  if (dialogOpen() || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); step(1); }
  if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); step(-1); }
  if (e.key === 'Escape') hideParts();
});
// one dish per scroll gesture: wait for the wheel to settle, or for a clear new push
let wheel = 0, wheelAt = 0, lockUntil = 0;
addEventListener('wheel', e => {
  if (dialogOpen() || e.ctrlKey) return;
  e.preventDefault();
  const now = performance.now();
  if (now - wheelAt > 250) wheel = 0;
  wheelAt = now;
  if (now < lockUntil) return;
  const d = Math.abs(e.deltaY) > Math.abs(e.deltaX) ? e.deltaY : e.deltaX;
  wheel += e.deltaMode ? d * 30 : d;
  if (Math.abs(wheel) >= 50) { step(Math.sign(wheel)); wheel = 0; lockUntil = now + 750; }
}, { passive: false });
let touch = null, swiped = false;
$('main').addEventListener('touchstart', e => { swiped = false; touch = e.touches.length === 1 ? [e.touches[0].clientX, e.touches[0].clientY] : null; }, { passive: true });
$('main').addEventListener('touchend', e => {
  if (!touch) return;
  const dx = e.changedTouches[0].clientX - touch[0], dy = e.changedTouches[0].clientY - touch[1]; touch = null;
  const page = document.scrollingElement, fits = page.scrollHeight <= page.clientHeight + 24;
  if (Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(dy)) { swiped = true; step(-Math.sign(dx)); }
  else if (fits && Math.abs(dy) > 60) { swiped = true; step(-Math.sign(dy)); }
}, { passive: true });

/* ---------- ingredient callouts ----------
   The plate stops wherever it happens to be, so each ingredient's photo position is turned
   by the plate's current angle to find where it is on screen. Labels are then spaced out. */
const NS = 'http://www.w3.org/2000/svg';
const svg = (tag, attrs) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); return n; };
let clearTimer = 0;

function showParts() {
  const p = current();
  if (focus || Math.abs(p.x) > radius() * .06) return;
  clearTimeout(clearTimer);
  focus = true; document.body.classList.add('focus');
  $('plate').setAttribute('aria-pressed', 'true');
  $('callouts').classList.remove('leaving');
  const box = $('plates').getBoundingClientRect(), size = box.width, r = radius();
  const cx = box.left + size / 2, cy = box.top + size / 2;
  const a = (p.angle + (calm.matches ? 0 : spin * .07)) * Math.PI / 180;
  const pts = DISHES[index].parts.map(([name, detail, x, y]) => {
    const dx = (x - .5) * size, dy = (y - .5) * size;
    return { name, detail, x: cx + dx * Math.cos(a) - dy * Math.sin(a), y: cy + dx * Math.sin(a) + dy * Math.cos(a) };
  });
  stacked.matches ? layoutRows(pts, cx, cy, r) : layoutColumns(pts, cx, cy, r);
  $('lines').replaceChildren(); $('labels').replaceChildren();
  pts.forEach((q, i) => {
    const wait = 60 + i * 75;
    const path = svg('path', { d: q.path, pathLength: 1 });
    const halo = svg('circle', { class: 'halo', cx: q.x, cy: q.y, r: 4 }), dot = svg('circle', { cx: q.x, cy: q.y, r: 4 });
    path.style.animationDelay = halo.style.animationDelay = dot.style.animationDelay = wait + 'ms';
    $('lines').append(path, halo, dot);
    const label = el('div', { className: 'label' }, el('b', { textContent: q.name }), el('span', { textContent: q.detail }));
    Object.assign(label.style, q.css, { animationDelay: wait + 260 + 'ms' });
    $('labels').append(label);
  });
}
function split(pts, key, mid, max) {              // two sides, never more than max on one
  const s = [...pts].sort((p, q) => p[key] - q[key]);
  let n = s.filter(p => p[key] < mid).length;
  n = clamp(n, Math.max(0, s.length - max), max);
  return [s.slice(0, n), s.slice(n)];
}
function layoutColumns(pts, cx, cy, r) {
  const gap = 62;
  split(pts, 'x', cx, 3).forEach((side, right) => {
    side.sort((p, q) => p.y - q.y);
    const ys = side.map(p => p.y);
    for (let i = 1; i < ys.length; i++) ys[i] = Math.max(ys[i], ys[i - 1] + gap);
    const shift = ys.reduce((s, y, i) => s + y - side[i].y, 0) / (ys.length || 1);
    side.forEach((p, i) => {
      const y = ys[i] - shift, s = right ? 1 : -1, end = cx + s * (r + 30), bend = cx + s * (r + 6);
      p.path = `M${p.x} ${p.y}L${bend} ${y}L${end} ${y}`;
      p.css = { top: y - 11 + 'px', width: Math.min(210, right ? innerWidth - end - 26 : end - 26) + 'px',
        ...(right ? { left: end + 12 + 'px' } : { right: document.documentElement.clientWidth - end + 12 + 'px', textAlign: 'right' }) };
    });
  });
}
function layoutRows(pts, cx, cy, r) {
  const W = document.documentElement.clientWidth, usable = Math.min(W - 24, 560), left = (W - usable) / 2;
  split(pts, 'y', cy, Math.ceil(pts.length / 2)).forEach((row, below) => {
    row.sort((p, q) => p.x - q.x);
    const w = usable / row.length, y = cy + (below ? 1 : -1) * (r + 8);
    row.forEach((p, i) => {
      const x = left + w * (i + .5);
      p.path = `M${p.x} ${p.y}L${x} ${y}`;
      p.css = { left: x - w / 2 + 4 + 'px', width: w - 8 + 'px', ...(below ? { top: y + 6 + 'px' } : { bottom: `calc(100% - ${y - 6}px)` }) };
    });
  });
}
function hideParts() {
  if (!focus) return;
  focus = false; document.body.classList.remove('focus');
  $('plate').setAttribute('aria-pressed', 'false');
  $('callouts').classList.add('leaving');
  clearTimer = setTimeout(() => { $('lines').replaceChildren(); $('labels').replaceChildren(); }, 220);
}
let overPlate = false;
$('plate').addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') { overPlate = true; showParts(); } });
$('plate').addEventListener('pointermove', e => { if (e.pointerType === 'mouse' && !focus) showParts(); });
$('plate').addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') { overPlate = false; hideParts(); } });
$('plate').addEventListener('click', e => {
  if (e.pointerType === 'mouse' || swiped) return;
  focus ? hideParts() : showParts();
});
document.addEventListener('pointerdown', e => { if (focus && e.pointerType !== 'mouse' && e.target !== $('plate')) hideParts(); });
addEventListener('resize', hideParts);
addEventListener('scroll', hideParts, { passive: true });

/* ---------- cart ---------- */
const count = () => [...cart.values()].reduce((a, b) => a + b, 0);
function totals() {
  const subtotal = [...cart].reduce((s, [id, n]) => s + byId(id).price * n, 0);
  const tax = Math.round(subtotal * TAX_RATE);
  return { subtotal, tax, total: subtotal + tax };
}
let shown = 0, counting = 0;
function updateButton(animate) {
  const goal = totals().subtotal, from = shown, start = performance.now(), n = count();
  $('cartCount').textContent = n;
  $('cartButton').setAttribute('aria-label', `Your order: ${n} ${n === 1 ? 'item' : 'items'}, ${money(goal)}`);
  cancelAnimationFrame(counting);
  if (!animate || calm.matches) { shown = goal; $('cartTotal').textContent = money(goal); return; }
  const tick = now => {
    const t = clamp((now - start) / 700, 0, 1);
    shown = Math.round(from + (goal - from) * ease(t)); $('cartTotal').textContent = money(shown);
    if (t < 1) counting = requestAnimationFrame(tick);
  };
  tick(start);
}
function setQty(id, n) { n > 0 ? cart.set(id, Math.min(n, 99)) : cart.delete(id); save(); }

$('add').onclick = () => {
  const dish = DISHES[index];
  setQty(dish.id, (cart.get(dish.id) || 0) + 1);
  if (calm.matches) return updateButton();
  fly(dish, () => { updateButton(true); $('cartCount').classList.remove('pop'); void $('cartCount').offsetWidth; $('cartCount').classList.add('pop'); });
};
function fly(dish, landed) {
  const p = current(), box = $('plates').getBoundingClientRect(), goal = $('cartCount').getBoundingClientRect();
  const size = box.width, ghost = el('img', { src: p.img.src, alt: '', className: 'flying' });
  ghost.style.width = ghost.style.height = size + 'px';
  document.body.append(ghost);
  p.fade = 0;                                     // a fresh plate fades back in underneath
  const x0 = box.left + size / 2 + p.x, y0 = box.top + size / 2, x1 = goal.left + goal.width / 2, y1 = goal.top + goal.height / 2;
  const mx = x0 + (x1 - x0) * .42, my = Math.min(y0, y1) - size * .34;   // top of the arc
  const start = performance.now(), a0 = p.angle, end = goal.width / size;
  const tick = now => {
    const t = clamp((now - start) / 850, 0, 1), k = t * t * (3 - 2 * t), u = 1 - k;
    const x = u * u * x0 + 2 * u * k * mx + k * k * x1, y = u * u * y0 + 2 * u * k * my + k * k * y1;
    const s = 1 + (end - 1) * k ** .8;
    ghost.style.transform = `translate3d(${x - size / 2}px,${y - size / 2}px,0) rotate(${a0 + 300 * k}deg) scale(${s})`;
    if (t < 1) requestAnimationFrame(tick); else { ghost.remove(); landed(); }
  };
  tick(start);
}

function renderCart() {
  const has = cart.size > 0;
  $('empty').hidden = has; $('checkout').hidden = !has; $('items').hidden = !has;
  $('items').replaceChildren(...[...cart].map(([id, n]) => {
    const d = byId(id);
    const change = (by, sign, word) => el('button', { type: 'button', textContent: sign, ariaLabel: `${word} ${d.name}`,
      onclick: () => {
        setQty(id, n + by); updateButton(); renderCart();
        const row = $('items').querySelector(`[data-id="${id}"]`);
        (row ? row.querySelectorAll('button')[by > 0 ? 1 : 0] : $('closeCart')).focus();
      } });
    const li = el('li', {}, el('img', { src: `images/thumbs/${id}.png`, alt: '' }),
      el('p', {}, d.name, el('small', { className: 'num', textContent: money(d.price * n) })),
      el('div', { className: 'qty' }, change(-1, '−', n === 1 ? 'Remove' : 'One less'), el('span', { className: 'num', textContent: n }), change(1, '+', 'One more')));
    li.dataset.id = id; return li;
  }));
  const t = totals();
  $('subtotal').textContent = money(t.subtotal); $('tax').textContent = money(t.tax); $('total').textContent = money(t.total);
}

/* ---------- pickup times ---------- */
const clock = m => { m = (m + 1440) % 1440; const h = Math.floor(m / 60); return `${h % 12 || 12}:${String(m % 60).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`; };
function slotList(date = new Date()) {
  const now = date.getHours() * 60 + date.getMinutes(), ready = now + PREP;
  const asap = now >= OPEN && ready <= LAST, tomorrow = ready > LAST;
  const first = tomorrow ? OPEN : Math.max(OPEN, Math.ceil((ready + (asap ? 1 : 0)) / 15) * 15);
  const list = asap ? [{ value: 'asap', label: `ASAP, ${PREP} min`, time: ready }] : [];
  for (let m = first; m <= LAST && list.length < (asap ? 7 : 8); m += 15) list.push({ value: String(m), label: clock(m), time: m });
  return { list, day: tomorrow ? 'tomorrow' : 'today' };
}
function renderSlots() {
  const { list, day } = slotList();
  if (!list.some(s => s.value === slot)) { slot = list[0].value; save(); }
  $('slotLegend').textContent = `Pickup time ${day}`;
  $('slots').replaceChildren(...list.map(s => el('label', { className: s.value === 'asap' ? 'asap' : '' },
    el('input', { type: 'radio', name: 'slot', value: s.value, checked: s.value === slot, onchange: () => { slot = s.value; save(); } }),
    el('span', { className: 'num', textContent: s.label }))));
}

/* ---------- drawer, checkout, confirmation ---------- */
const openCart = () => { hideParts(); renderCart(); renderSlots(); nameError(''); $('cart').showModal(); };
$('cartButton').onclick = openCart;
$('closeCart').onclick = $('browse').onclick = () => $('cart').close();
for (const d of [$('cart')]) d.addEventListener('pointerdown', e => {
  const b = d.getBoundingClientRect();
  if (e.target === d && (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom)) d.close();
});
function nameError(text) { $('nameError').textContent = text; $('customer').setAttribute('aria-invalid', !!text); }
$('customer').addEventListener('input', () => { save(); if ($('customer').value.trim()) nameError(''); });

let trackerTimer = 0;
$('orderForm').addEventListener('submit', e => {
  e.preventDefault();
  if (!cart.size) return;
  const name = $('customer').value.trim();
  if (!name) { nameError('Add a name so we know who’s picking up.'); $('customer').focus(); return; }
  const { list, day } = slotList(), chosen = list.find(s => s.value === slot);
  if (!chosen) { renderSlots(); return; }         // that time has just passed: show fresh ones
  const t = totals();
  $('orderNumber').textContent = `Order OLMO-${1000 + Math.floor(Math.random() * 9000)}`;
  $('thanks').textContent = `Thanks, ${name}.`;
  $('pickup').textContent = `Pickup ${day} at ${clock(chosen.time)}. Pay ${money(t.total)} at the counter.`;
  const row = (a, b) => el('li', {}, el('span', { textContent: a }), el('span', { className: 'num', textContent: b }));
  $('receiptItems').replaceChildren(...[...cart].map(([id, n]) => row(`${n} × ${byId(id).name}`, money(byId(id).price * n))), row('Tax', money(t.tax)), row('Total', money(t.total)));
  const steps = [...$('tracker').children]; steps.forEach((s, i) => s.classList.toggle('on', i === 0));
  clearTimeout(trackerTimer); trackerTimer = setTimeout(() => steps[1].classList.add('on'), 1600);
  cart.clear(); slot = 'asap'; save(); updateButton();
  $('cart').close(); $('confirm').showModal(); $('confirm').scrollTop = 0;
});
$('done').onclick = () => $('confirm').close();

/* ---------- start ---------- */
const fromHash = () => { const i = DISHES.findIndex(d => '#' + d.id === location.hash); if (i >= 0) show(i); };
addEventListener('hashchange', fromHash);
document.querySelector('.logo').onclick = e => { e.preventDefault(); show(0, -1); };
index = Math.max(0, DISHES.findIndex(d => '#' + d.id === location.hash));
addPlate(DISHES[index], 0); render(DISHES[index]); updateButton();
requestAnimationFrame(frame);
}
