/* ============================================================
   Swati's Kitchen · app.js  v5
   Full rewrite — Zomato/Swiggy inspired + forgot password
   ============================================================ */
const API = '';

// ── State ──────────────────────────────────────────────────
let cart = {};
let menuItems = [];
let categories = [];
let activeFilter = 'all';
let searchQuery = '';
let token = localStorage.getItem('ek_token');
let user  = JSON.parse(localStorage.getItem('ek_user') || 'null');
let chatSessionId = null;
let appliedOffer  = null;
let authMode      = 'login';
let chatOpen      = false;
let forgotEmail   = '';
let forgotOTP     = '';

// ── Boot ───────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  loadOffers();
  loadCategories();
  loadMenu();
  renderAuthState();

  document.getElementById('cart-toggle-btn').addEventListener('click', openCart);
  document.getElementById('auth-btn').addEventListener('click', openAuthModal);
  document.getElementById('logout-btn').addEventListener('click', logout);

  // Chat wiring
  const bubble    = document.getElementById('chat-bubble');
  const closeBtn  = document.getElementById('chat-close-btn');
  const sendBtn   = document.getElementById('chat-send-btn');
  const inputEl   = document.getElementById('chat-input');
  const navChatBtn= document.getElementById('chat-toggle-btn');
  if (bubble)     bubble.addEventListener('click', toggleChat);
  if (navChatBtn) navChatBtn.addEventListener('click', toggleChat);
  if (closeBtn)   closeBtn.addEventListener('click', closeChat);
  if (sendBtn)    sendBtn.addEventListener('click', sendBotMessage);
  if (inputEl)    inputEl.addEventListener('keydown', e => { if (e.key === 'Enter') sendBotMessage(); });
});

// ── Page nav ───────────────────────────────────────────────
function showPage(name, el) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  const pg = document.getElementById('page-' + name);
  if (pg) pg.classList.add('active');
  document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
  if (el) el.classList.add('active');
  if (name === 'track' && user) loadMyOrders();
}

// ── Offers ─────────────────────────────────────────────────
async function loadOffers() {
  try {
    const data = await apiFetch('/api/offers');
    const promoScroll = document.getElementById('promo-scroll');
    const colors = ['red','orange','purple','green'];
    const emojis = ['🎉','🚀','💫','🍽️'];
    if (!data.length) { promoScroll.style.display = 'none'; return; }
    promoScroll.innerHTML = data.map((o, i) => `
      <div class="promo-card ${colors[i % colors.length]}" onclick="applyPromoCode('${o.code || ''}')">
        <h3>${o.title}</h3>
        <p>${o.description || ''}</p>
        ${o.code ? `<span class="promo-code">🏷️ ${o.code}</span>` : ''}
        <span class="promo-emoji">${emojis[i % emojis.length]}</span>
      </div>`).join('');
  } catch (_) {}
}

function applyPromoCode(code) {
  if (!code) return;
  document.getElementById('offer-code-input').value = code;
  applyOfferCode();
  document.getElementById('offer-code-section') && document.getElementById('offer-code-section').scrollIntoView({behavior:'smooth'});
}

async function applyOfferCode() {
  const code  = document.getElementById('offer-code-input').value.trim().toUpperCase();
  const msgEl = document.getElementById('offer-message');
  if (!code) return;
  try {
    const res = await apiFetch('/api/offers/apply', {
      method: 'POST', body: JSON.stringify({ code, subtotal: cartSubtotal() }),
    });
    if (res.valid) {
      appliedOffer = res;
      msgEl.className = 'offer-message success';
      msgEl.textContent = '✓ ' + res.message;
      renderCartBody();
    } else {
      appliedOffer = null;
      msgEl.className = 'offer-message error';
      msgEl.textContent = '✗ ' + res.message;
    }
  } catch (_) {
    msgEl.className = 'offer-message error';
    msgEl.textContent = '✗ Could not apply offer.';
  }
}

