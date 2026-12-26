"use strict";
const $ = (s, el = document) => el.querySelector(s);
const view = $("#view");
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* private mode */ } }
};
let token = store.get("tg_token");
let user = null, meta = { cities: [], cuisines: [] }, city = store.get("tg_city") || "Pune";

// Everything from the server is escaped before it is put into HTML.
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const EMOJI = { "North Indian": "🍛", "South Indian": "🥞", Italian: "🍝", Chinese: "🍜", Mexican: "🌮", Healthy: "🥗", Desserts: "🍨", Maharashtrian: "🍲" };
const HUE = { "North Indian": 24, "South Indian": 80, Italian: 0, Chinese: 340, Mexican: 40, Healthy: 110, Desserts: 290, Maharashtrian: 50 };
const rupee = n => "₹" + Number(n).toLocaleString("en-IN");
const loading = () => (view.innerHTML = '<div class="spin" role="status" aria-label="Loading"></div>');
const empty = (icon, title, extra = "") => `<div class="empty"><i>${icon}</i><h3>${esc(title)}</h3>${extra}</div>`;

function toast(message, bad) {
  const t = document.createElement("div");
  t.className = "toast" + (bad ? " err" : "");
  t.textContent = message;
  $("#toasts").append(t);
  setTimeout(() => t.remove(), 4000);
}

async function api(path, method = "GET", body) {
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (body) headers["Content-Type"] = "application/json";
  let res, data;
  try {
    res = await fetch("/api" + path, { method, headers, body: body && JSON.stringify(body) });
    data = await res.json();
  } catch { throw new Error("Cannot reach the server. Is it still running?"); }
  if (!res.ok) {
    if (res.status === 401 && token && path !== "/auth/login") { setSession(null); location.hash = "#/login"; }
    throw Object.assign(new Error(data.error?.message || "Something went wrong"), { code: data.error?.code });
  }
  return data;
}

function setSession(newToken, newUser = null) {
  token = newToken; user = newUser; store.set("tg_token", newToken);
  if (user) setCity(user.city);
  $("#log").innerHTML = "";
  drawNav();
}
function setCity(c) {
  city = c; store.set("tg_city", c);
  if (![...$("#city").options].some(o => o.value === c)) $("#city").add(new Option(c, c));
  $("#city").value = c;
}
async function drawNav() {
  let count = 0;
  if (token) try { count = (await api("/cart")).items.reduce((a, i) => a + i.quantity, 0); } catch { /* shown elsewhere */ }
  $("#links").innerHTML = `<a href="#/restaurants">Restaurants</a><a href="#/cart">🛒 Cart <b>${count || ""}</b></a>` +
    (token ? `<a href="#/orders">Orders</a><a href="#/profile">👤 ${esc(user?.name.split(" ")[0] || "Profile")}</a><a href="#/" id="logout">Logout</a>`
      : `<a href="#/login">Log in</a><a class="btn accent" href="#/signup">Sign up</a>`);
  const out = $("#logout");
  if (out) out.onclick = () => { setSession(null); toast("Logged out"); setTimeout(route); };
}

function needLogin() {
  if (token) return false;
  view.innerHTML = empty("🔒", "Please log in to continue", '<a class="btn" href="#/login">Log in</a> <a class="btn ghost" href="#/signup">Sign up</a>');
  return true;
}

function restaurantCard(r) {
  return `<article class="card ${r.is_open ? "" : "closed"}">
    <div class="thumb" style="--h:${HUE[r.cuisine] ?? 200}">${EMOJI[r.cuisine] || "🍽️"}${r.pure_veg ? '<span class="tag veg">● Pure Veg</span>' : ""}</div>
    <div class="body"><div class="row"><h3>${esc(r.name)}</h3><span class="rating">★ ${esc(r.rating)}</span></div>
    <span class="muted">${esc(r.cuisine)} · ${esc(r.eta_minutes)} min · from ${rupee(r.price_from)}</span>
    <div class="row"><span class="${r.is_open ? "open" : "shut"}">${r.is_open ? "Open now" : "Closed"}</span>
    <a class="btn" href="#/restaurant/${r.id}">View menu</a></div></div></article>`;
}
function dishCard(d, cuisine, extra = "") {
  const blocked = d.blocked_reasons?.length;
  const label = { veg: "Veg", egg: "Contains egg", nonveg: "Non-veg" }[d.diet_type];
  return `<article class="card"><div class="thumb" style="--h:${HUE[cuisine] ?? 30}">${EMOJI[cuisine] || "🍽️"}</div>
    <div class="body"><h3><span class="dot ${esc(d.diet_type)}" title="${label}"></span>${esc(d.name)}</h3>
    ${extra}<span class="muted">${esc(d.description)}</span>
    <span class="muted">${label} · Allergens: ${d.allergens === null ? "unknown" : esc(d.allergens.join(", ") || "none listed")}</span>
    ${blocked ? `<span class="warn">⚠ ${esc(d.blocked_reasons.join(", "))}</span>` : ""}
    <div class="row"><b>${rupee(d.price)}</b><button data-add="${d.id}" ${blocked ? "disabled" : ""}>${blocked ? "Not for you" : "Add to Cart"}</button></div>
    </div></article>`;
}

