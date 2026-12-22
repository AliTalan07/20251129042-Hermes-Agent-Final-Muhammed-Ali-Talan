import os
from flask import Flask, jsonify, render_template_string, request
from database import (
    init_db,
    get_all_products,
    get_product_history,
    get_recent_notifications,
    update_target_price,
)
from fiyat_motoru import run_scan
from fiyat_dusur_demo import set_price

app = Flask(__name__)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hermes Fiyat Takip Dashboard v2.0</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    * { box-sizing: border-box; }
    body { font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }
    .container { max-width: 1180px; margin: auto; }
    header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 24px; }
    h1 { margin: 0; font-size: 24px; }
    .sub { color: #94a3b8; font-size: 14px; }
    .btn { background: #2563eb; color: #fff; border: none; padding: 10px 16px; border-radius: 8px; cursor: pointer; font-weight: 600; }
    .btn:hover { background: #1d4ed8; }
    .btn-warn { background: #ea580c; }
    .btn-warn:hover { background: #c2410c; }
    .btn-sm { padding: 6px 10px; font-size: 12px; }
    .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 18px; }
    .kpi-label { color: #94a3b8; font-size: 13px; }
    .kpi-val { font-size: 28px; font-weight: 700; margin-top: 6px; }
    table { width: 100%; border-collapse: collapse; margin-top: 8px; }
    th, td { text-align: left; padding: 10px; border-bottom: 1px solid #334155; font-size: 14px; }
    th { color: #94a3b8; font-weight: 600; }
    .badge { padding: 4px 8px; border-radius: 999px; font-size: 12px; background: #065f46; color: #6ee7b7; }
    .grid-2 { display: grid; grid-template-columns: 1.4fr 1fr; gap: 16px; margin-top: 20px; }
    @media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
    input[type=number] { width: 90px; background: #0f172a; color: #fff; border: 1px solid #475569; padding: 5px 8px; border-radius: 6px; }
    .toast { position: fixed; bottom: 20px; right: 20px; background: #10b981; color: #022c22; padding: 12px 18px; border-radius: 8px; font-weight: 600; display: none; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>Hermes Otonom Fiyat Takip v2.0</h1>
        <div class="sub">SQLite + Fallback Motoru + Cift Yonlu Telegram Bot | 20251129042 - Muhammed Ali Talan</div>
      </div>
      <div style="display:flex; gap:10px;">
        <button class="btn" onclick="scanNow()">Simdi Tara</button>
      </div>
    </header>

    <div class="kpis">
      <div class="card"><div class="kpi-label">Takip Edilen Urun</div><div class="kpi-val" id="kpi-products">-</div></div>
      <div class="card"><div class="kpi-label">Toplam Bildirim</div><div class="kpi-val" id="kpi-alerts">-</div></div>
      <div class="card"><div class="kpi-label">En Dusuk Klavye Fiyati</div><div class="kpi-val" id="kpi-min">-</div></div>
      <div class="card"><div class="kpi-label">Veritabani</div><div class="kpi-val" style="font-size:20px; margin-top:12px;">SQLite3</div></div>
    </div>

    <div class="card">
      <h3 style="margin-top:0;">Takip Edilen Urunler</h3>
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>Urun</th>
            <th>Guncel</th>
            <th>Min / Max</th>
            <th>Hedef Fiyat</th>
            <th>Stok</th>
            <th>Demo Islem</th>
          </tr>
        </thead>
        <tbody id="products-body"></tbody>
      </table>
    </div>

    <div class="grid-2">
      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3 style="margin:0;">Fiyat Gecmisi Grafigi</h3>
          <select id="chart-select" onchange="loadChart()" style="background:#0f172a;color:#fff;border:1px solid #475569;padding:6px;border-radius:6px;"></select>
        </div>
        <canvas id="priceChart" style="margin-top:12px; max-height:260px;"></canvas>
      </div>

      <div class="card">
        <h3 style="margin-top:0;">Son Bildirim Loglari</h3>
        <div id="logs-box" style="font-size:13px; color:#cbd5e1; max-height:260px; overflow-y:auto;"></div>
      </div>
    </div>
  </div>
  <div class="toast" id="toast"></div>

  <script>
    let chart = null;
    function showToast(msg) {
      const t = document.getElementById('toast');
      t.innerText = msg;
      t.style.display = 'block';
      setTimeout(() => t.style.display = 'none', 3000);
    }

    async function loadData() {
      const res = await fetch('/api/overview');
      const data = await res.json();
      document.getElementById('kpi-products').innerText = data.products.length;
      document.getElementById('kpi-alerts').innerText = data.notifications.length;
      if (data.products.length > 0) {
        document.getElementById('kpi-min').innerText = Math.round(data.products[0].en_dusuk_fiyat) + ' TL';
      }

      const tbody = document.getElementById('products-body');
      tbody.innerHTML = '';
      const sel = document.getElementById('chart-select');
      const prevVal = sel.value;
      sel.innerHTML = '';

      data.products.forEach(p => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>${p.id}</td>
          <td><b>${p.ad}</b><br><span style="color:#64748b;font-size:12px;">${p.kod}</span></td>
          <td style="font-weight:700;color:#60a5fa;">${Math.round(p.son_fiyat)} TL</td>
          <td>${Math.round(p.en_dusuk_fiyat)} / ${Math.round(p.en_yuksek_fiyat)} TL</td>
          <td>
            <input type="number" id="hedef-${p.id}" value="${Math.round(p.hedef_fiyat)}" />
            <button class="btn btn-sm" onclick="saveTarget(${p.id})">Kaydet</button>
          </td>
          <td><span class="badge">${p.stok}</span></td>
          <td>
            <button class="btn btn-warn btn-sm" onclick="demoDrop('${p.kod}', ${Math.round(p.son_fiyat * 0.78)})">-%22 Indir</button>
          </td>
        `;
        tbody.appendChild(tr);

        const opt = document.createElement('option');
        opt.value = p.id;
        opt.innerText = p.ad;
        sel.appendChild(opt);
      });
      if (prevVal) sel.value = prevVal;

      const logs = document.getElementById('logs-box');
      if (data.notifications.length === 0) {
        logs.innerHTML = '<p style="color:#64748b;">Henuz bildirim yok. "Demo Indir" ve "Simdi Tara" ile test edebilirsin.</p>';
      } else {
        logs.innerHTML = data.notifications.map(n => `
          <div style="padding:10px;border-bottom:1px solid #334155;">
            <b>${n.urun_ad}</b> — ${Math.round(n.eski_fiyat)} TL → <span style="color:#4ade80;">${Math.round(n.yeni_fiyat)} TL (-%${n.indirim_yuzde})</span><br>
            <span style="color:#64748b;">${n.gonderim_zamani} | ${n.durum} | ${n.kaynak}</span>
          </div>
        `).join('');
      }
      loadChart();
    }

    async function loadChart() {
      const uid = document.getElementById('chart-select').value;
      if (!uid) return;
      const res = await fetch('/api/history/' + uid);
      const data = await res.json();
      const labels = data.history.map(h => h.kayit_zamani.slice(11, 19));
      const prices = data.history.map(h => h.fiyat);

      const ctx = document.getElementById('priceChart').getContext('2d');
      if (chart) chart.destroy();
      chart = new Chart(ctx, {
        type: 'line',
        data: {
          labels,
          datasets: [{
            label: 'Fiyat (TL)',
            data: prices,
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59,130,246,0.18)',
            tension: 0.3,
            fill: true
          }]
        },
        options: {
          plugins: { legend: { labels: { color: '#e2e8f0' } } },
          scales: {
            x: { ticks: { color: '#94a3b8' }, grid: { color: '#334155' } },
            y: { ticks: { color: '#94a3b8' }, grid: { color: '#334155' } }
          }
        }
      });
    }

    async function scanNow() {
      await fetch('/api/scan', { method: 'POST' });
      showToast('Tarama tamamlandi!');
      loadData();
    }

    async function saveTarget(uid) {
      const val = document.getElementById('hedef-' + uid).value;
      await fetch('/api/target/' + uid, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ hedef_fiyat: val })
      });
      showToast('Hedef fiyat guncellendi!');
      loadData();
    }

    async function demoDrop(kod, yeniFiyat) {
      await fetch('/api/demo-drop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kod, yeni_fiyat: yeniFiyat })
      });
      await fetch('/api/scan', { method: 'POST' });
      showToast(kod + ' -> ' + yeniFiyat + ' TL dusuruldu ve tarandi!');
      loadData();
    }

    loadData();
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/overview")
def api_overview():
    return jsonify({
        "products": get_all_products(),
        "notifications": get_recent_notifications(20),
    })


@app.route("/api/history/<int:urun_id>")
def api_history(urun_id):
    return jsonify({"history": get_product_history(urun_id, 30)})


@app.route("/api/scan", methods=["POST"])
def api_scan():
    results = run_scan(kaynak="dashboard_scan")
    return jsonify({"ok": True, "results": results})


@app.route("/api/target/<int:urun_id>", methods=["POST"])
def api_target(urun_id):
    body = request.get_json() or {}
    update_target_price(urun_id, body.get("hedef_fiyat", 0))
    return jsonify({"ok": True})


@app.route("/api/demo-drop", methods=["POST"])
def api_demo_drop():
    body = request.get_json() or {}
    set_price(body["kod"], body["yeni_fiyat"])
    return jsonify({"ok": True})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