// ── Categories ─────────────────────────────────────────────
async function loadCategories() {
  try {
    categories = await apiFetch('/api/menu/categories');
    // Filter pills
    const bar = document.getElementById('filter-bar');
    categories.forEach(c => {
      const btn = document.createElement('button');
      btn.className = 'pill';
      btn.dataset.filter = c.slug;
      btn.innerHTML = (c.icon || '') + ' ' + c.name;
      btn.onclick = () => setFilter(c.slug, btn);
      bar.appendChild(btn);
    });
    // Category icon strip
    const catScroll = document.getElementById('cat-scroll');
    const catEmojis = {'starters':'🥗','mains':'🍽️','pizza':'🍕','desserts':'🍮','drinks':'🥤'};
    catScroll.innerHTML = categories.map(c => `
      <div class="cat-item" onclick="setFilterBySlug('${c.slug}')">
        <div class="cat-icon">${c.icon || catEmojis[c.slug] || '🍽️'}</div>
        <span>${c.name}</span>
      </div>`).join('');
  } catch (_) {}
}

function setFilter(slug, el) {
  activeFilter = slug;
  document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
  if (el) el.classList.add('active');
  renderMenuGrid();
}

function setFilterBySlug(slug) {
  const pill = document.querySelector(`.pill[data-filter="${slug}"]`);
  setFilter(slug, pill);
  document.getElementById('menu-section').scrollIntoView({behavior:'smooth'});
}

function filterMenu() {
  searchQuery = document.getElementById('search-input').value.toLowerCase();
  renderMenuGrid();
}

// ── Menu ───────────────────────────────────────────────────
async function loadMenu() {
  const grid = document.getElementById('menu-grid');
  try {
    menuItems = await apiFetch('/api/menu');
    renderMenuGrid();
  } catch (_) {
    grid.innerHTML = '<div class="no-results"><i class="ti ti-wifi-off"></i><p>Failed to load menu. Is the server running?</p></div>';
  }
}

function renderMenuGrid() {
  const grid = document.getElementById('menu-grid');
  let items = menuItems;

  // Filter by category
  if (activeFilter !== 'all') {
    const cat = categories.find(c => c.slug === activeFilter);
    if (cat) items = items.filter(i => i.category?.slug === activeFilter);
  }

  // Filter by search
  if (searchQuery) {
    items = items.filter(i =>
      i.name.toLowerCase().includes(searchQuery) ||
      (i.description || '').toLowerCase().includes(searchQuery)
    );
  }

  const countEl = document.getElementById('results-count');
  if (countEl) countEl.textContent = items.length + ' items';

  if (!items.length) {
    grid.innerHTML = '<div class="no-results"><i class="ti ti-search-off"></i><p>No items found</p></div>';
    return;
  }
  grid.innerHTML = items.map(item => menuCardHTML(item)).join('');
}

function menuCardHTML(item) {
  const qty = cart[item.id]?.qty || 0;
  const isVeg = item.is_vegetarian || item.is_vegan;
  const vegBadge = `<div class="${isVeg ? 'badge-veg' : 'badge-nonveg'}" title="${item.is_vegan ? 'Vegan' : isVeg ? 'Vegetarian' : 'Non-veg'}"></div>`;
  const featured = item.is_featured ? `<span class="badge-featured">⭐ Popular</span>` : '';
  const ctrl = qty === 0
    ? `<button class="add-btn" onclick="addToCart('${item.id}')"><i class="ti ti-plus"></i> ADD</button>`
    : `<div class="qty-ctrl">
        <button class="qty-btn" onclick="removeFromCart('${item.id}')">−</button>
        <span class="qty-num">${qty}</span>
        <button class="qty-btn" onclick="addToCart('${item.id}')">+</button>
       </div>`;
  const prepTime = `<span class="meta-tag"><i class="ti ti-clock" style="font-size:11px"></i> ${item.prep_time_mins}min</span>`;
  const vegLabel = `<span class="meta-tag" style="color:${isVeg?'var(--green)':'var(--brand)'}">${item.is_vegan?'🌿 Vegan':isVeg?'🟢 Veg':'🔴 Non-veg'}</span>`;

  // Use real photo if available, fall back to emoji
  const imgContent = item.image_url
    ? `<img src="${item.image_url}" alt="${item.name}" style="width:100%;height:100%;object-fit:cover;display:block;" loading="lazy" onerror="this.parentElement.innerHTML='<span style=font-size:64px>${item.image_emoji||'🍽️'}</span>'">`
    : `<span style="font-size:64px">${item.image_emoji || '🍽️'}</span>`;

  return `
  <div class="menu-card" id="card-${item.id}">
    <div class="menu-card-img" style="position:relative;overflow:hidden;">
      <div style="position:absolute;top:10px;left:10px;z-index:2">${vegBadge}</div>
      ${item.is_featured ? `<div style="position:absolute;top:10px;right:10px;z-index:2">${featured}</div>` : ''}
      ${imgContent}
    </div>
    <div class="menu-card-body">
      <div class="menu-card-name">${item.name}</div>
      <div class="menu-card-desc">${item.description || ''}</div>
      <div class="menu-card-meta">${prepTime}${vegLabel}</div>
      <div class="menu-card-footer">
        <div class="menu-price">₹${parseFloat(item.price).toFixed(0)}</div>
        <div id="ctrl-${item.id}">${ctrl}</div>
      </div>
    </div>
  </div>`;
}