async function addToCart(id, quantity = 1, mode = "add") {
  if (!token) { toast("Log in to add food to your cart", true); location.hash = "#/login"; return; }
  try {
    await api("/cart/items", "POST", { dish_id: id, quantity, mode });
    toast(mode === "add" ? "Added to cart" : "Cart updated");
  } catch (e) {
    if (e.code === "different_restaurant" && confirm(e.message + "\n\nClear the cart and add this dish?")) {
      await api("/cart", "DELETE"); return addToCart(id, quantity, mode);
    }
    toast(e.message, true);
  }
  drawNav();
}

// ---------- pages ----------
async function home() {
  const [list, dishes] = await Promise.all([api(`/restaurants?city=${encodeURIComponent(city)}&open_only=1&limit=8`),
    api(`/dishes/popular?city=${encodeURIComponent(city)}`)]);
  view.innerHTML = `<section class="hero"><div><h1>Tell the Genie.<br><em>Dinner is sorted.</em></h1>
    <p>Food from ${esc(city)} that fits your diet, allergies and budget. Nothing is ordered until you say yes.</p>
    <button class="accent" id="hero-ai">✨ Chat with AI Genie</button> <a class="btn" href="#/restaurants">Browse restaurants</a></div>
    <div class="plate" aria-hidden="true">🍛</div></section>
    <h2>What are you craving?</h2><div class="cats">${meta.cuisines.map(c => `<a class="cat" href="#/restaurants?cuisine=${encodeURIComponent(c)}"><i>${EMOJI[c] || "🍽️"}</i>${esc(c)}</a>`).join("")}</div>
    <h2>Recommended in ${esc(city)}</h2><div class="grid">${list.map(restaurantCard).join("") || empty("🏙️", "No restaurants in this city yet")}</div>
    <h2>Popular dishes</h2><div class="grid">${dishes.map(d => dishCard(d, d.cuisine, `<a class="muted" href="#/restaurant/${d.restaurant_id}">at <u>${esc(d.restaurant_name)}</u></a>`)).join("")}</div>`;
  $("#hero-ai").onclick = openGenie;
}

async function restaurants(params) {
  view.innerHTML = `<h1>Restaurants in ${esc(city)}</h1><form class="filters" id="filters">
    <select name="cuisine"><option value="">All cuisines</option>${meta.cuisines.map(c => `<option>${esc(c)}</option>`).join("")}</select>
    <select name="max_price"><option value="">Any price</option><option value="100">Dishes up to ₹100</option><option value="200">Dishes up to ₹200</option><option value="300">Dishes up to ₹300</option></select>
    <select name="min_rating"><option value="">Any rating</option><option value="4">4.0+</option><option value="4.5">4.5+</option></select>
    <select name="max_eta"><option value="">Any delivery time</option><option value="30">Within 30 min</option><option value="45">Within 45 min</option></select>
    <label class="check"><input type="checkbox" name="vegetarian_only" value="1">Pure veg only</label></form>
    <div id="results"></div>`;
  const form = $("#filters");
  if (params.get("cuisine")) form.cuisine.value = params.get("cuisine");
  const load = async () => {
    const q = new URLSearchParams([...new FormData(form)].filter(([, v]) => v));
    q.set("city", city); if (params.get("q")) q.set("query", params.get("q"));
    $("#results").innerHTML = '<div class="spin"></div>';
    try {
      const list = await api("/restaurants?" + q);
      $("#results").innerHTML = `<p class="muted">${list.length} shown${params.get("q") ? ` for “${esc(params.get("q"))}”` : ""}</p>` +
        (list.length ? `<div class="grid">${list.map(restaurantCard).join("")}</div>` : empty("🔍", "Nothing matches these filters"));
    } catch (e) { toast(e.message, true); }
  };
  form.onchange = load;
  await load();
}

