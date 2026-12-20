/* Cosmetik Wala - frontend (vanilla JS single page app) */
const $ = (s, el = document) => el.querySelector(s);
const app = $('#app');
const state = { user: null, wishlist_count: 0, cart_count: 0, categories: [] };

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const inr = (n) => '₹' + Number(n).toLocaleString('en-IN');

async function api(path, method = 'GET', body) {
  const res = await fetch('/api/' + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { const e = new Error(data.error || 'Something went wrong'); e.status = res.status; throw e; }
  return data;
}

let toastTimer;
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.hidden = true, 2200);
}

function setCounts(d) {
  if (d.wishlist_count !== undefined) state.wishlist_count = d.wishlist_count;
  if (d.cart_count !== undefined) state.cart_count = d.cart_count;
  const w = $('#wishCount'), c = $('#cartCount');
  w.textContent = state.wishlist_count; w.hidden = !state.wishlist_count;
  c.textContent = state.cart_count; c.hidden = !state.cart_count;
}

function renderAuth() {
  const a = $('#authArea');
  if (state.user) {
    a.innerHTML = `<span class="user-chip"><span class="avatar">${esc(state.user.name[0].toUpperCase())}</span>
      <a href="#/orders">My Orders</a><button id="logoutBtn">Logout</button></span>`;
    $('#logoutBtn').onclick = async () => {
      await api('logout', 'POST', {}); state.user = null; setCounts({ wishlist_count: 0, cart_count: 0 });
      renderAuth(); toast('Logged out. See you soon! 💋'); location.hash = '#/';
    };
  } else {
    a.innerHTML = `<a href="#/login" class="btn btn-primary btn-sm">Login / Sign up</a>`;
  }
}

/* ---------- product card ---------- */
const tint = (c) => `background:linear-gradient(145deg,${c}33,${c}99)`;
function stars(r) { return '★'.repeat(Math.round(r)) + '☆'.repeat(5 - Math.round(r)); }

function card(p) {
  return `<article class="card" data-id="${p.id}">
    <div class="thumb" style="${tint(p.color)}" data-open="${p.id}">
      <span class="big">${p.emoji}</span><span class="swatch" style="background:${esc(p.color)}"></span>
      <span class="off">${p.discount}% OFF</span>
    </div>
    <button class="heart ${p.in_wishlist ? 'on' : ''}" data-wish="${p.id}" title="Wishlist">${p.in_wishlist ? '♥' : '♡'}</button>
    <div class="info">
      <span class="brand">${esc(p.brand)} · ${esc(p.category)}</span>
      <div class="pname" data-open="${p.id}">${esc(p.name)}</div>
      <div class="rating">${stars(p.rating)} <span>${p.rating}</span></div>
      <div class="price"><b>${inr(p.price)}</b><s>${inr(p.mrp)}</s></div>
      <button class="btn btn-primary btn-sm" data-add="${p.id}" ${p.stock < 1 ? 'disabled' : ''}>${p.stock < 1 ? 'Out of stock' : '🛍️ Add to Cart'}</button>
    </div></article>`;
}

/* global click handling (wishlist, add to cart, open product, qty) */
document.addEventListener('click', async (e) => {
  const t = e.target.closest('[data-wish],[data-add],[data-open],[data-qty],[data-rm],[data-cat]');
  if (!t) return;
  try {
    if (t.dataset.open) { location.hash = '#/product/' + t.dataset.open; }
    else if (t.dataset.wish) { await toggleWish(t); }
    else if (t.dataset.add) { await addToCart(+t.dataset.add); }
    else if (t.dataset.qty) { await changeQty(+t.dataset.id, +t.dataset.qty); }
    else if (t.dataset.rm) { await api('cart/' + t.dataset.rm, 'DELETE'); route(); }
  } catch (err) { handleErr(err); }
});

function handleErr(err) {
  if (err.status === 401) { toast('Please login first 💕'); sessionStorage.setItem('next', location.hash); location.hash = '#/login'; }
  else toast(err.message);
}