// ── Cart ───────────────────────────────────────────────────
function addToCart(id) {
  const item = menuItems.find(i => i.id === id);
  if (!item) return;
  cart[id] = cart[id] ? { item, qty: cart[id].qty + 1 } : { item, qty: 1 };
  updateCartUI(id);
  showToast(`${item.name} added to cart 🛒`, 'success');
}

function removeFromCart(id) {
  if (!cart[id]) return;
  cart[id].qty--;
  if (cart[id].qty <= 0) delete cart[id];
  updateCartUI(id);
}

function updateCartUI(id) {
  updateCartCount();
  // Update card control
  const ctrlEl = document.getElementById('ctrl-' + id);
  if (ctrlEl) {
    const qty = cart[id]?.qty || 0;
    ctrlEl.innerHTML = qty === 0
      ? `<button class="add-btn" onclick="addToCart('${id}')"><i class="ti ti-plus"></i> ADD</button>`
      : `<div class="qty-ctrl">
          <button class="qty-btn" onclick="removeFromCart('${id}')">−</button>
          <span class="qty-num">${qty}</span>
          <button class="qty-btn" onclick="addToCart('${id}')">+</button>
         </div>`;
  }
  renderCartBody();
}

function updateCartCount() {
  const n = Object.values(cart).reduce((s, v) => s + v.qty, 0);
  document.getElementById('cart-badge').textContent = n;
  const total = cartTotal();
  const navTotal = document.getElementById('cart-total-nav');
  if (navTotal) navTotal.textContent = '₹'+ total.toFixed(2);
}

function cartSubtotal() {
  return Object.values(cart).reduce((s, v) => s + parseFloat(v.item.price) * v.qty, 0);
}

function cartTotal() {
  const sub = cartSubtotal();
  const delivery = sub > 0 && sub < 499 ? 40 : 0;
  const discount = appliedOffer ? appliedOffer.discount_amount : 0;
  return Math.max(0, sub + delivery - discount);
}

function openCart()  {
  document.getElementById('cart-drawer').classList.add('open');
  document.getElementById('drawer-overlay').classList.add('open');
  renderCartBody();
}
function closeCart() {
  document.getElementById('cart-drawer').classList.remove('open');
  document.getElementById('drawer-overlay').classList.remove('open');
}

