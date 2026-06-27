# ui.py
UI_HTML = r"""<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>RCP Control Center</title>
  <style>
    :root {
      --bg:        #0d0d1a;
      --surface:   #13132b;
      --surface2:  #1a1a3a;
      --border:    #2a2a4a;
      --border2:   #3a3a5a;
      --text:      #e2e8f0;
      --muted-col: #8892a4;
      --accent:    #06b6d4;
      --success:   #22c55e;
      --warn-col:  #f59e0b;
      --danger:    #ef4444;
      --btn-bg:    #1e1e3f;
      --btn-hover: #2a2a5a;
      --active:    #1e3a5f;
      --active-border: #06b6d4;
    }
    * { box-sizing: border-box; }
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 16px;
           background: var(--bg); color: var(--text); }
    .row { display: grid; grid-template-columns: 1.3fr 1fr; gap: 16px; }
    .card { border: 1px solid var(--border); border-radius: 12px; padding: 12px; background: var(--surface); }
    h2 { margin: 0 0 8px 0; font-size: 16px; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th { text-align: left; padding: 6px; border-bottom: 1px solid var(--border2); vertical-align: top;
         background: var(--surface2); color: var(--muted-col); font-size: 11px; text-transform: uppercase; letter-spacing:.03em; }
    td { text-align: left; padding: 6px; border-bottom: 1px solid var(--border); vertical-align: top; }
    tr:hover > td { background: var(--surface2); }
    .pill { display: inline-block; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--border2); font-size: 11px; }
    .TRUSTED { border-color: #22c55e; color: #22c55e; }
    .NEUTRAL { border-color: #06b6d4; color: #06b6d4; }
    .UNKNOWN { border-color: var(--border2); color: var(--muted-col); }
    .FLAGGED { border-color: #f59e0b; color: #f59e0b; background: rgba(245,158,11,.08); }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }
    .muted { color: var(--muted-col); }
    .link { cursor: pointer; text-decoration: underline; text-decoration-style: dotted; }
    .layout { display: grid; grid-template-columns: 1fr 420px; gap: 16px; }
    .drawer { position: sticky; top: 16px; height: calc(100vh - 32px); overflow: auto; }
    .kv { display: grid; grid-template-columns: 110px 1fr; gap: 6px 10px; font-size: 12px; }
    .sep { height: 1px; background: var(--border); margin: 10px 0; }
    pre { background: var(--surface2); border: 1px solid var(--border); border-radius: 10px; padding: 10px; overflow: auto; font-size: 11px; color: var(--text); }
    button { border: 1px solid var(--border2); background: var(--btn-bg); color: var(--text);
             border-radius: 10px; padding: 6px 10px; cursor: pointer; }
    button:hover { background: var(--btn-hover); }
    input, select, textarea { background: var(--surface2); color: var(--text); border: 1px solid var(--border2);
                               border-radius: 8px; padding: 5px 8px; font-size: 12px; }
    input:focus, select:focus, textarea:focus { outline: none; border-color: var(--accent); }
    .EXP { border-color: #f59e0b; }
    .badge { display:inline-block; padding:2px 8px; border:1px solid rgba(255,255,255,.15); border-radius:999px; font-size:11px; margin-right:6px; }
    .btn { background:var(--btn-bg); border:1px solid var(--border2); color:var(--text); padding:6px 10px; border-radius:10px; cursor:pointer; }
    .btn:hover { background:var(--btn-hover); border-color:var(--accent); }
    #rcp_nodes thead th { position: sticky; top: 0; background: var(--surface2); z-index: 1; }
    @keyframes dash { to { stroke-dashoffset: -80; } }
    .pathPulse {
      stroke-dasharray: 10 8; stroke-dashoffset: 0;
      animation: dash 1.2s linear infinite; filter: url(#glow);
    }
    .edgeDim { opacity: 0.30; }
    .edgeNorm { opacity: 0.55; }
    .nodeLabel { pointer-events:none; }
    #gpsmap { height: 360px; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
    .leaflet-popup-content { font-size: 12px; line-height: 1.45; }
    .leaflet-popup-content-wrapper, .leaflet-popup-tip {
      background: var(--surface2); color: var(--text); border: 1px solid var(--border2);
    }
    .mesh-fab-tab {
      border: 1px solid var(--border2); background: var(--btn-bg); border-radius: 10px;
      padding: 5px 10px; cursor: pointer; font-size: 12px; color: var(--muted-col);
    }
    .mesh-fab-tab:hover { background: var(--btn-hover); color: var(--text); }
    .mesh-fab-tab.active { background: var(--active); color: var(--accent); border-color: var(--accent); }
    .main-tab {
      border: none; background: transparent; border-bottom: 3px solid transparent;
      padding: 8px 16px; cursor: pointer; font-size: 13px; font-weight: 500; color: var(--muted-col);
      margin-bottom: -2px;
    }
    .main-tab:hover { color: var(--text); }
    .main-tab.active { color: var(--accent); border-bottom-color: var(--accent); }
    .radio-sub-tab {
      border: 1px solid var(--border2); background: var(--btn-bg); border-radius: 8px;
      padding: 5px 12px; cursor: pointer; font-size: 12px; color: var(--muted-col); white-space: nowrap;
    }
    .radio-sub-tab:hover { background: var(--btn-hover); color: var(--text); }
    .radio-sub-tab.active { background: var(--active); color: var(--accent); border-color: var(--accent); }
    .mc-sub-tab {
      padding: 4px 12px; font-size: 12px; border-radius: 6px;
      border: 1px solid var(--border2); cursor: pointer; background: var(--btn-bg); color: var(--muted-col);
    }
    .mc-sub-tab:hover { background: var(--btn-hover); color: var(--text); }
    .mc-sub-tab.active { background: var(--active); color: var(--accent); border-color: var(--accent); }
    .rc-section { margin-bottom: 18px; }
    .rc-section-title { font-size: 12px; font-weight: 600; color: var(--muted-col); text-transform: uppercase;
      letter-spacing: .04em; margin-bottom: 10px; padding-bottom: 5px; border-bottom: 1px solid var(--border); }
    .rc-row { display: flex; align-items: center; gap: 10px; margin-bottom: 9px; flex-wrap: wrap; }
    .rc-row > label:first-child { width: 148px; flex-shrink: 0; font-size: 12px; font-weight: 500; color: var(--text); }
    .rc-row .rc-hint { font-size: 11px; color: var(--muted-col); flex: 1; min-width: 0; }
    .rc-select, .rc-input { padding: 5px 8px; border: 1px solid var(--border2); border-radius: 8px; font-size: 12px;
                            background: var(--surface2); color: var(--text); }
    .rc-input-sm { width: 70px; }
    .toggle { position: relative; display: inline-block; width: 38px; height: 20px; flex-shrink: 0; }
    .toggle input { opacity: 0; width: 0; height: 0; }
    .toggle .slider { position: absolute; cursor: pointer; inset: 0; background: var(--border2);
      border-radius: 20px; transition: .2s; }
    .toggle .slider:before { position: absolute; content: ""; height: 14px; width: 14px;
      left: 3px; bottom: 3px; background: var(--text); border-radius: 50%; transition: .2s; }
    .toggle input:checked + .slider { background: var(--accent); }
    .toggle input:checked + .slider:before { transform: translateX(18px); }
    /* Modal overlay */
    .modal-overlay { position:fixed; inset:0; background:rgba(0,0,0,.6); z-index:9998; display:flex; align-items:center; justify-content:center; }
    .modal-box { background:var(--surface); border:1px solid var(--border2); border-radius:14px; padding:24px; min-width:300px; max-width:520px; width:90%; }
    /* Scrollbar */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: var(--bg); }
    ::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--accent); }
  </style>
  <link
  rel="stylesheet"
  href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
  integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY="
  crossorigin=""
/>
<script
  src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
  integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="
  crossorigin=""
></script>
</head>
<body>
  <h1 style="margin:0 0 4px 0;">RCP Control Center</h1>
  <div class="muted" id="status">Loading…</div>

  <nav id="main-tabs" style="display:flex; gap:2px; margin:10px 0 0 0; border-bottom:2px solid var(--border2); padding-bottom:0; flex-wrap:wrap;">
    <button class="main-tab active" data-tab="dashboard">Dashboard</button>
    <button class="main-tab" data-tab="mesh">Mesh</button>
    <button class="main-tab" data-tab="mc-chat">MC Chat</button>
    <button class="main-tab" data-tab="rooms">Rooms</button>
    <button class="main-tab" data-tab="flash">⚡ Flash</button>
    <button class="main-tab" data-tab="radio">⚙ Radio</button>
    <button class="main-tab" data-tab="global-map">🌍 Global Map</button>
  </nav>

<!-- ── DASHBOARD ─────────────────────────────────── -->
<div class="main-panel" id="panel-dashboard">

<div id="deviceHealthCard" class="card" style="margin-top:12px; padding:14px 16px;">
  <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:10px;">
    <div>
      <div style="font-size:14px; font-weight:600;">USB / Radio Health</div>
      <div class="muted" style="font-size:12px;">Local radio health and recent telemetry freshness</div>
    </div>
    <div class="muted" id="deviceHealthUpdated" style="font-size:12px;">Waiting for data…</div>
  </div>
  <div id="healthFabricTabs" style="display:none; flex-wrap:wrap; gap:6px; margin-bottom:10px;"></div>
  <div id="deviceHealthGrid" style="display:grid; grid-template-columns:repeat(4, minmax(140px, 1fr)); gap:10px;">
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_usb" style="font-size:11px;">Radio Link</div>
      <div id="dh_usb" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_battery" style="font-size:11px;">Battery</div>
      <div id="dh_battery" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_txrx" style="font-size:11px;">Packet Counters</div>
      <div id="dh_txrx" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_network" style="font-size:11px;">Network State</div>
      <div id="dh_network" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_chutil" style="font-size:11px;">Channel Utilization</div>
      <div id="dh_chutil" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_airutil" style="font-size:11px;">Air Utilization</div>
      <div id="dh_airutil" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_signal" style="font-size:11px;">Signal</div>
      <div id="dh_signal" style="margin-top:4px; font-weight:600;">—</div>
    </div>
    <div class="card" style="padding:10px;">
      <div class="muted" id="dhl_lastpkt" style="font-size:11px;">Last Activity</div>
      <div id="dh_lastpkt" style="margin-top:4px; font-weight:600;">—</div>
    </div>
  </div>
</div>

<div class="card" style="margin-top:8px; padding:12px 14px;">
  <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:8px;">
    <div>
      <div style="font-size:13px; font-weight:600;">Federation Relay</div>
      <div class="muted" style="font-size:12px;">Share trust data with the global RemappedProtocol network</div>
    </div>
    <div id="fedTierBadge" style="display:none; font-size:11px; font-weight:700; padding:2px 8px; border-radius:20px; background:#1a3a1a; color:#22c55e; border:1px solid #2a5a2a;">FREE</div>
    <a href="https://portal.remappedprotocol.org" target="_blank" style="font-size:11px; color:#4a9eff; text-decoration:none; white-space:nowrap;">Register / Get API key →</a>
  </div>
  <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:8px;">
    <div>
      <div style="font-size:11px; color:var(--muted-col); margin-bottom:3px;">Relay URL</div>
      <input id="fedRelayUrl" placeholder="https://relay.remappedprotocol.org" style="width:100%; box-sizing:border-box; padding:6px 10px; border:1px solid var(--border); border-radius:8px; font-size:12px;" />
    </div>
    <div>
      <div style="font-size:11px; color:var(--muted-col); margin-bottom:3px;">API Key</div>
      <input id="fedApiKey" type="password" placeholder="rcp_…" style="width:100%; box-sizing:border-box; padding:6px 10px; border:1px solid var(--border); border-radius:8px; font-size:12px;" />
    </div>
  </div>
  <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
    <button id="fedSaveBtn">Save</button>
    <button id="fedSyncBtn">Sync now</button>
    <div id="fedStatus" class="muted" style="font-size:12px;"></div>
  </div>
</div>

<div class="layout" style="margin-top:12px;">
    <div class="row">
      <div class="card">
        <h2>Subjects</h2>
        <div id="trustTierSummary" style="display:flex; gap:8px; margin-bottom:8px; flex-wrap:wrap;"></div>
        <div style="background:#1a1a0a; border:1px solid #3a3a0a; border-radius:6px; padding:8px 12px; margin-bottom:10px; font-size:11px; color:#aaa; line-height:1.5;">
          <strong style="color:#f59e0b;">How trust works:</strong>
          Scores here are synthesized from node connectivity until you issue explicit assertions.
          To vouch for or warn about a node, click it in the <strong>Nodes</strong> tab or <strong>Global Map</strong> and use the
          <strong style="color:#7fff7f;">✓ Vouch</strong> / <strong style="color:#ef4444;">⚠ Warn</strong> buttons.
          Signed TAMs are pushed to the relay and visible to all federation instances.
        </div>
  <div style="display:flex; gap:8px; align-items:center; margin: 8px 0 10px 0;">
    <input id="q" placeholder="Search (id, label, zone)…" style="flex:1; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;" />
        <select id="sort" style="padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;">
              <option value="last">Sort: last seen</option>
              <option value="score">Sort: trust score</option>
              <option value="tams">Sort: tam count</option>
        </select>
        </div>
        <div style="max-height: 420px; overflow:auto; border:1px solid var(--border); border-radius:12px;">
  <table id="subjects">
    <thead><tr>
        <th>ID</th><th>Src</th><th>Label</th><th>Zone</th><th>Role</th>
        <th>Last</th><th>TAMs</th><th>Status</th><th>Score</th>
    </tr></thead>
    <tbody></tbody>
  </table>
</div>
<div id="subjectsPager" style="display:flex; align-items:center; justify-content:space-between; gap:10px; margin-top:8px;">
  <div class="muted" id="subjectsCount">0 items</div>
  <div style="display:flex; align-items:center; gap:8px;">
    <button id="subjectsPrevBtn" type="button">Prev</button>
    <div class="muted" id="subjectsPageLabel">Page 1</div>
    <button id="subjectsNextBtn" type="button">Next</button>
  </div>
</div>
<div class="sep"></div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
          <h2 style="font-size:14px;margin:0;">RCP Nodes</h2>
          <div class="muted" style="font-size:12px;">Observed telemetry (Reticulum/agents)</div>
        </div>
        <div style="display:flex; gap:8px; align-items:center; margin: 8px 0 10px 0;">
  <input id="q_rcp" placeholder="Search RCP (id or name)…" style="flex:1; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;" />
</div>
<div style="display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin: 0 0 10px 0; font-size:12px;">
  <label><input type="checkbox" id="rcp_filter_pinned"> pinned</label>
  <label><input type="checkbox" id="rcp_filter_trusted"> trusted</label>
  <label><input type="checkbox" id="rcp_filter_gateway"> gateway</label>
  <label><input type="checkbox" id="rcp_filter_stale"> stale</label>
</div>
        <div style="max-height: 260px; overflow:auto; border:1px solid var(--border); border-radius:12px;">
          <table id="rcp_nodes">
            <thead><tr>
                  <th>ID</th><th>Name</th><th>State</th><th>Transports</th><th>Last</th>
            </tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h2>Edges</h2>
        <div class="muted" style="margin-bottom:8px;">Trust / assertion graph (signer → subject)</div>
        <table id="edges">
          <thead><tr><th>From</th><th>To</th><th>Weight</th><th>Last</th></tr></thead>
          <tbody></tbody>
        </table>
      <div class="sep"></div>
      <h2 style="font-size:14px;margin:0 0 6px 0;">Observed Edges</h2>
      <div class="muted" style="margin-bottom:8px;">Observed connectivity and adjacency from live network data</div>
      <table id="edges_obs">
        <thead><tr><th>From</th><th>To</th><th>W</th><th>Hops</th><th>Last</th></tr></thead>
        <tbody></tbody>
      </table>
      <div class="sep"></div>
      <h2 style="font-size:14px;margin:0 0 6px 0;">Mesh map</h2>
      <div class="muted" style="margin-bottom:6px;">Centered on the selected node (click nodes to open details)</div>
      <div id="meshmap" class="card" style="border:none; padding:0; background:transparent;"></div>
      </div>
    </div>

    <div class="card drawer" id="drawer">
      <div style="display:flex; align-items:center; justify-content:space-between;">
        <h2 style="margin:0;">Details</h2>
        <button id="closeBtn" title="Clear selection">Clear</button>
      </div>
      <div class="muted" style="margin:6px 0 10px 0;">Select a subject or edge to inspect.</div>
      <div id="detailBody"></div>
    </div>
  </div>

</div><!-- /panel-dashboard -->

<!-- ── MESH ──────────────────────────────────────── -->
<div class="main-panel" id="panel-mesh" style="display:none; margin-top:12px;">
  <div class="card">
  <div style="display:flex; gap:8px; align-items:center; margin: 8px 0 10px 0; flex-wrap:wrap;">
  <label class="muted" style="font-size:12px; display:flex; gap:6px; align-items:center;">
    <input type="checkbox" id="mesh_hide_stale" checked />Hide stale
  </label>
  <select id="mesh_fresh_window" style="padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;">
    <option value="300">Fresh ≤ 5m</option>
    <option value="1800" selected>Fresh ≤ 30m</option>
    <option value="7200">Fresh ≤ 2h</option>
    <option value="86400">Fresh ≤ 24h</option>
  </select>
<div id="mesh_fabric_tabs" style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:4px;">
  <button class="mesh-fab-tab active" data-fabric="meshtastic" style="white-space:nowrap;">📡 Meshtastic</button>
  <button class="mesh-fab-tab" data-fabric="meshcore" style="white-space:nowrap;">🧩 Meshcore</button>
  <button class="mesh-fab-tab" data-fabric="lxmf" style="white-space:nowrap;">🔗 Reticulum/LXMF</button>
</div>
<label class="muted" style="font-size:12px;">Mode</label>
<select id="mesh_view_mode" style="padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;">
  <option value="directory" selected>Directory</option>
  <option value="heard">RF heard</option>
</select>
  <button id="mesh_refresh" class="btn">Refresh</button>
</div>
<div class="sep"></div>
<h2 style="font-size:14px;margin:0 0 6px 0;">GPS map</h2>
<div class="muted" style="margin-bottom:8px;">Live positions for GPS-capable nodes</div>
<div id="gpsmap"></div>
<div id="gpsmap_msg" class="muted" style="margin-top:8px;"></div>
<div id="mesh_dir" style="max-height: 360px; overflow:auto; border:1px solid var(--border); border-radius:12px;"></div>
<div class="sep"></div>
<h2 style="font-size:14px;margin:0 0 6px 0;">Mesh directory</h2>
<div class="muted" style="margin-bottom:8px;">Names/models/hops/GPS seen via gateway</div>
<div style="display:flex; gap:8px; align-items:center; margin: 8px 0 10px 0;">
  <input id="q_mesh" placeholder="Search mesh (name, id, num)…" style="flex:1; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;" />
  <select id="sort_mesh" style="padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;">
    <option value="last">Sort: last heard</option>
    <option value="hops">Sort: hops</option>
    <option value="name">Sort: name</option>
  </select>
</div>
<div style="max-height: 340px; overflow:auto; border:1px solid var(--border); border-radius:12px;">
  <table id="mesh_nodes">
    <thead><tr><th>Node</th><th>Name</th><th>HW</th><th>Hops</th><th>Last</th><th>DM</th></tr></thead>
    <tbody></tbody>
  </table>
</div>
<div id="mesh_msg" class="muted" style="margin-top:8px;"></div>
  </div>
</div><!-- /panel-mesh -->

<div id="mesh-node-card" style="display:none; position:fixed; bottom:24px; right:24px; z-index:1000; width:288px; background:var(--surface2); border:1px solid var(--border2); border-radius:14px; box-shadow:0 4px 24px rgba(0,0,0,0.5); padding:16px 16px 14px 16px;">
  <button id="mesh-node-card-close" style="position:absolute;top:10px;right:12px;background:none;border:none;font-size:16px;cursor:pointer;color:#aaa;line-height:1;">✕</button>
  <div id="mesh-node-card-body"></div>
</div>

<!-- ── ROOMS ─────────────────────────────────────── -->
<div class="main-panel" id="panel-mc-chat" style="display:none; margin-top:12px;">

  <!-- ── Contacts ──────────────────────────────────── -->
  <div class="card" style="margin-bottom:12px;">
    <div class="card-title" style="display:flex; align-items:center; gap:10px;">
      Contacts
      <span class="muted" style="font-size:11px; font-weight:normal;">known to your radio</span>
      <button class="btn" style="margin-left:auto; font-size:11px;" onclick="mcSendAdvert()">📡 Send Advert</button>
    </div>
    <div id="mc-contacts-list" style="margin-top:8px; max-height:260px; overflow-y:auto;">
      <span class="muted" style="font-size:12px;">Loading contacts…</span>
    </div>
  </div>

  <!-- ── Public Channel ──────────────────────────── -->
  <div class="card" style="margin-bottom:12px;">
    <div class="card-title" style="display:flex; align-items:center; gap:10px;">
      📡 Public Channel
      <span class="muted" style="font-size:11px; font-weight:normal;">broadcast to all nearby nodes</span>
      <button class="btn" style="margin-left:auto; font-size:11px;" onclick="mcOpenChannel()">Open →</button>
    </div>
    <div id="mc-channel-preview" style="margin-top:6px; font-size:12px; color:var(--muted-col);">
      Loading…
    </div>
  </div>

  <!-- ── Room Servers ─────────────────────────────── -->
  <div class="card" style="margin-bottom:12px;">
    <div class="card-title" style="display:flex; align-items:center; gap:10px;">
      Room Servers
      <span class="muted" style="font-size:11px; font-weight:normal;">adv_type=3 · auto-discovered</span>
    </div>
    <div id="mc-room-servers" style="margin-top:8px;">
      <span class="muted" style="font-size:12px;">No room servers discovered yet. Send an advert to announce yourself, then wait for responses.</span>
    </div>
  </div>

  <!-- ── Advert Feed ───────────────────────────────── -->
  <div class="card" style="margin-bottom:12px;">
    <div class="card-title">
      Network Discovery
      <span class="muted" style="font-size:11px; font-weight:normal; margin-left:8px;">recent adverts received from nearby nodes</span>
    </div>
    <div id="mc-advert-feed" style="margin-top:8px; max-height:260px; overflow-y:auto;">
      <span class="muted" style="font-size:12px;">No adverts received yet.</span>
    </div>
  </div>

  <!-- ── Direct Messages ──────────────────────────── -->
  <div class="card">
    <div class="card-title">
      Direct Messages
      <button class="btn" style="margin-left:auto; font-size:11px;" onclick="mcOpenNewDM()">+ New DM</button>
    </div>
    <div id="mc-dm-list" style="margin-top:8px;">
      <span class="muted" style="font-size:12px;">No DM conversations yet.</span>
    </div>
  </div>

  <!-- Room join modal -->
  <div id="mc-join-modal" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.6); z-index:2000; align-items:center; justify-content:center;">
    <div style="background:#1a1a2e; border:1px solid #333; border-radius:12px; padding:24px; min-width:320px; max-width:440px;">
      <h3 style="margin:0 0 12px; color:#e0e0e0;">Join Room Server</h3>
      <p id="mc-join-name" style="color:#aaa; font-size:13px; margin:0 0 12px;"></p>
      <label style="font-size:12px; color:var(--muted-col);">Password</label>
      <input id="mc-join-pw" value="" placeholder="leave blank for no password" style="display:block; width:100%; margin:4px 0 16px; padding:8px; background:#0d0d1a; border:1px solid #444; border-radius:6px; color:#e0e0e0; font-size:13px; box-sizing:border-box;" />
      <div id="mc-join-status" style="min-height:18px; font-size:12px; margin-bottom:10px;"></div>
      <div style="display:flex; gap:8px; justify-content:flex-end;">
        <button class="btn" onclick="mcJoinCancel()">Cancel</button>
        <button id="mc-join-confirm-btn" class="btn" style="background:#1a4a2a; color:#7fff7f;" onclick="mcJoinConfirm()">Connect →</button>
      </div>
    </div>
  </div>

</div><!-- /panel-mc-chat -->

<div class="main-panel" id="panel-rooms" style="display:none; margin-top:12px;">
  <div class="card">
<div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
  <h2 style="font-size:14px;margin:0;">Rooms</h2>
  <div style="display:flex; gap:6px; align-items:center;">
    <span style="font-size:9px; background:#0d1f2d; color:#06b6d4; border:1px solid #1e4a70; border-radius:4px; padding:1px 5px;">MT Meshtastic</span>
    <span style="font-size:9px; background:#1a1a3a; color:#818cf8; border:1px solid #2a2a5a; border-radius:4px; padding:1px 5px;">MC Meshcore</span>
  </div>
</div>
<div style="display:flex; gap:8px; align-items:center; margin: 8px 0 10px 0;">
  <input id="room_id" placeholder="room_id (e.g. ops)" style="flex:1; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;" />
  <input id="room_name" placeholder="name" style="flex:1; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;" />
  <button id="btnRoomCreate" class="btn">Create</button>
</div>
<div style="display:flex; gap:12px;">
  <div style="width:200px; flex-shrink:0;">
    <div class="muted" style="margin-bottom:6px;">Rooms</div>
    <div id="room_list" style="border:1px solid var(--border); border-radius:12px; max-height:460px; overflow:auto;"></div>
  </div>
  <div style="flex:1;">
    <div class="muted" style="margin-bottom:6px;">Chat</div>
    <div id="room_chat" style="border:1px solid var(--border); border-radius:12px; height:400px; overflow:auto; padding:10px; background:var(--surface);"></div>
    <div style="display:flex; gap:8px; margin-top:8px;">
      <input id="room_text" placeholder="Type a message…" style="flex:1; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;" />
      <button id="btnRoomSend" class="btn">Send</button>
    </div>
    <div id="room_msg" class="muted" style="margin-top:6px;"></div>
  </div>
</div>
  </div>
</div><!-- /panel-rooms -->

<!-- ── FLASH ─────────────────────────────────────── -->
<div class="main-panel" id="panel-flash" style="display:none; margin-top:12px;">
  <div class="card">
    <h2 style="margin:0 0 4px 0;">⚡ Flash Radio Firmware</h2>
    <div class="muted" style="margin-bottom:10px; font-size:12px;">Flash firmware directly from this control panel — no Chrome required. Flashing runs server-side on the Pi via esptool.</div>

    <!-- Radio Port Assignment -->
    <div class="card" style="margin-bottom:12px; background:var(--surface2); border:1px solid var(--border);">
      <h3 style="margin:0 0 8px 0; font-size:14px;">📌 Radio Port Assignment</h3>
      <div class="muted" style="font-size:12px; margin-bottom:10px;">
        Set the serial port for each radio agent. Use the stable <code>/dev/serial/by-id/…</code> paths — they don't change when you switch USB ports.
        Click <b>Scan</b>, then click a port path below to copy it into the correct field. <b>Save</b> applies immediately — agents switch to the new ports on their next reconnect (within ~5 seconds).
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:8px;">
        <div>
          <div class="muted" style="font-size:11px; margin-bottom:3px;">Meshtastic Port</div>
          <input id="rp_meshtastic" placeholder="/dev/serial/by-id/…" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px; width:100%; box-sizing:border-box;" />
        </div>
        <div>
          <div class="muted" style="font-size:11px; margin-bottom:3px;">Meshcore Port</div>
          <input id="rp_meshcore" placeholder="/dev/serial/by-id/…" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px; width:100%; box-sizing:border-box;" />
        </div>
      </div>
      <div style="margin-bottom:8px;">
        <div class="muted" style="font-size:11px; margin-bottom:3px;">Meshcore Device Type</div>
        <select id="rp_mc_type" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;">
          <option value="1">📡 Companion (CLI) — default</option>
          <option value="2">🔁 Repeater</option>
          <option value="3">🏠 Room Server</option>
        </select>
        <span class="muted" style="font-size:11px; margin-left:8px;">Required for Repeater/Room Server — firmware doesn't auto-report type.</span>
      </div>
      <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
        <button id="rp_scan_btn" class="btn" style="white-space:nowrap;">🔍 Scan Ports</button>
        <button id="rp_save_btn" class="btn" style="white-space:nowrap;">💾 Save</button>
        <span id="rp_status" class="muted" style="font-size:12px;"></span>
      </div>
      <div id="rp_port_list" style="margin-top:8px; font-size:12px; color:var(--muted-col);"></div>
    </div>

    <!-- Hosted instance notice (shown via JS when data-hosted="1") -->
    <div id="flash_hosted_notice" style="display:none; background:#1a1f2e; border:1px solid #4c1d95; border-radius:12px; padding:20px 24px; margin-bottom:4px;">
      <div style="font-size:22px; margin-bottom:8px;">🚧</div>
      <h3 style="margin:0 0 6px 0; font-size:15px; color:#c4b5fd;">Local Flashing — Coming Soon</h3>
      <p style="margin:0 0 12px 0; font-size:13px; color:#94a3b8; line-height:1.5;">
        Direct firmware flashing requires USB access to your radio hardware.
        Because your rcpCodex instance runs in the cloud, it can't reach your local USB ports —
        this feature will be available in a future release via the rcpAgent bridge.
      </p>
      <p style="margin:0 0 12px 0; font-size:12px; color:#64748b;">In the meantime, use one of these web-based flashers from your local machine:</p>
      <div style="display:flex; flex-wrap:wrap; gap:10px;">
        <a href="https://flasher.meshtastic.org" target="_blank"
           style="display:inline-flex; align-items:center; gap:6px; padding:8px 14px;
                  background:#1e3a5f; border:1px solid #2563eb; border-radius:8px;
                  color:#93c5fd; text-decoration:none; font-size:12px; font-weight:500;">
          📡 Meshtastic Web Flasher ↗
        </a>
        <a href="https://github.com/ripplebiz/MeshCore/releases" target="_blank"
           style="display:inline-flex; align-items:center; gap:6px; padding:8px 14px;
                  background:#1a2e1a; border:1px solid #16a34a; border-radius:8px;
                  color:#86efac; text-decoration:none; font-size:12px; font-weight:500;">
          🧩 Meshcore Releases ↗
        </a>
      </div>
      <p style="margin:14px 0 0 0; font-size:11px; color:#475569;">
        Both tools run entirely in your browser (Chrome / Edge) using WebSerial — no install needed.
        Plug your radio in, open the link, follow the on-screen steps.
      </p>
    </div>

    <!-- Local-only section (hidden for hosted instances) -->
    <div id="flash_local_only">

    <!-- DFU / bootloader guidance -->
    <div style="background:#0d1f2d; border:1px solid #1e4a70; border-radius:10px; padding:10px 14px; margin-bottom:14px; font-size:12px;">
      <b>Before flashing:</b> most ESP32 radios need to be put in bootloader mode first.
      Hold the <b>BOOT / PRG / USER</b> button on the radio, plug in USB while holding it, then release.
      T-Beam users: hold the power button during USB connection.
      Heltec V3: hold the USER button while pressing RST, or use the reset button sequence.
      The device will appear as a serial port once in bootloader mode — click <b>Scan</b> to detect it.
    </div>

    <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px;">
      <div>
        <div class="kv">
          <span class="muted">Serial Port</span>
          <div style="display:flex; gap:6px;">
            <select id="flash_port" style="flex:1; padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;"><option value="">— select port —</option></select>
            <button class="btn" id="flash_scan_ports" style="white-space:nowrap;">Scan</button>
          </div>

          <span class="muted">Firmware</span>
          <div style="display:flex; gap:6px;" id="flash_target_btns">
            <button class="mesh-fab-tab active" data-ftarget="meshtastic" style="white-space:nowrap;">📡 Meshtastic</button>
            <button class="mesh-fab-tab" data-ftarget="meshcore" style="white-space:nowrap;">🧩 Meshcore</button>
          </div>
          <div id="flash_mc_type_row" style="display:none; flex-wrap:wrap; gap:6px; margin-top:4px;">
            <button class="mesh-fab-tab active" data-mctype="companion_radio_usb" style="white-space:nowrap;">📡 Companion USB</button>
            <button class="mesh-fab-tab" data-mctype="companion_radio_ble" style="white-space:nowrap;">🔵 Companion BT</button>
            <button class="mesh-fab-tab" data-mctype="repeater" style="white-space:nowrap;">🔁 Repeater</button>
            <button class="mesh-fab-tab" data-mctype="room_server" style="white-space:nowrap;">🏠 Room Server</button>
          </div>

          <span class="muted">Release</span>
          <select id="flash_release" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px; width:100%;"><option value="">— loading —</option></select>
          <div id="flash_stability_note" style="display:none; font-size:11px; padding:6px 10px; border-radius:8px; margin-top:2px;"></div>

          <span class="muted">Your Device</span>
          <div id="flash_board_search_wrap" style="display:none; margin-bottom:4px;">
            <input id="flash_board_search" placeholder="Search (e.g. heltec v3, tbeam, t-echo)…" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px; width:100%; box-sizing:border-box;" />
            <div id="flash_board_count" class="muted" style="font-size:11px; margin-top:3px;"></div>
          </div>
          <select id="flash_asset" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px; width:100%;"><option value="">— select release first —</option></select>
          <div id="flash_asset_note" class="muted" style="font-size:11px; margin-top:2px; display:none;"></div>

          <span class="muted">Or upload .bin</span>
          <input type="file" id="flash_file" accept=".bin" style="font-size:12px; width:100%;" />
        </div>

        <!-- Advanced settings (collapsed by default) -->
        <details style="margin-top:10px; font-size:12px;">
          <summary style="cursor:pointer; color:var(--muted-col); padding:4px 0; user-select:none;">Advanced settings</summary>
          <div class="kv" style="margin-top:8px;">
            <span class="muted">Flash address</span>
            <div>
              <input id="flash_addr" value="0x10000" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px; width:100%;" />
              <div class="muted" style="font-size:11px; margin-top:3px;">Auto-set when you pick a device. App-only: 0x10000 · Meshcore full flash: 0x0</div>
            </div>
            <span class="muted">Baud rate</span>
            <select id="flash_baud" style="padding:6px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;">
              <option value="460800" selected>460800 (recommended)</option>
              <option value="921600">921600 (fast)</option>
              <option value="115200">115200 (safe fallback)</option>
            </select>
          </div>
        </details>

        <div id="flash_full_erase_wrap" style="margin-top:10px; display:flex; align-items:center; gap:8px;">
          <input type="checkbox" id="flash_full_erase" />
          <label for="flash_full_erase" style="font-size:12px; color:var(--muted-col); cursor:pointer;">Full erase before flash <span class="muted" style="font-size:11px;">(fixes stuck/non-booting after upgrade)</span></label>
        </div>
        <div id="flash_mc_erase_note" style="display:none; font-size:12px; color:var(--muted-col); margin-top:10px; padding:8px 10px; background:#1a1500; border:1px solid #5a4500; border-radius:8px;">
          For first-time Meshcore install, pick the <b>[full flash]</b> variant from the board list above — it writes the complete merged binary at 0x0. No separate erase step needed.
        </div>
        <button id="flash_start_btn" style="width:100%; margin-top:12px; padding:10px; background:#1a1a2e; color:white; border:none; border-radius:10px; font-size:13px; cursor:pointer; font-weight:500;">⚡ Flash Now</button>
        <div id="flash_status" class="muted" style="margin-top:8px; font-size:12px;"></div>
      </div>
      <div>
        <div class="muted" style="margin-bottom:6px; font-size:12px;">esptool output</div>
        <pre id="flash_output" style="height:400px; overflow-y:auto; font-size:11px; background:#1a1a2e; color:#e8e8e8; border:1px solid #333; border-radius:10px; padding:10px; margin:0; white-space:pre-wrap; word-break:break-all;"></pre>
      </div>
    </div>
  </div>
    </div><!-- /flash_local_only -->
  </div>
</div><!-- /panel-flash -->

<!-- ── RADIO SETTINGS ────────────────────────────────── -->
<div class="main-panel" id="panel-radio" style="display:none; margin-top:12px;">
  <div class="card">
    <!-- Fabric selector -->
    <div style="display:flex; gap:8px; margin-bottom:16px; flex-wrap:wrap;">
      <button class="radio-fab-btn active" data-rfab="meshtastic" style="padding:5px 14px; font-size:12px; border-radius:6px; border:1px solid var(--border2); cursor:pointer; background:#1a1a2e; color:white;">📡 Meshtastic</button>
      <button class="radio-fab-btn" data-rfab="meshcore" style="padding:5px 14px; font-size:12px; border-radius:6px; border:1px solid var(--border2); cursor:pointer; background:var(--surface2); color:var(--text);">◈ Meshcore</button>
    </div>

    <!-- ===== MESHTASTIC PANEL ===== -->
    <div id="rc-fab-meshtastic">
      <div style="display:flex; align-items:flex-start; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
        <div>
          <h2 style="margin:0 0 3px 0;">⚙ Radio Settings — Meshtastic</h2>
          <div class="muted" style="font-size:11px;" id="rc_status_line">Connect the Meshtastic agent to load settings.</div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn" id="rc_refresh_btn" style="font-size:12px;">🔄 Refresh</button>
          <button class="btn" id="rc_save_btn" style="font-size:12px; background:#1a1a2e; color:white; border-color:#1a1a2e;">💾 Save Changes</button>
        </div>
      </div>
      <!-- Meshtastic Sub-tabs -->
      <div style="display:flex; gap:6px; margin-bottom:16px; flex-wrap:wrap;">
        <button class="radio-sub-tab active" data-rtab="lora">📡 LoRa</button>
        <button class="radio-sub-tab" data-rtab="device">🖥 Device</button>
        <button class="radio-sub-tab" data-rtab="channels">📻 Channels</button>
      </div>

    <!-- LoRa sub-panel -->
    <div id="rc-sub-lora">
      <div class="rc-section">
        <div class="rc-section-title">Mesh Settings</div>

        <div class="rc-row">
          <label>Region</label>
          <select id="rc_region" class="rc-select">
            <option value="UNSET">Unset</option>
            <option value="US">US</option>
            <option value="EU_433">EU 433 MHz</option>
            <option value="EU_868">EU 868 MHz</option>
            <option value="CN">China</option>
            <option value="JP">Japan</option>
            <option value="ANZ">Australia / NZ</option>
            <option value="ANZ_433">Australia / NZ 433</option>
            <option value="KR">Korea</option>
            <option value="TW">Taiwan</option>
            <option value="RU">Russia</option>
            <option value="IN">India</option>
            <option value="NZ_865">NZ 865</option>
            <option value="TH">Thailand</option>
            <option value="UA_433">Ukraine 433</option>
            <option value="UA_868">Ukraine 868</option>
            <option value="MY_433">Malaysia 433</option>
            <option value="MY_919">Malaysia 919</option>
            <option value="SG_923">Singapore 923</option>
            <option value="LORA_24">2.4 GHz</option>
          </select>
          <span class="rc-hint">Regional frequency band and power limits</span>
        </div>

        <div class="rc-row">
          <label>Hop Limit</label>
          <select id="rc_max_hops" class="rc-select">
            <option value="1">1</option><option value="2">2</option>
            <option value="3">3 (default)</option><option value="4">4</option>
            <option value="5">5</option><option value="6">6</option>
            <option value="7">7 (max)</option>
          </select>
          <span class="rc-hint">Maximum number of rebroadcast hops</span>
        </div>

        <div class="rc-row">
          <label>Use Modem Preset</label>
          <label class="toggle"><input type="checkbox" id="rc_use_preset"><span class="slider"></span></label>
          <span class="rc-hint">Use a pre-defined modem configuration</span>
        </div>

        <div class="rc-row" id="rc_preset_row">
          <label>Modem Preset</label>
          <select id="rc_modem_preset" class="rc-select">
            <option value="SHORT_TURBO">Short Turbo (fastest, <2km)</option>
            <option value="SHORT_FAST">Short Fast</option>
            <option value="SHORT_SLOW">Short Slow</option>
            <option value="MEDIUM_FAST">Medium Fast</option>
            <option value="MEDIUM_SLOW">Medium Slow</option>
            <option value="LONG_FAST">Long Fast (default)</option>
            <option value="LONG_MODERATE">Long Moderate</option>
            <option value="LONG_SLOW">Long Slow</option>
            <option value="VERY_LONG_SLOW">Very Long Slow (max range)</option>
          </select>
          <span class="rc-hint">Pre-defined bandwidth / spread-factor / coding-rate</span>
        </div>

        <div class="rc-row" id="rc_manual_row" style="display:none;">
          <label>TX Power (dBm)</label>
          <input type="number" id="rc_tx_power" class="rc-select rc-input-sm" min="0" max="30" placeholder="0">
          <span class="rc-hint">0 = use regional max</span>
        </div>
      </div>

      <div class="rc-section">
        <div class="rc-section-title">MQTT &amp; Transmit</div>

        <div class="rc-row">
          <label>TX Enabled</label>
          <label class="toggle"><input type="checkbox" id="rc_transmit_enabled" checked><span class="slider"></span></label>
          <span class="rc-hint">Allow LoRa transmissions from this node</span>
        </div>

        <div class="rc-row">
          <label>Ignore MQTT</label>
          <label class="toggle"><input type="checkbox" id="rc_ignore_mqtt"><span class="slider"></span></label>
          <span class="rc-hint">Don't forward MQTT messages over the mesh</span>
        </div>

        <div class="rc-row">
          <label>OK to MQTT</label>
          <label class="toggle"><input type="checkbox" id="rc_ok_to_mqtt"><span class="slider"></span></label>
          <span class="rc-hint">Allow uploading packets to public MQTT gateway</span>
        </div>
      </div>
    </div><!-- /rc-sub-lora -->

    <!-- Device sub-panel -->
    <div id="rc-sub-device" style="display:none;">
      <div class="rc-section">
        <div class="rc-section-title">Node Identity</div>

        <div class="rc-row">
          <label>Long Name</label>
          <input type="text" id="rc_long_name" class="rc-select" maxlength="39" placeholder="My Node Name" style="flex:1; min-width:140px;">
          <span class="rc-hint">Full name — use call sign if licensed</span>
        </div>

        <div class="rc-row">
          <label>Short Name</label>
          <input type="text" id="rc_short_name" class="rc-select rc-input-sm" maxlength="4" placeholder="NODE">
          <span class="rc-hint">4-character abbreviation shown on map</span>
        </div>

        <div class="rc-row">
          <label>Ham Licensed</label>
          <label class="toggle"><input type="checkbox" id="rc_is_licensed"><span class="slider"></span></label>
          <span class="rc-hint">Enables higher TX power where permitted</span>
        </div>
      </div>

      <div class="rc-section">
        <div class="rc-section-title">Node Role</div>

        <div class="rc-row">
          <label>Role</label>
          <select id="rc_role" class="rc-select">
            <option value="CLIENT">Client (default)</option>
            <option value="CLIENT_MUTE">Client Mute (no rebroadcast)</option>
            <option value="CLIENT_HIDDEN">Client Hidden</option>
            <option value="ROUTER">Router</option>
            <option value="ROUTER_LATE">Router Late</option>
            <option value="REPEATER">Repeater</option>
            <option value="TRACKER">Tracker</option>
            <option value="SENSOR">Sensor</option>
            <option value="TAK">TAK</option>
            <option value="TAK_TRACKER">TAK Tracker</option>
          </select>
          <span class="rc-hint">Determines rebroadcast behaviour</span>
        </div>

        <div class="rc-row">
          <label>Rebroadcast</label>
          <select id="rc_rebroadcast_mode" class="rc-select">
            <option value="ALL">All (default)</option>
            <option value="ALL_SKIP_DECODING">All — skip decoding</option>
            <option value="LOCAL_ONLY">Local only</option>
            <option value="KNOWN_ONLY">Known nodes only</option>
            <option value="NONE">None</option>
            <option value="CORE_PORTNUMS_ONLY">Core ports only</option>
          </select>
          <span class="rc-hint">Which messages this node forwards</span>
        </div>
      </div>
    </div><!-- /rc-sub-device -->

    <!-- Channels sub-panel -->
    <div id="rc-sub-channels" style="display:none;">
      <div class="muted" style="font-size:11px; margin-bottom:12px;">
        PSK (encryption key) is display-only — use the Meshtastic app to change keys.
        You can rename channels, change roles, and toggle MQTT uplink/downlink here.
      </div>
      <div id="rc_channels_list"></div>
    </div><!-- /rc-sub-channels -->

    </div><!-- /rc-fab-meshtastic -->

    <!-- ===== MESHCORE PANEL ===== -->
    <div id="rc-fab-meshcore" style="display:none;">
      <div style="display:flex; align-items:flex-start; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
        <div>
          <h2 style="margin:0 0 3px 0;">⚙ Radio Settings — Meshcore</h2>
          <div class="muted" style="font-size:11px;" id="mc_status_line">Connect the Meshcore agent to load settings.</div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn" id="mc_refresh_btn" style="font-size:12px;">🔄 Refresh</button>
          <button class="btn" id="mc_save_btn" style="font-size:12px; background:#1a1a2e; color:white; border-color:#1a1a2e;">💾 Save Changes</button>
        </div>
      </div>
      <!-- Device type banners — shown based on adv_type -->
      <div id="mc-banner-repeater" style="display:none; background:#1a2a1a; border:1px solid #2a5a2a; border-radius:8px; padding:10px 14px; margin-bottom:14px; display:none;">
        <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
          <span style="font-size:20px;">🔁</span>
          <div>
            <div style="font-weight:600; color:#7fff7f; font-size:13px;">Repeater Mode</div>
            <div class="muted" style="font-size:11px;">Forwards mesh traffic — no DMs or contact directory.</div>
          </div>
          <div style="margin-left:auto; text-align:right; font-size:11px; display:flex; gap:16px;">
            <span class="muted">Airtime factor: <strong id="mc_rep_airtime" style="color:#e0e0e0;">—</strong></span>
            <span class="muted">RX delay: <strong id="mc_rep_rxdelay" style="color:#e0e0e0;">—</strong> ms</span>
          </div>
        </div>
      </div>
      <div id="mc-banner-room" style="display:none; background:#1a1a2a; border:1px solid #2a2a5a; border-radius:8px; padding:10px 14px; margin-bottom:14px;">
        <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
          <span style="font-size:20px;">🏠</span>
          <div>
            <div style="font-weight:600; color:#818cf8; font-size:13px;">Room Server Mode</div>
            <div class="muted" style="font-size:11px;">Message gateway — clients connect via login. Manage rooms and passwords below.</div>
          </div>
          <div id="mc-room-client-count" style="margin-left:auto; font-size:11px; color:#818cf8;">— clients</div>
        </div>
      </div>

      <!-- Meshcore Sub-tabs -->
      <div id="mc-subtab-nav" style="display:flex; gap:6px; margin-bottom:16px; flex-wrap:wrap;">
        <button class="mc-sub-tab active" data-mctab="identity">👤 Identity</button>
        <button class="mc-sub-tab" data-mctab="radio">📡 Radio</button>
        <button class="mc-sub-tab" data-mctab="routing">🔀 Routing</button>
        <button class="mc-sub-tab" data-mctab="device">🖥 Device</button>
        <!-- Room Server only tabs -->
        <button class="mc-sub-tab mc-room-tab" data-mctab="room-settings" style="display:none; background:#1a1a3a; color:#818cf8; border-color:#2a2a5a;">🔑 Room Settings</button>
        <button class="mc-sub-tab mc-room-tab" data-mctab="room-clients"   style="display:none; background:#1a1a3a; color:#818cf8; border-color:#2a2a5a;">👥 Clients</button>
        <button class="mc-sub-tab mc-room-tab" data-mctab="room-messages"  style="display:none; background:#1a1a3a; color:#818cf8; border-color:#2a2a5a;">💬 Messages</button>
      </div>

      <!-- Identity sub-panel -->
      <div id="mc-sub-identity">
        <div class="rc-section">
          <div class="rc-section-title">Node Identity</div>
          <div class="rc-row">
            <label>Node Name</label>
            <input type="text" id="mc_name" maxlength="24" class="rc-input" placeholder="e.g. MyNode" style="max-width:220px;">
          </div>
          <div class="rc-row">
            <label>Public Key</label>
            <span id="mc_pubkey" class="muted" style="font-size:11px; word-break:break-all; max-width:340px;">—</span>
          </div>
          <div class="rc-row">
            <label>Node Type</label>
            <span id="mc_adv_type" class="muted" style="font-size:12px; font-weight:600;">—</span>
          </div>
        </div>
        <div class="rc-section">
          <div class="rc-section-title">Position</div>
          <div id="mc-pos-map" style="height:220px; border-radius:8px; border:1px solid var(--border); margin-bottom:10px; z-index:1;"></div>
          <div style="display:flex; gap:12px; flex-wrap:wrap; margin-bottom:4px;">
            <div style="display:flex; align-items:center; gap:8px; flex:1; min-width:140px;">
              <label style="min-width:60px; font-size:12px; color:var(--muted-col);">Latitude</label>
              <input type="number" id="mc_lat" step="0.000001" class="rc-input" placeholder="40.549217" style="flex:1; max-width:140px;">
            </div>
            <div style="display:flex; align-items:center; gap:8px; flex:1; min-width:140px;">
              <label style="min-width:68px; font-size:12px; color:var(--muted-col);">Longitude</label>
              <input type="number" id="mc_lon" step="0.000001" class="rc-input" placeholder="-79.980021" style="flex:1; max-width:140px;">
            </div>
          </div>
          <p class="muted" style="font-size:10px; margin:2px 0 0;">Click the map to place a pin, drag to adjust, or enter coordinates manually.</p>
          <div class="rc-row" style="margin-top:10px;">
            <label>Advertise Position</label>
            <label class="toggle"><input type="checkbox" id="mc_adv_loc"><span class="slider"></span></label>
          </div>
        </div>
      </div><!-- /mc-sub-identity -->

      <!-- Radio sub-panel -->
      <div id="mc-sub-radio" style="display:none;">
        <div class="rc-section">
          <div class="rc-section-title">RF Parameters</div>
          <div class="rc-row">
            <label>Frequency (MHz)</label>
            <input type="number" id="mc_freq" step="0.001" min="400" max="1000" class="rc-input" placeholder="e.g. 910.525" style="max-width:160px;">
          </div>
          <div class="rc-row">
            <label>Bandwidth (kHz)</label>
            <select id="mc_bw" class="rc-select">
              <option value="7.8">7.8</option>
              <option value="10.4">10.4</option>
              <option value="15.6">15.6</option>
              <option value="20.8">20.8</option>
              <option value="31.25">31.25</option>
              <option value="41.7">41.7</option>
              <option value="62.5">62.5</option>
              <option value="125">125</option>
              <option value="250">250</option>
              <option value="500">500</option>
            </select>
          </div>
          <div class="rc-row">
            <label>Spreading Factor</label>
            <select id="mc_sf" class="rc-select">
              <option value="5">5</option><option value="6">6</option><option value="7">7</option>
              <option value="8">8</option><option value="9">9</option><option value="10">10</option>
              <option value="11">11</option><option value="12">12</option>
            </select>
          </div>
          <div class="rc-row">
            <label>Coding Rate</label>
            <select id="mc_cr" class="rc-select">
              <option value="5">5</option><option value="6">6</option>
              <option value="7">7</option><option value="8">8</option>
            </select>
          </div>
          <div class="rc-row">
            <label>TX Power (dBm)</label>
            <input type="number" id="mc_tx_power" min="1" max="22" class="rc-input" style="max-width:80px;">
            <span id="mc_max_tx_power" class="muted" style="font-size:11px; margin-left:6px;"></span>
          </div>
          <div class="rc-row">
            <label>Enable Repeat Mode</label>
            <label class="toggle"><input type="checkbox" id="mc_repeat"><span class="slider"></span></label>
          </div>
        </div>
      </div><!-- /mc-sub-radio -->

      <!-- Routing sub-panel -->
      <div id="mc-sub-routing" style="display:none;">
        <div class="rc-section">
          <div class="rc-section-title">Flood / Routing</div>
          <div class="rc-row">
            <label>Loop Detection</label>
            <select id="mc_loop_detect" class="rc-select">
              <option value="off">Off</option>
              <option value="minimal">Minimal</option>
              <option value="moderate">Moderate</option>
              <option value="strict">Strict</option>
            </select>
          </div>
          <div class="rc-row">
            <label>Flood TX Delay</label>
            <input type="number" id="mc_txdelay" step="0.1" min="0" max="2" class="rc-input" placeholder="0.0" style="max-width:90px;">
            <span class="muted" style="font-size:11px; margin-left:6px;">0–2 factor</span>
          </div>
          <div class="rc-row">
            <label>Direct TX Delay</label>
            <input type="number" id="mc_direct_txdelay" step="0.1" min="0" max="2" class="rc-input" placeholder="0.0" style="max-width:90px;">
            <span class="muted" style="font-size:11px; margin-left:6px;">0–2 factor</span>
          </div>
          <div class="rc-row">
            <label>Duty Cycle (%)</label>
            <input type="number" id="mc_dutycycle" min="1" max="100" class="rc-input" placeholder="100" style="max-width:90px;">
          </div>
          <div class="rc-row">
            <label>Flood Max Hops</label>
            <input type="number" id="mc_flood_max" min="0" max="64" class="rc-input" placeholder="0" style="max-width:90px;">
            <span class="muted" style="font-size:11px; margin-left:6px;">0 = unlimited</span>
          </div>
        </div>
        <div class="rc-section">
          <div class="rc-section-title">Advertisement Intervals</div>
          <div class="rc-row">
            <label>Advert Interval</label>
            <input type="number" id="mc_advert_interval" min="60" max="240" class="rc-input" style="max-width:90px;">
            <span class="muted" style="font-size:11px; margin-left:6px;">minutes (60–240)</span>
          </div>
          <div class="rc-row">
            <label>Flood Advert Interval</label>
            <input type="number" id="mc_flood_advert_interval" min="3" max="168" class="rc-input" style="max-width:90px;">
            <span class="muted" style="font-size:11px; margin-left:6px;">hours (3–168)</span>
          </div>
        </div>
        <div class="rc-section">
          <div class="rc-section-title">Path / ACK</div>
          <div class="rc-row">
            <label>Path Hash Mode</label>
            <select id="mc_path_hash_mode" class="rc-select">
              <option value="0">0 — 1 byte</option>
              <option value="1">1 — 2 bytes</option>
              <option value="2">2 — 3 bytes</option>
            </select>
          </div>
          <div class="rc-row">
            <label>Multi-Acks</label>
            <label class="toggle"><input type="checkbox" id="mc_multi_acks"><span class="slider"></span></label>
          </div>
        </div>
      </div><!-- /mc-sub-routing -->

      <!-- Device sub-panel -->
      <div id="mc-sub-device" style="display:none;">
        <div class="rc-section">
          <div class="rc-section-title">Behaviour</div>
          <div class="rc-row">
            <label>Manual Add Contacts</label>
            <label class="toggle"><input type="checkbox" id="mc_manual_add"><span class="slider"></span></label>
          </div>
          <div class="rc-row">
            <label>Power Saving</label>
            <label class="toggle"><input type="checkbox" id="mc_powersaving"><span class="slider"></span></label>
          </div>
        </div>
        <div class="rc-section">
          <div class="rc-section-title">Telemetry Modes</div>
          <div class="rc-row">
            <label>Base Telemetry</label>
            <select id="mc_tel_base" class="rc-select">
              <option value="0">0 — Off</option>
              <option value="1">1 — Minimal</option>
              <option value="2">2 — Standard</option>
              <option value="3">3 — Full</option>
            </select>
          </div>
          <div class="rc-row">
            <label>Location Telemetry</label>
            <select id="mc_tel_loc" class="rc-select">
              <option value="0">0 — Off</option>
              <option value="1">1 — Minimal</option>
              <option value="2">2 — Standard</option>
              <option value="3">3 — Full</option>
            </select>
          </div>
          <div class="rc-row">
            <label>Environment Telemetry</label>
            <select id="mc_tel_env" class="rc-select">
              <option value="0">0 — Off</option>
              <option value="1">1 — Minimal</option>
              <option value="2">2 — Standard</option>
              <option value="3">3 — Full</option>
            </select>
          </div>
        </div>
        <!-- Room Server only — hidden by default, shown when adv_type=3 -->
        <div class="rc-section mc-room-only" style="display:none;">
          <div class="rc-section-title">Room Server</div>
          <div class="rc-row">
            <label>Read-Only Mode</label>
            <label class="toggle"><input type="checkbox" id="mc_allow_read_only"><span class="slider"></span></label>
            <span class="muted" style="font-size:11px; margin-left:6px;">Guests can read but not write</span>
          </div>
        </div>
        <!-- Bridge capable only — hidden by default, shown when bridge_type is set -->
        <div class="rc-section mc-bridge-only" style="display:none;">
          <div class="rc-section-title">Bridge</div>
          <div class="rc-row">
            <label>Bridge Enabled</label>
            <label class="toggle"><input type="checkbox" id="mc_bridge_enabled"><span class="slider"></span></label>
          </div>
        </div>
      </div><!-- /mc-sub-device -->

      <!-- Room Settings sub-panel (adv_type=3 only) -->
      <div id="mc-sub-room-settings" style="display:none;">
        <div class="rc-section">
          <div class="rc-section-title">Room Passwords</div>
          <div class="rc-row">
            <label>Guest Password</label>
            <input type="text" id="mc_room_password" class="rc-input" placeholder="leave blank for no password" />
            <span class="muted" style="font-size:11px; margin-left:6px;">Default: empty (no password)</span>
          </div>
          <div class="rc-row">
            <label>Admin Password</label>
            <input type="text" id="mc_admin_password" class="rc-input" placeholder="e.g. password" />
            <span class="muted" style="font-size:11px; margin-left:6px;">Full control access</span>
          </div>
        </div>
        <div class="rc-section">
          <div class="rc-section-title">Access Control</div>
          <div class="rc-row">
            <label>Allow Read-Only</label>
            <label class="toggle"><input type="checkbox" id="mc_allow_read_only2"><span class="slider"></span></label>
            <span class="muted" style="font-size:11px; margin-left:6px;">Guests can read without logging in</span>
          </div>
        </div>
      </div><!-- /mc-sub-room-settings -->

      <!-- Clients sub-panel (adv_type=3 only) -->
      <div id="mc-sub-room-clients" style="display:none;">
        <div class="card" style="margin-top:0;">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
            <div class="card-title" style="margin:0;">Connected Clients</div>
            <button class="btn" style="font-size:11px;" onclick="refreshMcRoomClients()">🔄 Refresh</button>
          </div>
          <div id="mc-clients-list">
            <span class="muted" style="font-size:12px;">Loading…</span>
          </div>
        </div>
      </div><!-- /mc-sub-room-clients -->

      <!-- Messages sub-panel (adv_type=3 only) -->
      <div id="mc-sub-room-messages" style="display:none;">
        <div class="card" style="margin-top:0;">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
            <div class="card-title" style="margin:0;">Recent Routed Messages</div>
            <button class="btn" style="font-size:11px;" onclick="refreshMcRoomMessages()">🔄 Refresh</button>
          </div>
          <div id="mc-messages-feed" style="max-height:400px; overflow-y:auto;">
            <span class="muted" style="font-size:12px;">Loading…</span>
          </div>
        </div>
      </div><!-- /mc-sub-room-messages -->

    </div><!-- /rc-fab-meshcore -->

  </div><!-- /card -->
</div><!-- /panel-radio -->

<!-- ── GLOBAL MAP ──────────────────────────────── -->
<div class="main-panel" id="panel-global-map" style="display:none; margin-top:12px;">
  <div class="card">
    <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
      <div>
        <h2 style="margin:0 0 3px 0;">🌍 Global Mesh Map</h2>
        <div class="muted" id="gmap_status" style="font-size:11px;">Node sightings from all federation instances.</div>
      </div>
      <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
        <select id="gmap_hours" style="padding:5px 8px; border-radius:6px; border:1px solid #333; background:#0d0d1a; color:#e0e0e0; font-size:12px;">
          <option value="1">Last 1h</option>
          <option value="6">Last 6h</option>
          <option value="24" selected>Last 24h</option>
          <option value="72">Last 3d</option>
          <option value="168">Last 7d</option>
        </select>
        <select id="gmap_fabric" style="padding:5px 8px; border-radius:6px; border:1px solid #333; background:#0d0d1a; color:#e0e0e0; font-size:12px;">
          <option value="">All fabrics</option>
          <option value="meshtastic">Meshtastic</option>
          <option value="meshcore">Meshcore</option>
          <option value="lxmf">LXMF</option>
        </select>
        <button class="btn" onclick="refreshGlobalMap()" style="font-size:12px;">🔄 Refresh</button>
      </div>
    </div>
    <div id="global-map-container" style="height:520px; border-radius:8px; overflow:hidden; background:#0a0a14; position:relative;">
      <div id="global-map" style="height:100%; width:100%;"></div>
      <div id="gmap_overlay" style="position:absolute; inset:0; display:flex; align-items:center; justify-content:center; background:rgba(10,10,20,0.8); color:var(--muted-col); font-size:13px; pointer-events:none;">
        Loading global map…
      </div>
    </div>
    <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-top:10px;">
      <div id="gmap_legend" style="display:flex; gap:16px; flex-wrap:wrap; font-size:11px; color:var(--muted-col);">
        <span><span style="color:#60a5fa;">●</span> Meshtastic</span>
        <span><span style="color:#7fff7f;">●</span> Meshcore</span>
        <span><span style="color:#c084fc;">●</span> LXMF/Reticulum</span>
        <span><span style="color:#f59e0b;">●</span> Other</span>
      </div>
      <div style="display:flex; gap:12px; flex-wrap:wrap; font-size:11px; color:var(--muted-col); align-items:center;">
        <span style="font-weight:600;">Ring = Trust:</span>
        <span style="color:#7fff7f;">● TRUSTED</span>
        <span style="color:#f59e0b;">● NEUTRAL</span>
        <span style="color:#ef4444;">● FLAGGED</span>
        <span style="color:var(--muted-col);">● UNKNOWN</span>
      </div>
    </div>
  </div>

  <!-- Non-GPS node directory -->
  <div id="gmap-no-gps-section" style="display:none; margin-top:12px;">
    <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
      <span class="muted" style="font-size:12px;" id="gmap-no-gps-count"></span>
    </div>
    <details>
      <summary style="cursor:pointer; font-size:12px; color:var(--muted-col); user-select:none;">Show nodes without GPS coordinates</summary>
      <div id="gmap-no-gps-list" style="margin-top:8px; max-height:200px; overflow-y:auto;"></div>
    </details>
  </div>

  <!-- Trust action modal -->
  <div id="gmap-trust-modal" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.7); z-index:3000; align-items:center; justify-content:center;">
    <div style="background:#1a1a2e; border:1px solid #333; border-radius:12px; padding:24px; min-width:320px; max-width:440px;">
      <h3 id="gmap-trust-title" style="margin:0 0 6px; font-size:16px;"></h3>
      <div class="muted" style="font-size:11px; margin-bottom:14px;">Node: <code id="gmap-trust-node"></code></div>
      <label style="font-size:12px; color:var(--muted-col);">Confidence: <strong id="gmap-trust-conf-display">75</strong></label>
      <input type="range" id="gmap-trust-confidence" min="10" max="100" value="75"
             style="display:block; width:100%; margin:4px 0 14px;"
             oninput="document.getElementById('gmap-trust-conf-display').textContent=this.value">
      <label style="font-size:12px; color:var(--muted-col);">Note (optional, max 80 chars)</label>
      <input type="text" id="gmap-trust-note" maxlength="80"
             placeholder="Reason for this assertion…"
             style="display:block; width:100%; margin:4px 0 16px; padding:8px; background:#0d0d1a; border:1px solid #444; border-radius:6px; color:#e0e0e0; font-size:13px; box-sizing:border-box;">
      <div class="muted" style="font-size:10px; margin-bottom:14px;">Scope: Regional (pushed to relay). Expires in 30 days. Rate limited: max 1 per node per 24h, max 10 total per 24h.</div>
      <div style="display:flex; gap:8px; justify-content:flex-end;">
        <button class="btn" onclick="gmapTrustCancel()">Cancel</button>
        <button id="gmap-trust-confirm-btn" class="btn" style="background:#1a3a1a; color:#7fff7f;" onclick="gmapTrustConfirm()">Issue →</button>
      </div>
    </div>
  </div>
</div><!-- /panel-global-map -->

<script>
const API = location.origin;

// Show hosted notice + hide local-only flash form when running as a hosted instance
(function() {
  const fp = document.getElementById('panel-flash');
  if (fp && fp.dataset.hosted) {
    document.getElementById('flash_hosted_notice').style.display = 'block';
    document.getElementById('flash_local_only').style.display   = 'none';
  }
})();

let SUBJECTS = [];
let EDGES = [];
let OBS_STATS = {}; // { idHex: {deg,last_ts} }
let MESH_TARGET = null; // currently selected target node in mini-map
let MESH_PATH = [];     // highlighted path array of hex ids
let SELECTED_NODE = null;   // hex id currently open in drawer
let AUTO_TICK = null;
let IN_OPENNODE = false;       // prevents re-entrant openNode loops
let PAUSE_AUTO_UNTIL = 0;      // timestamp ms
let ROOMS = [];
let ROOM_SELECTED = null;
let MESH_NODES = [];
let MESH_FABRIC = "meshtastic";
let MESH_HIDE_STALE = true;
let MESH_MAX_AGE_SEC = 60 * 30; // default 30m
let MESH_NOW = Math.floor(Date.now()/1000);
let GPS_MAP = null;
let GPS_LAYER = null;
let GPS_FIRST_FIT = true;
let SUBJECTS_PAGE = 1;
let MESH_VIEW_MODE = "directory"; // "directory" | "heard"
let NODE_TRUST_MAP = {};  // idHex -> "TRUSTED"|"UNKNOWN"|"FLAGGED"
let OPERATOR_KID = null;  // this panel's operator key id (hex)

const SUBJECTS_PAGE_SIZE = 15;

function short(hex) {
  if (!hex) return "";
  return hex.slice(0, 8) + "…" + hex.slice(-6);
}

function meshNameForSub(subHex) {
  const n = (MESH_NODES || []).find(m => m.rcp_node_id === subHex);
  return n ? (n.long_name || n.short_name || null) : null;
}

function displayLabel(it) {
  return it.label || it.mesh_name || meshNameForSub(it.sub || it.node_id) || short(it.sub || it.node_id);
}

function normalizeNodeRef(s) {
  let v = (s || "").trim().toLowerCase();

  // Meshtastic short form like !2e6714ce
  if (v.startsWith("!")) {
    v = v.slice(1);
  }

  return v;
}

function normHex(s) {
  return (s || "").trim().toLowerCase();
}

function pauseAuto(ms = 8000) {
  PAUSE_AUTO_UNTIL = Date.now() + ms;
}

function setText(id, value) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = (value === null || value === undefined || value === "") ? "—" : String(value);
}

function fmtPct(v) {
  const n = Number(v);
  if (!Number.isFinite(n) || n <= 0) return "—";
  return `${n}%`;
}

function fmtDbPair(rssi, snr) {
  const rr = Number(rssi);
  const ss = Number(snr);
  const parts = [];
  if (Number.isFinite(rr) && rr < 0) parts.push(`RSSI ${rr}`);
  if (Number.isFinite(ss) && Math.abs(ss) > 0.01) parts.push(`SNR ${ss}`);
  return parts.length ? parts.join(" • ") : "Unavailable";
}

function tsToLocal(sec) {
  const d = new Date(sec * 1000);
  return d.toLocaleString();
}
function secondsLeft(exp, nowSec) {
  return Math.max(0, exp - nowSec);
}
function expiryBadge(exp, nowSec) {
  const left = exp - nowSec;
  if (left <= 0) return '<span class="pill UNKNOWN">expired</span>';
  if (left <= 15 * 60) return '<span class="pill UNKNOWN">expiring ≤15m</span>';
  if (left <= 2 * 3600) return '<span class="pill UNKNOWN">expiring ≤2h</span>';
  return '<span class="pill TRUSTED">fresh</span>';
}
function esc(s) {
  return (s ?? "").toString()
    .replaceAll("&","&amp;")
    .replaceAll("<","&lt;")
    .replaceAll(">","&gt;");
}

function ago(sec, nowSec) {
  if (!sec) return "—";
  let d = Math.max(0, nowSec - sec);
  if (d < 60) return `${d}s ago`;
  if (d < 3600) return `${Math.floor(d/60)}m ago`;
  if (d < 86400) return `${Math.floor(d/3600)}h ago`;
  return `${Math.floor(d/86400)}d ago`;
}

function freshClass(lastHeard, nowSec) {
  if (!lastHeard) return "UNKNOWN";
  const d = nowSec - lastHeard;
  if (d <= 60*5) return "TRUSTED";     // “hot”
  if (d <= 60*30) return "EXP";        // “warm”
  return "UNKNOWN";                    // “stale”
}

function iconForTransport(name, status) {
  let icon = "🕸️";
  if (name === "wan") icon = "🌐";
  else if (name === "lora") icon = "📡";
  else if (name === "meshcore") icon = "🧩";
  else if (name === "wifi_direct") icon = "📶";
  else if (name === "serial") icon = "🧵";
  else if (name === "cellular") icon = "🛜";
  else if (name === "offline_relay") icon = "📦";
  else if (name === "meshtastic") icon = "📡";
  return icon + ((status && status !== "up") ? "❌" : "");
}

function summarizeTransports(list) {
  if (!list || !list.length) return "";
  return list
    .map(t => iconForTransport(t.transport, (t.status || "unknown").toLowerCase()))
    .join(" ");
}

function getMeshLatLon(n) {
  const lat =
    Number(n?.lat ?? n?.latitude ?? n?.gps_lat ?? n?.position?.latitude ?? NaN);
  const lon =
    Number(n?.lon ?? n?.lng ?? n?.longitude ?? n?.gps_lon ?? n?.position?.longitude ?? NaN);

  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
  if (Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;

  return { lat, lon };
}

function meshModeTs(n) {
  const heardTs = Number(n?.last_heard_ts || 0);
  const updatedTs = Number(n?.updated_ts || 0);

  if (MESH_VIEW_MODE === "heard") {
    return heardTs;
  }

  // Directory mode should still prefer real heard time.
  // Only fall back to directory update time when no heard time exists.
  return heardTs || updatedTs || 0;
}

function meshFreshnessBucket(n, nowSec) {
  const heardTs = Number(n?.last_heard_ts || 0);
  const updatedTs = Number(n?.updated_ts || 0);
  const ts = meshModeTs(n);

  if (MESH_VIEW_MODE === "directory" && !heardTs && updatedTs) {
    return "directory_only";
  }

  if (!ts) return "stale";

  const age = Math.max(0, nowSec - ts);

  if (age <= 60 * 5) return "active";
  if (age <= 60 * 30) return "warm";
  if (age <= 60 * 120) return "aging";
  return "stale";
}

function meshFreshnessColor(bucket) {
  if (bucket === "active") return "#22c55e";
  if (bucket === "warm") return "#f59e0b";
  if (bucket === "aging") return "#f59e0b";
  if (bucket === "directory_only") return "#60a5fa";
  return "#9ca3af";
}

function meshPassesWindow(n, nowSec) {
  if (!MESH_HIDE_STALE) return true;

  const heardTs = Number(n?.last_heard_ts || 0);
  const updatedTs = Number(n?.updated_ts || 0);
  const maxAge = Number(MESH_MAX_AGE_SEC || 1800);

  if (MESH_VIEW_MODE === "heard") {
    if (!heardTs) return false;
    return (nowSec - heardTs) <= maxAge;
  }

  // Directory mode:
  // 1) If RF-heard time is recent, show it.
  if (heardTs && (nowSec - heardTs) <= maxAge) return true;

  // 2) Fall back to updated_ts — when our agent last pushed this node.
  //    This covers nodes the radio knows about but hasn't heard via RF
  //    in the window (e.g. after a reconnect with a stale node database).
  if (updatedTs && (nowSec - updatedTs) <= maxAge) return true;

  return false;
}

function gpsPopupHtml(n, nowSec) {
  const modeTs = meshModeTs(n);
  const modeBucket = meshFreshnessBucket(n, nowSec);

  const updatedTs = Number(n?.updated_ts || 0);
  const heardTs = Number(n?.last_heard_ts || 0);

  const updatedWhen = updatedTs ? tsToLocal(updatedTs) : "—";
  const heardWhen = heardTs ? tsToLocal(heardTs) : "—";

  const hops = (n.hops_away === null || n.hops_away === undefined) ? "—" : n.hops_away;
  const loc = getMeshLatLon(n);

  const modeColor = meshFreshnessColor(modeBucket);
  const modeLabel = MESH_VIEW_MODE === "heard" ? "RF heard" : "Directory";

  return `
    <div style="min-width:240px;">
      <div style="font-weight:700; margin-bottom:4px;">${esc(meshName(n))}</div>
      <div><span class="muted">Node:</span> <span class="mono">${esc(n.node_id || ("mt:" + n.node_num))}</span></div>
      <div><span class="muted">HW:</span> ${esc(n.hw_model || "—")}</div>
      <div><span class="muted">Hops:</span> ${esc(String(hops))}</div>

      <div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap;">
        <span style="display:inline-flex; align-items:center; gap:6px; padding:2px 8px; border-radius:999px; background:${modeColor}22; border:1px solid ${modeColor}66; font-size:12px;">
          <span style="width:8px; height:8px; border-radius:50%; background:${modeColor}; display:inline-block;"></span>
          ${esc(modeLabel)}: ${esc(modeBucket)}
        </span>
      </div>

      <div style="margin-top:8px;"><span class="muted">Mode timestamp:</span> ${esc(modeTs ? tsToLocal(modeTs) : "—")}</div>
      <div><span class="muted">Directory updated:</span> ${esc(updatedWhen)}</div>
      <div><span class="muted">Last heard:</span> ${esc(heardWhen)}</div>

      ${
        loc
          ? `<div><span class="muted">GPS:</span> ${loc.lat.toFixed(5)}, ${loc.lon.toFixed(5)}</div>`
          : ""
      }

      ${
        n?.battery_level !== undefined && n?.battery_level !== null
          ? `<div><span class="muted">Battery:</span> ${esc(String(n.battery_level))}%</div>`
          : ""
      }

      ${
        n?.rcp_node_id
          ? `<div style="margin-top:8px;"><button class="btn" data-open-node="${esc(n.rcp_node_id)}">Open details</button></div>`
          : ""
      }
    </div>
  `;
}

function initGpsMap() {
  if (GPS_MAP || typeof L === "undefined") return;
  const container = document.getElementById("gpsmap");
  if (!container || container.offsetParent === null) return;

  GPS_MAP = L.map("gpsmap", {
    zoomControl: true,
    attributionControl: true,
  }).setView([39.5, -98.35], 4);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(GPS_MAP);

  GPS_LAYER = L.layerGroup().addTo(GPS_MAP);
  GPS_MAP.on("movestart", () => pauseAuto(10000));
  GPS_MAP.on("zoomstart", () => pauseAuto(10000));
}

function renderGpsMap() {
  const msg = document.getElementById("gpsmap_msg");
  if (!msg) return;

  if (typeof L === "undefined") {
    msg.textContent = "Leaflet failed to load.";
    return;
  }

  initGpsMap();
  if (!GPS_LAYER) return;
  GPS_LAYER.clearLayers();

  const nowSec = MESH_NOW || Math.floor(Date.now() / 1000);
  const allGpsNodes = (MESH_NODES || []).filter(n => getMeshLatLon(n));
  const nodes = allGpsNodes.filter(n => meshPassesWindow(n, nowSec));

  const modeFreshCount = allGpsNodes.filter(n => {
  const ts = meshModeTs(n);
  if (!ts) return false;
  return (nowSec - ts) <= Number(MESH_MAX_AGE_SEC || 1800);
});

  if (!nodes.length) {
    msg.textContent = "No GPS-capable nodes available.";
    return;
  }

  msg.textContent =
  `${nodes.length} GPS-capable node(s) shown • ` +
  `${modeFreshCount.length} within ${Math.round(Number(MESH_MAX_AGE_SEC || 1800) / 60)}m • ` +
  `mode=${MESH_VIEW_MODE}`;

  const bounds = [];

  for (const n of nodes) {
    const loc = getMeshLatLon(n);
    if (!loc) continue;

const bucket = meshFreshnessBucket(n, nowSec);
const fillColor = meshFreshnessColor(bucket);

const marker = L.circleMarker([loc.lat, loc.lon], {
  radius: 7,
  color: fillColor,
  weight: 2,
  fillColor: fillColor,
  fillOpacity: 0.85,
});

    marker.bindPopup(gpsPopupHtml(n, nowSec));
    marker.on("popupopen", () => {
      const root = marker.getPopup()?.getElement();
      const btn = root?.querySelector("[data-open-node]");
      if (btn) {
        btn.addEventListener("click", () => {
          const id = btn.getAttribute("data-open-node");
          if (id) {
            pauseAuto();
            openNode(id);
          }
        });
      }
    });

    marker.addTo(GPS_LAYER);
    bounds.push([loc.lat, loc.lon]);
  }

  if (GPS_FIRST_FIT) {
  if (bounds.length === 1) {
    GPS_MAP.setView(bounds[0], 11);
  } else if (bounds.length > 1) {
    GPS_MAP.fitBounds(bounds, { padding: [24, 24] });
  }
  GPS_FIRST_FIT = false;
}
}

function renderMeshMap(centerIdHex, nodeData, graphData) {
  centerIdHex = normHex(centerIdHex);
  const host = document.getElementById("meshmap");
  if (!host) return;

  if (!centerIdHex || !graphData || !graphData.ok) {
    host.innerHTML = `<div class="muted">Select a node to view the mesh map.</div>`;
    return;
  }

const top = graphData.top || {};
const out = (top.out || []).slice(0, 8);
const inn = (top.in || []).slice(0, 8);

// Observed neighbors from /node payload (Reticulum beacons)
const obs = (nodeData?.observed?.neighbors || []); // [{id,hops,last_ts,...}] expected

// Build neighbors + edges
const seen = new Set();
let neighbors = [];
let edges = [];

// --- Mode A: trust graph (TAM/topology) ---
if (out.length || inn.length) {
  for (const x of [...out, ...inn]) {
    if (!x || !x.id) continue;
    if (x.id === centerIdHex) continue;
    if (seen.has(x.id)) continue;
    seen.add(x.id);
    neighbors.push(x);
    if (neighbors.length >= 12) break;
  }

  // outbound (center -> n), inbound (n -> center)
  for (const x of out) edges.push({ from: centerIdHex, to: x.id, w: Number(x.w || 0), dir: "out" });
  for (const x of inn) edges.push({ from: x.id, to: centerIdHex, w: Number(x.w || 0), dir: "in" });

// --- Mode B: observed graph fallback (Reticulum beacons) ---
} else if (obs.length) {
  // normalize obs entries to {id, w}
  for (const n of obs) {
    const id = normHex((typeof n === "string") ? n : n?.id);
    if (!id) continue;
    if (id === centerIdHex) continue;
    if (seen.has(id)) continue;
    seen.add(id);
    neighbors.push({ id, w: 1 });
    if (neighbors.length >= 12) break;
  }

  // simple edges center -> neighbor (we’ll render without arrows below)
  for (const n of neighbors) edges.push({ from: centerIdHex, to: n.id, w: 1, dir: "obs" });
}

const maxW = Math.max(1, ...edges.map(e => e.w || 0));

  // Transports:
  // - center node: from /node payload
  // - neighbors: from /node/{id}/graph neighbor_transports
  const centerTransports = (nodeData?.rcp?.transports || []);
  const nt = (graphData.neighbor_transports || {}); // {hex: [ {transport,status,source}, ... ]}

  function transportsFor(idHex) {
    if (idHex === centerIdHex) return centerTransports;
    return nt[idHex] || [];
  }

  // Layout (hop rings when obs is present)
const W = 420, H = 280;
const cx = Math.floor(W / 2), cy = Math.floor(H / 2);

const pos = {};
pos[centerIdHex] = { x: cx, y: cy };

// Build hop map from obs payload if available
const hopMap = {};
for (const n of obs) {
  const id = normHex((typeof n === "string") ? n : n?.id);
  if (!id) continue;
  const h = Number((typeof n === "object" && n) ? n.hops : NaN);
  if (Number.isFinite(h)) hopMap[id] = h;
}

// Group neighbors by hop ring (default ring=1)
const rings = new Map(); // hop -> [id...]
for (const n of neighbors) {
  const h = Number.isFinite(hopMap[n.id]) ? hopMap[n.id] : 1;
  if (!rings.has(h)) rings.set(h, []);
  rings.get(h).push(n.id);
}

// Sort rings so hop=1 inner, hop=2 outer...
const ringKeys = Array.from(rings.keys()).sort((a,b) => a-b);

// radii per hop ring
const baseR = 70;
const stepR = 48;

for (let rk = 0; rk < ringKeys.length; rk++) {
  const hop = ringKeys[rk];
  const ids = rings.get(hop) || [];
  const R = baseR + rk * stepR;

  for (let i = 0; i < ids.length; i++) {
    const a = (Math.PI * 2 * i) / Math.max(1, ids.length);
    pos[ids[i]] = { x: cx + Math.cos(a) * R, y: cy + Math.sin(a) * R };
  }
}

  function strokeFor(w) {
    const t = (w || 0) / maxW;
    return (1.2 + 4.0 * t).toFixed(2);
  }

async function fetchPath(toIdHex) {
  try {
    const url = API + `/observed/path?a=${centerIdHex}&b=${toIdHex}&max_hops=12`;
    const res = await fetch(url).then(r => r.json());
    return (res && res.found) ? (res.path || []) : [];
  } catch {
    return [];
    }
  }

  function degFor(idHex) {
    return Number(OBS_STATS?.[idHex]?.deg || 0);
  }

  function nodeCircle(idHex, isCenter) {
  const p = pos[idHex];
  if (!p) return ""; // safety

  const tr = summarizeTransports(transportsFor(idHex));
  const tip = tr ? `${idHex}\n${tr}` : idHex;
  function transportEmojiSummary(list) {
    const s = new Set((list || []).map(x => (x.transport || "").toLowerCase()));
    const out = [];
    if (s.has("lora")) out.push("📡");
    if (s.has("reticulum")) out.push("🕸️");
    if (s.has("wifi_direct") || s.has("wifi")) out.push("📶");
    if (s.has("wan")) out.push("🌐");
    if (s.has("serial")) out.push("🔌");
    if (!out.length) out.push("•");
    return out.join("");
  }
  const hint = transportEmojiSummary(transportsFor(idHex));

  const deg = degFor(idHex);
  const r = isCenter ? 18 : 14;

  // Trust-based node color
  const trustStatus = NODE_TRUST_MAP[idHex] || "UNKNOWN";
  const nodeColor = trustStatus === "TRUSTED" ? "rgb(58,166,85)"
                  : trustStatus === "NEUTRAL"  ? "rgb(34,102,204)"
                  : trustStatus === "FLAGGED"  ? "rgb(204,119,0)"
                  : "rgb(255,255,255)";
  const nodeFillOpacity = (trustStatus === "UNKNOWN") ? "0.10" : "0.25";
  const nodeStroke = nodeColor;

  // glow strength: 0..1
  const glow = Math.min(1, deg / 6);
  const haloR = r + 6 + glow * 10;
  const haloOpacity = (0.10 + glow * 0.25).toFixed(3);
  const haloColor = trustStatus === "TRUSTED" ? "rgb(58,166,85)"
                  : trustStatus === "NEUTRAL"  ? "rgb(34,102,204)"
                  : trustStatus === "FLAGGED"  ? "rgb(204,119,0)"
                  : "rgb(80,160,255)";

  const isTarget = (MESH_TARGET === idHex);

  return `
    <g class="node" data-node="${idHex}" style="cursor:pointer;">
      <title>${esc(tip)}</title>

      <!-- halo -->
      <circle cx="${p.x}" cy="${p.y}" r="${haloR}"
              fill="${haloColor}" fill-opacity="${haloOpacity}" stroke="none" />

      <!-- core -->
      <circle cx="${p.x}" cy="${p.y}" r="${r}"
              fill="${nodeColor}" fill-opacity="${nodeFillOpacity}"
              stroke="${nodeStroke}" stroke-opacity="0.55" stroke-width="1.5" />

      <!-- selected ring -->
      ${isTarget ? `
        <circle cx="${p.x}" cy="${p.y}" r="${r + 5}"
                fill="none" stroke="rgb(80,160,255)" stroke-opacity="0.95" stroke-width="2.5" />
      ` : ""}

      <text x="${p.x}" y="${p.y + 4}" text-anchor="middle"
            font-size="${isCenter ? 11 : 10}"
            fill="rgb(255,255,255)" fill-opacity="0.95"
            class="mono">${esc(short(idHex))}</text>

      ${hint ? `
        <text x="${p.x}" y="${p.y + (isCenter ? 30 : 26)}" text-anchor="middle"
              font-size="12"
              fill="rgb(255,255,255)" fill-opacity="0.70">${esc(hint)}</text>
      ` : ""}
    </g>
  `;
}

  // Safety: if any coords are NaN, bail to a simple message
  for (const [k, v] of Object.entries(pos)) {
    if (!v || !Number.isFinite(v.x) || !Number.isFinite(v.y)) {
      host.innerHTML = `<div class="muted">Mesh map: bad coordinates for ${esc(k)}</div>`;
    return;
  }
}

  // SVG
  const edgeSvgs = edges.map(e => {
    const a = pos[e.from], b = pos[e.to];
    if (!a || !b) return "";
    return `
      <line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"
            stroke="rgb(255,255,255)" stroke-opacity="0.25"
            stroke-width="${strokeFor(e.w)}"
            ${e.dir === "obs" ? "" : `marker-end="url(#arrow)"`}
        />
      `;
  }).join("");

// Path highlight overlay (center -> target)
const pathPairs = [];
for (let i = 0; i + 1 < (MESH_PATH || []).length; i++) {
  pathPairs.push([MESH_PATH[i], MESH_PATH[i + 1]]);
}

const pathSvgs = pathPairs.map(([u, v]) => {
  const a = pos[u], b = pos[v];
  if (!a || !b) return "";
  return `
  <line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"
        class="pathPulse"
        stroke="rgba(80,160,255,.95)"
        stroke-width="6"
        marker-end="url(#arrowGlow)" />
`;
}).join("");

  const nodesSvg = [
    nodeCircle(centerIdHex, true),
    ...neighbors.map(n => nodeCircle(normHex(n.id), false))
  ].join("");
  host.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" width="100%" height="280" style="border:1px solid rgba(255,255,255,.10); background:linear-gradient(180deg, rgba(0,0,0,.45), rgba(0,0,0,.25));">
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
          <path d="M0,0 L8,4 L0,8 Z" fill="rgb(255,255,255)" fill-opacity="0.35"></path>
        </marker>
        <marker id="arrowGlow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
          <path d="M0,0 L7,3.5 L0,7 Z" fill="rgb(80,160,255)" fill-opacity="0.85"></path>
        </marker>
        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="2.2" result="coloredBlur"/>
          <feMerge>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>
      </defs>

      ${edgeSvgs}
      ${pathSvgs}
      ${nodesSvg}
    </svg>
  `;

    // Wire clicks
  host.querySelectorAll("[data-node]").forEach(el => {
    el.addEventListener("click", async () => {
      pauseAuto(); // prevent auto-refresh from stomping our selection while we click around 
      const id = el.getAttribute("data-node");
      if (!id) return;

      if (id === centerIdHex) {
        // Clear highlight if clicking center
        MESH_TARGET = null;
        MESH_PATH = [];
        renderMeshMap(centerIdHex, nodeData, graphData);
        openNode(id);
        return;
      }

      // Set target + fetch path from center -> id
      MESH_TARGET = id;
      MESH_PATH = await fetchPath(id);

      // Re-render so highlight shows immediately
      renderMeshMap(centerIdHex, nodeData, graphData);

      // Open details
      openNode(id);
    });
  });
}

function setHashNode(id) {
  history.replaceState(null, "", "#node=" + id);
}
function getHashNode() {
  const m = location.hash.match(/node=([0-9a-f]+)/i);
  return m ? m[1] : null;
}
function clearHash() {
  history.replaceState(null, "", "#");
}

function renderDeviceHealth(health) {
  const radio =
    health?.radio ||
    health?.usb_radio ||
    health?.meshtastic ||
    {};

  const net =
    health?.network ||
    health?.wan ||
    {};

  const tx = Number(radio?.tx_count ?? radio?.tx ?? NaN);
  const rx = Number(radio?.rx_count ?? radio?.rx ?? NaN);

  const lastPacketTs =
    Number(radio?.last_packet_ts ?? radio?.last_rx_ts ?? radio?.last_seen_ts ?? NaN);

  const pktAgeSec = Number.isFinite(lastPacketTs)
    ? Math.max(0, Math.floor(Date.now() / 1000) - Number(lastPacketTs))
    : null;

  setText(
    "dh_usb",
    pktAgeSec === null ? "No telemetry" :
    pktAgeSec <= 120 ? "Live" :
    pktAgeSec <= 600 ? "Warm" :
    "Stale"
  );

  const batt = Number(radio?.battery_percent);
  setText(
    "dh_battery",
    Number.isFinite(batt) && batt > 0 ? `${batt}%` : (radio?.battery_text || "Unavailable")
  );

  const hasTxRx = Number.isFinite(tx) || Number.isFinite(rx);
  setText(
  "dh_txrx",
  hasTxRx ? `${Number.isFinite(tx) ? tx : 0} / ${Number.isFinite(rx) ? rx : 0}` : "Unavailable"
  );

  setText(
    "dh_network",
    pktAgeSec === null ? (net?.status || "—") :
    pktAgeSec <= 120 ? "Online" :
    pktAgeSec <= 600 ? "Degraded" :
    "Offline"
  );

  setText(
    "dh_chutil",
    fmtPct(radio?.channel_utilization ?? radio?.channel_util ?? radio?.chutil)
  );

  setText(
    "dh_airutil",
    fmtPct(radio?.air_utilization ?? radio?.airtime_utilization ?? radio?.air_util)
  );

  setText(
    "dh_signal",
    fmtDbPair(radio?.rssi, radio?.snr)
  );

  setText(
    "dh_lastpkt",
    Number.isFinite(lastPacketTs) ? ago(lastPacketTs, Math.floor(Date.now() / 1000)) : "—"
  );

  setText(
    "deviceHealthUpdated",
    `Updated ${new Date().toLocaleTimeString()}`
  );

  // Fabric-specific label + value overrides
  const fabric = health.fabric || "meshtastic";
  if (fabric === "meshcore") {
    setText("dhl_battery", "TX Power");
    setText("dh_battery",  radio?.radio_tx_power_dbm != null ? `${radio.radio_tx_power_dbm} dBm` : "—");

    setText("dhl_txrx", "Contacts");
    const cnt = radio?.contact_count ?? null;
    setText("dh_txrx", cnt != null ? `${cnt} node${cnt !== 1 ? "s" : ""}` : "—");

    setText("dhl_chutil", "Frequency");
    setText("dh_chutil",  radio?.radio_freq_mhz != null ? `${radio.radio_freq_mhz} MHz` : "—");

    setText("dhl_airutil", "BW / SF");
    const bwStr = radio?.radio_bw_hz != null ? `${Math.round(radio.radio_bw_hz / 1000)} kHz` : null;
    const sfStr = radio?.radio_sf    != null ? `SF${radio.radio_sf}` : null;
    setText("dh_airutil", [bwStr, sfStr].filter(Boolean).join(" / ") || "—");

    setText("dhl_signal", "Coding Rate");
    setText("dh_signal",  radio?.radio_cr != null ? `4/${radio.radio_cr}` : "—");
  } else {
    setText("dhl_battery", "Battery");
    setText("dhl_txrx",    "Packet Counters");
    setText("dhl_chutil",  "Channel Utilization");
    setText("dhl_airutil", "Air Utilization");
    setText("dhl_signal",  "Signal");
  }
}

function renderFabricTabs(radios) {
  const bar = document.getElementById("healthFabricTabs");
  if (!bar) return;
  if (radios.length <= 1) { bar.style.display = "none"; return; }
  bar.style.display = "flex";
  bar.innerHTML = radios.map(r => {
    const active = r.fabric === HEALTH_FABRIC;
    const dot = r.network?.online ? "🟢" : "🔴";
    return `<button onclick="selectHealthFabric('${r.fabric}')"
      style="padding:3px 10px;border-radius:12px;border:1px solid ${active ? "#4a9eff" : "#555"};
             background:${active ? "#1a3a5c" : "transparent"};color:#ccc;cursor:pointer;font-size:12px;">
      ${dot} ${r.fabric}</button>`;
  }).join("");
}

function selectHealthFabric(fabric) {
  HEALTH_FABRIC = fabric;
  const snap = HEALTH_RADIOS.find(r => r.fabric === fabric);
  if (snap) { renderFabricTabs(HEALTH_RADIOS); renderDeviceHealth(snap); }
}

async function loadAll() {
  wireDrawerAutoPause();
  syncMeshModeFromUI();

  // Load operator identity for vouch/warn/revoke UI
  try {
    const opId = await fetch(API + "/operator/identity").then(r => r.json());
    if (opId.ok) OPERATOR_KID = opId.kid;
  } catch (e) {
    console.warn("operator identity load failed", e);
  }

  // Load federation config
  try {
    const fc = await fetch(API + "/federation/config").then(r => r.json());
    if (fc.ok) {
      if (fc.config.relay_url) {
        const inp = document.getElementById("fedRelayUrl");
        if (inp) inp.value = fc.config.relay_url;
      }
      if (fc.config.api_key) {
        const inp = document.getElementById("fedApiKey");
        if (inp) inp.value = fc.config.api_key;
      }
    }
    updateFedStatus();
  } catch (e) {}

  try {
    const hAll = await fetch(API + "/health/all").then(r => r.json());
    if (hAll?.radios?.length) {
      HEALTH_RADIOS = hAll.radios;
      if (!HEALTH_RADIOS.find(r => r.fabric === HEALTH_FABRIC))
        HEALTH_FABRIC = HEALTH_RADIOS[0]?.fabric || "meshtastic";
    }
    const snap = HEALTH_RADIOS.find(r => r.fabric === HEALTH_FABRIC) || {};
    document.getElementById("status").textContent =
      `OK • KAMs ${hAll.kam_count ?? "?"} • Server ${tsToLocal(hAll.time)}`;
    renderFabricTabs(HEALTH_RADIOS);
    if (Object.keys(snap).length) renderDeviceHealth(snap);
  } catch (e) {
    console.warn("initial health load failed", e);
    document.getElementById("status").textContent = "Connection issue loading dashboard.";
  }

  await Promise.allSettled([
    refreshSubjects(),
    refreshGraph(),
    refreshRcpNodes(),
    refreshMeshNodes(),
    refreshObservedGraph(),
    refreshRooms(),
    refreshObservedStats(),
    refreshMcChat(),
  ]);

  const pinned = getHashNode();
  if (pinned) {
    try {
      await openNode(pinned);
    } catch (e) {
      console.warn("initial openNode failed", e);
    }
  }

  startAutoRefresh();
}

function startAutoRefresh() {
  if (AUTO_TICK) return;
  async function tick() {
    try {
      const hAll = await fetch(API + "/health/all").then(r => r.json()).catch(() => null);
      if (hAll?.radios?.length) {
        HEALTH_RADIOS = hAll.radios;
        if (!HEALTH_RADIOS.find(r => r.fabric === HEALTH_FABRIC))
          HEALTH_FABRIC = HEALTH_RADIOS[0]?.fabric || "meshtastic";
        const snap = HEALTH_RADIOS.find(r => r.fabric === HEALTH_FABRIC) || {};
        renderFabricTabs(HEALTH_RADIOS);
        if (Object.keys(snap).length) renderDeviceHealth(snap);
      }
      await fetch(API + "/admin/sweep_offline?ttl_sec=300&degrade_sec=60", { method:"POST" }).catch(()=>{});
      await refreshObservedStats();
      await refreshSubjects();
      await refreshGraph();
      await refreshMeshNodes();
      await refreshObservedGraph();
      if (typeof refreshRcpNodes === "function") await refreshRcpNodes();

      // Rooms
      if (typeof refreshRooms === "function") await refreshRooms();
      if (ROOM_SELECTED && Date.now() > PAUSE_AUTO_UNTIL) await openRoom(ROOM_SELECTED);

      // MC Chat
      if (typeof refreshMcChat === "function") await refreshMcChat();

      // If a node is selected, refresh its details + mesh map (only if not paused)
      if (SELECTED_NODE && Date.now() > PAUSE_AUTO_UNTIL) {
        await openNode(SELECTED_NODE, { silent: true });
      }
    } catch (e) {
      console.warn("autoRefresh error", e);
    }
    AUTO_TICK = setTimeout(tick, 5000);
  }
  AUTO_TICK = setTimeout(tick, 5000);
}

async function refreshSubjects() {
  try {
    const res = await fetch(API + "/subjects?limit=200&enrich=1");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const data = await res.json();
    SUBJECTS = data.items || [];

    // Populate trust map for graph coloring
    NODE_TRUST_MAP = {};
    for (const it of SUBJECTS) {
      if (it.sub) NODE_TRUST_MAP[it.sub] = it.best_status || "UNKNOWN";
    }

    renderSubjects();
    renderTierSummary();
  } catch (e) {
    console.warn("refreshSubjects failed", e);
  }
}

function renderTierSummary() {
  const el = document.getElementById("trustTierSummary");
  if (!el) return;
  const counts = { TRUSTED: 0, NEUTRAL: 0, UNKNOWN: 0, FLAGGED: 0 };
  for (const it of SUBJECTS) {
    const s = it.best_status || "UNKNOWN";
    counts[s] = (counts[s] || 0) + 1;
  }
  el.innerHTML = [
    counts.TRUSTED ? `<span class="pill TRUSTED">✓ ${counts.TRUSTED} trusted</span>` : "",
    counts.NEUTRAL ? `<span class="pill NEUTRAL">~ ${counts.NEUTRAL} neutral</span>` : "",
    counts.FLAGGED ? `<span class="pill FLAGGED">⚠ ${counts.FLAGGED} flagged</span>` : "",
    counts.UNKNOWN ? `<span class="pill UNKNOWN">${counts.UNKNOWN} unknown</span>` : "",
  ].filter(Boolean).join(" ");
}

let RCP_NODES = [];

function isPinnedNode(n) {
  return !!(
    n?.pinned ||
    n?.rcp?.pinned ||
    n?.meta_json?.pinned
  );
}

function isPinnedSubject(it) {
  const sub = normHex(it?.sub || "");
  if (!sub) return false;

  const match = (RCP_NODES || []).find(n => normHex(n.node_id) === sub);
  return isPinnedNode(match);
}

function comparePinnedThenLast(aPinned, aLast, bPinned, bLast) {
  if (aPinned !== bPinned) return bPinned - aPinned; // pinned first
  return Number(bLast || 0) - Number(aLast || 0);   // newest next
}

function transportBadges(transports) {
  const list = transports || [];
  if (!list.length) return `<span class="muted">—</span>`;
  return list.map(t => {
    const st = (t.status || "unknown").toLowerCase();
    const icon =
      t.transport === "wan" ? "🌐" :
      t.transport === "lora" ? "📡" :
      t.transport === "meshcore" ? "🧩" :
      t.transport === "wifi_direct" ? "📶" :
      t.transport === "serial" ? "🧵" :
      t.transport === "cellular" ? "🛜" :
      t.transport === "meshtastic" ? "📡" :
      t.transport === "offline_relay" ? "📦" : "🕸️";
    const down = (st !== "up") ? "❌" : "";
    return `<span class="badge" title="${esc(t.transport)}:${esc(st)}">${icon}${down}</span>`;
  }).join(" ");
}

async function refreshRcpNodes() {
  try {
    const res = await fetch(API + "/rcp/nodes?limit=200");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const data = await res.json();
    RCP_NODES = data.items || [];
    renderRcpNodes();
  } catch (e) {
    console.warn("refreshRcpNodes failed", e);
  }
}

function renderMeshDirectory() {
  const host = document.getElementById("mesh_dir");
  if (!host) return;

  const hideStale = !!document.getElementById("mesh_hide_stale")?.checked;
  const maxAge = Number(MESH_MAX_AGE_SEC || 1800);

  const nowSec = (typeof MESH_NOW === "number" && MESH_NOW > 0)
    ? MESH_NOW
    : Math.floor(Date.now() / 1000);

  const all = (MESH_NODES || []).slice();

  function heardTs(n) {
    return Number(n?.last_heard_ts || 0);
  }

  function updatedTs(n) {
    return Number(n?.updated_ts || 0);
  }

  function heardAge(n) {
    const ts = heardTs(n);
    return ts ? (nowSec - ts) : null;
  }

  function isFreshHeard(n) {
    const age = heardAge(n);
    return age !== null && age <= maxAge;
  }

  let items = [];

  if (MESH_VIEW_MODE === "heard") {
    items = all
      .filter(n => heardTs(n) > 0)
      .filter(n => !hideStale || isFreshHeard(n))
      .sort((a, b) => heardTs(b) - heardTs(a));
  } else {
    // Directory mode = inventory view, always broader than RF heard
    const freshHeard = all
      .filter(n => isFreshHeard(n))
      .sort((a, b) => heardTs(b) - heardTs(a));

    const olderHeard = all
      .filter(n => heardTs(n) > 0 && !isFreshHeard(n))
      .sort((a, b) => heardTs(b) - heardTs(a));

    const knownOnly = all
      .filter(n => heardTs(n) <= 0 && updatedTs(n) > 0)
      .sort((a, b) => updatedTs(b) - updatedTs(a));

    items = hideStale
      ? [...freshHeard, ...knownOnly]
      : [...freshHeard, ...olderHeard, ...knownOnly];
  }

  if (!items.length) {
    host.innerHTML = `<div class="muted" style="padding:10px;">No mesh nodes.</div>`;
    return;
  }

  host.innerHTML = items.map(n => {
    const heard = heardTs(n);
    const updated = updatedTs(n);
    const hops = (n.hops_away === null || n.hops_away === undefined) ? "—" : n.hops_away;
    const title = `${n.long_name || ""} ${n.hw_model || ""}`.trim();

    let stateLabel = "stale";
    let stateClass = "UNKNOWN";
    let subline = `no heard time • hops=${String(hops)}`;

    if (MESH_VIEW_MODE === "heard") {
      const age = heard ? (nowSec - heard) : null;
      if (age !== null) {
        if (age <= 60 * 5) {
          stateLabel = "online";
          stateClass = "TRUSTED";
        } else if (age <= 60 * 30) {
          stateLabel = "warm";
          stateClass = "EXP";
        } else if (age <= 60 * 120) {
          stateLabel = "aging";
          stateClass = "EXP";
        }
        subline = `${ago(heard, nowSec)} • hops=${String(hops)}`;
      }
    } else {
      if (heard && isFreshHeard(n)) {
        stateLabel = "heard";
        stateClass = "TRUSTED";
        subline = `heard ${ago(heard, nowSec)} • hops=${String(hops)}`;
      } else if (heard) {
        stateLabel = "older";
        stateClass = "UNKNOWN";
        subline = `last heard ${ago(heard, nowSec)} • hops=${String(hops)}`;
      } else if (updated) {
        stateLabel = "known";
        stateClass = "EXP";
        subline = `Directory record • updated ${ago(updated, nowSec)} • hops=${String(hops)}`;
      }
    }

    return `
      <div data-meshnode="${n.node_num}"
           style="padding:8px 10px; border-bottom:1px solid var(--border); cursor:pointer;">
        <div style="display:flex; justify-content:space-between; gap:10px;">
          <div>
            <div style="font-size:12px;"><b>${esc(n.short_name || n.node_id || String(n.node_num))}</b></div>
            <div class="muted" style="font-size:11px;">${esc(title || "—")}</div>
          </div>
          <div style="text-align:right;">
            <div><span class="pill ${stateClass}">${stateLabel}</span></div>
            <div class="muted" style="font-size:11px;">${esc(subline)}</div>
          </div>
        </div>
      </div>
    `;
  }).join("");

  host.querySelectorAll("[data-meshnode]").forEach((el, idx) => {
    el.addEventListener("click", () => {
      pauseAuto();
      showMeshNodeCard(items[idx]);
    });
  });
}

async function refreshMeshNodes() {
  try {
    syncMeshModeFromUI();
    const params = new URLSearchParams();
    params.set("fabric", MESH_FABRIC);
    params.set("limit", "200");

    const res = await fetch(API + "/mesh/nodes?" + params.toString());
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const data = await res.json();
    MESH_NODES = data.items || [];
    MESH_NOW = data.now || Math.floor(Date.now() / 1000);

    renderMeshDirectory();
    renderMeshNodes();
    renderGpsMap();
    renderRcpNodes();
  } catch (e) {
    console.warn("refreshMeshNodes failed", e);
  }
}

function meshFabricRouteSelector(fabric, node) {
  if (!fabric || !node) return null;
  const f = (fabric || "").toLowerCase();
  if (f === "meshtastic") {
    const nodeNum = Number(node.node_num);
    return Number.isFinite(nodeNum) && nodeNum > 0 ? `dm:${nodeNum}` : null;
  }
  if (f === "meshcore") {
    const id = node.node_id || node.selector || node.short_name || node.long_name;
    if (id) {
      return `dest:${String(id).trim()}`;
    }
    if (node.node_num) {
      return `dest:mc:${node.node_num}`;
    }
    return null;
  }
  if (f === "lxmf") {
    const id = node.node_id || node.selector;
    return id ? `dest:${String(id).trim()}` : null;
  }
  return node.selector || null;
}

function meshRoomIdFor(fabric, node) {
  const f = (fabric || "").toLowerCase();
  const key = node.node_id || node.node_num || node.selector || node.short_name || node.long_name;
  if (!key) return null;
  if (f === "meshcore") {
    // Must match ingest_dm's dm_mc_{full_key[:12]} format exactly
    return `dm_mc_${String(key).slice(0, 12)}`;
  }
  const normalized = String(key).replace(/[^a-zA-Z0-9_-]/g, "_");
  return `dm_${f}_${normalized}`;
}

function meshRoomNameFor(fabric, node) {
  const f = (fabric || "").toLowerCase();
  const humanName = node.long_name || node.longName || node.short_name || node.shortName || null;
  if (f === "meshcore") {
    return humanName ? `DM: ${humanName}` : `DM: meshcore:${node.node_id || node.selector || node.node_num}`;
  }
  if (f === "meshtastic") {
    return humanName ? `DM: ${humanName}` : `DM: mt:${node.node_num}`;
  }
  if (f === "lxmf") {
    return humanName ? `DM: ${humanName}` : `DM: lxmf:${node.node_id || node.selector || "unknown"}`;
  }
  return humanName ? `DM: ${humanName}` : `DM: ${f}:${node.node_id || node.selector || node.node_num}`;
}

async function openDmForFabric(fabric, node) {
  const out = document.getElementById("mesh_msg");
  const roomId = meshRoomIdFor(fabric, node);
  const roomName = meshRoomNameFor(fabric, node);
  const selector = meshFabricRouteSelector(fabric, node);

  if (!roomId || !roomName || !selector) {
    if (out) out.textContent = "Unable to create DM route for this node.";
    return;
  }

  if (out) out.textContent = "Opening DM…";

  const res = await ensureRoom(roomId, roomName, [
    {
      fabric,
      selector,
      meta: {}
    }
  ]);

  if (!res.ok) {
    if (out) out.textContent = "Error creating DM.";
    return res;
  }

  await refreshRooms();
  ROOM_SELECTED = roomId;
  await openRoom(roomId);
  renderRooms();

  // Switch to Rooms tab
  document.querySelectorAll(".main-tab").forEach(b => b.classList.remove("active"));
  document.querySelector(".main-tab[data-tab='rooms']")?.classList.add("active");
  document.querySelectorAll(".main-panel").forEach(p => p.style.display = "none");
  const _rp = document.getElementById("panel-rooms");
  if (_rp) _rp.style.display = "";
  document.getElementById("room_text")?.focus();

  if (out) out.textContent = "";
  return res;
}

function isTrustedNode(n) {
  const tier =
    String(
      n?.trust_tier ??
      n?.rcp?.trust_tier ??
      n?.meta_json?.trust_tier ??
      ""
    ).toLowerCase();

  // Also honour TAM-derived trust synced from relay
  const tamStatus = String(n?.tam_status ?? "").toUpperCase();
  return tier === "trusted" || tier === "high" || tier === "operator" || tamStatus === "TRUSTED";
}

function tamBadge(n) {
  const s = String(n?.tam_status ?? "UNKNOWN").toUpperCase();
  if (s === "TRUSTED")  return `<span class="badge" style="background:#1a4731;color:#4ade80;font-size:10px;">✓ TRUSTED</span>`;
  if (s === "FLAGGED")  return `<span class="badge" style="background:#4a1a1a;color:#f87171;font-size:10px;">⚠ FLAGGED</span>`;
  if (s === "NEUTRAL")  return `<span class="badge" style="background:#2a3a1a;color:#a3e635;font-size:10px;">~ NEUTRAL</span>`;
  return "";
}

function isGatewayNode(n) {
  const owner =
    String(
      n?.owner_type ??
      n?.rcp?.owner_type ??
      n?.meta_json?.owner_type ??
      ""
    ).toLowerCase();

  const transports = Array.isArray(n?.transports) ? n.transports.join(" ").toLowerCase() : "";

  return owner.includes("gateway") || transports.includes("gateway");
}

function isStaleNode(n) {
  const ts = Number(n?.last_seen_ts || 0);
  if (!ts) return true;

  const nowSec = Math.floor(Date.now() / 1000);
  return (nowSec - ts) > 1800; // 30 minutes
}

async function saveNodeSettings(nodeIdHex) {
  const msg = document.getElementById("nodeSaveMsg");
  if (msg) msg.textContent = "Saving...";

  const trustTier = document.getElementById("trustTier")?.value || "unknown";
  const ownerType = document.getElementById("ownerType")?.value || "unknown";
  const notes = document.getElementById("nodeNotes")?.value || "";
  const pinBtn = document.getElementById("btnPin");
  const pinned = pinBtn?.dataset?.pinned === "1";

  const res = await fetch(API + "/rcp/node/" + nodeIdHex, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      pinned,
      trust_tier: trustTier,
      owner_type: ownerType,
      notes,
    }),
  }).then(async r => {
    const data = await r.json().catch(() => null);
    return { ok: r.ok && data?.ok, status: r.status, data };
  }).catch(e => ({
    ok: false,
    status: 0,
    data: { error: String(e) }
  }));

  if (!res.ok) {
    if (msg) msg.textContent = "Error: " + (res.data?.error || "save_failed");
    return false;
  }

  if (msg) msg.textContent = "Saved.";
  return true;
}

function meshName(n) {
  return (n.short_name || n.long_name || n.node_id || ("mt:" + n.node_num) || "").toString();
}

function renderMeshNodes() {
  const tbody = document.querySelector("#mesh_nodes tbody");
  if (!tbody) return;

  const q = (document.getElementById("q_mesh")?.value || "").trim().toLowerCase();
  const sort = document.getElementById("sort_mesh")?.value || "last";

  let items = (MESH_NODES || []).slice();

  // filter
  if (q) {
    items = items.filter(n => {
      const nm = meshName(n).toLowerCase();
      const id = (n.node_id || "").toLowerCase();
      const num = String(n.node_num || "");
      return nm.includes(q) || id.includes(q) || num.includes(q);
    });
  }

  // sort
  if (sort === "hops") {
    items.sort((a,b) => (Number(a.hops_away ?? 999) - Number(b.hops_away ?? 999)) ||
                        (Number(b.last_heard_ts ?? 0) - Number(a.last_heard_ts ?? 0)));
  } else if (sort === "name") {
    items.sort((a,b) => meshName(a).localeCompare(meshName(b)) ||
                        (Number(b.last_heard_ts ?? 0) - Number(a.last_heard_ts ?? 0)));
  } else {
    items.sort((a,b) => Number(b.last_heard_ts ?? 0) - Number(a.last_heard_ts ?? 0));
  }

  tbody.innerHTML = "";

  const maxRows = 120;
  for (const n of items.slice(0, maxRows)) {
    const nodeNum = Number(n.node_num || 0);
    const nodeId = (n.node_id || "");
    const name = meshName(n);
    const hw = n.hw_model || "—";
    const hops = (n.hops_away === null || n.hops_away === undefined) ? "—" : String(n.hops_away);
    const last = n.last_heard_ts ? tsToLocal(n.last_heard_ts) : "—";
    const displayId = MESH_FABRIC === "meshcore" ? (nodeId || String(nodeNum))
                    : MESH_FABRIC === "lxmf"      ? (nodeId || "unknown")
                    : `mt:${nodeNum}`;
    const adminBadge = (MESH_FABRIC === "meshcore" && n.role === "ROUTER")
      ? ` <span class="pill" style="border-color:#22c55e;font-size:10px;margin-left:3px;vertical-align:middle;color:#22c55e;">ADMIN</span>`
      : "";

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="mono">${esc(displayId)}</td>
      <td>${esc(name)}${adminBadge}</td>
      <td class="mono">${esc(hw)}</td>
      <td>${esc(hops)}</td>
      <td>${esc(last)}</td>
      <td>
        <button class="btn" data-dm="1" title="Direct message">DM</button>
      </td>
    `;
    tbody.appendChild(tr);
  }

  // wire DM buttons
  tbody.querySelectorAll("[data-dm]").forEach((btn, idx) => {
    btn.addEventListener("click", async () => {
      pauseAuto();
      const node = items[idx];
      if (!node) return;
      await openDmForFabric(MESH_FABRIC, node);
    });
  });

tbody.querySelectorAll("tr").forEach((row, idx) => {
  row.addEventListener("click", (e) => {
    if (e.target.closest("[data-dm]")) return;

    const n = items[idx];
    showMeshNodeCard(n);
    pauseAuto();

    const loc = getMeshLatLon(n);
    if (loc && GPS_MAP) {
      GPS_MAP.setView([loc.lat, loc.lon], Math.max(GPS_MAP.getZoom(), 11));
    }
  });
});

}

async function refreshObservedGraph() {
  const data = await fetch(API + "/graph_observed?limit=2000").then(r => r.json()).catch(() => ({ edges: [] }));
  const edges = data.edges || [];

  const tbody = document.querySelector("#edges_obs tbody");
  tbody.innerHTML = "";

  if (!edges.length) {
    tbody.innerHTML = `
      <tr>
        <td colspan="5" class="muted" style="padding:10px;">
          No observed peer edges yet. Live connectivity will appear here as beacon-based adjacency is recorded.
        </td>
      </tr>
    `;
    return;
  }

  for (const e of edges.slice(0, 80)) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="mono link" data-node="${e.from}" title="${e.from}">${short(e.from)}</td>
      <td class="mono link" data-node="${e.to}" title="${e.to}">${short(e.to)}</td>
      <td>${e.weight}</td>
      <td>${e.hops ?? "—"}</td>
      <td>${tsToLocal(e.last_ts)}</td>
    `;
    tbody.appendChild(tr);
  }

  tbody.querySelectorAll("[data-node]").forEach(el => {
    el.addEventListener("click", () => openNode(el.getAttribute("data-node")));
  });
}

async function refreshObservedStats() {
  try {
    const res = await fetch(API + "/observed/stats?limit=50000");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const data = await res.json();
    const map = {};
    for (const it of (data.items || [])) {
      map[it.id] = { deg: Number(it.deg || 0), last_ts: Number(it.last_ts || 0) };
    }
    OBS_STATS = map;
  } catch (e) {
    console.warn("refreshObservedStats failed", e);
  }
}

async function openDmForMeshtastic(nodeNumStr) {
  const node = { node_num: Number(nodeNumStr) };
  return openDmForFabric("meshtastic", node);
}

function renderRcpNodes() {
  const q = (document.getElementById("q_rcp")?.value || "").trim().toLowerCase();
  const onlyPinned = !!document.getElementById("rcp_filter_pinned")?.checked;
  const onlyTrusted = !!document.getElementById("rcp_filter_trusted")?.checked;
  const onlyGateway = !!document.getElementById("rcp_filter_gateway")?.checked;
  const onlyStale = !!document.getElementById("rcp_filter_stale")?.checked;

  let items = RCP_NODES.slice();

  if (q) {
    items = items.filter(n => {
      const id = (n.node_id || "").toLowerCase();
      const shortName = (n.mesh_short_name || "").toLowerCase();
      const longName = (n.mesh_long_name || "").toLowerCase();
      return id.includes(q) || shortName.includes(q) || longName.includes(q);
    });
  }

  if (onlyPinned) {
    items = items.filter(n => isPinnedNode(n));
  }

  if (onlyTrusted) {
    items = items.filter(n => isTrustedNode(n));
  }

  if (onlyGateway) {
    items = items.filter(n => isGatewayNode(n));
  }

  if (onlyStale) {
    items = items.filter(n => isStaleNode(n));
  }

  items.sort((a, b) =>
    comparePinnedThenLast(
      isPinnedNode(a) ? 1 : 0,
      a.last_seen_ts,
      isPinnedNode(b) ? 1 : 0,
      b.last_seen_ts
    )
  );

  const tbody = document.querySelector("#rcp_nodes tbody");
  tbody.innerHTML = "";

  for (const n of items) {
    const friendly =
      n.mesh_short_name ||
      n.mesh_long_name ||
      short(n.node_id);

  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td class="mono link" data-node="${n.node_id}" title="${n.node_id}">${short(n.node_id)}</td>
    <td>${esc(friendly)} ${tamBadge(n)}</td>
    <td><span class="pill ${esc((n.state || "UNKNOWN").toUpperCase())}">${esc(n.state || "unknown")}</span></td>
    <td>${transportBadges(n.transports)}</td>
    <td>${n.last_seen_ts ? tsToLocal(n.last_seen_ts) : "—"}</td>
  `;
    tbody.appendChild(tr);
  }

  tbody.querySelectorAll("[data-node]").forEach(el => {
    el.addEventListener("click", () => openNode(el.getAttribute("data-node")));
  });
}

function renderSubjects() {
  const q = (document.getElementById("q")?.value || "").trim().toLowerCase();
  const sort = document.getElementById("sort")?.value || "last";

  let items = SUBJECTS.slice();

  // Fallback: synthesize subject rows from live RCP nodes if trust subjects are empty
  if (!items.length && (RCP_NODES || []).length) {
    items = RCP_NODES.map(n => ({
      sub: n.node_id,
      label: n.mesh_short_name || n.mesh_long_name || short(n.node_id),
      zone: "—",
      role: "—",
      last_ts: n.last_seen_ts || 0,
      tam_count: 0,
      best_status:
        n.state === "online" ? "TRUSTED" :
        n.state === "degraded" ? "EXP" :
        "UNKNOWN",
      best_score:
        n.state === "online" ? 50 :
        n.state === "degraded" ? 25 :
        0,
      label_override: false,
      _fallback: true,
    }));
  }

  // filter
  if (q) {
    items = items.filter(it => {
      const sub = (it.sub || "").toLowerCase();
      const label = (it.label || "").toLowerCase();
      const zone = (it.zone || "").toLowerCase();
      const role = String(it.role ?? "").toLowerCase();
      return sub.includes(q) || label.includes(q) || zone.includes(q) || role.includes(q);
    });
  }

  // sort
  if (sort === "score") {
    items.sort((a, b) => {
      const ap = isPinnedSubject(a) ? 1 : 0;
      const bp = isPinnedSubject(b) ? 1 : 0;
      return (
        comparePinnedThenLast(ap, a.last_ts, bp, b.last_ts) ||
        (Number(b.best_score || 0) - Number(a.best_score || 0)) ||
        (Number(b.last_ts || 0) - Number(a.last_ts || 0))
      );
    });
  } else if (sort === "tams") {
    items.sort((a, b) => {
      const ap = isPinnedSubject(a) ? 1 : 0;
      const bp = isPinnedSubject(b) ? 1 : 0;
      return (
        comparePinnedThenLast(ap, a.last_ts, bp, b.last_ts) ||
        (Number(b.tam_count || 0) - Number(a.tam_count || 0)) ||
        (Number(b.last_ts || 0) - Number(a.last_ts || 0))
      );
    });
  } else {
    items.sort((a, b) => {
      const ap = isPinnedSubject(a) ? 1 : 0;
      const bp = isPinnedSubject(b) ? 1 : 0;
      return comparePinnedThenLast(ap, a.last_ts, bp, b.last_ts);
    });
  }

    const dash = v => (v === null || v === undefined || v === "" ? "—" : v);

  const tbody = document.querySelector("#subjects tbody");
  const countEl = document.getElementById("subjectsCount");
  const pageLabelEl = document.getElementById("subjectsPageLabel");
  const prevBtn = document.getElementById("subjectsPrevBtn");
  const nextBtn = document.getElementById("subjectsNextBtn");

  tbody.innerHTML = "";

  if (!items.length) {
    SUBJECTS_PAGE = 1;

    if (countEl) countEl.textContent = "0 items";
    if (pageLabelEl) pageLabelEl.textContent = "Page 1";
    if (prevBtn) prevBtn.disabled = true;
    if (nextBtn) nextBtn.disabled = true;

    tbody.innerHTML = `
      <tr>
        <td colspan="9" class="muted" style="padding:10px;">
          No identity / trust subjects yet.
        </td>
      </tr>
    `;
    return;
  }

  const totalItems = items.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / SUBJECTS_PAGE_SIZE));

  if (SUBJECTS_PAGE > totalPages) SUBJECTS_PAGE = totalPages;
  if (SUBJECTS_PAGE < 1) SUBJECTS_PAGE = 1;

  const startIdx = (SUBJECTS_PAGE - 1) * SUBJECTS_PAGE_SIZE;
  const pageItems = items.slice(startIdx, startIdx + SUBJECTS_PAGE_SIZE);

  if (countEl) {
    const shownStart = startIdx + 1;
    const shownEnd = Math.min(startIdx + SUBJECTS_PAGE_SIZE, totalItems);
    countEl.textContent = `${shownStart}-${shownEnd} of ${totalItems}`;
  }

  if (pageLabelEl) pageLabelEl.textContent = `Page ${SUBJECTS_PAGE} / ${totalPages}`;
  if (prevBtn) prevBtn.disabled = SUBJECTS_PAGE <= 1;
  if (nextBtn) nextBtn.disabled = SUBJECTS_PAGE >= totalPages;

  for (const it of pageItems) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="mono link" data-node="${it.sub}" title="${it.sub}">${short(it.sub)}</td>
      <td>${it._fallback ? `<span class="muted">live</span>` : (it.label_override ? `<span class="badge">local</span>` : `<span class="muted">kam</span>`)}</td>
      <td>${esc(displayLabel(it))}</td>
      <td>${esc(dash(it.zone))}</td>
      <td class="mono">${esc(dash(it.role))}</td>
      <td>${it.last_ts ? tsToLocal(it.last_ts) : "—"}</td>
      <td>${it.tam_count ?? 0}</td>
      <td><span class="pill ${it.best_status || "UNKNOWN"}">${it.best_status || "UNKNOWN"}</span></td>
      <td>${it.best_score ?? 0}${(() => { const ws = it.services?.global?.warn_score || 0; return ws > 0 ? ` <span style="color:#cc7700;font-size:10px;" title="warn score: ${ws}">&#9888;${ws}</span>` : ""; })()}</td>
    `;
    tbody.appendChild(tr);
  }

  tbody.querySelectorAll("[data-node]").forEach(el => {
    el.addEventListener("click", () => openNode(el.getAttribute("data-node")));
  });
}

async function refreshGraph() {
  try {
    const res = await fetch(API + "/graph?limit=2000");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const data = await res.json();
    const edges = data.edges || [];

    const tbody = document.querySelector("#edges tbody");
    tbody.innerHTML = "";

    if (!edges.length) {
      tbody.innerHTML = `
        <tr>
          <td colspan="4" class="muted" style="padding:10px;">
            No trust graph edges yet. This section will populate as assertions and trust relationships are observed.
          </td>
        </tr>
      `;
      return;
    }

    for (const e of edges.slice(0, 80)) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="mono link" data-node="${e.from}" title="${e.from}">${short(e.from)}</td>
        <td class="mono link" data-node="${e.to}" title="${e.to}">${short(e.to)}</td>
        <td>${e.weight}</td>
        <td>${tsToLocal(e.last_ts)}</td>
      `;
      tbody.appendChild(tr);
    }

    tbody.querySelectorAll("[data-node]").forEach(el => {
      el.addEventListener("click", () => openNode(el.getAttribute("data-node")));
    });
  } catch (e) {
    console.warn("refreshGraph failed", e);
  }
}

async function ensureRoom(room_id, name, routes) {
  // If room exists, do nothing
  if (ROOMS.some(r => r.room_id === room_id)) return { ok: true, existed: true };

  const res = await fetch(API + "/rooms", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({
      room_id,
      name,
      vis: "private",
      routes: routes || []
    })
  }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));

  return res;
}

async function selectRoom(room_id) {
  ROOM_SELECTED = room_id;
  await openRoom(room_id);
  renderRooms();
}

async function refreshRooms() {
  const data = await fetch(API + "/rooms").then(r => r.json());
  ROOMS = data.items || [];
  renderRooms();
}

// ── MC Chat Tab ──────────────────────────────────────────────────────────────

let _mcJoinKey = "";

async function refreshMcChat() {
  await Promise.allSettled([refreshMcContacts(), refreshMcAdverts(), refreshMcDMs(), _refreshMcChannelPreview()]);
}

async function refreshMcContacts() {
  try {
    const d = await fetch(API + "/mesh/nodes?fabric=meshcore&limit=200").then(r => r.json());
    renderMcContacts(d.items || []);
  } catch(e) {}
}

const _ADV_TYPE_LABELS = ["NONE", "CLIENT", "REPEATER", "ROOM", "SENSOR"];

function renderMcContacts(nodes) {
  const host = document.getElementById("mc-contacts-list");
  if (!host) return;
  if (!nodes.length) {
    host.innerHTML = `<span class="muted" style="font-size:12px;">No contacts yet. Send an advert to discover nearby nodes.</span>`;
    return;
  }
  const now_s = Math.floor(Date.now() / 1000);
  host.innerHTML = nodes.map(n => {
    const name    = esc(n.long_name || n.short_name || n.node_id?.slice(0,8) || "?");
    const typeIdx = n.hw_model?.startsWith("MC-type") ? parseInt(n.hw_model.replace("MC-type","")) : null;
    const typeIdx2 = n.hw_model?.startsWith("meshcore/") ? _ADV_TYPE_LABELS.indexOf(n.hw_model.replace("meshcore/","")) : typeIdx;
    const typeLbl = (typeIdx2 != null && typeIdx2 >= 0) ? (_ADV_TYPE_LABELS[typeIdx2] || "?") : "?";
    const typeColor = typeLbl === "ROOM" ? "#7fff7f" : typeLbl === "REPEATER" ? "#f59e0b" : "#60a5fa";
    const ago_ = n.last_heard_ts ? ago(n.last_heard_ts, now_s) + " ago" : "unknown";
    const canDM = n.node_id && n.node_id.length > 4;
    return `<div style="display:flex; align-items:center; gap:10px; padding:6px 0; border-bottom:1px solid #1a1a2a;">
      <span style="font-weight:600; color:#e0e0e0; min-width:120px;">${name}</span>
      <span class="badge" style="font-size:10px; color:${typeColor}; border-color:${typeColor}44;">${typeLbl}</span>
      <span class="muted" style="font-size:11px; flex:1;">${n.node_id?.slice(0,12) || ""}</span>
      <span class="muted" style="font-size:11px;">${ago_}</span>
      ${canDM ? `<button class="btn" style="font-size:10px; padding:2px 8px;"
        onclick="mcOpenDMTo('${esc(n.node_id)}','${esc(name)}')">DM</button>` : ""}
    </div>`;
  }).join("");
}

async function mcOpenDMTo(nodeId, name) {
  const roomId = "dm_mc_" + nodeId.slice(0,12);
  // Create the room + Meshcore route if they don't exist yet
  try {
    await fetch(API + "/rooms", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        room_id: roomId,
        name: "DM: " + name,
        vis: "private",
        routes: [{fabric: "meshcore", selector: "dest:" + nodeId, meta: {}, enabled: true}]
      })
    });
  } catch(e) {}
  // Switch to Rooms tab and open
  document.querySelector(".main-tab[data-tab='rooms']")?.click();
  await new Promise(r => setTimeout(r, 150));
  await refreshRooms();
  ROOM_SELECTED = roomId;
  await openRoom(roomId);
  renderRooms();
}

async function refreshMcAdverts() {
  try {
    const d = await fetch(API + "/admin/mc/adverts?limit=50").then(r => r.json());
    if (!d.ok) return;
    renderMcAdverts(d.items || []);
    renderMcRoomServers(d.items || []);
  } catch(e) {}
}

function renderMcRoomServers(adverts) {
  const host = document.getElementById("mc-room-servers");
  if (!host) return;
  const rooms = adverts.filter(a => Number(a.adv_type) === 3);
  if (!rooms.length) {
    host.innerHTML = `<span class="muted" style="font-size:12px;">No room servers discovered yet. Send an advert to announce yourself, then wait for responses.</span>`;
    return;
  }
  host.innerHTML = rooms.map(r => {
    const name = esc(r.name || r.src?.slice(0,8) || "Room Server");
    const ago_ = r.ts ? ago(r.ts, Math.floor(Date.now()/1000)) : "?";
    const freq = r.freq ? `${Number(r.freq).toFixed(3)} MHz` : "";
    return `<div style="display:flex; align-items:center; gap:12px; padding:8px 0; border-bottom:1px solid #222;">
      <div style="flex:1;">
        <span style="font-weight:600; color:#7fff7f;">${name}</span>
        <span class="badge" style="background:#1a3a1a; color:#7fff7f; font-size:10px; margin-left:6px;">Room Server</span>
        <span class="muted" style="font-size:11px; margin-left:8px;">${freq} · ${ago_} ago</span>
        <div style="font-size:10px; color:var(--muted-col); margin-top:2px;">Leave blank for no password (most room servers). Admin password: <code>password</code></div>
      </div>
      <button class="btn" style="font-size:11px; background:#1a3a2a; color:#7fff7f;"
        onclick="mcJoinRoom('${esc(r.src||'')}','${name}')">Join →</button>
    </div>`;
  }).join("");
}

function renderMcAdverts(adverts) {
  const host = document.getElementById("mc-advert-feed");
  if (!host) return;
  if (!adverts.length) {
    host.innerHTML = `<span class="muted" style="font-size:12px;">No adverts received yet.</span>`;
    return;
  }
  const _ADV_LABELS = ["NONE","CLIENT","REPEATER","ROOM SERVER","SENSOR"];
  host.innerHTML = adverts.map(a => {
    const name   = esc(a.name || a.src?.slice(0,8) || "?");
    const type   = _ADV_LABELS[Number(a.adv_type)] || "UNKNOWN";
    const freq   = a.freq   ? `${Number(a.freq).toFixed(3)} MHz` : "";
    const pwr    = a.tx_power != null ? `${a.tx_power} dBm` : "";
    const ago_   = a.ts ? ago(a.ts, Math.floor(Date.now()/1000)) : "?";
    const isRoom = Number(a.adv_type) === 3;
    const color  = isRoom ? "#7fff7f" : "#60a5fa";
    return `<div style="display:flex; gap:10px; align-items:center; padding:5px 0; border-bottom:1px solid #1a1a2a;">
      <span style="font-weight:600; color:${color}; min-width:100px;">${name}</span>
      <span class="badge" style="font-size:10px;">${type}</span>
      <span class="muted" style="font-size:11px;">${freq}</span>
      <span class="muted" style="font-size:11px;">${pwr}</span>
      <span class="muted" style="font-size:11px; margin-left:auto;">${ago_} ago</span>
    </div>`;
  }).join("");
}

async function refreshMcDMs() {
  try {
    const d = await fetch(API + "/rooms").then(r => r.json());
    const dmRooms = (d.items || []).filter(r => r.room_id?.startsWith("dm_mc_"));
    renderMcDMs(dmRooms);
  } catch(e) {}
}

function renderMcDMs(rooms) {
  const host = document.getElementById("mc-dm-list");
  if (!host) return;
  if (!rooms.length) {
    host.innerHTML = `<span class="muted" style="font-size:12px;">No DM conversations yet.</span>`;
    return;
  }
  host.innerHTML = rooms.map(r => {
    const name = esc(r.name || r.room_id?.replace("dm_mc_","") || r.room_id);
    return `<div style="display:flex; align-items:center; padding:6px 0; border-bottom:1px solid #222; cursor:pointer;"
      onclick="openDmRoom('${esc(r.room_id)}')">
      <span style="flex:1; color:#e0e0e0;">${name}</span>
      <span class="muted" style="font-size:11px;">→ Open</span>
    </div>`;
  }).join("");
}

async function openDmRoom(roomId) {
  document.querySelector(".main-tab[data-tab='rooms']")?.click();
  await new Promise(r => setTimeout(r, 150));
  await refreshRooms();
  ROOM_SELECTED = roomId;
  await openRoom(roomId);
  renderRooms();
}

async function mcSendAdvert() {
  try {
    await fetch(API + "/admin/mc/send_advert", {method: "POST"});
    const btn = event.target;
    const orig = btn.textContent;
    btn.textContent = "✓ Queued";
    setTimeout(() => { btn.textContent = orig; }, 2000);
  } catch(e) {}
}

function mcJoinRoom(contactKey, name) {
  _mcJoinKey = contactKey;
  document.getElementById("mc-join-name").textContent = `Connect to: ${name}`;
  document.getElementById("mc-join-pw").value = "";
  document.getElementById("mc-join-status").textContent = "";
  document.getElementById("mc-join-status").style.color = "#aaa";
  const btn = document.getElementById("mc-join-confirm-btn");
  if (btn) { btn.textContent = "Connect →"; btn.disabled = false; }
  document.getElementById("mc-join-modal").style.display = "flex";
}

function mcJoinCancel() {
  document.getElementById("mc-join-modal").style.display = "none";
}

async function mcJoinConfirm() {
  const pw     = document.getElementById("mc-join-pw").value.trim();
  const status = document.getElementById("mc-join-status");
  const btn    = document.getElementById("mc-join-confirm-btn");
  if (btn) { btn.textContent = "Joining…"; btn.disabled = true; }
  if (status) status.textContent = "";
  try {
    const r = await fetch(API + "/admin/mc/room_join", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({contact_key: _mcJoinKey, password: pw}),
    }).then(r => r.json());
    if (r.ok) {
      // Room server firmware doesn't send an explicit login confirmation —
      // open the DM room immediately so messages can be sent/received
      const roomId = "dm_mc_" + _mcJoinKey.slice(0, 12);
      try {
        await fetch(API + "/rooms", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            room_id: roomId,
            name: "Room: " + (document.getElementById("mc-join-name")?.textContent?.replace("Connect to: ", "") || _mcJoinKey.slice(0,8)),
            vis: "private",
            routes: [{fabric: "meshcore", selector: "dest:" + _mcJoinKey, meta: {}, enabled: true}]
          })
        });
      } catch(e) {}
      document.getElementById("mc-join-modal").style.display = "none";
      // Switch to Rooms tab and open the room
      document.querySelector(".main-tab[data-tab='rooms']")?.click();
      await new Promise(r => setTimeout(r, 150));
      await refreshRooms();
      ROOM_SELECTED = roomId;
      await openRoom(roomId);
      renderRooms();
    } else {
      if (status) {
        status.style.color = "#ef4444";
        if (r.error === "room_server_not_in_contacts") {
          status.textContent = "⚠️ Room server not in your radio's contact list yet. Wait for it to advertise, then retry.";
        } else {
          status.textContent = "⚠️ " + (r.error || "Failed to queue login");
        }
      }
      if (btn) { btn.textContent = "Connect →"; btn.disabled = false; }
    }
  } catch(e) {
    if (status) { status.style.color = "#ef4444"; status.textContent = "Error: " + e; }
    if (btn) { btn.textContent = "Connect →"; btn.disabled = false; }
  }
}

function mcOpenNewDM() {
  // Show Meshcore contacts for DM target selection
  const nodes = (typeof MESH_NODES !== "undefined" ? MESH_NODES : [])
    .filter(n => (n.fabric || "").toLowerCase() === "meshcore");
  if (!nodes.length) {
    alert("No Meshcore contacts found yet. Wait for the agent to push contacts.");
    return;
  }
  const picked = nodes[0]; // Simple: open DM with first contact; ideally a modal picker
  openDmForFabric("meshcore", picked);
}

async function mcOpenChannel() {
  const roomId   = "chan_mc_0";
  const roomName = "MC Public Channel";
  // Ensure the room exists via the standard rooms API
  try {
    await fetch(API + "/rooms", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({room_id: roomId, name: roomName}),
    });
  } catch(_) {}
  // Switch to Rooms tab
  document.querySelectorAll(".main-tab").forEach(t => t.classList.remove("active"));
  document.querySelectorAll(".main-panel").forEach(p => p.style.display = "none");
  const roomsTab = document.querySelector(".main-tab[data-tab='rooms']");
  if (roomsTab) roomsTab.classList.add("active");
  const roomsPanel = document.getElementById("panel-rooms");
  if (roomsPanel) roomsPanel.style.display = "";
  // Open the channel room
  ROOM_SELECTED = roomId;
  if (typeof openRoom === "function") await openRoom(roomId);
  renderRooms();
}

async function _refreshMcChannelPreview() {
  const el = document.getElementById("mc-channel-preview");
  if (!el) return;
  try {
    const r = await fetch(API + "/admin/rooms/messages?room_id=chan_mc_0&limit=3").then(r => r.json());
    const msgs = (r.messages || []).reverse();
    if (!msgs.length) {
      el.textContent = "No messages yet — open the channel to send the first one.";
      return;
    }
    el.innerHTML = msgs.map(m => {
      const name = esc(m.src?.slice(0,8) || "?");
      const txt  = esc((m.text || "").slice(0, 60));
      return `<div style="padding:2px 0; border-bottom:1px solid #1a1a2e; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">
        <span style="color:#818cf8; font-size:11px;">${name}</span>
        <span style="color:#ccc; font-size:12px; margin-left:6px;">${txt}</span>
      </div>`;
    }).join("");
  } catch(_) {
    el.textContent = "No messages yet.";
  }
}

function renderRooms() {
  const host = document.getElementById("room_list");
  if (!host) return;

  if (!ROOMS.length) {
    host.innerHTML = `<div class="muted" style="padding:10px;">No rooms yet.</div>`;
    return;
  }

  // Sort rooms: Meshtastic first, then Meshcore, then others
  const _roomsSorted = [...ROOMS].sort((a, b) => {
    const fab = r => r.room_id.startsWith("chan_mc") || r.room_id.startsWith("dm_mc") ? 1 :
                     r.room_id === "ops" || r.room_id.startsWith("dm_") ? 0 : 2;
    return fab(a) - fab(b);
  });

  host.innerHTML = _roomsSorted.map(r => {
    const active = (ROOM_SELECTED === r.room_id);
    const style = active ? "background:var(--active); color:var(--accent); border-color:var(--accent);" : "background:var(--btn-bg); color:var(--muted-col);";
    // Fabric badge
    const isMC = r.room_id.startsWith("chan_mc") || r.room_id.startsWith("dm_mc");
    const isMT = !isMC;
    const badge = isMC
      ? `<span style="font-size:9px; background:#1a1a3a; color:#818cf8; border:1px solid #2a2a5a; border-radius:4px; padding:1px 4px; margin-left:4px;">MC</span>`
      : `<span style="font-size:9px; background:#0d1f2d; color:#06b6d4; border:1px solid #1e4a70; border-radius:4px; padding:1px 4px; margin-left:4px;">MT</span>`;
    return `
      <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; border-bottom:1px solid var(--border); ${style}">
        <div data-room="${esc(r.room_id)}"
            style="flex:1; padding:8px 10px; cursor:pointer;">
        <div style="font-size:12px; display:flex; align-items:center;"><b>${esc(r.name)}</b>${badge}</div>
        <div class="mono" style="font-size:11px; opacity:.8;">${esc(r.room_id)}</div>
        </div>

        <button class="btn roomDel"
                data-room-del="${esc(r.room_id)}"
                title="Delete room"
                style="margin-right:8px; padding:6px 8px;">
          🗑️
        </button>
      </div>
    `;
  }).join("");

  host.querySelectorAll("[data-room]").forEach(el => {
  el.addEventListener("click", async () => {
    pauseAuto();
    ROOM_SELECTED = el.getAttribute("data-room");
    await openRoom(ROOM_SELECTED);
    renderRooms();
  });
});

host.querySelectorAll("[data-room-del]").forEach(btn => {
  btn.addEventListener("click", async (e) => {
    e.stopPropagation();
    pauseAuto();

    const rid = btn.getAttribute("data-room-del");
    if (!rid) return;

    if (!confirm(`Delete room "${rid}"? This will remove its messages too.`)) return;

    const res = await fetch(API + `/rooms/${encodeURIComponent(rid)}`, {
      method: "DELETE"
    }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));

    if (!res.ok) {
      alert("Delete failed: " + (res.error || "delete_failed"));
      return;
    }

    if (ROOM_SELECTED === rid) {
      ROOM_SELECTED = null;
      document.getElementById("room_chat").innerHTML = `<div class="muted">Pick a room.</div>`;
    }

    await refreshRooms();
  });
});
}

async function openRoom(roomId) {
  const chat = document.getElementById("room_chat");
  const msg = document.getElementById("room_msg");
  if (!chat) return;

  chat.innerHTML = `<div class="muted">Loading…</div>`;
  msg.textContent = "";

  // Always select the room so the send button works
  ROOM_SELECTED = roomId;

  const data = await fetch(API + `/rooms/${roomId}/messages?limit=200`).then(r => r.json());
  const items = data.items || [];

  if (!items.length) {
    chat.innerHTML = `<div class="muted" style="font-size:12px; padding:8px 0;">No messages yet — type below to start the conversation.</div>`;
    return;
  }

  chat.innerHTML = items.map(m => {
  function prettyWho(m) {
    // prefer explicit meta short/long
    const meta = m.meta || {};
    const nick = meta.shortName || meta.longName;
    if (nick) return nick;

    // fallback: show mt:123 as-is
    return m.src || "unknown";
    }
    const who = prettyWho(m);
    const when = tsToLocal(m.ts);
    const fabric = m.fabric || "";
    return `
      <div style="margin:0 0 8px 0;">
        <div class="muted" style="font-size:11px;">
          <span class="mono">${esc(who)}</span> • ${esc(fabric)} • ${esc(when)}
        </div>
        <div style="font-size:12px;">${esc(m.body || "")}</div>
      </div>
    `;
  }).join("");

  // scroll to bottom
  chat.scrollTop = chat.scrollHeight;
}

async function sendRoomMsg() {
  const msg = document.getElementById("room_msg");
  const input = document.getElementById("room_text");
  if (!ROOM_SELECTED) {
    msg.textContent = "Pick a room first.";
    return;
  }
  const text = (input.value || "").trim();
  if (!text) return;

  msg.textContent = "Sending…";
  const res = await fetch(API + `/rooms/${ROOM_SELECTED}/send`, {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({ text })
  }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));

  if (!res.ok) {
    msg.textContent = "Error: " + (res.error || "send_failed");
    return;
  }

  input.value = "";
  msg.textContent = "Sent.";
  await openRoom(ROOM_SELECTED);
}

async function openNode(idHex, opts = {}) {
  idHex = normalizeNodeRef(idHex);
  SELECTED_NODE = idHex;
  setHashNode(idHex);

  if (IN_OPENNODE) return;
  IN_OPENNODE = true;

  const body = document.getElementById("detailBody");
  if (!opts.silent) {
  body.innerHTML = `<div class="muted">Loading ${short(idHex)}…</div>`;
  }
try {
const data = await fetch(API + "/node/" + idHex + "?limit=200").then(r => r.json());
const g = await fetch(API + "/node/" + idHex + "/graph?limit=5000").then(r => r.json());
renderMeshMap(idHex, data, g);
// if auto-refresh + user is reading, do NOT rebuild the whole drawer
if (opts.silent && Date.now() < PAUSE_AUTO_UNTIL) return;
const nt = (g.neighbor_transports || {});
const counts = (g.counts || {});
const weights = (g.weights || {});
const top = (g.top || {});

if (!data.ok) {
  body.innerHTML = `<div class="muted">Error: ${esc(data.error || "unknown")}</div>`;
  return;
}

const kam = data.kam;
const trust = data.trust || {};
const about = data.tams_about || [];
const issued = data.tams_issued || [];

// effective badges come from the fetched payload
const eff = data.effective || {};
const effBadges = [
  eff.label ? `<span class="badge">label:${esc(eff.label)}</span>` : "",
  eff.zone ? `<span class="badge">zone:${esc(eff.zone)}</span>` : "",
  (eff.role !== null && eff.role !== undefined && eff.role !== "")
    ? `<span class="badge">role:${esc(String(eff.role))}</span>` : "",
].filter(Boolean).join(" ") || `<span class="muted">no tags</span>`;

const rcp = data.rcp || {};
const mnode = rcp.node || {};
const transports = rcp.transports || [];

function parseMeta(t){
  try { return JSON.parse(t.meta_json || "{}"); } catch { return {}; }
}
const isGateway = transports.some(t => parseMeta(t).gateway === true);
const meshT = transports.find(t => ["meshtastic", "meshcore"].includes((t.transport || "").toLowerCase()));
const meshMeta = meshT ? parseMeta(meshT) : {};
const meshNode = meshT ? {
  node_num: meshT.transport === "meshtastic" ? Number(meshMeta.node_num) : null,
  node_id: meshT.transport === "meshcore" ? (meshMeta.node_id || meshMeta.dest || meshMeta.selector || "") : (meshMeta.node_id || meshMeta.dest || meshMeta.selector || ""),
  selector: meshMeta.selector || meshMeta.dest || null,
} : {};
const meshRoute = meshT ? meshFabricRouteSelector(meshT.transport, meshNode) : null;
const canDM = !!meshRoute;

const batt = meshMeta.batteryLevel;
const lat = meshMeta.lat;
const lon = meshMeta.lon;
const hops = meshMeta.hops;
const obs = (data.observed && data.observed.neighbors) ? data.observed.neighbors : [];
const obsRows = obs.slice(0, 10).map(n => `
  <div style="display:flex; justify-content:space-between; gap:10px; margin:4px 0;">
    <div class="mono link" data-node="${n.id}" title="${n.id}">${short(n.id)}</div>
    <div class="muted">hops=${n.hops} • ${tsToLocal(n.last_ts)}</div>
  </div>
`).join("") || `<div class="muted">none</div>`;

function transportBadge(t) {
  const name = t.transport || "other";
  const st = (t.status || "unknown").toLowerCase();
  const src = (t.source || "observed").toLowerCase();

  let icon = "🕸️";
  if (name === "wan") icon = "🌐";
  else if (name === "lora") icon = "📡";
  else if (name === "wifi_direct") icon = "📶";
  else if (name === "serial") icon = "🧵";
  else if (name === "cellular") icon = "🛜";
  else if (name === "offline_relay") icon = "📦";

  const srcMark = (src === "operator") ? " (op)" : (src === "declared" ? " (decl)" : "");
  return `<span class="badge" title="source: ${esc(src)}">${esc(icon + " " + name + ":" + st + srcMark)}</span>`;
}

const topoBadges = `
  <span class="badge">🔗 peers:${esc(String(counts.peers_all ?? 0))}</span>
  <span class="badge">↗ out:${esc(String(counts.out_peers ?? 0))}</span>
  <span class="badge">↘ in:${esc(String(counts.in_peers ?? 0))}</span>
  <span class="badge">✅ vouchPeers:${esc(String(counts.peers_vouch ?? 0))}</span>
`;

function transportIcons(list) {
  if (!list || !list.length) return "";
  return list.map(t => {
    const name = t.transport;
    const st = (t.status || "unknown").toLowerCase();
    let icon = "🕸️";
    if (name === "wan") icon = "🌐";
    else if (name === "lora") icon = "📡";
    else if (name === "wifi_direct") icon = "📶";
    else if (name === "serial") icon = "🧵";
    else if (name === "cellular") icon = "🛜";
    else if (name === "offline_relay") icon = "📦";
    return icon + (st === "up" ? "" : "❌");
  }).join(" ");
}

const evts = (rcp.events || []);
const evtRows = evts.slice(0, 10).map(e =>
  `<div class="muted" style="margin:4px 0;">
     <span class="mono">${esc(new Date(e.at_ts*1000).toLocaleString())}</span>
     • <span class="mono">${esc(e.event_type)}</span>
     • ${esc(e.summary)}
   </div>`
).join("") || `<div class="muted">no events yet</div>`;

const transportBadges = transports.length
  ? transports.map(transportBadge).join(" ")
  : `<span class="muted">no transport data yet</span>`;

  let bestStatus = "UNKNOWN";
  let bestScore = 0;
  for (const [svc, sdata] of Object.entries(trust)) {
    const sc = Number(sdata.score || 0);
    if (sc > bestScore) {
      bestScore = sc;
      bestStatus = sdata.status || "UNKNOWN";
    }
  }

  const trustLines = Object.entries(trust).map(([svc, sdata]) => {
    const warnS = sdata.warn_score || 0;
    const warnSig = sdata.warn_signers || 0;
    const warnLine = warnS > 0
      ? `<div class="muted">warn</div><div style="color:#cc7700">${esc(String(warnS))} (${esc(String(warnSig))} signer(s)) — needs &#8805;50 + &#8805;2 signers for FLAGGED</div>`
      : "";
    return `<div class="kv"><div class="muted">svc</div><div class="mono">${esc(svc)}</div>
            <div class="muted">status</div><div><span class="pill ${esc(sdata.status)}">${esc(sdata.status)}</span></div>
            <div class="muted">score</div><div>${esc(sdata.score)}</div>
            ${warnLine}</div><div class="sep"></div>
            <div class="muted">why</div><div class="muted">${esc(sdata.explain || "")}</div>`;
  }).join("");

  const nowSec = data.now || Math.floor(Date.now()/1000);
  const aboutRows = about.slice(0, 30).map(t =>
  `<tr>
    <td class="mono link" data-node="${t.sid}" title="${t.sid}">${short(t.sid)}</td>
    <td>${t.cnf}</td>
    <td class="mono">${esc(t.svc)}</td>
    <td>${tsToLocal(t.ts)}</td>
    <td>${expiryBadge(t.exp, nowSec)} <span class="muted mono" title="exp">${tsToLocal(t.exp)}</span></td>
  </tr>`
).join("");

  const issuedRows = issued.slice(0, 30).map(t =>
  `<tr>
    <td class="mono link" data-node="${t.sub}" title="${t.sub}">${short(t.sub)}</td>
    <td>${t.cnf}</td>
    <td class="mono">${esc(t.svc)}</td>
    <td>${tsToLocal(t.ts)}</td>
    <td>${expiryBadge(t.exp, nowSec)} <span class="muted mono" title="exp">${tsToLocal(t.exp)}</span></td>
  </tr>`
).join("");

function miniList(items, title) {
  const rows = (items || []).slice(0, 8).map(x => {
    const icons = transportIcons(nt[x.id]); // nt is the dict from g.neighbor_transports
    return `
      <div style="display:flex; justify-content:space-between; gap:10px; margin:4px 0;">
        <div class="mono link" data-node="${x.id}" title="${x.id}">${short(x.id)}</div>
        <div class="muted">w=${x.w}</div>
        <div class="muted" title="neighbor transports">${icons || ""}</div>
      </div>
    `;
  }).join("") || `<div class="muted">none</div>`;

  return `
    <div style="margin-top:10px;">
      <div class="muted" style="margin-bottom:4px;">${esc(title)}</div>
      ${rows}
    </div>
  `;
}

const miniMesh = `
  ${miniList(top.out, "→ Outbound (this node → others)")}
  ${miniList(top.in,  "← Inbound (others → this node)")}
  <div class="muted" style="margin-top:10px;">Vouch-only</div>
  ${miniList(top.out_vouch, "→ Outbound vouch")}
  ${miniList(top.in_vouch,  "← Inbound vouch")}
`;

  const nodeDisplayName = (kam?.label) || meshNameForSub(idHex) || short(idHex);
  const nameIsHex = nodeDisplayName === short(idHex);
  body.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; margin-bottom:8px;">
    <div>
      <div style="font-size:14px; font-weight:600;">${esc(nodeDisplayName)}</div>
      ${!nameIsHex ? `<div class="mono muted" style="font-size:11px;" title="${esc(idHex)}">${short(idHex)}</div>` : ""}
    </div>
    <div style="display:flex; gap:8px; align-items:center;">
      ${canDM ? `<button id="btnDM" class="btn">Message</button>` : ``}
      <button id="btnEditLabel" class="btn">Edit label</button>
      </div>
    </div>

    <div id="labelForm" style="display:none; margin:10px 0; padding:10px; border:1px solid rgba(255,255,255,.10); border-radius:14px;">
    <div class="muted" style="margin-bottom:6px;">Local label override (operator)</div>
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <input id="lfLabel" placeholder="label" style="flex:1; min-width:180px;" />
      <input id="lfZone" placeholder="zone" style="width:140px;" />
      <input id="lfRole" placeholder="role (number)" style="width:140px;" />
      <button id="lfSave" class="btn">Save</button>
    </div>
    <div id="lfMsg" class="muted" style="margin-top:6px;"></div>
    </div>

    <div style="margin:8px 0;">
      ${effBadges}
    </div>

    <div class="sep"></div>
    <h2 style="font-size:14px;margin:0 0 6px 0;">RCP badges</h2>
    <div style="margin:6px 0 8px 0;">
    <span class="badge">health:${esc(data.health || "unknown")}</span>
    ${mnode.last_seen_ts ? `<span class="badge">last:${esc(tsToLocal(mnode.last_seen_ts))}</span>` : ``}
    ${isGateway ? `<span class="badge">gateway</span>` : ``}
    ${typeof batt === "number" ? `<span class="badge">🔋 ${batt}%</span>` : ``}
    ${(lat && lon) ? `<span class="badge">📍 ${lat.toFixed(4)}, ${lon.toFixed(4)}</span>` : ``}
    ${typeof hops === "number" ? `<span class="badge">🧭 hops:${hops}</span>` : ``}
    </div>
    <div class="muted" style="margin-bottom:4px;">Transports</div>
    <div style="margin:6px 0 10px 0;">${transportBadges}</div>
    <div class="muted" style="margin:8px 0 4px 0;">Topology</div>
    <div style="margin:6px 0 10px 0;">${topoBadges}</div>

    <div class="sep"></div>
<h2 style="font-size:14px;margin:0 0 6px 0;">Node actions</h2>

<div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:8px;">
  <button id="btnPin" class="btn" data-pinned="${mnode?.pinned ? "1" : "0"}">
    ${mnode?.pinned ? "Unpin" : "Pin"}
  </button>

  <select id="trustTier" class="btn">
    <option value="unknown" ${(mnode?.trust_tier || "unknown") === "unknown" ? "selected" : ""}>trust: unknown</option>
    <option value="seen" ${(mnode?.trust_tier || "") === "seen" ? "selected" : ""}>trust: seen</option>
    <option value="verified" ${(mnode?.trust_tier || "") === "verified" ? "selected" : ""}>trust: verified</option>
    <option value="council" ${(mnode?.trust_tier || "") === "council" ? "selected" : ""}>trust: council</option>
    <option value="system" ${(mnode?.trust_tier || "") === "system" ? "selected" : ""}>trust: system</option>
  </select>

  <select id="ownerType" class="btn">
    <option value="unknown" ${(mnode?.owner_type || "unknown") === "unknown" ? "selected" : ""}>owner: unknown</option>
    <option value="operator" ${(mnode?.owner_type || "") === "operator" ? "selected" : ""}>owner: operator</option>
    <option value="org" ${(mnode?.owner_type || "") === "org" ? "selected" : ""}>owner: org</option>
    <option value="third_party" ${(mnode?.owner_type || "") === "third_party" ? "selected" : ""}>owner: third_party</option>
  </select>
</div>

<div style="margin-bottom:8px;">
  <div class="muted" style="margin-bottom:4px;">Notes</div>
  <textarea id="nodeNotes"
            style="width:100%; min-height:72px; padding:8px 10px; border:1px solid var(--border); border-radius:10px; font-size:12px;"
            placeholder="Operator notes for this node...">${esc(mnode?.notes || "")}</textarea>
</div>

<div style="display:flex; gap:8px; align-items:center; margin-bottom:10px;">
  <button id="btnSaveNode" class="btn">Save node</button>
  <div id="nodeSaveMsg" class="muted"></div>
</div>

    <div class="muted" style="margin:10px 0 4px 0;">Recent RCP events</div>
    <div>${evtRows}</div>

    <div class="sep"></div>
    <h2 style="font-size:14px;margin:0 0 8px 0;">Trust actions</h2>
    <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:8px;">
      <button id="btnVouch" class="btn" style="border-color:#22c55e; color:#22c55e;">+ Vouch</button>
      <button id="btnWarn" class="btn" style="border-color:#cc7700; color:#cc7700;">! Warn</button>
      ${about.some(t => t.sid === OPERATOR_KID && t.ct === 0)
        ? `<button id="btnRevoke" class="btn" style="border-color:#cc0000; color:#cc0000;">✕ Revoke my vouch</button>`
        : ""}
    </div>

    <div id="vouchForm" style="display:none; padding:10px; border:1px solid rgba(58,166,85,.3); border-radius:10px; margin-bottom:8px; background:rgba(58,166,85,.04);">
      <div class="muted" style="margin-bottom:6px; font-size:12px;">Issue a VOUCH for this node</div>
      <div style="display:flex; flex-direction:column; gap:8px;">
        <label style="font-size:12px;">Confidence: <span id="vouchConfVal">75</span>%
          <input id="vouchConf" type="range" min="10" max="100" value="75" style="width:100%; margin-top:4px;" oninput="document.getElementById('vouchConfVal').textContent=this.value" />
        </label>
        <input id="vouchNote" placeholder="Note (optional, max 80 chars)" maxlength="80" style="padding:6px 10px; border:1px solid var(--border); border-radius:8px; font-size:12px;" />
        <select id="vouchExpiry" style="padding:6px 10px; border:1px solid var(--border); border-radius:8px; font-size:12px;">
          <option value="168">Expires in 7 days</option>
          <option value="720" selected>Expires in 30 days</option>
          <option value="2160">Expires in 90 days</option>
          <option value="8760">Expires in 1 year</option>
        </select>
        <div style="display:flex; gap:8px; align-items:center;">
          <button id="vouchSubmit" class="btn" style="border-color:#22c55e; color:#22c55e;">Submit vouch</button>
          <div id="vouchMsg" class="muted" style="font-size:12px;"></div>
        </div>
      </div>
    </div>

    <div id="warnForm" style="display:none; padding:10px; border:1px solid rgba(204,119,0,.3); border-radius:10px; margin-bottom:8px; background:rgba(204,119,0,.04);">
      <div class="muted" style="margin-bottom:6px; font-size:12px;">Issue a WARN for this node (requires ≥2 unique warn signers to become FLAGGED)</div>
      <div style="display:flex; flex-direction:column; gap:8px;">
        <input id="warnNote" placeholder="Reason (required, max 80 chars)" maxlength="80" style="padding:6px 10px; border:1px solid var(--border); border-radius:8px; font-size:12px;" />
        <select id="warnExpiry" style="padding:6px 10px; border:1px solid var(--border); border-radius:8px; font-size:12px;">
          <option value="168">Expires in 7 days</option>
          <option value="720" selected>Expires in 30 days</option>
          <option value="2160">Expires in 90 days</option>
        </select>
        <div style="display:flex; gap:8px; align-items:center;">
          <button id="warnSubmit" class="btn" style="border-color:#cc7700; color:#cc7700;">Submit warning</button>
          <div id="warnMsg" class="muted" style="font-size:12px;"></div>
        </div>
      </div>
    </div>

    <div class="sep"></div>
    <h2 style="font-size:14px;margin:0 0 6px 0;">Mini mesh</h2>
    <div>${miniMesh}</div>

    <h2 style="font-size:14px;margin:10px 0 6px 0;">Observed neighbors</h2>
    <div class="muted" style="margin-bottom:6px;">From reticulum beacons (peer-to-peer)</div>
    ${obsRows}

    <div class="kv">
    <div class="muted">node</div>
    <div class="mono">
    ${esc(idHex)}
    <span class="link muted" style="margin-left:8px;" id="copyNode">(copy)</span>
    </div>
    <div class="muted">best</div><div><span class="pill ${bestStatus}">${bestStatus}</span> <span class="muted">(${bestScore})</span></div>
    <div class="muted">kam</div><div>${kam ? "yes" : "no"}</div>
    ${kam ? `<div class="muted">label</div><div>${esc(kam.label || "")}</div>` : ""}
    ${kam ? `<div class="muted">tags</div><div>${
  (() => {
    let zone = "", role = "", svc = [];
    try {
      const meta = JSON.parse(kam.meta_json||"{}");
      zone = meta.zone || "";
      role = (meta.role ?? "") === "" ? "" : String(meta.role);
      svc = meta.svc || [];
    } catch {}
    const parts = [];
    if (zone) parts.push(`<span class="badge">zone:${esc(zone)}</span>`);
    if (role) parts.push(`<span class="badge">role:${esc(role)}</span>`);
    if (svc.length) parts.push(`<span class="badge">svc:${esc(svc.join(","))}</span>`);
    return parts.join(" ") || `<span class="muted">none</span>`;
  })()
  }</div>` : ""}
    ${kam ? `<div class="muted">last_seen</div><div>${tsToLocal(kam.last_seen)}</div>` : ""}
    ${kam ? `<div class="muted">kam_exp</div><div class="muted">${tsToLocal(kam.exp)}</div>` : ""}
  </div>

  <div class="sep"></div>

  <h2 style="font-size:14px;margin:0 0 6px 0;">Trust by service</h2>
  ${trustLines || `<div class="muted">No active trust records for this node.</div>`}

  <h2 style="font-size:14px;margin:10px 0 6px 0;">Evidence timeline (TAMs about this node)</h2>
  <div class="muted" style="margin-bottom:6px;">Shows freshness/expiry to support replay/recency awareness.</div>
  <table>
    <thead><tr><th>Signer</th><th>CNF</th><th>SVC</th><th>TS</th><th>Expiry</th></tr></thead>
    <tbody>${aboutRows || `<tr><td colspan="5" class="muted">None</td></tr>`}</tbody>
  </table>

  <h2 style="font-size:14px;margin:10px 0 6px 0;">Assertions issued by this node</h2>
  <table>
    <thead><tr><th>Subject</th><th>CNF</th><th>SVC</th><th>TS</th><th>Expiry</th></tr></thead>
    <tbody>${issuedRows || `<tr><td colspan="5" class="muted">None</td></tr>`}</tbody>
  </table>

  ${kam && kam.meta_json ? `<h2 style="font-size:14px;margin:10px 0 6px 0;">KAM meta (raw)</h2><pre>${esc(kam.meta_json)}</pre>` : ""}
`;

const pinBtn = body.querySelector("#btnPin");
const saveBtn = body.querySelector("#btnSaveNode");

if (pinBtn) {
  pinBtn.addEventListener("click", () => {
    const next = pinBtn.dataset.pinned === "1" ? "0" : "1";
    pinBtn.dataset.pinned = next;
    pinBtn.textContent = next === "1" ? "Unpin" : "Pin";
  });
}

if (saveBtn) {
  saveBtn.addEventListener("click", async () => {
    pauseAuto();

    const ok = await saveNodeSettings(idHex);

    if (ok) {
      await refreshRcpNodes();
      await openNode(idHex, { silent: true });
    }
  });
}

const btn = document.getElementById("copyNode");
if (btn) {
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(idHex);
      btn.textContent = "(copied)";
      setTimeout(() => btn.textContent = "(copy)", 800);
    } catch {}
  });
}

// Vouch/warn/revoke wiring
const vouchBtn = body.querySelector("#btnVouch");
const warnBtn = body.querySelector("#btnWarn");
const revokeBtn = body.querySelector("#btnRevoke");
const vouchForm = body.querySelector("#vouchForm");
const warnForm = body.querySelector("#warnForm");

if (vouchBtn && vouchForm) {
  vouchBtn.addEventListener("click", () => {
    vouchForm.style.display = vouchForm.style.display === "none" ? "block" : "none";
    if (warnForm) warnForm.style.display = "none";
  });
}

if (warnBtn && warnForm) {
  warnBtn.addEventListener("click", () => {
    warnForm.style.display = warnForm.style.display === "none" ? "block" : "none";
    if (vouchForm) vouchForm.style.display = "none";
  });
}

const vouchSubmit = body.querySelector("#vouchSubmit");
if (vouchSubmit) {
  vouchSubmit.addEventListener("click", async () => {
    const msg = body.querySelector("#vouchMsg");
    const note = body.querySelector("#vouchNote")?.value.trim() || "";
    const conf = Number(body.querySelector("#vouchConf")?.value || 75);
    const expiry = Number(body.querySelector("#vouchExpiry")?.value || 720);
    msg.textContent = "Submitting…";
    const res = await fetch(API + "/tam/issue", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ sub_hex: idHex, claim_type: 0, confidence: conf, note, expiry_hours: expiry }),
    }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));
    if (!res.ok) { msg.textContent = "Error: " + (res.error || "unknown"); return; }
    msg.textContent = "Vouched! Refreshing…";
    await openNode(idHex);
    await refreshSubjects();
  });
}

const warnSubmit = body.querySelector("#warnSubmit");
if (warnSubmit) {
  warnSubmit.addEventListener("click", async () => {
    const msg = body.querySelector("#warnMsg");
    const note = body.querySelector("#warnNote")?.value.trim() || "";
    const expiry = Number(body.querySelector("#warnExpiry")?.value || 720);
    if (!note) { msg.textContent = "Reason is required."; return; }
    msg.textContent = "Submitting…";
    const res = await fetch(API + "/tam/issue", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ sub_hex: idHex, claim_type: 5, confidence: 75, note, expiry_hours: expiry }),
    }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));
    if (!res.ok) { msg.textContent = "Error: " + (res.error || "unknown"); return; }
    msg.textContent = "Warning issued! Refreshing…";
    await openNode(idHex);
    await refreshSubjects();
  });
}

if (revokeBtn) {
  revokeBtn.addEventListener("click", async () => {
    if (!confirm("Revoke your vouch for this node?")) return;
    const res = await fetch(API + "/tam/issue", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ sub_hex: idHex, claim_type: 4, confidence: 100, expiry_hours: 720 }),
    }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));
    if (!res.ok) { alert("Revoke failed: " + (res.error || "unknown")); return; }
    await openNode(idHex);
    await refreshSubjects();
  });
}

// --- Local label override wiring ---
const editBtn = body.querySelector("#btnEditLabel");
const form = body.querySelector("#labelForm");
const msg = body.querySelector("#lfMsg");

editBtn?.addEventListener("click", () => {
  form.style.display = (form.style.display === "none" ? "block" : "none");
});

const dmBtn = body.querySelector("#btnDM");
dmBtn?.addEventListener("click", async () => {
  pauseAuto();

  if (!meshT) {
    alert("DM room create failed: no mesh transport available");
    return;
  }

  const created = await openDmForFabric(meshT.transport, meshNode);
  if (!created || !created.ok) {
    alert("DM room create failed");
    return;
  }

  // focus chat input
  try { document.getElementById("room_text")?.focus(); } catch {}
});

const ovr = data.label_override || {};
body.querySelector("#lfLabel").value = ovr.label || "";
body.querySelector("#lfZone").value  = ovr.zone || "";
body.querySelector("#lfRole").value  = (ovr.role === null || ovr.role === undefined) ? "" : String(ovr.role);

body.querySelector("#lfSave")?.addEventListener("click", async () => {
  const label = body.querySelector("#lfLabel").value.trim();
  const zone  = body.querySelector("#lfZone").value.trim();
  const roleRaw = body.querySelector("#lfRole").value.trim();
  const role = roleRaw === "" ? null : Number(roleRaw);

  msg.textContent = "Saving...";
  const res = await fetch(API + "/label/" + idHex, {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({
      label: label || null,
      zone: zone || null,
      role: Number.isFinite(role) ? role : null
    })
  }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));

  if (!res.ok) {
    msg.textContent = "Error: " + (res.error || "save_failed");
    return;
  }

  msg.textContent = "Saved.";

  // refresh this drawer
  await openNode(idHex);

  // refresh subjects list if you have it
  if (typeof refreshSubjects === "function") {
    await refreshSubjects();
  }
});

  // wire links inside drawer
  body.querySelectorAll("[data-node]").forEach(el => {
    el.addEventListener("click", () => {
      pauseAuto(); // prevent auto-refresh from stomping our selection while we click around
      openNode(el.getAttribute("data-node"));
    });
  });
  } finally {
  IN_OPENNODE = false;
  }
}
function startEvents() {
  const es = new EventSource(API + "/events");

  es.onopen = () => {
    // console.log("SSE open");
  };

  es.onerror = () => {
    // This will fire during reloads/restarts; EventSource auto-reconnects.
    // console.log("SSE error (will retry)");
  };

  es.onmessage = async (ev) => {
    try {
      const evt = JSON.parse(ev.data);
      if (evt.type === "KAM" || evt.type === "TAM" || evt.type === "TRANSPORT" || evt.type === "RCP_NODE" || evt.type === "ROOM" || evt.type === "MSG") {
        await refreshRcpNodes();
        await refreshSubjects();
        await refreshGraph();
        await refreshObservedStats();
        const pinned = getHashNode();
        if (pinned) openNode(pinned);
      }
      if (evt.type === "federation_sync") {
        await refreshRcpNodes();
        await refreshSubjects();
        await refreshGraph();
        const stored = evt.stored || 0;
        if (stored > 0) {
          document.getElementById("status").textContent =
            `Federation synced — ${stored} trust record${stored !== 1 ? "s" : ""} received`;
        }
      }
    } catch {}
  };
}

setInterval(() => {
  if (typeof refreshRcpNodes === "function") {
    refreshRcpNodes().catch(err => console.warn("refreshRcpNodes error", err));
  }
}, 2500);

// Mesh node map refreshes every 30s independently of SSE
setInterval(() => {
  if (typeof refreshMeshNodes === "function") {
    refreshMeshNodes().catch(err => console.warn("refreshMeshNodes error", err));
  }
}, 30000);

// MC Chat refreshes every 30s independently of SSE
setInterval(() => {
  const panel = document.getElementById("panel-mc-chat");
  if (panel && panel.style.display !== "none" && typeof refreshMcChat === "function") {
    refreshMcChat().catch(err => console.warn("refreshMcChat error", err));
  }
}, 30000);

document.getElementById("closeBtn").addEventListener("click", () => {
  document.getElementById("detailBody").innerHTML = "";
  document.getElementById("meshmap").innerHTML =
    `<div class="muted">Select a node to view the mesh map.</div>`;
  clearHash();
});
document.getElementById("btnRoomSend")?.addEventListener("click", () => {
  pauseAuto();
  sendRoomMsg();
});

document.getElementById("room_text")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    pauseAuto();
    sendRoomMsg();
  }
});

document.getElementById("btnRoomCreate")?.addEventListener("click", async () => {
  pauseAuto();
  const rid = (document.getElementById("room_id").value || "").trim();
  const name = (document.getElementById("room_name").value || "").trim() || rid;
  const out = document.getElementById("room_msg");

  if (!rid) { out.textContent = "room_id required"; return; }

  out.textContent = "Creating…";
  const res = await fetch(API + "/rooms", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({ room_id: rid, name, vis: "private" })
  }).then(r => r.json()).catch(e => ({ok:false, error:String(e)}));

  if (!res.ok) {
    out.textContent = "Error: " + (res.error || "create_failed");
    return;
  }

  out.textContent = "Created.";
  await refreshRooms();
  ROOM_SELECTED = rid;
  await openRoom(rid);
  renderRooms();
});
document.addEventListener("input", (e) => {
  if (e.target && e.target.id === "q") {
    SUBJECTS_PAGE = 1;
    renderSubjects();
  }

  if (
    e.target &&
    (
      e.target.id === "q_rcp" ||
      e.target.id === "rcp_filter_pinned" ||
      e.target.id === "rcp_filter_trusted" ||
      e.target.id === "rcp_filter_gateway" ||
      e.target.id === "rcp_filter_stale"
    )
  ) {
    renderRcpNodes();
  }
});
document.addEventListener("change", (e) => {
  if (e.target && e.target.id === "sort") {
    SUBJECTS_PAGE = 1;
    renderSubjects();
  }
});
document.addEventListener("input", (e) => {
  if (e.target && e.target.id === "q_mesh") renderMeshNodes();
});
document.getElementById("mesh_hide_stale")?.addEventListener("change", (e) => {
  pauseAuto();
  MESH_HIDE_STALE = !!e.target.checked;
  renderMeshDirectory();
  renderGpsMap();
});

document.getElementById("mesh_fresh_window")?.addEventListener("change", (e) => {
  pauseAuto();
  MESH_MAX_AGE_SEC = Number(e.target.value || 1800);
  renderMeshDirectory();
  renderGpsMap();
});

document.querySelectorAll("#panel-mesh .mesh-fab-tab").forEach(btn => {
  btn.addEventListener("click", async () => {
    pauseAuto();
    document.querySelectorAll("#panel-mesh .mesh-fab-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    MESH_FABRIC = btn.dataset.fabric || "meshtastic";
    await refreshMeshNodes();
  });
});

document.getElementById("mesh_refresh")?.addEventListener("click", async () => {
  pauseAuto();
  await refreshMeshNodes();
});
document.addEventListener("change", (e) => {
  if (e.target && e.target.id === "sort_mesh") renderMeshNodes();
});
document.getElementById("subjectsPrevBtn")?.addEventListener("click", () => {
  if (SUBJECTS_PAGE > 1) {
    SUBJECTS_PAGE--;
    renderSubjects();
  }
});

document.getElementById("mesh_view_mode")?.addEventListener("change", (e) => {
  pauseAuto();
  MESH_VIEW_MODE = e.target.value || "directory";
  renderMeshDirectory();
  renderGpsMap();
  renderMeshNodes();
});

document.getElementById("subjectsNextBtn")?.addEventListener("click", () => {
  SUBJECTS_PAGE++;
  renderSubjects();
});
function wireDrawerAutoPause() {
  const drawer = document.getElementById("drawer");
  if (!drawer) return;

  // any interaction with the drawer pauses auto refresh
  const bump = () => pauseAuto(10000); // 10s feels good

  drawer.addEventListener("scroll", bump, { passive: true });
  drawer.addEventListener("wheel", bump, { passive: true });
  drawer.addEventListener("mousemove", bump, { passive: true });
  drawer.addEventListener("touchstart", bump, { passive: true });
  drawer.addEventListener("keydown", bump);
  drawer.addEventListener("click", bump);
}

function syncMeshModeFromUI() {
  const sel = document.getElementById("mesh_view_mode");
  MESH_VIEW_MODE = sel?.value || "directory";
}

// ---------------------------------------------------------------------------
// Mesh node floating card
// ---------------------------------------------------------------------------
function showMeshNodeCard(n) {
  const card = document.getElementById("mesh-node-card");
  const body = document.getElementById("mesh-node-card-body");
  if (!card || !body) return;

  const nodeNum = n.node_num;
  const nodeId  = n.node_id;
  const name    = n.long_name || n.short_name || "Unknown";
  const hw      = n.hw_model   || "—";
  const role    = n.role       || "—";
  const hops    = n.hops_away != null ? n.hops_away : "—";
  const snr     = n.snr  != null ? n.snr.toFixed(1) + " dB"  : "—";
  const rssi    = n.rssi != null ? n.rssi + " dBm"            : "—";
  const last    = n.last_heard_ts ? tsToLocal(n.last_heard_ts) : "—";
  const lat     = n.lat != null ? parseFloat(n.lat).toFixed(5) : null;
  const lon     = n.lon != null ? parseFloat(n.lon).toFixed(5) : null;
  const displayId = MESH_FABRIC === "meshcore" ? (nodeId || String(nodeNum))
                  : MESH_FABRIC === "lxmf"     ? (nodeId || "unknown")
                  : `mt:${nodeNum}`;
  const isAdmin = MESH_FABRIC === "meshcore" && role === "ROUTER";

  body.innerHTML = `
    <div style="font-weight:600;font-size:14px;margin-bottom:6px;padding-right:20px;">
      ${esc(name)}${isAdmin ? ' <span class="pill" style="border-color:#22c55e;font-size:10px;vertical-align:middle;color:#22c55e;">ADMIN</span>' : ''}
    </div>
    <div style="font-size:11px;color:var(--muted-col);margin-bottom:10px;word-break:break-all;">${esc(displayId)}</div>
    <div class="kv" style="font-size:12px;gap:4px 8px;">
      <span class="muted">Hardware</span><span>${esc(hw)}</span>
      <span class="muted">Role</span><span>${esc(role)}</span>
      <span class="muted">Hops</span><span>${hops}</span>
      <span class="muted">SNR / RSSI</span><span>${snr} / ${rssi}</span>
      <span class="muted">Last heard</span><span>${last}</span>
      ${lat != null ? `<span class="muted">GPS</span><span>${lat}, ${lon}</span>` : ""}
    </div>
    <button class="btn" id="mesh-card-dm-btn" style="width:100%;margin-top:12px;">💬 Direct Message</button>
  `;

  card.style.display = "";

  document.getElementById("mesh-card-dm-btn")?.addEventListener("click", async () => {
    card.style.display = "none";
    await openDmForFabric(MESH_FABRIC, n);
  });
}

document.getElementById("mesh-node-card-close")?.addEventListener("click", () => {
  document.getElementById("mesh-node-card").style.display = "none";
});

// ---------------------------------------------------------------------------
// Main tab switching
// ---------------------------------------------------------------------------
document.querySelectorAll(".main-tab").forEach(btn => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.tab;
    document.querySelectorAll(".main-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.querySelectorAll(".main-panel").forEach(p => p.style.display = "none");
    const panel = document.getElementById("panel-" + tab);
    if (panel) panel.style.display = "";
    if (tab === "mesh") {
      renderGpsMap();
    }
    if (tab === "flash") {
      flashScanPorts();
      if (!FLASH_RELEASES.length) flashLoadReleases(FLASH_TARGET);
    }
    if (tab === "radio") {
      rcLoadConfig();
      // also pre-fetch meshcore config so switching fabric is instant
      mcLoadConfig && mcLoadConfig();
    }
    if (tab === "global-map") {
      setTimeout(() => { _initGlobalMap(); refreshGlobalMap(); }, 50);
    }
  });
});

// ---------------------------------------------------------------------------
// Flash feature
// ---------------------------------------------------------------------------
let FLASH_TARGET = "meshtastic";
let FLASH_POLL_IV = null;
let FLASH_OFFSET = 0;
let FLASH_RELEASES = [];
let FLASH_ALL_BOARDS = [];
let FLASH_MC_TYPE = "companion_radio_usb";

let HEALTH_RADIOS = [];
let HEALTH_FABRIC = "meshtastic";

document.querySelectorAll("#flash_target_btns .mesh-fab-tab").forEach(btn => {
  btn.addEventListener("click", async () => {
    document.querySelectorAll("#flash_target_btns .mesh-fab-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    FLASH_TARGET = btn.dataset.ftarget || "meshtastic";
    const _ismc = FLASH_TARGET === "meshcore";
    document.getElementById("flash_mc_type_row").style.display = _ismc ? "flex" : "none";
    document.getElementById("flash_full_erase_wrap").style.display = _ismc ? "none" : "flex";
    document.getElementById("flash_mc_erase_note").style.display = _ismc ? "block" : "none";
    if (_ismc) document.getElementById("flash_full_erase").checked = false;
    document.getElementById("flash_board_search_wrap").style.display = "none";
    document.getElementById("flash_stability_note").style.display = "none";
    document.getElementById("flash_asset_note").style.display = "none";
    await flashLoadReleases(FLASH_TARGET);
  });
});

document.querySelectorAll("#flash_mc_type_row .mesh-fab-tab").forEach(btn => {
  btn.addEventListener("click", async () => {
    document.querySelectorAll("#flash_mc_type_row .mesh-fab-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    FLASH_MC_TYPE = btn.dataset.mctype;
    await flashFilterMcReleases();
  });
});

document.getElementById("flash_scan_ports")?.addEventListener("click", flashScanPorts);

// Radio Port Assignment card
function rpRenderPorts(ports, assignedMesh, assignedMc) {
  if (!ports || !ports.length) return;
  const list = document.getElementById("rp_port_list");
  const warn = (ports.length >= 2 && (!assignedMesh || !assignedMc))
    ? `<div style="background:#1a1500;border:1px solid #5a4500;border-radius:8px;padding:8px 10px;margin-bottom:8px;font-size:12px;">
        ⚠️ <b>${ports.length} serial ports detected — please assign each radio below.</b>
       </div>` : "";
  list.innerHTML = warn + ports.map(p => {
    const port = p.port || p;
    const desc = p.desc || port;
    const isMesh = assignedMesh && assignedMesh === port;
    const isMc   = assignedMc   && assignedMc   === port;
    const badge  = isMesh ? ' <span style="color:#1a3a5c;font-weight:600;">[Meshtastic]</span>'
                 : isMc   ? ' <span style="color:#4a9eff;font-weight:600;">[Meshcore]</span>' : "";
    return `<div style="margin-bottom:6px;padding:6px 10px;background:var(--surface2);border-radius:8px;">
      <div style="color:var(--muted-col);font-size:12px;margin-bottom:3px;">${desc}${badge}</div>
      <div style="font-family:monospace;font-size:11px;color:var(--muted-col);margin-bottom:4px;">${port}</div>
      <div style="display:flex;gap:10px;">
        <span style="font-size:11px;color:var(--muted-col);cursor:pointer;text-decoration:underline;"
          onclick="document.getElementById('rp_meshtastic').value='${port}'">[→ Set as Meshtastic]</span>
        <span style="font-size:11px;color:#4a9eff;cursor:pointer;text-decoration:underline;"
          onclick="document.getElementById('rp_meshcore').value='${port}'">[→ Set as Meshcore]</span>
      </div>
    </div>`;
  }).join("");
}

(async () => {
  try {
    const d = await fetch(API + "/admin/radio_ports").then(r => r.json());
    if (d.ok) {
      const mesh = d.ports.meshtastic || "";
      const mc   = d.ports.meshcore   || "";
      document.getElementById("rp_meshtastic").value = mesh;
      document.getElementById("rp_meshcore").value   = mc;
      const mcType = d.ports.meshcore_type || 1;
      const mcTypeSel = document.getElementById("rp_mc_type");
      if (mcTypeSel) mcTypeSel.value = String(mcType);
      // If agent already reported available ports, show them automatically
      if (d.available_ports && d.available_ports.length) {
        rpRenderPorts(d.available_ports, mesh, mc);
      }
    }
  } catch(e) {}
})();

document.getElementById("rp_scan_btn")?.addEventListener("click", async () => {
  const list = document.getElementById("rp_port_list");
  list.textContent = "Scanning…";
  const mc   = document.getElementById("rp_meshcore").value.trim();
  const mesh = document.getElementById("rp_meshtastic").value.trim();
  try {
    // Try agent-reported ports first (works for hosted/Windows); fall back to server-side scan (Pi)
    const rpData = await fetch(API + "/admin/radio_ports").then(r => r.json());
    if (rpData.available_ports && rpData.available_ports.length) {
      rpRenderPorts(rpData.available_ports, mesh, mc);
      return;
    }
    // Pi self-hosted: scan server-side
    const d = await fetch(API + "/flash/ports").then(r => r.json());
    const ports = d.ports || [];
    if (!ports.length) { list.textContent = "No serial ports found."; return; }
    let warn = "";
    if (ports.length >= 2 && (!mc || !mesh)) {
      warn = `<div style="background:#1a1500;border:1px solid #5a4500;border-radius:8px;padding:8px 10px;margin-bottom:8px;font-size:12px;">
        ⚠️ <b>${ports.length} radios detected — assign each radio below, then Save.</b></div>`;
    }
    if (ports.some(p => p.duplicate_id)) {
      warn += `<div style="background:#1a1500;border:1px solid #5a4500;border-radius:8px;padding:8px 10px;margin-bottom:8px;font-size:12px;">
        ⚠️ <b>These radios share the same USB ID.</b> Use ttyUSB paths and keep each radio in the same USB port.</div>`;
    }
    list.innerHTML = warn + ports.map(p => {
      const stablePath = p.by_id || p.port;
      const pathLabel = p.by_id
        ? `<span style="font-family:monospace;font-size:11px;color:#1a3a5c;">${p.by_id}</span> <span class="muted" style="font-size:10px;">(→ ${p.resolved})</span>`
        : `<span style="font-family:monospace;font-size:11px;">${p.port}</span>`;
      return `<div style="margin-bottom:6px;padding:6px 10px;background:var(--surface2);border-radius:8px;">
        <div style="color:var(--muted-col);font-size:12px;margin-bottom:3px;">${p.desc || p.port}</div>
        <div style="margin-bottom:4px;">${pathLabel}</div>
        <div style="display:flex;gap:10px;">
          <span style="font-size:11px;color:var(--muted-col);cursor:pointer;text-decoration:underline;"
            onclick="document.getElementById('rp_meshtastic').value='${stablePath}'">[→ Set as Meshtastic]</span>
          <span style="font-size:11px;color:#4a9eff;cursor:pointer;text-decoration:underline;"
            onclick="document.getElementById('rp_meshcore').value='${stablePath}'">[→ Set as Meshcore]</span>
        </div>
      </div>`;
    }).join("");
  } catch(e) { list.textContent = "Error scanning ports: " + e.message; }
});

document.getElementById("rp_save_btn")?.addEventListener("click", async () => {
  const status = document.getElementById("rp_status");
  const mc   = document.getElementById("rp_meshcore").value.trim();
  const mesh = document.getElementById("rp_meshtastic").value.trim();
  if (mc && mesh && mc.toUpperCase() === mesh.toUpperCase()) {
    status.textContent = "⚠️ Meshtastic and Meshcore cannot share the same port — clear one first.";
    return;
  }
  status.textContent = "Saving…";
  try {
    const d = await fetch(API + "/admin/radio_ports", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({meshcore: mc, meshtastic: mesh,
        meshcore_type: parseInt(document.getElementById("rp_mc_type")?.value || "1")}),
    }).then(r => r.json());
    status.textContent = d.ok ? "✅ Saved — agents will switch to the new ports within a few seconds." : "Error: " + (d.error || "unknown");
  } catch(e) { status.textContent = "Error: " + e.message; }
});
document.getElementById("flash_release")?.addEventListener("change", flashReleaseChanged);
document.getElementById("flash_board_search")?.addEventListener("input", flashFilterBoards);
document.getElementById("flash_asset")?.addEventListener("change", flashAssetChanged);
document.getElementById("flash_start_btn")?.addEventListener("click", flashStart);

async function flashScanPorts() {
  try {
    const d = await fetch(`${API}/flash/ports`).then(r => r.json());
    const sel = document.getElementById("flash_port");
    sel.innerHTML = '<option value="">— select port —</option>';
    (d.ports || []).forEach(p => {
      const o = document.createElement("option");
      o.value = p.port;
      o.textContent = `${p.port}  —  ${p.desc}`;
      sel.appendChild(o);
    });
    if ((d.ports || []).length === 1) sel.value = d.ports[0].port;
    if (!(d.ports || []).length) {
      document.getElementById("flash_status").textContent = "No serial ports found. Is the radio plugged in?";
    }
  } catch(e) {
    console.error("flashScanPorts:", e);
  }
}

async function flashLoadReleases(target) {
  const sel = document.getElementById("flash_release");
  sel.innerHTML = '<option value="">— loading releases —</option>';
  document.getElementById("flash_asset").innerHTML = '<option value="">— select release first —</option>';
  document.getElementById("flash_board_search_wrap").style.display = "none";
  document.getElementById("flash_stability_note").style.display = "none";
  FLASH_RELEASES = [];
  FLASH_ALL_BOARDS = [];
  try {
    const d = await fetch(`${API}/flash/${target}/releases`).then(r => r.json());
    FLASH_RELEASES = d.releases || [];
    if (target === "meshcore") {
      await flashFilterMcReleases();
      return;
    }
    sel.innerHTML = '<option value="">— select release —</option>';
    const stable = FLASH_RELEASES.filter(r => !r.prerelease);
    const pre    = FLASH_RELEASES.filter(r =>  r.prerelease);
    if (stable.length) {
      const og = document.createElement("optgroup");
      og.label = "✅  Stable Releases";
      stable.forEach(rel => {
        const o = document.createElement("option");
        o.value = rel.tag;
        o.textContent = rel.tag + (rel.name ? "  —  " + rel.name : "");
        og.appendChild(o);
      });
      sel.appendChild(og);
    }
    if (pre.length) {
      const og = document.createElement("optgroup");
      og.label = "⚠️  Beta / Pre-release";
      pre.forEach(rel => {
        const o = document.createElement("option");
        o.value = rel.tag;
        o.textContent = rel.tag + (rel.name ? "  —  " + rel.name : "");
        og.appendChild(o);
      });
      sel.appendChild(og);
    }
    // Auto-select first stable, else first pre
    if (stable.length) { sel.value = stable[0].tag; await flashReleaseChanged(); }
    else if (pre.length) { sel.value = pre[0].tag; await flashReleaseChanged(); }
  } catch(e) {
    sel.innerHTML = '<option value="">— error loading releases —</option>';
    console.error("flashLoadReleases:", e);
  }
}

async function flashFilterMcReleases() {
  const sel = document.getElementById("flash_release");
  const typeMap = {
    companion_radio_usb: "companion",
    companion_radio_ble: "companion",
    repeater:            "repeater",
    room_server:         "room_server",
  };
  const wantType = typeMap[FLASH_MC_TYPE] || "companion";
  const filtered = FLASH_RELEASES.filter(r => r.fw_type === wantType);
  sel.innerHTML = '<option value="">— select release —</option>';
  const stable = filtered.filter(r => !r.prerelease);
  const pre    = filtered.filter(r =>  r.prerelease);
  if (stable.length) {
    const og = document.createElement("optgroup");
    og.label = "✅  Stable Releases";
    stable.forEach(rel => {
      const o = document.createElement("option");
      o.value = rel.tag;
      o.textContent = rel.tag + (rel.name ? "  —  " + rel.name : "");
      og.appendChild(o);
    });
    sel.appendChild(og);
  }
  if (pre.length) {
    const og = document.createElement("optgroup");
    og.label = "🌙  Nightly Builds";
    pre.forEach(rel => {
      const o = document.createElement("option");
      o.value = rel.tag;
      o.textContent = rel.tag + (rel.name ? "  —  " + rel.name : "");
      og.appendChild(o);
    });
    sel.appendChild(og);
  }
  document.getElementById("flash_board_search_wrap").style.display = "none";
  document.getElementById("flash_stability_note").style.display = "none";
  document.getElementById("flash_asset").innerHTML = '<option value="">— select release first —</option>';
  if (stable.length) { sel.value = stable[0].tag; await flashReleaseChanged(); }
  else if (pre.length) { sel.value = pre[0].tag; await flashReleaseChanged(); }
}

async function flashReleaseChanged() {
  const sel  = document.getElementById("flash_release");
  const note = document.getElementById("flash_stability_note");
  const searchWrap = document.getElementById("flash_board_search_wrap");
  const assetSel   = document.getElementById("flash_asset");

  assetSel.innerHTML = '<option value="">— loading —</option>';
  searchWrap.style.display = "none";
  document.getElementById("flash_board_search").value = "";
  note.style.display = "none";

  const tag = sel.value;
  if (!tag) {
    assetSel.innerHTML = '<option value="">— select release first —</option>';
    return;
  }

  const rel = FLASH_RELEASES.find(r => r.tag === tag);
  if (!rel) return;

  // Stability banner
  if (rel.prerelease) {
    const msg = FLASH_TARGET === "meshcore"
      ? "🌙 Nightly build — may be unstable. Recommended for testing or if you know your device."
      : "⚠️ Beta / pre-release — may contain bugs. Use a Stable release for production nodes.";
    note.textContent = msg;
    note.style.cssText = "display:block; font-size:11px; padding:6px 10px; border-radius:8px; background:#2a2000; border:1px solid #f59e0b; color:#f59e0b; margin-top:2px;";
  } else {
    note.textContent = "✅ Stable release.";
    note.style.cssText = "display:block; font-size:11px; padding:6px 10px; border-radius:8px; background:#1a3a1a; border:1px solid #22c55e; color:#22c55e; margin-top:2px;";
  }

  if (FLASH_TARGET === "meshtastic") {
    await flashLoadBoards(tag);
  } else {
    // Meshcore — filter by fw_subtype, load into FLASH_ALL_BOARDS, show search
    const matchedAssets = (rel.assets || []).filter(a => a.fw_subtype === FLASH_MC_TYPE);
    FLASH_ALL_BOARDS = matchedAssets.map(a => ({
      board:          a.board,
      display_name:   a.display_name,
      url:            a.url,
      flash_addr:     a.merged ? "0x0" : "0x10000",
      platform_label: a.merged ? "Full Flash" : "App Only",
      zip_entry:      "",
      factory_parts:  [],
    }));
    searchWrap.style.display = "";
    document.getElementById("flash_board_count").textContent =
      `${FLASH_ALL_BOARDS.length} boards available`;
    document.getElementById("flash_board_search").value = "";
    flashFilterBoards();
  }
}

async function flashLoadBoards(tag) {
  const assetSel   = document.getElementById("flash_asset");
  const searchWrap = document.getElementById("flash_board_search_wrap");
  assetSel.innerHTML = '<option value="">— fetching board list —</option>';
  searchWrap.style.display = "none";
  FLASH_ALL_BOARDS = [];
  try {
    const d = await fetch(`${API}/flash/meshtastic/${tag}/boards`).then(r => r.json());
    if (!d.ok) throw new Error(d.error || "board fetch failed");
    FLASH_ALL_BOARDS = d.boards || [];
    searchWrap.style.display = "";
    document.getElementById("flash_board_count").textContent = `${FLASH_ALL_BOARDS.length} boards available`;
    flashFilterBoards();
  } catch(e) {
    assetSel.innerHTML = '<option value="">— error fetching boards —</option>';
    console.error("flashLoadBoards:", e);
  }
}

function flashFilterBoards() {
  const q = (document.getElementById("flash_board_search").value || "").toLowerCase().trim();
  const assetSel = document.getElementById("flash_asset");
  const filtered = q
    ? FLASH_ALL_BOARDS.filter(b =>
        b.board.toLowerCase().includes(q) ||
        b.display_name.toLowerCase().includes(q) ||
        b.platform_label.toLowerCase().includes(q)
      )
    : FLASH_ALL_BOARDS;

  assetSel.innerHTML = '<option value="">— select your board —</option>';
  // Group by platform
  const platforms = [...new Set(filtered.map(b => b.platform_label))].sort();
  platforms.forEach(plat => {
    const og = document.createElement("optgroup");
    og.label = plat;
    filtered.filter(b => b.platform_label === plat).forEach(b => {
      const o = document.createElement("option");
      o.value = b.url;
      o.dataset.flashAddr = b.flash_addr;
      o.dataset.zipEntry = b.zip_entry || "";
      o.dataset.factoryParts = JSON.stringify(b.factory_parts || []);
      o.textContent = b.display_name;
      og.appendChild(o);
    });
    assetSel.appendChild(og);
  });

  document.getElementById("flash_board_count").textContent =
    `${filtered.length} of ${FLASH_ALL_BOARDS.length} boards` + (q ? ` matching "${q}"` : "");
}

function flashAssetChanged() {
  const sel  = document.getElementById("flash_asset");
  const opt  = sel.options[sel.selectedIndex];
  const note = document.getElementById("flash_asset_note");
  const name = opt?.textContent || "";
  const addrEl = document.getElementById("flash_addr");

  if (!opt?.value) { note.style.display = "none"; return; }

  // Auto-set flash address
  if (opt.dataset.flashAddr) {
    addrEl.value = opt.dataset.flashAddr;
  } else if (name.includes("[full flash]")) {
    addrEl.value = "0x0";
  } else {
    addrEl.value = "0x10000";
  }

  // Advisory note
  if (name.includes("[full flash]")) {
    note.textContent = "Full flash (bootloader + app combined) — flashes at 0x0. Use this for first-time installs.";
    note.style.display = "";
  } else if (FLASH_TARGET === "meshcore" && opt?.value) {
    note.textContent = "App-only bin. For a first-time install on a stock device, pick the [full flash] variant from the list instead.";
    note.style.display = "";
  } else {
    note.style.display = "none";
  }
}

async function flashStart() {
  const port      = document.getElementById("flash_port").value;
  const assetUrl  = document.getElementById("flash_asset").value;
  const file      = document.getElementById("flash_file").files[0];
  const addr      = document.getElementById("flash_addr").value || "0x0";
  const baud      = parseInt(document.getElementById("flash_baud").value) || 460800;
  const fullErase = !!document.getElementById("flash_full_erase")?.checked;

  if (!port) { alert("Select a serial port first."); return; }
  if (!assetUrl && !file) { alert("Select a device/board or upload a .bin file."); return; }

  document.getElementById("flash_output").textContent = "";
  document.getElementById("flash_status").textContent = "Starting flash...";
  FLASH_OFFSET = 0;

  try {
    let resp;
    if (file) {
      const fd = new FormData();
      fd.append("port", port);
      fd.append("flash_addr", addr);
      fd.append("baud", String(baud));
      fd.append("file", file);
      resp = await fetch(`${API}/flash/upload`, { method: "POST", body: fd });
    } else {
      const flashOpt = document.getElementById("flash_asset").options[
        document.getElementById("flash_asset").selectedIndex];
      const zipEntry = flashOpt?.dataset?.zipEntry || "";
      const factoryParts = JSON.parse(flashOpt?.dataset?.factoryParts || "[]");
      resp = await fetch(`${API}/flash/start`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({port, firmware_url: assetUrl, flash_addr: addr, baud, zip_entry: zipEntry, full_erase: fullErase, factory_parts: factoryParts}),
      });
    }
    const d = await resp.json();
    if (!d.ok) {
      document.getElementById("flash_status").textContent = "Error: " + (d.error || "unknown");
      return;
    }
    startFlashPoll();
  } catch(e) {
    document.getElementById("flash_status").textContent = "Error: " + e.message;
  }
}

function startFlashPoll() {
  if (FLASH_POLL_IV) clearTimeout(FLASH_POLL_IV);
  FLASH_POLL_IV = setTimeout(pollFlashOutput, 500);
}

async function pollFlashOutput() {
  FLASH_POLL_IV = null;
  try {
    const d = await fetch(`${API}/flash/output?since=${FLASH_OFFSET}`).then(r => r.json());
    if (d.lines && d.lines.length) {
      const pre = document.getElementById("flash_output");
      d.lines.forEach(line => { pre.textContent += line + "\n"; });
      pre.scrollTop = pre.scrollHeight;
      FLASH_OFFSET = d.total;
    }
    if (!d.running && FLASH_OFFSET >= d.total) {
      document.getElementById("flash_status").textContent = "Done.";
      return;
    }
    FLASH_POLL_IV = setTimeout(pollFlashOutput, 500);
  } catch(e) {
    console.error("pollFlashOutput:", e);
    FLASH_POLL_IV = setTimeout(pollFlashOutput, 1000);
  }
}

// Federation widget
async function updateFedStatus() {
  try {
    const st = await fetch(API + "/federation/status").then(r => r.json());
    const el = document.getElementById("fedStatus");
    if (!el) return;
    if (!st.relay_url) {
      el.textContent = "No relay configured.";
      return;
    }
    const dot = st.healthy ? "🟢" : "🔴";
    const ago = st.last_sync_ts > 0 ? `synced ${tsAgo(st.last_sync_ts)}` : "never synced";
    el.textContent = `${dot} ${ago}${st.last_error ? " · " + st.last_error : ""}`;
    // Show tier badge if known
    if (st.tier) {
      const badge = document.getElementById("fedTierBadge");
      if (badge) {
        badge.textContent = st.tier.toUpperCase();
        badge.style.display = "";
        badge.style.background = st.tier === "paid" ? "#e3f2fd" : "#e8f5e9";
        badge.style.color      = st.tier === "paid" ? "#1565c0" : "#2e7d32";
        badge.style.border     = st.tier === "paid" ? "1px solid #90caf9" : "1px solid #a5d6a7";
      }
    }
  } catch {}
}

function tsAgo(ts) {
  const d = Math.floor(Date.now()/1000) - ts;
  if (d < 60) return d + "s ago";
  if (d < 3600) return Math.floor(d/60) + "m ago";
  return Math.floor(d/3600) + "h ago";
}

document.getElementById("fedSaveBtn")?.addEventListener("click", async () => {
  const url = document.getElementById("fedRelayUrl")?.value.trim() || "";
  const key = document.getElementById("fedApiKey")?.value.trim() || "";
  await fetch(API + "/federation/config", {
    method: "PUT",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({ relay_url: url, api_key: key, auto_sync_minutes: 30 }),
  }).catch(() => {});
  updateFedStatus();
});

document.getElementById("fedSyncBtn")?.addEventListener("click", async () => {
  const el = document.getElementById("fedStatus");
  if (el) el.textContent = "Syncing…";
  const res = await fetch(API + "/federation/sync", { method: "POST" })
    .then(r => r.json()).catch(e => ({ok:false, error:String(e)}));
  if (el) el.textContent = res.ok ? `Synced: ${res.stored} new TAM(s)` : "Error: " + (res.error || "unknown");
  if (res.ok) { await refreshSubjects(); }
});

loadAll();
startEvents();

// ── Radio Settings ────────────────────────────────────────────────────────────

// Meshtastic protobuf enum integer→string maps (in case serializer returns ints)
const RC_REGION_MAP = {
  0:'UNSET',1:'US',2:'EU_433',3:'EU_868',4:'CN',5:'JP',6:'ANZ',7:'ANZ_433',
  8:'KR',9:'TW',10:'RU',11:'IN',12:'NZ_865',13:'TH',14:'UA_433',15:'UA_868',
  16:'MY_433',17:'MY_919',18:'SG_923',19:'KZ_433',20:'KZ_863',21:'BR_902',
  22:'PH_433',23:'PH_868',24:'PH_915',25:'NP_865',26:'LORA_24',
};
const RC_PRESET_MAP = {
  0:'LONG_FAST',1:'LONG_SLOW',2:'VERY_LONG_SLOW',3:'MEDIUM_SLOW',
  4:'MEDIUM_FAST',5:'SHORT_SLOW',6:'SHORT_FAST',7:'SHORT_TURBO',
};
const RC_ROLE_MAP = {
  0:'CLIENT',1:'CLIENT_MUTE',2:'CLIENT_HIDDEN',3:'TRACKER',4:'SENSOR',
  5:'TAK',6:'CLIENT_BASE',7:'TAK_TRACKER',8:'ROUTER',9:'ROUTER_LATE',
  10:'REPEATER',11:'LOST_AND_FOUND',
};
const RC_REBROADCAST_MAP = {
  0:'ALL',1:'ALL_SKIP_DECODING',2:'LOCAL_ONLY',3:'KNOWN_ONLY',
  4:'NONE',5:'CORE_PORTNUMS_ONLY',
};
const RC_CHANNEL_ROLE_MAP = {0:'DISABLED',1:'PRIMARY',2:'SECONDARY'};

function rcEnum(val, map) {
  if (typeof val === 'string' && val) return val;
  if (typeof val === 'number') return map[val] || null;
  return null;
}

function rcSetDropdown(id, val, map, fallback) {
  const el = document.getElementById(id);
  if (!el) return;
  const v = rcEnum(val, map) || fallback || '';
  el.value = v;
  // If value didn't match any option, log for debugging
  if (el.value !== v) console.warn(`rcSetDropdown: "${v}" not found in #${id}`);
}

let _rcConfig = null;  // last loaded config from server

function rcSetStatus(msg, color) {
  const el = document.getElementById("rc_status_line");
  if (el) { el.textContent = msg; el.style.color = color || "#666"; }
}

function rcPopulateForm(cfg) {
  if (!cfg) { rcSetStatus("No config available — is the agent connected?", "#888"); return; }

  const lora = cfg.lora || {};
  const dev  = cfg.device || {};
  const user = cfg.user || {};

  // LoRa — use rcSetDropdown to handle both string names and integer values
  rcSetDropdown("rc_region",       lora.region,       RC_REGION_MAP, "UNSET");
  // proto field is hop_limit in newer versions, max_hops in some older ones
  const _hops = lora.hop_limit ?? lora.max_hops ?? 3;
  rcSetDropdown("rc_max_hops", _hops, {1:'1',2:'2',3:'3',4:'4',5:'5',6:'6',7:'7'}, "3");
  const usePreset = document.getElementById("rc_use_preset");
  if (usePreset) usePreset.checked = !!lora.use_preset;
  rcSetDropdown("rc_modem_preset", lora.modem_preset, RC_PRESET_MAP, "LONG_FAST");
  const txPow = document.getElementById("rc_tx_power");
  if (txPow) txPow.value = lora.tx_power ?? 0;
  const txEn = document.getElementById("rc_transmit_enabled");
  // proto field is tx_enabled in older versions, transmit_enabled in newer ones
  const txVal = lora.transmit_enabled ?? lora.tx_enabled ?? true;
  if (txEn) txEn.checked = txVal !== false && txVal !== 0;
  const ignoreMqtt = document.getElementById("rc_ignore_mqtt");
  if (ignoreMqtt) ignoreMqtt.checked = !!(lora.ignore_mqtt);
  const okMqtt = document.getElementById("rc_ok_to_mqtt");
  if (okMqtt) okMqtt.checked = !!(lora.ok_to_mqtt);
  rcTogglePresetRows(!!lora.use_preset);

  // Device
  rcSetDropdown("rc_role",             dev.role,             RC_ROLE_MAP,       "CLIENT");
  rcSetDropdown("rc_rebroadcast_mode", dev.rebroadcast_mode, RC_REBROADCAST_MAP,"ALL");

  // User
  const ln = document.getElementById("rc_long_name");
  if (ln) ln.value = user.long_name || "";
  const sn = document.getElementById("rc_short_name");
  if (sn) sn.value = user.short_name || "";
  const lic = document.getElementById("rc_is_licensed");
  if (lic) lic.checked = !!user.is_licensed;

  // Channels
  rcRenderChannels(cfg.channels || []);
}

function rcTogglePresetRows(usePreset) {
  const pr = document.getElementById("rc_preset_row");
  const mr = document.getElementById("rc_manual_row");
  if (pr) pr.style.display = usePreset ? "" : "none";
  if (mr) mr.style.display = usePreset ? "none" : "";
}

document.getElementById("rc_use_preset")?.addEventListener("change", e => {
  rcTogglePresetRows(e.target.checked);
});

function rcRenderChannels(channels) {
  const container = document.getElementById("rc_channels_list");
  if (!container) return;
  if (!channels || !channels.length) {
    container.innerHTML = '<div class="muted" style="font-size:12px;">No channel data — connect radio and refresh.</div>';
    return;
  }
  container.innerHTML = channels.map(ch => {
    const idx      = ch.index ?? 0;
    const role     = rcEnum(ch.role, RC_CHANNEL_ROLE_MAP) || "DISABLED";
    const settings = ch.settings || {};
    const name     = settings.name || "";
    const psk      = settings.psk || "";
    let pskLabel   = 'None (unencrypted)';
    if (psk === 'AQ==') pskLabel = 'Default Meshtastic key';
    else if (psk)       pskLabel = `Custom (${Math.round(atob(psk).length * 1)} bytes)`;
    const isPrimary = role === "PRIMARY";
    return `
      <div class="rc-section" style="border:1px solid var(--border); border-radius:10px; padding:12px; margin-bottom:10px;">
        <div class="rc-section-title" style="border:none; padding:0; margin-bottom:10px;">
          Channel ${idx}${isPrimary ? ' — Primary' : ''}
        </div>
        <div class="rc-row">
          <label>Name</label>
          <input type="text" id="rch${idx}_name" value="${esc(name)}" maxlength="11"
                 placeholder="(none)" class="rc-select" style="width:140px;">
          <span class="rc-hint">Up to 11 chars</span>
        </div>
        <div class="rc-row">
          <label>Role</label>
          <select id="rch${idx}_role" class="rc-select">
            <option value="PRIMARY"   ${role==="PRIMARY"  ?"selected":""}>Primary</option>
            <option value="SECONDARY" ${role==="SECONDARY"?"selected":""}>Secondary</option>
            <option value="DISABLED"  ${role==="DISABLED" ?"selected":""}>Disabled</option>
          </select>
        </div>
        <div class="rc-row">
          <label>Encryption</label>
          <span style="font-size:11px; color:${psk?"#059669":"#9ca3af"};">${esc(pskLabel)}</span>
        </div>
        <div class="rc-row">
          <label>Uplink to MQTT</label>
          <label class="toggle">
            <input type="checkbox" id="rch${idx}_uplink" ${settings.uplink_enabled?"checked":""}>
            <span class="slider"></span>
          </label>
        </div>
        <div class="rc-row">
          <label>Downlink from MQTT</label>
          <label class="toggle">
            <input type="checkbox" id="rch${idx}_downlink" ${settings.downlink_enabled?"checked":""}>
            <span class="slider"></span>
          </label>
        </div>
      </div>`;
  }).join("");
}

async function rcLoadConfig() {
  rcSetStatus("Loading...", "#888");
  try {
    const data = await fetch(`${API}/admin/radio_config/meshtastic`).then(r => r.json());
    if (!data.ok || !data.config) {
      rcSetStatus("No config cached — agent not yet connected or radio not online.", "#888");
      return;
    }
    _rcConfig = data.config;
    rcPopulateForm(_rcConfig);
    const ago = data.updated_ts ? Math.round((Date.now()/1000 - data.updated_ts)) : null;
    rcSetStatus(ago !== null ? `Last updated ${ago}s ago` : "Loaded", "#2a8b45");
  } catch(e) {
    rcSetStatus("Error loading config: " + e, "#cc4444");
  }
}

document.getElementById("rc_refresh_btn")?.addEventListener("click", rcLoadConfig);

document.getElementById("rc_save_btn")?.addEventListener("click", async () => {
  const channels = [];
  // Collect all rendered channel rows
  document.querySelectorAll("[id^='rch'][id$='_name']").forEach(el => {
    const idx = parseInt(el.id.replace("rch","").replace("_name",""));
    if (isNaN(idx)) return;
    channels.push({
      index: idx,
      role: document.getElementById(`rch${idx}_role`)?.value || "DISABLED",
      settings: {
        name:              (document.getElementById(`rch${idx}_name`)?.value || "").trim(),
        uplink_enabled:    !!(document.getElementById(`rch${idx}_uplink`)?.checked),
        downlink_enabled:  !!(document.getElementById(`rch${idx}_downlink`)?.checked),
      },
    });
  });

  const payload = {
    lora: {
      region:           document.getElementById("rc_region")?.value        || "UNSET",
      hop_limit:        parseInt(document.getElementById("rc_max_hops")?.value) || 3,
      use_preset:       !!(document.getElementById("rc_use_preset")?.checked),
      modem_preset:     document.getElementById("rc_modem_preset")?.value  || "LONG_FAST",
      tx_power:         parseInt(document.getElementById("rc_tx_power")?.value) || 0,
      tx_enabled:       !!(document.getElementById("rc_transmit_enabled")?.checked),
      ignore_mqtt:      !!(document.getElementById("rc_ignore_mqtt")?.checked),
      ok_to_mqtt:       !!(document.getElementById("rc_ok_to_mqtt")?.checked),
    },
    device: {
      role:              document.getElementById("rc_role")?.value            || "CLIENT",
      rebroadcast_mode:  document.getElementById("rc_rebroadcast_mode")?.value || "ALL",
    },
    user: {
      long_name:   (document.getElementById("rc_long_name")?.value  || "").trim(),
      short_name:  (document.getElementById("rc_short_name")?.value || "").trim().toUpperCase().slice(0,4),
      is_licensed: !!(document.getElementById("rc_is_licensed")?.checked),
    },
    channels,
  };

  rcSetStatus("Queuing config update...", "#888");
  try {
    const r = await fetch(`${API}/admin/radio_config/meshtastic/pending`, {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload),
    }).then(r => r.json());
    if (r.ok) {
      rcSetStatus("✅ Queued — agent will apply within 10 seconds. Radio may reconnect.", "#2a8b45");
    } else {
      rcSetStatus("Error queuing: " + JSON.stringify(r), "#cc4444");
    }
  } catch(e) {
    rcSetStatus("Error: " + e, "#cc4444");
  }
});

// Radio sub-tab switching
document.querySelectorAll(".radio-sub-tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".radio-sub-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    ["lora","device","channels"].forEach(t => {
      const el = document.getElementById("rc-sub-" + t);
      if (el) el.style.display = (t === btn.dataset.rtab) ? "" : "none";
    });
  });
});

// ===== Radio fabric selector =====
document.querySelectorAll(".radio-fab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".radio-fab-btn").forEach(b => {
      b.style.background = "white"; b.style.color = "#333";
    });
    btn.style.background = "#1a1a2e"; btn.style.color = "white";
    const fab = btn.dataset.rfab;
    document.getElementById("rc-fab-meshtastic").style.display = fab === "meshtastic" ? "" : "none";
    document.getElementById("rc-fab-meshcore").style.display   = fab === "meshcore"   ? "" : "none";
    if (fab === "meshcore") mcLoadConfig();
    else rcLoadConfig();
  });
});

// ===== Meshcore sub-tab switching =====
const _MC_ALL_PANELS = ["identity","radio","routing","device","room-settings","room-clients","room-messages"];
document.querySelectorAll(".mc-sub-tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".mc-sub-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    const target = btn.dataset.mctab;
    _MC_ALL_PANELS.forEach(t => {
      const el = document.getElementById("mc-sub-" + t);
      if (el) el.style.display = (t === target) ? "" : "none";
    });
    if (target === "identity" && _mcPosMap) {
      setTimeout(() => _mcPosMap.invalidateSize(), 50);
    }
    if (target === "room-clients")  refreshMcRoomClients();
    if (target === "room-messages") refreshMcRoomMessages();
  });
});

// ===== Meshcore position map =====
let _mcPosMap = null;
let _mcPosMarker = null;

function mcInitPosMap(lat, lon) {
  if (!window.L) return;
  const hasPos = lat != null && lon != null && (lat !== 0 || lon !== 0);
  const cLat   = hasPos ? lat : 39.8283;
  const cLon   = hasPos ? lon : -98.5795;
  const zoom   = hasPos ? 10 : 3;

  if (!_mcPosMap) {
    _mcPosMap = L.map("mc-pos-map", {zoomControl: true, attributionControl: false})
                 .setView([cLat, cLon], zoom);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom:18}).addTo(_mcPosMap);

    _mcPosMap.on("click", e => {
      const p = e.latlng;
      document.getElementById("mc_lat").value = p.lat.toFixed(6);
      document.getElementById("mc_lon").value = p.lng.toFixed(6);
      if (_mcPosMarker) _mcPosMarker.setLatLng(p);
      else {
        _mcPosMarker = L.marker(p, {draggable:true}).addTo(_mcPosMap);
        _mcPosMarker.on("dragend", ev => {
          const q = ev.target.getLatLng();
          document.getElementById("mc_lat").value = q.lat.toFixed(6);
          document.getElementById("mc_lon").value = q.lng.toFixed(6);
        });
      }
    });
  } else {
    _mcPosMap.setView([cLat, cLon], zoom);
  }

  if (hasPos) {
    if (_mcPosMarker) _mcPosMarker.setLatLng([lat, lon]);
    else {
      _mcPosMarker = L.marker([lat, lon], {draggable:true}).addTo(_mcPosMap);
      _mcPosMarker.on("dragend", ev => {
        const q = ev.target.getLatLng();
        document.getElementById("mc_lat").value = q.lat.toFixed(6);
        document.getElementById("mc_lon").value = q.lng.toFixed(6);
      });
    }
  }

  // Leaflet needs a size hint when revealed inside a hidden panel
  setTimeout(() => _mcPosMap && _mcPosMap.invalidateSize(), 100);
}

// Sync typed lat/lon → map marker
["mc_lat","mc_lon"].forEach(id => {
  document.getElementById(id)?.addEventListener("change", () => {
    const lat = parseFloat(document.getElementById("mc_lat")?.value);
    const lon = parseFloat(document.getElementById("mc_lon")?.value);
    if (!isNaN(lat) && !isNaN(lon)) mcInitPosMap(lat, lon);
  });
});

// ===== Meshcore config load =====
const MC_ADV_TYPE_MAP = {0:"NONE", 1:"CLIENT", 2:"REPEATER", 3:"ROOM SERVER", 4:"SENSOR"};

function mcSetStatus(msg, color) {
  const el = document.getElementById("mc_status_line");
  if (el) { el.textContent = msg; el.style.color = color || ""; }
}

function mcSetBwDropdown(val) {
  const el = document.getElementById("mc_bw");
  if (!el || val == null) return;
  const opts  = Array.from(el.options).map(o => parseFloat(o.value));
  const target = parseFloat(val);
  const closest = opts.reduce((a, b) => Math.abs(b - target) < Math.abs(a - target) ? b : a);
  el.value = String(closest);
}

async function mcLoadConfig() {
  mcSetStatus("Loading...", "#888");
  try {
    const data = await fetch(`${API}/admin/radio_config/meshcore`).then(r => r.json());
    if (!data.ok || !data.config) {
      mcSetStatus("No config cached — Meshcore agent not yet connected or radio not online.", "#888");
      return;
    }
    const cfg = data.config;
    const ts  = data.updated_ts ? new Date(data.updated_ts * 1000).toLocaleTimeString() : "?";
    const el  = id => document.getElementById(id);

    // Identity
    const id = cfg.identity || {};
    if (el("mc_name"))    el("mc_name").value    = id.name || "";
    if (el("mc_pubkey"))  el("mc_pubkey").textContent = id.public_key || "—";
    const advType = MC_ADV_TYPE_MAP[id.adv_type] || String(id.adv_type ?? "—");
    if (el("mc_adv_type")) el("mc_adv_type").textContent = advType;
    const lat = id.lat ?? null, lon = id.lon ?? null;
    if (el("mc_lat"))  el("mc_lat").value  = lat != null ? lat : "";
    if (el("mc_lon"))  el("mc_lon").value  = lon != null ? lon : "";
    if (el("mc_adv_loc")) el("mc_adv_loc").checked = !!(id.adv_loc_policy);

    // Show/hide type-specific sections
    const advTypeNum = Number(id.adv_type ?? 1);
    const isCompanion = advTypeNum === 1 || advTypeNum === 0;
    const isRepeater  = advTypeNum === 2;
    const isRoom      = advTypeNum === 3;

    // Device type banners
    const repBanner  = document.getElementById("mc-banner-repeater");
    const roomBanner = document.getElementById("mc-banner-room");
    if (repBanner)  repBanner.style.display  = isRepeater ? "" : "none";
    if (roomBanner) roomBanner.style.display = isRoom     ? "" : "none";

    // Repeater stats populated after adv is declared below

    // Sub-tab visibility: hide identity/device for repeater; show room tabs for room server
    const identityTab = document.querySelector('.mc-sub-tab[data-mctab="identity"]');
    const deviceTab   = document.querySelector('.mc-sub-tab[data-mctab="device"]');
    if (identityTab) identityTab.style.display = isRepeater ? "none" : "";
    if (deviceTab)   deviceTab.style.display   = isRepeater ? "none" : "";
    document.querySelectorAll(".mc-room-tab").forEach(t => t.style.display = isRoom ? "" : "none");

    // If repeater and identity tab is active, switch to radio tab
    if (isRepeater) {
      const activeTab = document.querySelector('.mc-sub-tab.active');
      if (!activeTab || activeTab.dataset.mctab === "identity" || activeTab.dataset.mctab === "device") {
        document.querySelector('.mc-sub-tab[data-mctab="radio"]')?.click();
      }
    }

    document.querySelectorAll(".mc-room-only").forEach(e => e.style.display = isRoom ? "" : "none");

    // Radio
    const rad = cfg.radio || {};
    if (el("mc_freq"))     el("mc_freq").value     = rad.freq ?? "";
    mcSetBwDropdown(rad.bw);
    if (el("mc_sf"))       el("mc_sf").value        = String(rad.sf ?? 7);
    if (el("mc_cr"))       el("mc_cr").value        = String(rad.cr ?? 5);
    if (el("mc_tx_power")) el("mc_tx_power").value  = rad.tx_power ?? "";
    if (el("mc_max_tx_power") && rad.max_tx_power)
      el("mc_max_tx_power").textContent = `(max: ${rad.max_tx_power} dBm)`;

    // Advanced (binary protocol fields)
    const adv = cfg.advanced || {};
    // Repeater stats (needs adv to be declared first)
    if (isRepeater) {
      if (el("mc_rep_airtime")) el("mc_rep_airtime").textContent = (adv.airtime_factor != null) ? adv.airtime_factor : "—";
      if (el("mc_rep_rxdelay")) el("mc_rep_rxdelay").textContent = (adv.rx_delay != null) ? adv.rx_delay : "—";
    }
    if (el("mc_multi_acks"))     el("mc_multi_acks").checked     = !!(adv.multi_acks);
    if (el("mc_path_hash_mode")) el("mc_path_hash_mode").value   = String(adv.path_hash_mode ?? 0);
    if (el("mc_manual_add"))     el("mc_manual_add").checked     = !!(adv.manual_add_contacts);
    if (el("mc_tel_base"))       el("mc_tel_base").value         = String(adv.telemetry_mode_base ?? 0);
    if (el("mc_tel_loc"))        el("mc_tel_loc").value          = String(adv.telemetry_mode_loc  ?? 0);
    if (el("mc_tel_env"))        el("mc_tel_env").value          = String(adv.telemetry_mode_env  ?? 0);

    // CLI vars (routing + device)
    const cv = cfg.cli_vars || {};
    if (el("mc_loop_detect"))         el("mc_loop_detect").value           = cv["loop.detect"]          || "off";
    if (el("mc_txdelay"))             el("mc_txdelay").value               = cv["txdelay"]              ?? "";
    if (el("mc_direct_txdelay"))      el("mc_direct_txdelay").value        = cv["direct.txdelay"]       ?? "";
    if (el("mc_dutycycle"))           el("mc_dutycycle").value             = cv["dutycycle"]            ?? "";
    if (el("mc_flood_max"))           el("mc_flood_max").value             = cv["flood.max"]            ?? "";
    if (el("mc_advert_interval"))     el("mc_advert_interval").value       = cv["advert.interval"]      ?? "";
    if (el("mc_flood_advert_interval")) el("mc_flood_advert_interval").value = cv["flood.advert.interval"] ?? "";
    if (el("mc_powersaving"))         el("mc_powersaving").checked         = cv["powersaving"] === "on";
    if (el("mc_allow_read_only"))     el("mc_allow_read_only").checked     = cv["allow.read.only"] === "on";
    const hasBridge = cv["bridge.type"] && cv["bridge.type"] !== "none";
    document.querySelectorAll(".mc-bridge-only").forEach(e => e.style.display = hasBridge ? "" : "none");
    if (el("mc_bridge_enabled"))      el("mc_bridge_enabled").checked      = cv["bridge.enabled"] === "on";

    // Room server-specific fields
    if (el("mc_room_password"))  el("mc_room_password").value   = cv["room.password"]   || cv["password"]       || "";
    if (el("mc_admin_password")) el("mc_admin_password").value  = cv["admin.password"]  || cv["room.admin"]     || "";
    if (el("mc_allow_read_only2")) el("mc_allow_read_only2").checked = cv["allow.read.only"] === "on";

    // If room server, trigger a client count refresh
    if (isRoom) refreshMcRoomClients();

    // Init position map after panel is visible
    setTimeout(() => mcInitPosMap(lat, lon), 50);

    mcSetStatus(`Loaded at ${ts}`, "#2a8b45");
  } catch(e) {
    mcSetStatus("Error: " + e, "#cc4444");
  }
}

document.getElementById("mc_refresh_btn")?.addEventListener("click", mcLoadConfig);

// ===== Meshcore config save =====
document.getElementById("mc_save_btn")?.addEventListener("click", async () => {
  const el  = id => document.getElementById(id);
  const num = (id, fb) => { const v = parseFloat(el(id)?.value); return isNaN(v) ? fb : v; };
  const int = (id, fb) => { const v = parseInt(el(id)?.value);   return isNaN(v) ? fb : v; };
  const str = id => (el(id)?.value || "").trim();

  // CLI vars — only include fields the user has touched (non-empty)
  const cli_vars = {};
  const addCli = (key, id, transform) => {
    const raw = el(id)?.value;
    if (raw !== null && raw !== undefined && raw !== "") {
      cli_vars[key] = transform ? transform(raw) : raw;
    }
  };
  addCli("loop.detect",            "mc_loop_detect",           v => v);
  addCli("txdelay",                "mc_txdelay",               v => parseFloat(v));
  addCli("direct.txdelay",         "mc_direct_txdelay",        v => parseFloat(v));
  addCli("dutycycle",              "mc_dutycycle",             v => parseInt(v));
  addCli("flood.max",              "mc_flood_max",             v => parseInt(v));
  addCli("advert.interval",        "mc_advert_interval",       v => parseInt(v));
  addCli("flood.advert.interval",  "mc_flood_advert_interval", v => parseInt(v));
  cli_vars["powersaving"]      = el("mc_powersaving")?.checked     ? "on" : "off";
  cli_vars["allow.read.only"]  = (el("mc_allow_read_only")?.checked || el("mc_allow_read_only2")?.checked) ? "on" : "off";
  cli_vars["bridge.enabled"]   = el("mc_bridge_enabled")?.checked  ? "on" : "off";
  // Room server passwords (only sent if filled in)
  const roomPw  = (el("mc_room_password")?.value  || "").trim();
  const adminPw = (el("mc_admin_password")?.value || "").trim();
  if (roomPw)  cli_vars["room.password"]  = roomPw;
  if (adminPw) cli_vars["admin.password"] = adminPw;

  const payload = {
    identity: {
      name:           str("mc_name"),
      lat:            num("mc_lat", 0),
      lon:            num("mc_lon", 0),
      adv_loc_policy: el("mc_adv_loc")?.checked ? 1 : 0,
    },
    radio: {
      freq:     num("mc_freq", null),
      bw:       num("mc_bw",   null),
      sf:       int("mc_sf",   null),
      cr:       int("mc_cr",   null),
      tx_power: int("mc_tx_power", null),
      repeat:   el("mc_repeat")?.checked ? 1 : 0,
    },
    advanced: {
      multi_acks:           el("mc_multi_acks")?.checked ? 1 : 0,
      manual_add_contacts:  !!(el("mc_manual_add")?.checked),
      path_hash_mode:       int("mc_path_hash_mode", 0),
      telemetry_mode_base:  int("mc_tel_base", 0),
      telemetry_mode_loc:   int("mc_tel_loc",  0),
      telemetry_mode_env:   int("mc_tel_env",  0),
    },
    cli_vars,
  };

  mcSetStatus("Queuing config update...", "#888");
  try {
    const r = await fetch(`${API}/admin/radio_config/meshcore/pending`, {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload),
    }).then(r => r.json());
    if (r.ok) {
      mcSetStatus("✅ Queued — agent will apply within 10 seconds.", "#2a8b45");
    } else {
      mcSetStatus("Error: " + JSON.stringify(r), "#cc4444");
    }
  } catch(e) {
    mcSetStatus("Error: " + e, "#cc4444");
  }
});

// ── Room Server: Clients ──────────────────────────────────────────────────────

async function refreshMcRoomClients() {
  try {
    const d = await fetch(API + "/mesh/nodes?fabric=meshcore&limit=100").then(r => r.json());
    const nodes = d.items || [];
    const host  = document.getElementById("mc-clients-list");
    const badge = document.getElementById("mc-room-client-count");
    if (badge) badge.textContent = nodes.length ? `${nodes.length} contact${nodes.length !== 1 ? "s" : ""}` : "0 contacts";
    if (!host) return;
    if (!nodes.length) {
      host.innerHTML = `<span class="muted" style="font-size:12px;">No contacts connected yet. Send an advert to announce the room server.</span>`;
      return;
    }
    const now_s = Math.floor(Date.now() / 1000);
    host.innerHTML = nodes.map(n => {
      const name = esc(n.long_name || n.short_name || n.node_id?.slice(0,12) || "?");
      const hw   = (n.hw_model || "").replace("meshcore/","").replace("MC-type","type ");
      const ago_ = n.last_heard_ts ? ago(n.last_heard_ts, now_s) + " ago" : "?";
      return `<div style="display:flex; align-items:center; gap:10px; padding:6px 0; border-bottom:1px solid #1a1a2a;">
        <span style="font-weight:600; color:#818cf8; min-width:120px;">${name}</span>
        <span class="badge" style="font-size:10px; color:#818cf8; border-color:#2a2a5a;">${esc(hw)}</span>
        <span class="muted" style="font-size:11px;">${esc(n.node_id?.slice(0,16) || "")}</span>
        <span class="muted" style="font-size:11px; margin-left:auto;">${ago_}</span>
      </div>`;
    }).join("");
  } catch(e) { console.warn("refreshMcRoomClients error", e); }
}

async function refreshMcRoomMessages() {
  try {
    const d = await fetch(API + "/rooms/ops/messages?limit=50").then(r => r.json());
    const items = d.items || [];
    const host  = document.getElementById("mc-messages-feed");
    if (!host) return;
    if (!items.length) {
      host.innerHTML = `<span class="muted" style="font-size:12px;">No messages routed yet.</span>`;
      return;
    }
    host.innerHTML = items.map(m => {
      const who  = esc(m.src?.slice(0,12) || "?");
      const body = esc(m.body || "");
      const when = tsToLocal(m.ts);
      return `<div style="padding:5px 0; border-bottom:1px solid #1a1a2a;">
        <div class="muted" style="font-size:10px;">${who} · ${when}</div>
        <div style="font-size:12px; margin-top:2px;">${body}</div>
      </div>`;
    }).reverse().join("");
    host.scrollTop = host.scrollHeight;
  } catch(e) { console.warn("refreshMcRoomMessages error", e); }
}

// ── Global Map ────────────────────────────────────────────────────────────────

let _globalMap     = null;
let _globalLayer   = null;
let _globalMarkers = [];

function _initGlobalMap() {
  if (_globalMap) return;
  const el = document.getElementById("global-map");
  if (!el || typeof L === "undefined") return;
  _globalMap   = L.map("global-map", {zoomControl: true}).setView([20, 0], 2);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "© OpenStreetMap contributors", maxZoom: 18,
  }).addTo(_globalMap);
  _globalLayer = L.layerGroup().addTo(_globalMap);
}

const _GMAP_COLORS = {
  meshtastic: "#60a5fa",
  meshcore:   "#7fff7f",
  lxmf:       "#c084fc",
  reticulum:  "#c084fc",
};

async function refreshGlobalMap() {
  _initGlobalMap();
  if (!_globalMap) return;
  const hours   = document.getElementById("gmap_hours")?.value  || "24";
  const fabric  = document.getElementById("gmap_fabric")?.value || "";
  const overlay = document.getElementById("gmap_overlay");
  const status  = document.getElementById("gmap_status");
  if (overlay) overlay.style.display = "flex";
  if (status)  status.textContent = "Fetching from relay…";
  try {
    const d = await fetch(`${API}/rcp/global_map?since_hours=${hours}`).then(r => r.json());
    if (overlay) overlay.style.display = "none";
    if (!d.ok && d.error === "relay_not_configured") {
      if (status) status.textContent = "Relay not configured — set relay URL in Federation settings.";
      return;
    }
    let nodes = (d.nodes || []);
    if (fabric) nodes = nodes.filter(n => (n.fabric||"").toLowerCase() === fabric);
    const gps = nodes.filter(n => n.lat && n.lon && Math.abs(n.lat) > 0.001);
    if (status) status.textContent =
      `${nodes.length} node${nodes.length !== 1 ? "s" : ""} seen in last ${hours}h` +
      (gps.length !== nodes.length ? ` · ${gps.length} with GPS` : "") +
      (d.relay_url ? ` · ${d.relay_url}` : "");

    const _TRUST_COLORS = {TRUSTED:"#7fff7f", FLAGGED:"#ef4444", NEUTRAL:"#f59e0b", UNKNOWN:"#888"};
    _globalLayer.clearLayers();
    const bounds = [];
    const now_s  = Math.floor(Date.now() / 1000);
    for (const n of gps) {
      const fabricColor  = _GMAP_COLORS[(n.fabric||"").toLowerCase()] || "#f59e0b";
      const trustStatus  = n.trust_status || "UNKNOWN";
      const trustColor   = _TRUST_COLORS[trustStatus];
      const ageMin  = n.last_seen_ts ? Math.round((now_s - n.last_seen_ts) / 60) : null;
      const ageTxt  = ageMin != null ? (ageMin < 60 ? `${ageMin}m ago` : `${Math.round(ageMin/60)}h ago`) : "?";
      const label   = esc(n.name || n.node_id?.slice(0,12) || "?");
      const nodeId  = n.node_id || "";
      // Ring color = trust status; fill = fabric
      const marker  = L.circleMarker([n.lat, n.lon], {
        radius: 7, color: trustColor, weight: 3, fillColor: fabricColor, fillOpacity: 0.85,
      }).bindPopup(`<div style="font-size:12px; min-width:180px; font-family:monospace;">
        <strong style="color:#e0e0e0;">${label}</strong>
        <span style="color:${fabricColor}; margin-left:6px; font-size:10px;">${esc(n.fabric||"")}</span><br>
        <span style="color:${trustColor}; font-weight:600;">${trustStatus}</span>
        ${n.vouch_count ? `<span style="color:var(--muted-col); font-size:10px;"> · ${n.vouch_count} vouch${n.vouch_count>1?"es":""}</span>` : ""}
        ${n.warn_count  ? `<span style="color:#ef4444; font-size:10px;"> · ⚠ ${n.warn_count} warn${n.warn_count>1?"s":""}</span>` : ""}
        <br><span style="color:var(--muted-col); font-size:10px;">Last seen: ${ageTxt} · ${n.reporter_count||0} reporter${(n.reporter_count||0)!==1?"s":""}</span>
        ${n.lat && n.lon ? `<br><span style="color:var(--muted-col); font-size:9px;">${n.lat.toFixed(5)}, ${n.lon.toFixed(5)}</span>` : ""}
        <div style="margin-top:8px; display:flex; gap:6px;">
          <button onclick="gmapVouch('${nodeId}')" style="flex:1; padding:4px; background:#1a3a1a; color:#7fff7f; border:1px solid #2a5a2a; border-radius:4px; cursor:pointer; font-size:11px;">✓ Vouch</button>
          <button onclick="gmapWarn('${nodeId}')"  style="flex:1; padding:4px; background:#3a1a1a; color:#ef4444; border:1px solid #5a2a2a; border-radius:4px; cursor:pointer; font-size:11px;">⚠ Warn</button>
        </div>
      </div>`);
      _globalLayer.addLayer(marker);
      bounds.push([n.lat, n.lon]);
    }
    if (bounds.length > 0) {
      _globalMap.fitBounds(bounds, {padding: [30, 30], maxZoom: 10});
    }

    // Non-GPS directory
    const noGps   = nodes.filter(n => !n.lat || !n.lon || Math.abs(n.lat) < 0.001);
    const ngSection = document.getElementById("gmap-no-gps-section");
    const ngCount   = document.getElementById("gmap-no-gps-count");
    const ngList    = document.getElementById("gmap-no-gps-list");
    if (ngSection) ngSection.style.display = noGps.length ? "" : "none";
    if (ngCount)   ngCount.textContent = `+ ${noGps.length} node${noGps.length !== 1 ? "s" : ""} without GPS coordinates`;
    if (ngList && noGps.length) {
      const now_s2 = Math.floor(Date.now() / 1000);
      ngList.innerHTML = noGps.map(n => {
        const name2  = esc(n.name || n.node_id?.slice(0,12) || "?");
        const color2 = _GMAP_COLORS[(n.fabric||"").toLowerCase()] || "#f59e0b";
        const ago2   = n.last_seen_ts ? ago(n.last_seen_ts, now_s2) + " ago" : "?";
        const trust2 = n.trust_status || "UNKNOWN";
        const tc2    = (_TRUST_COLORS||{})[trust2] || "#888";
        return `<div style="display:flex;gap:10px;align-items:center;padding:5px 0;border-bottom:1px solid #1a1a2a;">
          <span style="color:${color2};font-weight:600;min-width:110px;">${name2}</span>
          <span class="badge" style="font-size:10px;color:${color2};border-color:${color2}44;">${esc(n.fabric||"")}</span>
          <span style="color:${tc2};font-size:10px;">${trust2}</span>
          <span class="muted" style="font-size:11px;margin-left:auto;">${ago2}</span>
        </div>`;
      }).join("");
    }

    if (gps.length === 0 && nodes.length > 0) {
      if (status) status.textContent += " — none have GPS coordinates";
    }
  } catch(e) {
    if (overlay) overlay.style.display = "none";
    if (status) status.textContent = "Error: " + e;
  }
}

// ── Global Map: Trust actions ─────────────────────────────────────────────────

let _gmapTrustNodeId   = "";
let _gmapTrustClaimType = 0;

function gmapVouch(nodeId) {
  _gmapTrustNodeId    = nodeId;
  _gmapTrustClaimType = 0;
  _openTrustModal("VOUCH", nodeId);
}
function gmapWarn(nodeId) {
  _gmapTrustNodeId    = nodeId;
  _gmapTrustClaimType = 5;
  _openTrustModal("WARN", nodeId);
}

function _openTrustModal(action, nodeId) {
  const modal = document.getElementById("gmap-trust-modal");
  if (!modal) return;
  const isWarn = action === "WARN";
  document.getElementById("gmap-trust-title").textContent = isWarn ? "⚠ Issue Warning" : "✓ Issue Vouch";
  document.getElementById("gmap-trust-title").style.color  = isWarn ? "#ef4444" : "#7fff7f";
  document.getElementById("gmap-trust-node").textContent   = nodeId.slice(0,16) + "…";
  document.getElementById("gmap-trust-note").value         = "";
  document.getElementById("gmap-trust-confidence").value   = isWarn ? "80" : "75";
  document.getElementById("gmap-trust-conf-display").textContent = isWarn ? "80" : "75";
  modal.style.display = "flex";
}

function gmapTrustCancel() {
  document.getElementById("gmap-trust-modal").style.display = "none";
}

async function gmapTrustConfirm() {
  const confidence = parseInt(document.getElementById("gmap-trust-confidence").value || "75");
  const note       = (document.getElementById("gmap-trust-note").value || "").trim();
  const btn        = document.getElementById("gmap-trust-confirm-btn");
  const orig       = btn.textContent;
  btn.textContent  = "Issuing…";
  btn.disabled     = true;
  try {
    const r = await fetch(API + "/tam/issue", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        sub_hex:    _gmapTrustNodeId,
        claim_type: _gmapTrustClaimType,
        confidence: confidence,
        note:       note.slice(0, 80),
        scope:      2,          // REGIONAL — push to relay
        expiry_hours: 720,      // 30 days
      }),
    }).then(r => r.json());
    if (r.ok) {
      gmapTrustCancel();
      setTimeout(refreshGlobalMap, 500);
    } else {
      btn.textContent = "Error: " + (r.error || "failed");
      setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 2500);
    }
  } catch(e) {
    btn.textContent = "Error";
    setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 2000);
  }
}

// Auto-refresh global map when tab becomes visible; filter controls trigger refresh
document.getElementById("gmap_hours")?.addEventListener("change",  () => refreshGlobalMap());
document.getElementById("gmap_fabric")?.addEventListener("change", () => refreshGlobalMap());

setInterval(() => {
  const panel = document.getElementById("panel-global-map");
  if (panel && panel.style.display !== "none") refreshGlobalMap();
}, 60000);

</script>
<div style="text-align:center; padding:12px 0 8px 0; font-size:11px; color:var(--muted-col);">
  <a href="https://github.com/RMPRanoko/rcpCodex/issues" target="_blank" style="color:var(--muted-col); text-decoration:none;">Report a bug ↗</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/RMPRanoko" target="_blank" style="color:var(--muted-col); text-decoration:none;">GitHub ↗</a>
</div>
</body>
</html>
"""