async function toggleWish(btn) {
  const id = btn.dataset.wish, on = btn.classList.contains('on');
  const r = await api('wishlist' + (on ? '/' + id : ''), on ? 'DELETE' : 'POST', on ? undefined : { product_id: +id });
  setCounts(r);
  document.querySelectorAll(`[data-wish="${id}"]`).forEach(b => {
    b.classList.toggle('on', !on); b.textContent = on ? '♡' : '♥';
  });
  toast(on ? 'Removed from wishlist' : 'Added to wishlist ♥');
  if (on && location.hash === '#/wishlist') route();
}

async function addToCart(id, qty = 1) {
  const r = await api('cart', 'POST', { product_id: id, qty });
  setCounts({ cart_count: r.count }); toast('Added to cart 🛍️');
}

async function changeQty(id, delta) {
  const r = await api('cart', 'POST', { product_id: id, qty: delta });
  setCounts({ cart_count: r.count }); route();
}

/* ---------- pages ---------- */
const loading = () => { app.innerHTML = '<div class="spinner"></div>'; };

async function home() {
  loading();
  const [{ products }, { categories }] = await Promise.all([api('products?sort=rating'), api('categories')]);
  state.categories = categories;
  app.innerHTML = `
  <section class="hero">
    <div><h1>Glow up with <em>every</em> shade</h1>
      <p>Sunscreen, foundation, lipstick, kajal, mascara, eyeliner and 
      more — all your makeup favourites in one beautiful place.</p>
      <a href="#/shop" class="btn btn-light">Shop Makeup →</a></div>
    <div class="hero-art">💄<small>✨💅👁️</small></div>
  </section>
  <section class="section">
    <div class="section-head"><h2>Shop by Category</h2></div>
    <div class="cats">${categories.map(c => `<a class="cat" href="#/shop?cat=${encodeURIComponent(c.category)}"><span class="e">${c.emoji}</span>${esc(c.category)}<small>${c.n} products</small></a>`).join('')}</div>
  </section>
  <section class="section"><div class="section-head"><h2>Top Rated Picks</h2>
    <a class="link" href="#/shop">View all →</a></div>
    <div class="grid">${products.slice(0, 8).map(card).join('')}</div></section>
  <section class="promo">
    <div><b>🚚</b>Free delivery above ₹499</div>
    <div><b>💯</b>100% genuine products</div>
    <div><b>💸</b>Cash on Delivery</div>
    <div><b>↩️</b>Easy returns</div></section>`;
}