function renderCartBody() {
  const itemsEl  = document.getElementById('cart-items');
  const footerEl = document.getElementById('cart-footer');
  const entries  = Object.values(cart);

  if (!entries.length) {
    itemsEl.innerHTML = `<div class="cart-empty">
      <div class="empty-icon">🛒</div>
      <p style="font-weight:600;margin-bottom:6px">Your cart is empty</p>
      <p style="font-size:13px;color:var(--muted)">Add some delicious dishes!</p>
    </div>`;
    footerEl.style.display = 'none';
    return;
  }

  itemsEl.innerHTML = entries.map(({ item, qty }) => `
    <div class="cart-item">
      <div class="cart-item-emoji">${item.image_emoji || '🍽️'}</div>
      <div class="cart-item-info">
        <div class="cart-item-name">${item.name}</div>
        <div class="cart-item-price">₹${parseFloat(item.price).toFixed(0)} × ${qty}</div>
      </div>
      <div class="qty-ctrl">
        <button class="qty-btn" onclick="removeFromCart('${item.id}');renderCartBody()">−</button>
        <span class="qty-num">${qty}</span>
        <button class="qty-btn" onclick="addToCart('${item.id}');renderCartBody()">+</button>
      </div>
    </div>`).join('');

  const subtotal    = cartSubtotal();
  const deliveryFee = subtotal >= 25 ? 0 : 2.99;
  const discount    = appliedOffer ? appliedOffer.discount_amount : 0;
  const total       = Math.max(0, subtotal + deliveryFee - discount);

  document.getElementById('cart-subtotal').textContent = '₹'+ subtotal.toFixed(2);
  document.getElementById('cart-delivery').textContent = deliveryFee === 0 ? '🎉 Free!' : '₹'+ deliveryFee.toFixed(2);
  const discRow = document.getElementById('discount-row');
  if (discount > 0) { discRow.style.display = 'flex'; document.getElementById('cart-discount').textContent = '-₹' + discount.toFixed(0); }
  else discRow.style.display = 'none';
  document.getElementById('cart-total').textContent = '₹'+ total.toFixed(2);
  footerEl.style.display = 'block';
}

// ── Order placement ────────────────────────────────────────
async function placeOrder() {
  if (!user) { closeCart(); openAuthModal(); showToast('Please sign in to order', 'error'); return; }
  const address = document.getElementById('delivery-address').value.trim();
  if (!address) { showToast('Please enter a delivery address', 'error'); return; }
  const btn = document.querySelector('#cart-footer .btn-primary');
  if (btn) { btn.disabled = true; btn.innerHTML = '<i class="ti ti-loader-2"></i> Placing order…'; }
  try {
    const order = await apiFetch('/api/orders', {
      method: 'POST',
      body: JSON.stringify({
        items: Object.values(cart).map(({ item, qty }) => ({ menu_item_id: item.id, quantity: qty })),
        offer_code: appliedOffer?.offer?.code || null,
        special_instructions: address,
      }),
    });
    cart = {}; appliedOffer = null;
    updateCartCount(); closeCart(); renderCartBody();
    showToast(`Order ${order.order_number} placed! 🎉`, 'success');
    showPage('track', document.querySelector('[data-page="track"]'));
    renderTrackCard(order);
  } catch (err) {
    showToast(err.message || 'Failed to place order', 'error');
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '<i class="ti ti-check"></i> Place Order'; }
  }
}

// ── Order Tracking ─────────────────────────────────────────
const STATUS_STEPS  = ['confirmed','preparing','ready','out_for_delivery','delivered'];
const STATUS_LABELS = { pending:'Received', confirmed:'Confirmed', preparing:'Preparing', ready:'Ready', out_for_delivery:'On the Way', delivered:'Delivered' };

async function trackOrder() {
  const num = document.getElementById('order-lookup').value.trim().toUpperCase();
  const result = document.getElementById('track-result');
  if (!num) return;
  result.innerHTML = '<div class="loading-spinner"><i class="ti ti-loader-2"></i> Searching…</div>';
  try {
    const orders = user ? await apiFetch('/api/orders/my') : [];
    const order  = orders.find(o => o.order_number === num);
    order ? renderTrackCard(order) : (result.innerHTML = `<div class="track-card"><p style="color:var(--muted)">Order ${num} not found. Sign in to view your orders.</p></div>`);
  } catch (_) {
    result.innerHTML = '<div class="track-card"><p style="color:var(--muted)">Please sign in to track orders.</p></div>';
  }
}

async function loadMyOrders() {
  if (!user) return;
  const result = document.getElementById('track-result');
  result.innerHTML = '<div class="loading-spinner"><i class="ti ti-loader-2"></i> Loading your orders…</div>';
  try {
    const orders = await apiFetch('/api/orders/my');
    result.innerHTML = orders.length ? orders.map(o => trackCardHTML(o)).join('') : '<div class="track-card"><p style="color:var(--muted)">No orders yet. Start ordering!</p></div>';
  } catch (_) { result.innerHTML = ''; }
}

function renderTrackCard(order) { document.getElementById('track-result').innerHTML = trackCardHTML(order); }