async function menu(id) {
  const { restaurant: r, dishes } = await api(`/restaurants/${id}/menu`);
  view.innerHTML = `<div class="panel"><div class="row"><h1>${esc(r.name)}</h1><span class="rating">★ ${esc(r.rating)}</span></div>
    <span class="muted">${esc(r.cuisine)} · ${esc(r.city)} · ${esc(r.eta_minutes)} min · </span>
    <span class="${r.is_open ? "open" : "shut"}">${r.is_open ? "Open now" : "Closed — not accepting orders"}</span>
    ${r.pure_veg ? '<span class="veg"> · Pure Veg</span>' : ""}</div>
    <h2>Menu (${dishes.length} dishes)</h2><div class="grid">${dishes.map(d => dishCard(r.is_open ? d : { ...d, blocked_reasons: ["Restaurant closed"] }, r.cuisine)).join("")}</div>`;
}

function authPage(signup) {
  view.innerHTML = `<div class="panel narrow"><h1>${signup ? "Create your account" : "Welcome back"}</h1>
    <form class="form" id="auth">
    ${signup ? '<label>Name<input name="name" required maxlength="80"></label>' : ""}
    <label>Email<input name="email" type="email" required></label>
    <label>Password<input name="password" type="password" required ${signup ? 'minlength="8"' : ""}></label>
    ${signup ? profileFields({ city, diet: "veg", budget: 500, allergies: [], address: "" }) : ""}
    <button>${signup ? "Sign up" : "Log in"}</button></form>
    <p class="muted">${signup ? 'Have an account? <a href="#/login"><u>Log in</u></a>' : 'New here? <a href="#/signup"><u>Sign up</u></a>'}</p></div>`;
  $("#auth").onsubmit = async e => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    try {
      const res = await api(signup ? "/auth/signup" : "/auth/login", "POST", signup ? cleanProfile(data) : data);
      setSession(res.token, res.user); toast(`Hello, ${res.user.name}`); location.hash = "#/";
    } catch (err) { toast(err.message, true); }
  };
}
const profileFields = u => `
  <label>Delivery address<textarea name="address" rows="2" maxlength="300">${esc(u.address)}</textarea></label>
  <label>City<select name="city">${[...new Set([u.city, ...meta.cities])].map(c => `<option ${c === u.city ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
  <label>Dietary preference<select name="diet">${[["veg", "Veg"], ["non_veg", "Non-Veg"], ["jain", "Jain"], ["eggetarian", "Eggetarian"]].map(([v, t]) => `<option value="${v}" ${v === u.diet ? "selected" : ""}>${t}</option>`).join("")}</select></label>
  <label>Allergies (comma separated)<input name="allergies" value="${esc(u.allergies.join(", "))}" placeholder="peanuts, dairy"></label>
  <label>Food budget (₹)<input name="budget" type="number" min="50" max="100000" value="${esc(u.budget)}" required></label>`;
const cleanProfile = d => ({ ...d, budget: Number(d.budget), allergies: d.allergies.split(",").map(s => s.trim()).filter(Boolean) });

async function profile() {
  if (needLogin()) return;
  user = await api("/profile");
  view.innerHTML = `<div class="panel narrow"><h1>Your profile</h1><p class="muted">${esc(user.email)}</p>
    <form class="form" id="prof"><label>Name<input name="name" value="${esc(user.name)}" required></label>
    ${profileFields(user)}<button>Save changes</button></form></div>`;
  $("#prof").onsubmit = async e => {
    e.preventDefault();
    try {
      user = await api("/profile", "PUT", cleanProfile(Object.fromEntries(new FormData(e.target))));
      setCity(user.city); drawNav(); toast("Profile saved");
    } catch (err) { toast(err.message, true); }
  };
}

async function cart() {
  if (needLogin()) return;
  const c = await api("/cart");
  if (!c.items.length) { view.innerHTML = empty("🛒", "Your cart is empty", '<a class="btn" href="#/restaurants">Find food</a>'); return; }
  view.innerHTML = `<h1>Your cart</h1><div class="split"><div class="panel">
    <h3>${esc(c.restaurant.name)}</h3><span class="muted">${esc(c.restaurant.cuisine)} · ${esc(c.restaurant.eta_minutes)} min</span>
    ${c.items.map(i => `<div class="line"><div><span class="dot ${esc(i.diet_type)}"></span><b>${esc(i.name)}</b><div class="muted">${rupee(i.price)} each</div></div>
      <div class="qty"><button data-set="${i.dish_id}" data-q="${i.quantity - 1}" aria-label="Decrease">−</button><b>${i.quantity}</b>
      <button data-set="${i.dish_id}" data-q="${i.quantity + 1}" aria-label="Increase">+</button></div>
      <b>${rupee(i.subtotal)}</b><button class="ghost" data-set="${i.dish_id}" data-q="0">Remove</button></div>`).join("")}</div>
    <div class="panel"><h3>Order summary</h3><div class="row"><span>Grand total</span><span class="total">${rupee(c.total)}</span></div>
    ${c.over_budget ? `<p class="warn">Above your ${rupee(c.budget)} budget</p>` : ""}
    <p><b>Deliver to</b><br>${esc(c.address) || '<span class="warn">No address yet</span>'}<br><a href="#/profile"><u>Edit address</u></a></p>
    ${c.problems.map(p => `<p class="warn">⚠ ${esc(p)}</p>`).join("")}
    <button class="accent" id="preview">Preview order</button></div></div>`;
  $("#preview").onclick = async () => {
    try { showPreview(await api("/orders/preview", "POST")); } catch (e) { toast(e.message, true); }
  };
}

function showPreview(p) {
  const d = $("#modal");
  d.innerHTML = `<h2 style="margin-top:0">Confirm your order</h2><b>${esc(p.restaurant.name)}</b>
    ${p.items.map(i => `<div class="line"><div>${i.quantity} × ${esc(i.name)}</div><b>${rupee(i.subtotal)}</b></div>`).join("")}
    <div class="row"><span>Total</span><span class="total">${rupee(p.total)}</span></div>
    <p class="muted">Deliver to: ${esc(p.address)}<br>This preview expires in 5 minutes. No payment is taken (demo).</p>
    ${p.requires_high_value_approval ? '<label class="check"><input type="checkbox" id="high">I also approve this order above ₹2,000</label><br>' : ""}
    <div class="row"><button class="ghost" id="no">Go back</button><button class="accent" id="yes">Yes, place the order</button></div>`;
  d.showModal();
  $("#no", d).onclick = () => d.close();
  $("#yes", d).onclick = async () => {
    const high = $("#high", d)?.checked || false;
    if (p.requires_high_value_approval && !high) return toast("Tick the high-value approval first", true);
    $("#yes", d).disabled = true;
    try {
      const order = await api("/orders/place", "POST", { confirmation_id: p.confirmation_id, user_approved: true, high_value_approved: high });
      d.close(); toast("Order placed"); location.hash = "#/order/" + order.id; drawNav();
    } catch (e) { d.close(); toast(e.message, true); }
  };
}

const nice = s => s.replaceAll("_", " ").toLowerCase().replace(/^./, c => c.toUpperCase());
const clock = t => new Date(t * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });

async function orders() {
  if (needLogin()) return;
  const list = await api("/orders");
  view.innerHTML = "<h1>Your orders</h1>" + (list.length ? list.map(o => `<a class="panel row" style="margin-bottom:12px" href="#/order/${o.id}">
    <div><b>Order #${o.id}</b> · ${esc(o.restaurant_name)}<div class="muted">${o.items.map(i => `${i.quantity}× ${esc(i.name)}`).join(", ")}</div></div>
    <div><b>${rupee(o.total)}</b> · ${nice(o.status)}</div></a>`).join("") : empty("📦", "No orders yet"));
}

async function order(id) {
  if (needLogin()) return;
  const o = await api("/orders/" + id);
  const cancelled = o.status === "CANCELLED";
  const steps = cancelled ? o.history.map(h => h.status) : ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
  const at = Object.fromEntries(o.history.map(h => [h.status, h.at]));
  view.innerHTML = `<div class="split"><div class="panel"><h1>Order #${o.id}</h1><p>Status: <b>${nice(o.status)}</b></p>
    ${cancelled ? "" : `<p class="muted">Estimated delivery: ${clock(o.estimated_delivery_at)}</p>`}
    <ul class="timeline">${steps.map(s => `<li class="${at[s] ? "done" : ""}">${nice(s)} ${at[s] ? `<span class="muted">${clock(at[s])}</span>` : ""}</li>`).join("")}</ul>
    ${!cancelled && o.status !== "DELIVERED" ? '<button id="next">Demo: advance status</button> ' : ""}
    ${o.can_cancel ? '<button class="ghost" id="cancel">Cancel order</button>' : ""}</div>
    <div class="panel"><h3>${esc(o.restaurant_name)}</h3>${o.items.map(i => `<div class="line"><div>${i.quantity} × ${esc(i.name)}</div><b>${rupee(i.subtotal)}</b></div>`).join("")}
    <p class="total">${rupee(o.total)}</p><p><b>Delivery address</b><br>${esc(o.address)}</p></div></div>`;
  const act = action => async () => { try { await api(`/orders/${id}/${action}`, "POST"); await order(id); } catch (e) { toast(e.message, true); } };
  if ($("#next")) $("#next").onclick = act("advance");
  if ($("#cancel")) $("#cancel").onclick = () => confirm("Cancel this order?") && act("cancel")();
}

// ---------- assistant ----------
function say(text, who = "bot", html = "") {
  const el = document.createElement("div");
  el.className = "msg " + who; el.textContent = text;
  $("#log").append(el);
  if (html) $("#log").insertAdjacentHTML("beforeend", html);
  $("#log").scrollTop = $("#log").scrollHeight;
  return el;
}
function openGenie() {
  if (!token) { toast("Log in to chat with the Genie", true); location.hash = "#/login"; return; }
  $("#genie").hidden = false; $("#genie-btn").hidden = true;
  if (!$("#log").children.length) say("Hi! Tell me what you feel like eating. I will always ask before placing an order.");
  $("#msg").focus();
}
async function send(message) {
  say(message, "me");
  const wait = say("Thinking…");
  $("#chat button").disabled = true;
  try {
    const r = await api("/chat", "POST", { message });
    wait.remove();
    $("#mode").textContent = r.mode === "llm" ? "AI model mode" : "fallback mode (no AI key)";
    const cards = (r.restaurants || []).map(x => `<a class="mini" href="#/restaurant/${x.id}"><span><b>${esc(x.name)}</b><br><span class="muted">${esc(x.matching_dishes.map(d => `${d.name} ₹${d.price}`).join(" · "))}</span></span><span class="rating">★ ${esc(x.rating)}</span></a>`).join("");
    say(r.reply, "bot", cards);
    drawNav();
    if (location.hash.startsWith("#/cart") || location.hash.startsWith("#/order")) route();
  } catch (e) { wait.remove(); say(e.message); }
  $("#chat button").disabled = false;
}
$("#genie-btn").onclick = openGenie;
$("#genie-close").onclick = () => { $("#genie").hidden = true; $("#genie-btn").hidden = false; };
$("#chat").onsubmit = e => { e.preventDefault(); const m = $("#msg").value.trim(); if (m && !$("#chat button").disabled) { $("#msg").value = ""; send(m); } };
for (const text of ["Vegetarian food under ₹300", "Show Italian options", "Add the cheapest pasta", "Make it two", "Order it", "Yes, place the order", "Track my order"]) {
  const b = document.createElement("button");
  b.textContent = text; b.onclick = () => !$("#chat button").disabled && send(text);
  $("#chips").append(b);
}

// ---------- routing ----------
document.addEventListener("click", e => {
  const add = e.target.closest("[data-add]"), set = e.target.closest("[data-set]");
  if (add) addToCart(Number(add.dataset.add));
  if (set) addToCart(Number(set.dataset.set), Number(set.dataset.q), "set").then(cart);
  if (e.target.closest("#genie a")) $("#genie-close").click();
});
async function route() {
  const [path, query] = (location.hash.slice(1) || "/").split("?");
  const [, page, id] = path.split("/");
  const params = new URLSearchParams(query);
  loading();
  try {
    const pages = { "": home, restaurants: () => restaurants(params), restaurant: () => menu(id), login: () => authPage(false),
      signup: () => authPage(true), profile, cart, orders, order: () => order(id) };
    await (pages[page || ""] || home)();
  } catch (e) {
    view.innerHTML = empty("😕", e.message, '<a class="btn" href="#/">Go home</a>');
  }
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); route(); });
$("#search").onsubmit = e => { e.preventDefault(); const h = "#/restaurants?q=" + encodeURIComponent($("#q").value.trim()); location.hash === h ? route() : (location.hash = h); };
$("#city").onchange = e => { setCity(e.target.value); route(); };

(async () => {
  try {
    meta = await api("/meta");
    for (const c of meta.cities) $("#city").add(new Option(c, c));
    if (token) { try { user = await api("/profile"); } catch { setSession(null); } }
    setCity(city);
  } catch (e) { toast(e.message, true); }
  drawNav();
  route();
})();
