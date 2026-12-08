window.PV = {
  tokenKey: "pvlamin_token",
  getToken() { try { return sessionStorage.getItem(this.tokenKey) || ""; } catch (_) { return ""; } },
  setToken(token) {
    try {
      if (token) sessionStorage.setItem(this.tokenKey, token);
      else sessionStorage.removeItem(this.tokenKey);
    } catch (_) {}
  },
  headers(extra) {
    const h = Object.assign({}, extra || {});
    const token = this.getToken();
    if (token) h["X-Pvlamin-Token"] = token;
    return h;
  },
  wireChrome() {
    const btn = document.getElementById("btn-logout");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.onclick = async () => {
        try { await this.post("/api/logout", {}); } catch (_) {}
        this.setToken("");
        location.href = "/login";
      };
    }
  },
  async boot(title) {
    this.wireChrome();
    let me = null;
    try { me = await this.get("/api/me"); } catch (_) { me = null; }
    if (!me || !me.user) { location.href = "/login"; return; }
    const banner = document.getElementById("session-banner");
    if (banner) banner.textContent = me.user.username + " · " + me.user.role + (title ? " · " + title : "");
    if (me.user.role !== "dispatcher") {
      document.querySelectorAll("[data-write-only]").forEach((el) => {
        el.style.opacity = .5;
        el.querySelectorAll("input,button,select").forEach(i => i.disabled = true);
      });
    }
    this.renderPolicyRule();
    this.renderChainHint();
  },
  renderPolicyRule() {
    const box = document.getElementById("policy-rule");
    if (!box) return;
    this.get("/api/policy").then((p) => {
      const g = p.vacure_gate || {};
      box.textContent = "固化策略 · 真空门槛 mbar<=" + (g.mbar_limit ?? "?") + " · " + (g.rule || "");
    }).catch(() => {});
  },
  renderVacureLights(el, ready) {
    if (!el || !ready) return;
    const lights = ready.lights || {};
    const label = { vacuum: "真空读点", sampling: "抽检水线", cure: "固化温区席", el: "隐裂依赖候补", frame: "边框预排" };
    el.innerHTML = Object.keys(lights).map((k) => {
      const L = lights[k] || {};
      const ok = L.light === "green";
      return `<span class="chip ${ok ? "ok" : "warn"}" data-light="${k}" data-state="${ok ? "green" : "red"}">${label[k] || k}: ${ok ? "绿灯" : "红灯"}</span>`;
    }).join(" ") + (ready.messages && ready.messages.length
      ? `<ul>${ready.messages.map((m) => `<li class="muted">${m}</li>`).join("")}</ul>`
      : `<p class="muted">真空达标，下游席面一致放行。</p>`);
  },
  async vacureCheck(batchNo) {
    const data = await this.get("/api/vacure/readiness?batch_no=" + encodeURIComponent(batchNo || ""));
    this.renderVacureLights(document.getElementById("vacure-lights"), data);
    const banner = document.getElementById("vacure-banner");
    if (banner) {
      banner.textContent = data.qualified ? "真空达标 · 固化温区写口开启" : "真空未达标 · 固化温区写口关闭";
      banner.classList.toggle("err", !data.qualified);
      banner.classList.remove("hidden");
    }
    return data;
  },
  renderChainHint() {
    const box = document.getElementById("triage-hint");
    if (!box) return;
    this.get("/api/gate/triage").then((data) => {
      if (!data.items || !data.items.length) {
        box.innerHTML = '<span class="chip ok">当前无阻断提示</span>';
        return;
      }
      box.innerHTML = `<p class="muted">共 ${data.count} 条</p><ul>` +
        data.items.slice(0, 12).map(i => `<li><span class="chip warn">${i.kind}</span> ${i.ref} · ${i.text}</li>`).join("") +
        "</ul>";
    }).catch((e) => { box.textContent = e.message || String(e); });
  },
  renderReadiness(el, readiness) {
    if (!el || !readiness) return;
    el.innerHTML = `<p>${readiness.summary_zh || ""}</p>` + (readiness.checks || []).map(c =>
      `<div class="chip ${c.ok ? "ok" : "warn"}">${c.title}: ${c.ok ? "可继续" : "阻断"}</div> <span class="muted">${c.detail}</span><br/>`
    ).join("");
  },
  async get(url) {
    const r = await fetch(url, { credentials: "same-origin", headers: this.headers() });
    if (r.status === 401) { this.setToken(""); location.href = "/login"; throw new Error("未登录"); }
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: this.headers({ "Content-Type": "application/json" }),
      body: JSON.stringify(body || {})
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || ("HTTP " + r.status));
    return data;
  },
  async api(method, url, body) {
    if (method === "GET") return this.get(url);
    const data = await this.post(url, body);
    if (data.token) this.setToken(data.token);
    return data;
  },
  renderTable(el, rows, prefer) {
    if (!el) return;
    if (!rows || !rows.length) { el.innerHTML = "<p class=\"muted\">暂无数据</p>"; return; }
    const keys = prefer && prefer.length ? [...new Set([...prefer, ...Object.keys(rows[0])])] : Object.keys(rows[0]);
    el.innerHTML = "<table><thead><tr>" + keys.map(k => `<th>${k}</th>`).join("") + "</tr></thead><tbody>" +
      rows.map(r => "<tr>" + keys.map(k => `<td>${r[k] ?? ""}</td>`).join("") + "</tr>").join("") + "</tbody></table>";
  },
  flash(msg, err) {
    const bar = document.getElementById("flash-bar");
    if (!bar) { alert(msg); return; }
    bar.classList.remove("hidden");
    bar.classList.toggle("err", !!err);
    bar.textContent = String(msg && msg.message ? msg.message : msg);
  }
};
PV.wireChrome();