function trackCardHTML(order) {
  const currentIdx = STATUS_STEPS.indexOf(order.status);
  const stepsHTML  = STATUS_STEPS.map((step, i) => {
    const isDone   = i < currentIdx || order.status === 'delivered';
    const isActive = step === order.status;
    const dot = isDone ? 'done' : isActive ? 'active' : '';
    return `<div style="display:flex;flex-direction:column;align-items:center;flex:1">
      <div style="width:28px;height:28px;border-radius:50%;border:2px solid ${isDone||isActive?'var(--brand)':'var(--border)'};background:${isDone?'var(--brand)':isActive?'var(--brand-light)':'#fff'};display:flex;align-items:center;justify-content:center;font-size:11px;color:${isDone?'#fff':'var(--brand)'}">
        ${isDone?'✓':isActive?'●':''}
      </div>
      <div style="font-size:10px;color:${isActive?'var(--brand)':'var(--muted)'};margin-top:4px;text-align:center;font-weight:${isActive?'700':'400'}">${STATUS_LABELS[step]}</div>
    </div>${i < STATUS_STEPS.length-1 ? `<div style="flex:1;height:2px;background:${i<currentIdx?'var(--brand)':'var(--border)'};margin-bottom:16px;align-self:flex-start;margin-top:14px"></div>` : ''}`;
  }).join('');

  const itemNames = order.items.map(i => `${i.name} ×${i.quantity}`).join(', ');
  return `<div class="track-card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
      <div style="font-size:16px;font-weight:700">${order.order_number}</div>
      <div style="font-size:12px;color:var(--muted)">${new Date(order.created_at).toLocaleString()}</div>
    </div>
    <div style="font-size:13px;color:var(--muted);margin-bottom:16px">${itemNames}</div>
    <div style="font-size:18px;font-weight:700;color:var(--brand);margin-bottom:16px">₹${order.total.toFixed(0)}</div>
    <div style="display:flex;align-items:center;margin-bottom:8px">${stepsHTML}</div>
  </div>`;
}

// ── Chatbot ────────────────────────────────────────────────
function toggleChat() {
  chatOpen = !chatOpen;
  const panel = document.getElementById('chat-panel');
  panel.classList.toggle('open', chatOpen);
  if (chatOpen) document.getElementById('chat-input').focus();
}
function closeChat() { chatOpen = false; document.getElementById('chat-panel').classList.remove('open'); }
function openChat()  { if (!chatOpen) toggleChat(); }


// ── Chat quick actions — fetch real data ──────────────────
async function showOffersInChat() {
  openChat();
  appendChatMsg('user', 'What are the current offers?');
  const tid = 'typing-' + Date.now();
  appendTyping(tid);
  try {
    const offers = await apiFetch('/api/offers');
    removeTyping(tid);
    if (offers && offers.length) {
      let msg = "🏷️ Here are our current deals:\n";
      offers.forEach(o => {
        msg += `\n• *${o.title}* — Use code **${o.code || 'auto'}**`;
        if (o.description) msg += `\n  ${o.description}`;
      });
      msg += "\n\nApply the code in your cart at checkout!";
      appendChatMsg('bot', msg);
    } else {
      appendChatMsg('bot', "No active offers right now, but check back soon! 🙏");
    }
  } catch(_) {
    removeTyping(tid);
    askBot('What are the current offers and promo codes?');
  }
}

async function showPopularInChat() {
  openChat();
  appendChatMsg('user', 'What are the most popular dishes?');
  const tid = 'typing-' + Date.now();
  appendTyping(tid);
  try {
    const items = await apiFetch('/api/menu/popular?limit=6');
    removeTyping(tid);
    if (items && items.length) {
      let msg = "🔥 Our most popular dishes right now:\n";
      items.forEach((item, i) => {
        const tag = item.is_vegetarian ? '🟢' : '🔴';
        msg += `\n${i+1}. ${item.image_emoji} *${item.name}* — ₹${Math.round(item.price)} ${tag}`;
      });
      msg += "\n\nTap any item in the menu to add it to your order! Want to know more about any dish?";
      appendChatMsg('bot', msg);
    } else {
      askBot('What are the most popular and recommended dishes?');
    }
  } catch(_) {
    removeTyping(tid);
    askBot('What are the most popular and recommended dishes?');
  }
}

function askBot(text) {
  openChat();
  setTimeout(() => { document.getElementById('chat-input').value = text; sendBotMessage(); }, 100);
}