async function shop(params) {
  loading();
  const cat = params.get('cat') || '', q = params.get('q') || '', sort = params.get('sort') || '';
  const qs = new URLSearchParams({ category: cat, q, sort });
  const [{ products }, { categories }] = await Promise.all([api('products?' + qs), api('categories')]);
  app.innerHTML = `
  <h1 class="page-title">${cat ? esc(cat) : q ? 'Results for “' + esc(q) + '”' : 'All Makeup Products'}</h1>
  <div class="cats" style="margin-bottom:10px">
    <a class="cat ${!cat ? 'active' : ''}" href="#/shop"><span class="e">🛒</span>All</a>
    ${categories.map(c => `<a class="cat ${cat === c.category ? 'active' : ''}" href="#/shop?cat=${encodeURIComponent(c.category)}"><span class="e">${c.emoji}</span>${esc(c.category)}</a>`).join('')}
  </div>
  <div class="toolbar"><span class="count">${products.length} product${products.length === 1 ? '' : 's'} found</span>
    <select id="sortSel"><option value="">Sort: Featured</option>
      ${[['rating', 'Top rated'], ['price_asc', 'Price: low to high'], ['price_desc', 'Price: high to low'], ['discount', 'Biggest discount']]
        .map(([v, l]) => `<option value="${v}" ${sort === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
  ${products.length ? `<div class="grid">${products.map(card).join('')}</div>` :
      `<div class="empty"><div class="e">🔎</div><h3>No products found</h3><p>Try another search or category.</p><a class="btn btn-primary" href="#/shop">See all products</a></div>`}`;
  $('#sortSel').onchange = (e) => { location.hash = '#/shop?' + new URLSearchParams({ cat, q, sort: e.target.value }); };
}

async function product(id) {
  loading();
  const { product: p } = await api('products/' + id);
  app.innerHTML = `
  <div class="crumbs"><a href="#/">Home</a> / <a href="#/shop?cat=${encodeURIComponent(p.category)}">${esc(p.category)}</a> / ${esc(p.name)}</div>
  <section class="detail">
    <div class="thumb" style="${tint(p.color)}"><span class="big">${p.emoji}</span><span class="swatch" style="background:${esc(p.color)};width:40px;height:40px"></span><span class="off">${p.discount}% OFF</span></div>
    <div><span class="brand">${esc(p.brand)}</span><h1>${esc(p.name)}</h1>
      <div class="rating">${stars(p.rating)} <span>${p.rating} / 5</span></div>
      <div class="price"><b>${inr(p.price)}</b><s>${inr(p.mrp)}</s><span class="chip ok">Save ${inr(p.mrp - p.price)}</span></div>
      <p class="desc">${esc(p.description)}</p>
      <div class="chips"><span class="chip">${p.emoji} ${esc(p.category)}</span>
        <span class="chip" style="display:inline-flex;gap:6px;align-items:center"><i style="width:12px;height:12px;border-radius:50%;background:${esc(p.color)};display:inline-block"></i> Shade</span>
        <span class="chip ${p.stock > 0 ? 'ok' : ''}">${p.stock > 0 ? (p.stock < 10 ? 'Only ' + p.stock + ' left' : 'In stock') : 'Out of stock'}</span>
        <span class="chip">🚚 Free delivery above ₹499</span></div>
      <div class="row">
        <button class="btn btn-primary" data-add="${p.id}" ${p.stock < 1 ? 'disabled' : ''}>🛍️ Add to Cart</button>
        <button class="btn btn-outline heart-btn" id="wishBtn" data-wish="${p.id}" style="${''}">${p.in_wishlist ? '♥ In Wishlist' : '♡ Add to Wishlist'}</button>
      </div></div></section>`;
  // detail-page wishlist button: reuse toggle logic but keep text
  const wb = $('#wishBtn'); if (p.in_wishlist) wb.classList.add('on');
  wb.addEventListener('click', () => setTimeout(() => { wb.textContent = wb.classList.contains('on') ? '♥ In Wishlist' : '♡ Add to Wishlist'; }, 400));
  const { products } = await api('products?category=' + encodeURIComponent(p.category));
  const more = products.filter(x => x.id !== p.id).slice(0, 4);
  if (more.length) app.insertAdjacentHTML('beforeend', `<section class="section"><div class="section-head"><h2>More ${esc(p.category)}</h2></div><div class="grid">${more.map(card).join('')}</div></section>`);
}

async function wishlist() {
  loading();
  const { products } = await api('wishlist');
  app.innerHTML = `<h1 class="page-title">♥ My Wishlist</h1>` + (products.length
    ? `<div class="grid">${products.map(card).join('')}</div>`
    : `<div class="empty"><div class="e">💝</div><h3>Your wishlist is empty</h3><p>Tap the heart on any product to save it here.</p><a class="btn btn-primary" href="#/shop">Browse makeup</a></div>`);
}

async function cart() {
  loading();
  const c = await api('cart');
  setCounts({ cart_count: c.count });
  if (!c.items.length) {
    app.innerHTML = `<h1 class="page-title">🛍️ My Cart</h1><div class="empty"><div class="e">🛒</div><h3>Your cart is empty</h3><p>Add some lovely products to get started.</p><a class="btn btn-primary" href="#/shop">Start shopping</a></div>`;
    return;
  }
  app.innerHTML = `<h1 class="page-title">🛍️ My Cart</h1><div class="two">
    <div class="panel">${c.items.map(i => `<div class="line-item">
      <div class="thumb" style="${tint(i.color)}"><span class="big">${i.emoji}</span></div>
      <div><a href="#/product/${i.id}"><b>${esc(i.name)}</b></a><div class="brand">${esc(i.brand)}</div>
        <div class="qty"><button data-qty="-1" data-id="${i.id}">−</button><span>${i.qty}</span><button data-qty="1" data-id="${i.id}">+</button></div></div>
      <div style="text-align:right"><b>${inr(i.price * i.qty)}</b><button class="rm" data-rm="${i.id}">Remove</button></div></div>`).join('')}</div>
    <div class="panel"><h3 style="margin-bottom:10px">Order Summary</h3>
      <div class="sum"><span>Subtotal</span><span>${inr(c.subtotal)}</span></div>
      <div class="sum"><span>Delivery</span><span>${c.shipping ? inr(c.shipping) : 'FREE'}</span></div>
      ${c.shipping ? `<div class="ship-note">Add ${inr(c.free_shipping_above - c.subtotal)} more for free delivery</div>` : ''}
      <div class="sum total"><span>Total</span><span>${inr(c.total)}</span></div>
      <a href="#/checkout" class="btn btn-primary btn-block" style="margin-top:14px">Proceed to Checkout</a></div></div>`;
}

async function checkout() {
  loading();
  const c = await api('cart');
  if (!c.items.length) { location.hash = '#/cart'; return; }
  app.innerHTML = `<h1 class="page-title">Checkout</h1><div class="two">
    <form class="panel" id="coForm"><h3 style="margin-bottom:14px">Delivery details</h3><div id="coErr"></div>
      <div class="field"><label>Full name</label><input name="name" required value="${esc(state.user.name)}"></div>
      <div class="field"><label>Mobile number</label><input name="phone" required inputmode="numeric" maxlength="10" placeholder="10-digit number"></div>
      <div class="field"><label>Full address</label><textarea name="address" rows="3" required placeholder="House no, street, city, state, pincode"></textarea></div>
      <div class="field"><label>Payment method</label><div class="pay">
        <label><input type="radio" name="payment" value="COD" checked>💸 Cash on Delivery</label>
        <label><input type="radio" name="payment" value="UPI">📱 UPI</label>
        <label><input type="radio" name="payment" value="Card">💳 Card</label></div>
        <small style="color:var(--muted)">Demo store: no real payment is taken.</small></div>
      <button class="btn btn-primary btn-block">Place Order · ${inr(c.total)}</button></form>
    <div class="panel"><h3 style="margin-bottom:10px">Your items</h3>
      ${c.items.map(i => `<div class="mini"><div class="dot" style="${tint(i.color)}">${i.emoji}</div><div style="flex:1;font-size:.88rem">${esc(i.name)}<br><small>Qty ${i.qty}</small></div><b>${inr(i.price * i.qty)}</b></div>`).join('')}
      <div class="sum"><span>Subtotal</span><span>${inr(c.subtotal)}</span></div>
      <div class="sum"><span>Delivery</span><span>${c.shipping ? inr(c.shipping) : 'FREE'}</span></div>
      <div class="sum total"><span>Total</span><span>${inr(c.total)}</span></div></div></div>`;
  $('#coForm').onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    try {
      const r = await api('orders', 'POST', f);
      setCounts({ cart_count: 0 });
      app.innerHTML = `<div class="success"><div class="e">🎉</div><h1 class="page-title">Order placed!</h1>
        <p>Thank you ${esc(state.user.name)}! Your order <b>#${r.order_id}</b> is confirmed.</p>
        <p style="margin:18px 0"><a class="btn btn-primary" href="#/orders">View my orders</a> <a class="btn btn-outline" href="#/shop">Continue shopping</a></p></div>`;
    } catch (err) { $('#coErr').innerHTML = `<div class="err">${esc(err.message)}</div>`; }
  };
}

async function orders() {
  loading();
  const { orders } = await api('orders');
  app.innerHTML = `<h1 class="page-title">📦 My Orders</h1>` + (orders.length ? orders.map(o => `
    <div class="panel order"><div class="order-head"><div><b>Order #${o.id}</b><br><small style="color:var(--muted)">${new Date(o.created * 1000).toLocaleString('en-IN')} · ${esc(o.payment)}</small></div>
      <div><span class="status">${esc(o.status)}</span> <b style="margin-left:10px">${inr(o.total)}</b></div></div>
      ${o.items.map(i => `<div class="mini"><div class="dot" style="${tint(i.color || '#e11d74')}">${i.emoji}</div><div style="flex:1;font-size:.9rem">${esc(i.name)}<br><small>Qty ${i.qty} × ${inr(i.price)}</small></div></div>`).join('')}
      <small style="color:var(--muted)">Deliver to: ${esc(o.name)}, ${esc(o.phone)} — ${esc(o.address)}</small></div>`).join('')
    : `<div class="empty"><div class="e">📦</div><h3>No orders yet</h3><p>Your orders will appear here.</p><a class="btn btn-primary" href="#/shop">Shop now</a></div>`);
}

function authPage(mode) {
  const reg = mode === 'register';
  app.innerHTML = `<div class="auth"><h2>${reg ? 'Create account' : 'Welcome back'} 💄</h2>
    <p class="sub">${reg ? 'Join Cosmetik Wala to save wishlist & order makeup' : 'Login to see your wishlist, cart and orders'}</p>
    <form id="authForm"><div id="authErr"></div>
      ${reg ? '<div class="field"><label>Your name</label><input name="name" required placeholder="e.g. Priya Sharma"></div>' : ''}
      <div class="field"><label>Email</label><input type="email" name="email" required placeholder="you@example.com"></div>
      <div class="field"><label>Password</label><input type="password" name="password" required minlength="6" placeholder="At least 6 characters"></div>
      <button class="btn btn-primary btn-block">${reg ? 'Sign up' : 'Login'}</button></form>
    <p class="switch">${reg ? 'Already have an account? <a class="link" href="#/login">Login</a>' : 'New here? <a class="link" href="#/register">Create account</a>'}</p></div>`;
  $('#authForm').onsubmit = async (e) => {
    e.preventDefault();
    try {
      const r = await api(reg ? 'register' : 'login', 'POST', Object.fromEntries(new FormData(e.target)));
      state.user = r.user; setCounts(r); renderAuth();
      toast('Welcome, ' + r.user.name + '! 💖');
      const next = sessionStorage.getItem('next') || '#/'; sessionStorage.removeItem('next');
      location.hash = next.startsWith('#/login') || next.startsWith('#/register') ? '#/' : next;
    } catch (err) { $('#authErr').innerHTML = `<div class="err">${esc(err.message)}</div>`; }
  };
}

/* ---------- router ---------- */
async function route() {
  const [path, query = ''] = (location.hash.slice(1) || '/').split('?');
  const params = new URLSearchParams(query);
  const secure = ['/wishlist', '/cart', '/checkout', '/orders'];
  window.scrollTo(0, 0);
  try {
    if (secure.includes(path) && !state.user) { sessionStorage.setItem('next', '#' + path); toast('Please login first 💕'); location.hash = '#/login'; return; }
    if (path === '/') await home();
    else if (path === '/shop') await shop(params);
    else if (path.startsWith('/product/')) await product(path.split('/')[2]);
    else if (path === '/wishlist') await wishlist();
    else if (path === '/cart') await cart();
    else if (path === '/checkout') await checkout();
    else if (path === '/orders') await orders();
    else if (path === '/login') authPage('login');
    else if (path === '/register') authPage('register');
    else location.hash = '#/';
  } catch (err) { handleErr(err); if (err.status !== 401) app.innerHTML = `<div class="empty"><div class="e">😕</div><h3>${esc(err.message)}</h3><a class="btn btn-primary" href="#/">Go home</a></div>`; }
}

$('#searchForm').onsubmit = (e) => {
  e.preventDefault();
  location.hash = '#/shop?q=' + encodeURIComponent($('#searchInput').value.trim());
};
window.addEventListener('hashchange', route);

(async function init() {
  try { const me = await api('me'); state.user = me.user; if (me.user) setCounts(me); } catch (e) { }
  renderAuth(); route();
})();
