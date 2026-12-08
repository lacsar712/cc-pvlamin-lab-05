/* 光伏层压台 · EL检测 */
(function () {
  const api = "/api/els";
  const title = "EL检测";
  async function refresh() {
    const rows = await PV.get(api);
    PV.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await PV.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
  }
  async function showCandidates() {
    const box = document.getElementById("candidates-box");
    if (!box) return;
    const data = await PV.get("/api/els/candidates");
    const rows = data.items || [];
    if (!rows.length) {
      box.innerHTML = '<span class="chip warn">隐裂检测席：无固化完成且真空达标的可检批次</span>';
      return;
    }
    box.innerHTML = rows.map((r) =>
      `<span class="chip ok">可检 · ${r.batch_no} · ${r.zone_no} · mbar=${r.mbar}</span>`
    ).join(" ");
  }
  function bind() {
    PV.wireChrome();
    document.getElementById("btn-refresh").onclick = async () => {
      try { await refresh(); await showCandidates(); } catch (e) { PV.flash(e, true); }
    };
    showCandidates().catch(() => {});
    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await PV.post(api, body);
        PV.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
        await showCandidates();
      } catch (ex) { PV.flash(ex, true); }
    };
    document.getElementById("btn-vacure").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const data = await PV.vacureCheck(ref);
        const box = document.getElementById("summary-box");
        if (box) box.textContent = JSON.stringify(data, null, 2);
      } catch (ex) { PV.flash(ex, true); }
    };
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const out = await PV.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        PV.renderReadiness(document.getElementById("readiness-box"), out.readiness);
      } catch (ex) { PV.flash(ex, true); }
    };
  }
  function start() {
    bind();
    setTimeout(async () => {
      try { await PV.boot(title); await refresh(); }
      catch (e) { PV.flash(e, true); }
    }, 50);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