async function sendBotMessage() {
  const input = document.getElementById('chat-input');
  const text  = input.value.trim();
  if (!text) return;
  input.value = '';
  appendChatMsg('user', text);
  const typingId = 'typing-' + Date.now();
  appendTyping(typingId);
  try {
    const res = await apiFetch('/api/chat', { method: 'POST', body: JSON.stringify({ message: text, session_id: chatSessionId }) });
    chatSessionId = res.session_id;
    removeTyping(typingId);
    appendChatMsg('bot', res.reply);
  } catch (_) { removeTyping(typingId); appendChatMsg('bot', "I'm having trouble connecting. Try again!"); }
}

function appendChatMsg(role, text) {
  const msgs = document.getElementById('chat-messages');
  const div  = document.createElement('div');
  div.className = 'msg-row' + (role === 'user' ? ' user' : '');
  div.innerHTML = `<div class="msg-bubble">${escapeHTML(text)}</div>`;
  msgs.appendChild(div);
  msgs.scrollTop = msgs.scrollHeight;
}
function appendTyping(id) {
  const msgs = document.getElementById('chat-messages');
  const div  = document.createElement('div');
  div.id = id; div.className = 'msg-row';
  div.innerHTML = `<div class="msg-bubble"><span style="letter-spacing:3px">···</span></div>`;
  msgs.appendChild(div); msgs.scrollTop = msgs.scrollHeight;
}
function removeTyping(id) { document.getElementById(id)?.remove(); }

// ── Auth ───────────────────────────────────────────────────
function openAuthModal() {
  showAuthStep();
  document.getElementById('auth-modal').classList.remove('hidden');
  document.getElementById('auth-modal-overlay').classList.remove('hidden');
}
function closeAuthModal() {
  document.getElementById('auth-modal').classList.add('hidden');
  document.getElementById('auth-modal-overlay').classList.add('hidden');
}
function logout() {
  localStorage.removeItem('ek_token'); localStorage.removeItem('ek_user');
  token = null; user = null; renderAuthState();
  showToast('Signed out successfully', 'success');
}
function toggleAuthMode() {
  authMode = authMode === 'login' ? 'register' : 'login';
  const isLogin = authMode === 'login';
  document.getElementById('auth-modal-title').textContent = isLogin ? 'Sign In' : 'Create Account';
  document.getElementById('auth-register-fields').classList.toggle('hidden', isLogin);
  document.getElementById('forgot-link-wrap').classList.toggle('hidden', !isLogin);
  document.querySelector('.auth-switch').innerHTML = isLogin
    ? `Don't have an account? <a href="#" onclick="toggleAuthMode()">Register</a>`
    : `Already have an account? <a href="#" onclick="toggleAuthMode()">Sign in</a>`;
  document.querySelector('#step-auth .btn-primary').textContent = isLogin ? 'Sign In' : 'Create Account';
}

async function submitAuth() {
  const email    = document.getElementById('auth-email').value.trim();
  const password = document.getElementById('auth-password').value;
  const errEl    = document.getElementById('auth-error');
  errEl.classList.add('hidden');
  try {
    let res;
    if (authMode === 'login') {
      res = await apiFetch('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
    } else {
      const full_name = document.getElementById('auth-name').value.trim();
      res = await apiFetch('/api/auth/register', { method: 'POST', body: JSON.stringify({ email, password, full_name }) });
    }
    token = res.access_token; user = res.user;
    localStorage.setItem('ek_token', token);
    localStorage.setItem('ek_user', JSON.stringify(user));
    renderAuthState(); closeAuthModal();
    showToast(`Welcome, ${user.full_name.split(' ')[0]}! 👋`, 'success');
  } catch (err) {
    errEl.textContent = err.message || 'Something went wrong.';
    errEl.classList.remove('hidden');
  }
}

function renderAuthState() {
  const authBtn  = document.getElementById('auth-btn');
  const userMenu = document.getElementById('user-menu');
  if (user) {
    authBtn.classList.add('hidden');
    userMenu.classList.remove('hidden');
    document.getElementById('user-name').textContent = user.full_name.split(' ')[0];
  } else {
    authBtn.classList.remove('hidden');
    userMenu.classList.add('hidden');
  }
}

// ── Forgot Password ────────────────────────────────────────
function showStep(id) {
  document.querySelectorAll('.modal-step').forEach(s => s.classList.remove('active'));
  document.getElementById(id).classList.add('active');
}
function showAuthStep()   { showStep('step-auth'); }
function showForgotStep() {
  document.getElementById('auth-modal-title').textContent = 'Reset Password';
  showStep('step-forgot');
}

async function sendOTP() {
  const email = document.getElementById('forgot-email').value.trim();
  const errEl = document.getElementById('forgot-error');
  errEl.classList.add('hidden');
  if (!email) { errEl.textContent = 'Please enter your email'; errEl.classList.remove('hidden'); return; }
  forgotEmail = email;
  try {
    const res = await apiFetch('/api/auth/forgot-password', { method: 'POST', body: JSON.stringify({ email }) });
    document.getElementById('otp-email-display').textContent = email;
    // Dev mode: show OTP hint
    if (res.dev_otp) {
      document.getElementById('dev-otp-hint').classList.remove('hidden');
      document.getElementById('dev-otp-val').textContent = res.dev_otp;
    }
    document.getElementById('auth-modal-title').textContent = 'Enter OTP';
    showStep('step-otp');
    document.getElementById('otp-0').focus();
  } catch (err) {
    errEl.textContent = err.message || 'Failed to send OTP';
    errEl.classList.remove('hidden');
  }
}

function otpMove(idx) {
  const val = document.getElementById('otp-' + idx).value;
  if (val && idx < 5) document.getElementById('otp-' + (idx + 1)).focus();
  // Auto-verify when all 6 filled
  const full = Array.from({length:6}, (_,i) => document.getElementById('otp-'+i).value).join('');
  if (full.length === 6) verifyOTP();
}
function otpBack(idx, e) {
  if (e.key === 'Backspace' && !document.getElementById('otp-' + idx).value && idx > 0)
    document.getElementById('otp-' + (idx - 1)).focus();
}

async function verifyOTP() {
  const otp = Array.from({length:6}, (_,i) => document.getElementById('otp-'+i).value).join('');
  const errEl = document.getElementById('otp-error');
  errEl.classList.add('hidden');
  if (otp.length < 6) { errEl.textContent = 'Enter all 6 digits'; errEl.classList.remove('hidden'); return; }
  forgotOTP = otp;
  try {
    await apiFetch('/api/auth/verify-otp', { method: 'POST', body: JSON.stringify({ email: forgotEmail, otp }) });
    document.getElementById('auth-modal-title').textContent = 'New Password';
    showStep('step-newpw');
  } catch (err) {
    errEl.textContent = err.message || 'Invalid OTP';
    errEl.classList.remove('hidden');
  }
}

async function resetPassword() {
  const newPw  = document.getElementById('new-password').value;
  const confirm= document.getElementById('confirm-password').value;
  const errEl  = document.getElementById('newpw-error');
  errEl.classList.add('hidden');
  if (newPw.length < 6) { errEl.textContent = 'Password must be at least 6 characters'; errEl.classList.remove('hidden'); return; }
  if (newPw !== confirm) { errEl.textContent = 'Passwords do not match'; errEl.classList.remove('hidden'); return; }
  try {
    const res = await apiFetch('/api/auth/reset-password', {
      method: 'POST', body: JSON.stringify({ email: forgotEmail, otp: forgotOTP, new_password: newPw }),
    });
    token = res.access_token; user = res.user;
    localStorage.setItem('ek_token', token);
    localStorage.setItem('ek_user', JSON.stringify(user));
    renderAuthState(); closeAuthModal();
    showToast('Password reset! Welcome back 👋', 'success');
  } catch (err) {
    errEl.textContent = err.message || 'Reset failed';
    errEl.classList.remove('hidden');
  }
}

// ── API helper ─────────────────────────────────────────────
async function apiFetch(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...opts.headers };
  if (token) headers['Authorization'] = 'Bearer ' + token;
  const res  = await fetch(API + path, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

// ── Toast ──────────────────────────────────────────────────
let toastTimer;
function showToast(msg, type = '') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `toast show ${type}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3200);
}

function escapeHTML(str) {
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
