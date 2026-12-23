// 天賦樹前端：Canvas 繪製、滾輪縮放、拖曳平移；點節點「暫選」→ 按保存確認 → 依序呼叫 learn
// 與伺服器溝通：
//   網頁方案（index.php 有 <meta name="talent-api">）→ 同源 fetch api.php（state／learn／reset），身份在 session
//   舊 DLL 方案 → bridge（window.talentBridge／WebView2）送 action#id、收 [TALENT] 訊息
// 離線（直接用瀏覽器開 index.html）時兩者皆無，仍可瀏覽樹狀圖並本地模擬（不寫入任何資料）

(function () {
  "use strict";

  const canvas = document.getElementById("tree");
  const ctx = canvas.getContext("2d");

  // ---------- 外觀設定 ----------
  const THEMES = {
    phys:    { name: "物理", main: "#e8584a", accent: "#ffcf6b", dark: "#3a1210", glow: "255,120,80" },
    magic:   { name: "魔法", main: "#7f7cff", accent: "#cfa6ff", dark: "#1a1640", glow: "140,120,255" },
    def:     { name: "防禦", main: "#43c98a", accent: "#dbe7ee", dark: "#0f2e22", glow: "90,220,160" },
    neutral: { name: "橋接", main: "#8f9bbf", accent: "#e6ecff", dark: "#1a2033", glow: "160,175,220" },
    str:     { name: "力・近戰", main: "#e8584a", accent: "#ffcf6b", dark: "#3a1210", glow: "255,120,80" },
    vit:     { name: "體・堅韌", main: "#43c98a", accent: "#dbe7ee", dark: "#0f2e22", glow: "90,220,160" },
    luk:     { name: "運・命運", main: "#e0b13c", accent: "#fff0b8", dark: "#3a2c08", glow: "240,200,90" },
    int:     { name: "智・魔法", main: "#7f7cff", accent: "#cfa6ff", dark: "#1a1640", glow: "140,120,255" },
    dex:     { name: "靈・遠程", main: "#3fb8d8", accent: "#c8f2ff", dark: "#0c2a35", glow: "80,200,240" },
    agi:     { name: "敏・疾風", main: "#9ad14b", accent: "#e8ffc4", dark: "#22330c", glow: "170,230,90" },
    root:    { name: "起點", main: "#ffcf5e", accent: "#fff3c4", dark: "#4a3510", glow: "255,211,107" },
    skill:   { name: "技能格", main: "#3fd0e8", accent: "#c9f6ff", dark: "#0b2a33", glow: "80,210,240" },
  };
  const PENDING = { ring: "#ffe28a", glow: "255,226,138" };
  const GOLD = "#d9b35a";
  const RADIUS = { start: 26, keystone: 24, skillslot: 21, notable: 16, small: 10, minor: 7 };
  const TYPE_LABEL = { start: "天賦起點", keystone: "關鍵天賦", skillslot: "三轉技能格", notable: "重要天賦", small: "小天賦", minor: "過渡格" };
  // 真三轉已開：UI 不畫 801–803／技能格按鈕；API 另回 SLOTOFF（勿重開政策）
  const SKILL_SLOTS_OFF = true;
  const SKILL_SLOT_IDS = new Set([801, 802, 803]);
  function isSkillSlotNode(n) {
    return !!(n && (n.type === "skillslot" || SKILL_SLOT_IDS.has(Number(n.id))));
  }
  const OFFLINE_SP = Number(new URLSearchParams(location.search).get("sp")) || 80;
  let KEYSTONE_MAX = 3;
  const OFFLINE_JOB = Number(new URLSearchParams(location.search).get("job")) || 4008;

  // stat → [效果名稱, 節點圖示字, 是否百分比, 分類]
  const STAT = {
    bStr: ["力量", "力", 0, "phys"], bAgi: ["敏捷", "敏", 0, "phys"], bDex: ["靈巧", "巧", 0, "phys"],
    bLuk: ["幸運", "運", 0, "phys"], bAtkRate: ["物理攻擊", "攻", 1, "phys"], bBaseAtk: ["攻擊力", "攻", 0, "phys"],
    bHit: ["命中", "命", 0, "phys"], bCritical: ["暴擊", "暴", 0, "phys"], bAspd: ["攻擊速度", "速", 0, "phys"],
    bAspdRate: ["攻擊速度", "速", 1, "phys"], bFlee: ["迴避", "迴", 0, "phys"], bFlee2: ["完全迴避", "閃", 0, "phys"],
    bLongAtkRate: ["遠距離攻擊", "遠", 1, "phys"], bCritAtkRate: ["暴擊傷害", "暴", 1, "phys"],
    bInt: ["智力", "智", 0, "magic"], bMatkRate: ["魔法攻擊", "魔", 1, "magic"], bMatk: ["魔法攻擊力", "魔", 0, "magic"],
    bMaxSPrate: ["最大SP", "SP", 1, "magic"], bMaxSP: ["最大SP", "SP", 0, "magic"], bCastrate: ["變動詠唱", "變詠", 1, "magic"],
    bSPrecovRate: ["SP回復", "回", 1, "magic"], bHealPower: ["治癒量", "癒", 1, "magic"],
    bVit: ["體力", "體", 0, "def"], bMaxHPrate: ["最大HP", "HP", 1, "def"], bMaxHP: ["最大HP", "HP", 0, "def"],
    bDef: ["防禦", "防", 0, "def"], bMdef: ["魔法防禦", "抗", 0, "def"], bDefRate: ["防禦", "防", 1, "def"],
    bMdefRate: ["魔法防禦", "抗", 1, "def"], bHPrecovRate: ["HP回復", "回", 1, "def"],
  };

  // ---------- 狀態 ----------
  let nodes = [];
  let byId = {};
  let edges = [];
  let groups = [];
  let ringRadii = [];
  let rootId = 1;

  const state = { sp: 0, spent: 0, resetCredit: 1, resetZeny: 10000, owned: new Set(), name: "", job: 0, jobName: "", slots: [], skills: [], upcost: {} };
  let pending = [];      // 暫選節點，依點選順序（保存時照此順序 learn）
  let busy = false;

  const view = { scale: 1, ox: 0, oy: 0 };
  let minScale = 0.2, maxScale = 3;
  let W = 0, H = 0, dpr = 1;
  let drag = null;
  let hoverId = null;
  let lastMouse = null;
  let dirty = true;
  let animating = false;
  let lastDraw = 0;

  const API = metaContent("talent-api");
  const CSRF = metaContent("talent-csrf");
  state.name = metaContent("talent-name");

  const ui = buildUi();
  if (mode() === "offline") state.sp = OFFLINE_SP;

  // ---------- 載入節點 ----------
  resize();
  refreshHud();
  fetch("talent_nodes.json", { cache: "no-store" })
    .then((r) => r.json())
    .then((data) => {
      prepareGraph(data);
      if (mode() === "offline") {
        (new URLSearchParams(location.search).get("owned") || "").split(",").map(Number).forEach((id) => {
          if (byId[id] && id !== rootId && !state.owned.has(id)) { state.owned.add(id); state.spent += byId[id].cost; }
        });
        state.sp = Math.max(0, OFFLINE_SP - state.spent);
      }
      buildLegend();
      fitView();
      refreshHud();
      return mode() === "offline" ? loadOfflineSkills() : null;
    })
    .then(() => syncState())
    .catch((e) => setStatus("節點資料載入失敗：" + e));
  requestAnimationFrame(loop);

  function metaContent(name) {
    const m = document.querySelector('meta[name="' + name + '"]');
    return m ? m.getAttribute("content") || "" : "";
  }

  function mode() {
    if (API) return "api";
    if ((window.talentBridge && window.talentBridge.send) || (window.chrome && window.chrome.webview)) return "bridge";
    return "offline";
  }

  // ---------- 節點資料前處理 ----------
  function prepareGraph(data) {
    rootId = Number((data.meta && data.meta.root) || 1);
    KEYSTONE_MAX = Number((data.meta && data.meta.keystone_max) || 3);
    const src = (data.nodes || []).filter((n) => !(SKILL_SLOTS_OFF && isSkillSlotNode(n)));
    nodes = src.map((n) => Object.assign({}, n, {
      id: Number(n.id), x: Number(n.x) || 0, y: Number(n.y) || 0,
      cost: Number(n.cost) || 0,
      links: (n.links || []).map(Number).filter((id) => !(SKILL_SLOTS_OFF && SKILL_SLOT_IDS.has(id))),
      slot: Number(n.slot) || 0, req: Number(n.req) || 0, branch: n.type === "skillslot" ? "skill" : n.branch,
    }));
    byId = {};
    nodes.forEach((n) => { byId[n.id] = n; n.adj = new Set(); });

    const seen = new Set();
    edges = [];
    nodes.forEach((n) => n.links.forEach((l) => {
      const m = byId[l];
      if (!m || m === n) return;
      const k = n.id < l ? n.id + "-" + l : l + "-" + n.id;
      if (seen.has(k)) return;
      seen.add(k);
      edges.push([n, m]);
      n.adj.add(m.id); m.adj.add(n.id);
    }));

    assignThemes();

    const root = byId[rootId];
    let maxD = 0;
    if (root) nodes.forEach((n) => { maxD = Math.max(maxD, Math.hypot(n.x - root.x, n.y - root.y)); });
    ringRadii = [];
    for (let r = 130; r <= maxD + 90; r += 130) ringRadii.push(r);
  }

  // 以起點的每個鄰居為一個分支（多源 BFS），分支配色取該分支多數節點的 stat 分類；節點可用 "branch" 欄位強制指定
  function assignThemes() {
    const root = byId[rootId];
    nodes.forEach((n) => { n.grp = null; });
    const queue = [];
    if (root) {
      root.adj.forEach((id) => { byId[id].grp = id; queue.push(byId[id]); });
      for (let i = 0; i < queue.length; i++) {
        const c = queue[i];
        c.adj.forEach((id) => {
          const m = byId[id];
          if (m.id === rootId || m.grp !== null) return;
          m.grp = c.grp;
          queue.push(m);
        });
      }
    }
    const byGrp = {};
    nodes.forEach((n) => {
      if (n.id === rootId) { n.theme = THEMES.root; return; }
      if (n.grp === null) return;
      (byGrp[n.grp] = byGrp[n.grp] || []).push(n);
    });
    groups = [];
    Object.keys(byGrp).forEach((g) => {
      const list = byGrp[g];
      const cnt = {};
      list.forEach((n) => {
        const c = THEMES[n.branch] ? n.branch : (STAT[n.stat] ? STAT[n.stat][3] : "neutral");
        cnt[c] = (cnt[c] || 0) + 1;
      });
      let best = "neutral", bestN = -1;
      Object.keys(cnt).forEach((c) => { if (c !== "neutral" && cnt[c] > bestN) { best = c; bestN = cnt[c]; } });
      const theme = THEMES[best];
      let sx = 0, sy = 0;
      list.forEach((n) => { n.theme = THEMES[n.branch] || theme; sx += n.x; sy += n.y; });
      const cx = sx / list.length, cy = sy / list.length;
      let r = 0;
      list.forEach((n) => { r = Math.max(r, Math.hypot(n.x - cx, n.y - cy)); });
      groups.push({ theme, x: cx, y: cy, r });
    });
    nodes.forEach((n) => {
      if (!n.theme) n.theme = THEMES[n.branch] || THEMES[STAT[n.stat] ? STAT[n.stat][3] : "neutral"];
    });
  }

  function effectText(n) {
    if (n.type === "skillslot") {
      return "開啟第 " + n.slot + " 個三轉技能格（學到 Lv1）" +
        (n.req > 0 ? "；需先點亮合計 " + n.req + " 點的節點（不含技能升級，目前 " + treeCost(previewSet()) + " 點）" : "");
    }
    if (n.type === "keystone") return (n.desc || "") + "（關鍵天賦每人最多 " + KEYSTONE_MAX + " 個）";
    if (n.desc) return n.desc;
    const s = STAT[n.stat];
    if (!n.stat || !s) return "";
    const v = Number(n.val) || 0;
    return s[0] + " " + (v > 0 ? "+" : "") + v + (s[2] ? "%" : "");
  }
  function glyphOf(n) {
    if (n.id === rootId) return "";
    if (n.type === "skillslot") return "技";
    if (n.type === "keystone") return String(n.name || "").slice(0, 2);
    const s = STAT[n.stat];
    return s ? s[1] : String(n.name || "?").slice(0, 1);
  }
  function radiusOf(n) { return n.id === rootId ? RADIUS.start : RADIUS[n.type] || 10; }
  function nodeName(id) { return byId[id] ? byId[id].name : String(id); }
  function isBig(n) { return n.type === "keystone" || n.type === "notable" || n.type === "skillslot" || n.id === rootId; }
  function slotOf(s) { return state.slots.find((x) => x.slot === s) || null; }

  // ---------- 規則（與 lib.php talent_learn 相同：連到起點或已學、點數足夠）----------
  function activeSet() { const s = new Set(state.owned); s.add(rootId); return s; }
  function previewSet() { const s = activeSet(); pending.forEach((id) => s.add(id)); return s; }
  function pendingCost() { return pending.reduce((a, id) => a + (byId[id] ? byId[id].cost : 0), 0); }
  function linkedTo(n, set) { return n.links.some((l) => set.has(l)); }

  // 重排暫選：盡量保留原順序，但保證每一個都連到起點／已學／前面的暫選，且總花費不超過可用點數
  function legalize(list) {
    const set = activeSet();
    const left = [...new Set(list)].filter((id) => byId[id] && id !== rootId && !state.owned.has(id));
    const out = [];
    let budget = state.sp;
    let progress = true;
    while (progress && left.length) {
      progress = false;
      for (let i = 0; i < left.length; i++) {
        const n = byId[left[i]];
        if (linkedTo(n, set) && n.cost <= budget) {
          out.push(n.id); set.add(n.id); budget -= n.cost;
          left.splice(i, 1);
          progress = true;
          break;
        }
      }
    }
    return out;
  }

  function nodeStatus(n, pre, rem) {
    if (n.id === rootId) return "root";
    if (state.owned.has(n.id)) return "owned";
    if (pending.indexOf(n.id) >= 0) return "pending";
    if (linkedTo(n, pre)) return n.cost <= rem ? "avail" : "nopoint";
    return "locked";
  }

  // ---------- 與伺服器溝通 ----------
  function apiCall(action, id) {
    const isState = action === "state";
    const opt = isState
      ? { method: "GET" }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Talent-CSRF": CSRF },
          body: JSON.stringify(id === undefined ? {} : typeof id === "object" ? id : { id: id }),
        };
    opt.credentials = "same-origin";
    opt.cache = "no-store";
    return fetch(API + "?action=" + action, opt)
      .then((r) => r.json().catch(() => ({ ok: false, err: "HTTP" + r.status })))
      .then((res) => {
        res = res || { ok: false, err: "SERVER" };
        applyState(res);
        if (res.err === "NOSESSION") setStatus("網頁登入已失效，請回遊戲重新輸入 @talent web");
        return res;
      });
  }
  function applyState(res) {
    if (Array.isArray(res.owned)) {
      state.sp = parseInt(res.sp || 0, 10);
      state.spent = parseInt(res.spent || 0, 10);
      if (res.reset_credit !== undefined) state.resetCredit = parseInt(res.reset_credit || 0, 10);
      if (res.reset_zeny !== undefined) state.resetZeny = parseInt(res.reset_zeny || 0, 10);
      state.owned = new Set(res.owned.map(Number));
    }
    if (Array.isArray(res.slots)) {
      state.job = Number(res.job) || 0;
      state.jobName = String(res.job_name || "");
      state.slots = res.slots.map((s) => Object.assign({}, s, { slot: Number(s.slot), node: Number(s.node), skill: Number(s.skill), lv: Number(s.lv), max: Number(s.max) }));
      state.skills = Array.isArray(res.skills) ? res.skills : [];
      state.upcost = res.upcost || {};
    }
    const nm = res.name || res.char_name;
    if (nm) state.name = String(nm);
  }

  // 離線預覽：讀 talent_skills.json，以 ?job=（預設騎士領主 4008）模擬技能格
  function loadOfflineSkills() {
    return fetch("talent_skills.json", { cache: "no-store" })
      .then((r) => r.json())
      .then((cfg) => {
        const alias = (cfg.meta.job_alias || {})[OFFLINE_JOB];
        const job = alias || OFFLINE_JOB;
        const def = cfg.jobs[job];
        state.job = def ? job : 0;
        state.jobName = def ? def.name : "";
        state.skills = def ? def.list.map((k) => cfg.skills[k]) : [];
        state.upcost = cfg.meta.upcost || {};
        state.slots = Object.keys(cfg.meta.slot_nodes).map((s) => ({
          slot: Number(s), node: Number(cfg.meta.slot_nodes[s]), open: false, skill: 0, lv: 0, max: 0, name: "", valid: true,
        }));
        offlineRefreshSlots();
      })
      .catch(() => {});
  }
  function offlineRefreshSlots() {
    state.slots.forEach((s) => { s.open = state.owned.has(s.node); });
  }
  function offlineSlot(action, body) {
    const s = slotOf(body.slot);
    if (!s) return { ok: false, err: "BADSLOT" };
    if (action === "slot_pick") {
      const sk = state.skills.find((x) => Number(x.id) === Number(body.skill));
      if (!s.open) return { ok: false, err: "NOSLOT" };
      if (!sk) return { ok: false, err: "BADSKILL" };
      if (s.skill) return { ok: false, err: "FILLED" };
      if (state.slots.some((x) => x.skill === Number(sk.id))) return { ok: false, err: "DUP" };
      Object.assign(s, { skill: Number(sk.id), lv: 1, max: Number(sk.max), name: sk.name });
      return { ok: true };
    }
    if (!s.skill) return { ok: false, err: "EMPTY" };
    if (s.lv >= s.max) return { ok: false, err: "MAXLV" };
    const cost = Number(state.upcost[s.lv + 1]) || 0;
    if (state.sp < cost) return { ok: false, err: "NOPOINT" };
    state.sp -= cost; state.spent += cost; s.lv++;
    return { ok: true };
  }

  let bridgeWait = null;
  function bridgeSend(payload) {
    if (window.talentBridge && window.talentBridge.send) window.talentBridge.send(payload);
    else window.chrome.webview.postMessage(payload);
  }
  function bridgeRequest(payload, kinds) {
    return new Promise((resolve) => {
      const timer = setTimeout(() => { bridgeWait = null; resolve({ ok: false, err: "TIMEOUT" }); }, 8000);
      bridgeWait = { kinds, done: (r) => { clearTimeout(timer); bridgeWait = null; resolve(r); } };
      bridgeSend(payload);
    });
  }

  // 伺服器回來的 [TALENT] 訊息（由 bridge 呼叫）
  window.onTalentMessage = function (line) {
    if (typeof line !== "string" || line.indexOf("[TALENT]") !== 0) return;
    const p = line.substring(8).split("|");
    const kind = p[0];
    let result = null;
    if (kind === "SYNC") {
      state.sp = parseInt(p[1] || "0", 10);
      state.spent = parseInt(p[2] || "0", 10);
      state.owned = new Set((p[3] || "").split(",").filter(Boolean).map(Number));
      result = { ok: true };
    } else if (kind === "OK") {
      const id = parseInt(p[1], 10);
      state.owned.add(id);
      state.sp = parseInt(p[2] || "0", 10);
      if (byId[id]) state.spent += byId[id].cost;
      result = { ok: true };
    } else if (kind === "RESET") {
      state.owned = new Set();
      state.spent = 0;
      state.sp = parseInt(p[1] || "0", 10);
      result = { ok: true };
    } else if (kind === "ERR") {
      result = { ok: false, err: p[2] };
    }
    if (result && bridgeWait && bridgeWait.kinds.indexOf(kind) >= 0) bridgeWait.done(result);
    refreshHud();
    markDirty();
  };

  function syncState() {
    const m = mode();
    let p;
    if (m === "api") p = apiCall("state");
    else if (m === "bridge") p = bridgeRequest("info", ["SYNC"]);
    else p = Promise.resolve({ ok: true });
    return p.catch((e) => ({ ok: false, err: "NET", msg: String(e) })).then((res) => {
      pending = legalize(pending);
      refreshHud();
      markDirty();
      return res;
    });
  }

  function learnOne(id) {
    const m = mode();
    if (m === "api") return apiCall("learn", id);
    if (m === "bridge") return bridgeRequest("learn#" + id, ["OK", "ERR"]);
    return Promise.resolve(offlineLearn(id));
  }

  function resetAll() {
    const m = mode();
    if (m === "api") return apiCall("reset");
    if (m === "bridge") return bridgeRequest("reset", ["RESET", "ERR"]);
    state.sp += state.spent; state.spent = 0; state.owned = new Set();
    state.slots.forEach((s) => Object.assign(s, { open: false, skill: 0, lv: 0, max: 0, name: "" }));
    return Promise.resolve({ ok: true });
  }

  function slotAction(action, body) {
    if (mode() === "api") return apiCall(action, body);
    return Promise.resolve(offlineSlot(action, body));
  }

  function offlineLearn(id) {
    const n = byId[id];
    if (!n) return { ok: false, err: "NOEXIST" };
    if (id === rootId) return { ok: false, err: "ROOT" };
    if (state.owned.has(id)) return { ok: false, err: "OWNED" };
    if (!linkedTo(n, activeSet())) return { ok: false, err: "NOLINK" };
    if (state.sp < n.cost) return { ok: false, err: "NOPOINT" };
    if (SKILL_SLOTS_OFF && isSkillSlotNode(n)) return { ok: false, err: "SLOTOFF" };
    if (n.type === "skillslot" && !state.job) return { ok: false, err: "NOJOB" };
    if (n.type === "keystone" && keystoneCount(state.owned) >= KEYSTONE_MAX) return { ok: false, err: "KSMAX" };
    if (n.req > 0 && treeCost(state.owned) < n.req) return { ok: false, err: "NOREQ" };
    state.owned.add(id); state.sp -= n.cost; state.spent += n.cost;
    offlineRefreshSlots();
    return { ok: true };
  }

  function reason(code) {
    return ({
      NOEXIST: "節點不存在", ROOT: "起點免學", OWNED: "已學過",
      NOLINK: "尚未與已學節點相連", NOPOINT: "點數不足",
      NOSESSION: "網頁登入已失效，請回遊戲重新輸入 @talent web", CSRF: "驗證失敗，請重新整理頁面",
      SERVER: "伺服器錯誤", BADREQ: "請求格式錯誤", NET: "連線失敗", TIMEOUT: "伺服器沒有回應",
      NOJOB: "三轉技能格只開放給進階二轉職業", SLOTOFF: "已開放真三轉，技能格已停用", NOSLOT: "這個技能格還沒開啟", BADSLOT: "技能格編號錯誤",
      BADSKILL: "你的職業不能選這個技能", FILLED: "這格已經選過技能（只能洗點重來）", DUP: "這招已經在別的技能格",
      EMPTY: "這格還沒選技能", MAXLV: "已經是最高等級",
      NOFREE: "免費洗點次數已用完；網頁不能付費，請到遊戲內天賦大師或輸入 @talent reset 付費洗點", NOTHING: "目前沒有已學的天賦，不需要洗點",
      KSMAX: "關鍵天賦最多 " + KEYSTONE_MAX + " 個", NOREQ: "天賦樹上點亮的節點花費還不夠，暫時不能開這個技能格",
    })[code] || code || "未知錯誤";
  }

  function keystoneCount(set) {
    return [...set].filter((id) => byId[id] && byId[id].type === "keystone").length;
  }

  // 已點亮節點的花費合計（不含技能升級）；技能格門檻用
  function treeCost(set) {
    return [...set].reduce((a, id) => a + (byId[id] && id !== rootId ? byId[id].cost : 0), 0);
  }

  // ---------- 暫選／保存／洗點 ----------
  function onNodeClick(n) {
    if (busy) return;
    if (SKILL_SLOTS_OFF && isSkillSlotNode(n)) {
      openSlotPanel(n.slot || 0);
      return;
    }
    const pre = previewSet();
    const rem = state.sp - pendingCost();
    const st = nodeStatus(n, pre, rem);
    if (st === "root") {
      toast("起點免學，從相鄰的節點開始點亮");
    } else if (st === "owned" && n.type === "skillslot") {
      openSlotPanel(n.slot);
      return;
    } else if (st === "owned") {
      toast("「" + n.name + "」已學會；想重新配置請用洗點");
    } else if (st === "avail" && n.type === "skillslot" && mode() !== "bridge") {
      openSlotPanel(n.slot || 0);
    } else if (st === "avail" && n.type === "keystone" && keystoneCount(pre) >= KEYSTONE_MAX) {
      toast(reason("KSMAX"), true);
    } else if (st === "avail" && n.req > 0 && treeCost(pre) < n.req) {
      toast("「" + n.name + "」需要先點亮合計 " + n.req + " 點的節點（目前 " + treeCost(pre) + " 點）", true);
    } else if (st === "pending") {
      const before = pending.length;
      pending = legalize(pending.filter((id) => id !== n.id));
      const dropped = before - 1 - pending.length;
      toast(dropped > 0
        ? "已取消「" + n.name + "」，連帶取消 " + dropped + " 個接在後面的暫選"
        : "已取消暫選「" + n.name + "」");
    } else if (st === "avail") {
      pending.push(n.id);
    } else if (st === "nopoint") {
      toast("點數不足：需要 " + n.cost + " 點，目前只剩 " + rem + " 點", true);
    } else {
      toast("需要先學（或暫選）相鄰的節點", true);
    }
    refreshHud();
    markDirty();
    if (lastMouse) updateTip(n, lastMouse.x, lastMouse.y);
  }

  function openSaveConfirm() {
    if (busy || !pending.length) return;
    pending = legalize(pending);
    if (!pending.length) { refreshHud(); markDirty(); return; }
    const total = pendingCost();
    const rows = pending.map((id, i) => {
      const n = byId[id];
      return "<tr><td class=\"c-idx\">" + (i + 1) + "</td>" +
        "<td><span class=\"dot\" style=\"background:" + n.theme.main + "\"></span>" + esc(n.name) + "</td>" +
        "<td class=\"c-eff\">" + esc(effectText(n)) + "</td>" +
        "<td class=\"c-cost\">" + n.cost + "</td></tr>";
    }).join("");
    modal({
      title: "確認保存天賦",
      body:
        "<p>以下 <b>" + pending.length + "</b> 個節點將依序學習：</p>" +
        "<div class=\"mtable-wrap\"><table class=\"mtable\"><thead><tr><th>#</th><th>節點</th><th>效果</th><th>點數</th></tr></thead>" +
        "<tbody>" + rows + "</tbody></table></div>" +
        "<div class=\"msum\">總花費 <b>" + total + "</b> 點　・　保存後剩 <b>" + (state.sp - total) + "</b> 點</div>" +
        "<p class=\"mnote\">保存後不能單獨取消，只能用洗點重新配置。<br>保存後請<b>重新登入角色或在遊戲內輸入 @talent sync</b>才會套用。</p>" +
        (mode() === "offline" ? "<p class=\"mnote off\">離線預覽：只在本頁模擬，不會寫入伺服器。</p>" : ""),
      buttons: [
        { text: "返回", cls: "btn" },
        { text: "確認保存", cls: "btn btn-primary", onClick: () => { doSave(); return false; } },
      ],
    });
  }

  async function doSave() {
    const list = pending.slice();
    busy = true;
    refreshHud();
    let done = 0, spentNow = 0, fail = null;
    for (const id of list) {
      modalProgress("保存天賦中", "正在學習第 " + (done + 1) + " / " + list.length + " 個：" + nodeName(id));
      let res;
      try { res = await learnOne(id); } catch (e) { res = { ok: false, err: "NET" }; }
      if (!res || !res.ok) { fail = { id, err: res && res.err }; break; }
      done++;
      spentNow += byId[id] ? byId[id].cost : 0;
      pending = pending.filter((x) => x !== id);
      refreshHud();
      markDirty();
    }
    modalProgress("保存天賦中", "與伺服器同步中…");
    await syncState();
    busy = false;
    refreshHud();
    markDirty();
    if (!fail) {
      modal({
        title: "已保存",
        body: "<div class=\"mresult ok\">已保存 <b>" + done + "</b> 個天賦節點（花費 " + spentNow + " 點）</div>" +
          "<p class=\"mnote big\">請<b>重新登入角色或在遊戲內輸入 @talent sync</b>才會套用到角色。</p>",
        buttons: [{ text: "知道了", cls: "btn btn-primary" }],
      });
      toast("已保存，請重登或輸入 @talent sync 套用");
    } else {
      modal({
        title: "保存中斷",
        body: "<div class=\"mresult err\">第 " + (done + 1) + " 個「" + esc(nodeName(fail.id)) + "」學習失敗：<b>" + esc(reason(fail.err)) + "</b></div>" +
          "<p>已成功保存 <b>" + done + "</b> 個" + (done ? "（重登或輸入 @talent sync 後套用）" : "") + "。</p>" +
          "<p>畫面已與伺服器重新同步；其餘仍可學的節點保留為暫選（剩 " + pending.length + " 個）。</p>",
        buttons: [{ text: "知道了", cls: "btn btn-primary" }],
      });
    }
  }

  function openResetConfirm() {
    if (busy) return;
    if (!state.owned.size && !state.spent) {
      if (pending.length) cancelAll();
      else toast("目前沒有已學的天賦，不需要洗點");
      return;
    }
    if (mode() === "api" && state.resetCredit <= 0) {
      modal({
        title: "網頁不能付費洗點",
        body:
          "<p>你的<b>免費洗點次數已用完</b>。</p>" +
          "<p>之後洗點要收 <b>已用點數 × " + state.resetZeny.toLocaleString() + " Zeny</b>（目前約 <b>" + (state.spent * state.resetZeny).toLocaleString() + "</b> Zeny），網頁無法扣 Zeny。</p>" +
          "<p class=\"mnote\">請到遊戲內<b>天賦大師</b>，或輸入 <b>@talent reset</b> 洗點。</p>",
        buttons: [{ text: "知道了", cls: "btn btn-primary" }],
      });
      return;
    }
    modal({
      title: "確認洗點",
      body:
        "<p>洗點會<b>清空全部已學天賦</b>，並返還已用的 <b>" + state.spent + "</b> 點。</p>" +
        (mode() === "api" ? "<p>這次<b>免費</b>（會用掉 1 次免費洗點，剩 " + state.resetCredit + " 次）。之後要到遊戲內付費洗點。</p>" : "") +
        (pending.length ? "<p>目前 " + pending.length + " 個暫選也會一起取消。</p>" : "") +
        "<p class=\"mnote\">洗點後請<b>重新登入角色或在遊戲內輸入 @talent sync</b>才會套用到角色。</p>",
      buttons: [
        { text: "返回", cls: "btn" },
        { text: "確定洗點", cls: "btn btn-danger", onClick: () => { doReset(); return false; } },
      ],
    });
  }

  async function doReset() {
    busy = true;
    refreshHud();
    modalProgress("洗點中", "正在返還點數…");
    let res;
    try { res = await resetAll(); } catch (e) { res = { ok: false, err: "NET" }; }
    pending = [];
    await syncState();
    busy = false;
    refreshHud();
    markDirty();
    if (res && res.ok) {
      modal({
        title: "已洗點",
        body: "<div class=\"mresult ok\">已清空天賦並返還點數，目前可用 <b>" + state.sp + "</b> 點</div>" +
          "<p class=\"mnote big\">請<b>重新登入角色或在遊戲內輸入 @talent sync</b>才會套用到角色。</p>",
        buttons: [{ text: "知道了", cls: "btn btn-primary" }],
      });
    } else {
      modal({
        title: "洗點失敗",
        body: "<div class=\"mresult err\">" + esc(reason(res && res.err)) + "</div><p>畫面已與伺服器重新同步。</p>",
        buttons: [{ text: "知道了", cls: "btn btn-primary" }],
      });
    }
  }

  function cancelAll() {
    if (busy || !pending.length) return;
    const n = pending.length;
    pending = [];
    toast("已取消全部 " + n + " 個暫選");
    refreshHud();
    markDirty();
  }

  // ---------- 三轉技能格 ----------
  const SLOT_ROMAN = ["", "I", "II", "III"];

  function openSlotPanel(focus) {
    if (busy) return;
    if (SKILL_SLOTS_OFF) {
      modal({
        title: "三轉技能格",
        body: "<div class=\"mresult err\">" + esc(reason("SLOTOFF")) + "</div><p class=\"mnote\">一般天賦節點不受影響，可照常點亮。</p>",
        buttons: [{ text: "知道了", cls: "btn btn-primary" }],
      });
      return;
    }
    if (mode() === "bridge") { toast("技能格請在遊戲內輸入 @talent skill 設定", true); return; }
    if (!state.job) {
      modal({ title: "三轉技能格", body: "<div class=\"mresult err\">" + esc(reason("NOJOB")) + "</div>" });
      return;
    }
    const rows = state.slots.map((s) => {
      let info, btn = "";
      if (!s.open) {
        info = "<span class=\"sl-off\">未開啟（學天賦樹上的「技能格 " + SLOT_ROMAN[s.slot] + "」）</span>";
      } else if (!s.skill) {
        info = "<span class=\"sl-empty\">尚未選技能</span>";
        btn = "<button class=\"btn btn-primary\" data-act=\"pick\" data-slot=\"" + s.slot + "\">選擇技能</button>";
      } else {
        info = "<b>" + esc(s.name) + "</b> <span class=\"sl-lv\">Lv " + s.lv + " / " + s.max + "</span>" +
          (s.valid === false ? " <span class=\"sl-off\">（目前職業不可用）</span>" : "");
        if (s.lv < s.max && s.valid !== false) {
          btn = "<button class=\"btn\" data-act=\"up\" data-slot=\"" + s.slot + "\">升級（" + (Number(state.upcost[s.lv + 1]) || 0) + " 點）</button>";
        } else if (s.lv >= s.max) {
          info += " <span class=\"sl-max\">已滿級</span>";
        }
      }
      return "<div class=\"slot-row" + (s.slot === focus ? " focus" : "") + "\"><div class=\"sl-name\">技能格 " + SLOT_ROMAN[s.slot] + "</div>" +
        "<div class=\"sl-info\">" + info + "</div><div class=\"sl-act\">" + btn + "</div></div>";
    }).join("");
    modal({
      title: "三轉技能格・" + state.jobName,
      body: "<p>可用點數 <b>" + state.sp + "</b> 點</p><div class=\"slot-list\">" + rows + "</div>" +
        "<p class=\"mnote\">選了技能不能單獨更換，只能用洗點重來。升級花費：Lv2～4 每級 1 點、Lv5～7 每級 2 點、Lv8～10 每級 3 點。<br>" +
        "選好或升級後，<b>重新登入角色或在遊戲內輸入 @talent sync</b>，技能才會出現在技能視窗「其他」頁。</p>" +
        (mode() === "offline" ? "<p class=\"mnote off\">離線預覽：只在本頁模擬，不會寫入伺服器。</p>" : ""),
      buttons: [{ text: "關閉", cls: "btn" }],
    });
    ui.modalBody.querySelectorAll("button[data-act]").forEach((b) => {
      const slot = Number(b.dataset.slot);
      b.addEventListener("click", () => (b.dataset.act === "pick" ? openSkillPick(slot) : openSlotUp(slot)));
    });
  }

  function openSkillPick(slot) {
    const used = new Set(state.slots.filter((s) => s.slot !== slot && s.skill).map((s) => s.skill));
    const list = state.skills.filter((k) => !used.has(Number(k.id)));
    const items = list.map((k) =>
      "<button class=\"sk-item\" data-id=\"" + Number(k.id) + "\"><div class=\"sk-head\"><b>" + esc(k.name) + "</b>" +
        "<span class=\"sk-max\">最高 Lv" + Number(k.max) + "</span></div>" +
        "<div class=\"sk-desc\">" + esc(k.desc || "") + "</div></button>").join("");
    modal({
      title: "技能格 " + SLOT_ROMAN[slot] + "・選擇技能",
      body: "<p>選一招放進這格（從 Lv1 開始）。<b>選了不能換</b>，只能洗點重來。</p><div class=\"sk-list\">" +
        (items || "<p class=\"mnote\">沒有可選的技能</p>") + "</div>",
      buttons: [{ text: "返回", cls: "btn", onClick: () => { openSlotPanel(slot); return false; } }],
    });
    ui.modalBody.querySelectorAll(".sk-item").forEach((b) => {
      const k = list.find((x) => Number(x.id) === Number(b.dataset.id));
      b.addEventListener("click", () => modal({
        title: "確認選擇",
        body: "<p>在技能格 " + SLOT_ROMAN[slot] + " 學會 <b>" + esc(k.name) + "</b> Lv1？</p><p class=\"mnote\">選了不能單獨更換，只能用洗點重來。</p>",
        buttons: [
          { text: "返回", cls: "btn", onClick: () => { openSkillPick(slot); return false; } },
          { text: "確定選擇", cls: "btn btn-primary", onClick: () => { doSlot("slot_pick", { slot: slot, skill: Number(k.id) }); return false; } },
        ],
      }));
    });
  }

  function openSlotUp(slot) {
    const s = slotOf(slot);
    if (!s || !s.skill) return;
    const cost = Number(state.upcost[s.lv + 1]) || 0;
    modal({
      title: "確認升級",
      body: "<p><b>" + esc(s.name) + "</b> Lv" + s.lv + " → <b>Lv" + (s.lv + 1) + "</b></p>" +
        "<div class=\"msum\">花費 <b>" + cost + "</b> 點　・　升級後剩 <b>" + (state.sp - cost) + "</b> 點</div>" +
        (state.sp < cost ? "<p class=\"mnote\" style=\"color:#ff8f8f\">點數不足</p>" : ""),
      buttons: [
        { text: "返回", cls: "btn", onClick: () => { openSlotPanel(slot); return false; } },
        { text: "確定升級", cls: "btn btn-primary", onClick: () => { doSlot("slot_up", { slot: slot }); return false; } },
      ],
    });
  }

  async function doSlot(action, body) {
    busy = true;
    refreshHud();
    modalProgress("處理中", action === "slot_pick" ? "正在學習技能…" : "正在升級技能…");
    let res;
    try { res = await slotAction(action, body); } catch (e) { res = { ok: false, err: "NET" }; }
    if (mode() !== "api") await syncState();
    busy = false;
    refreshHud();
    markDirty();
    if (res && res.ok) {
      toast(action === "slot_pick" ? "已選擇技能，請重登或 @talent sync 套用" : "已升級，請重登或 @talent sync 套用");
      openSlotPanel(body.slot);
    } else {
      modal({
        title: "失敗",
        body: "<div class=\"mresult err\">" + esc(reason(res && res.err)) + "</div>",
        buttons: [{ text: "返回", cls: "btn btn-primary", onClick: () => { openSlotPanel(body.slot); return false; } }],
      });
    }
  }

  // ---------- UI 元件 ----------
  function buildUi() {
    ["hud", "tip", "hint"].forEach((id) => { const old = document.getElementById(id); if (old) old.remove(); });
    const wrap = document.createElement("div");
    wrap.innerHTML =
      '<div id="hud">' +
        '<div class="hud-id"><div class="emblem"></div><div>' +
          '<div class="hud-title">天賦樹</div>' +
          '<div class="hud-who">角色<b id="who">-</b><span id="modeBadge" class="mode-badge hidden">離線預覽</span></div>' +
        "</div></div>" +
        '<div class="hud-stats">' +
          '<div class="stat stat-sp"><div class="stat-label">可用點數</div><div class="stat-val" id="sp">-</div><div class="stat-sub" id="spSub"></div></div>' +
          '<div class="stat stat-spent"><div class="stat-label">已用點數</div><div class="stat-val" id="spent">-</div><div class="stat-sub" id="spentSub"></div></div>' +
          '<div class="stat stat-pend"><div class="stat-label">待保存</div><div class="stat-val" id="pend">0</div><div class="stat-sub" id="pendSub"></div></div>' +
        "</div>" +
        '<div class="hud-actions">' +
          '<button id="saveBtn" class="btn btn-primary" title="把暫選的節點寫入角色">保存</button>' +
          '<button id="cancelBtn" class="btn" title="清除全部暫選">取消全部</button>' +
          (SKILL_SLOTS_OFF
            ? ''
            : '<button id="slotBtn" class="btn btn-skill" title="三轉技能格：選技能／升級">技能格</button>') +
          '<button id="resetBtn" class="btn btn-danger" title="洗點：返還已用點數">洗點</button>' +
          '<button id="fitBtn" class="btn btn-ghost" title="縮放置中整棵樹（F）">置中</button>' +
        "</div>" +
        '<div id="status" class="hud-status hidden"></div>' +
        '<div class="hud-note">點節點＝<b>暫選</b>，按「保存」確認後才寫入；保存後需<b>重新登入角色或在遊戲內輸入 @talent sync</b>才會套用</div>' +
      "</div>" +
      '<div id="tip" class="tip hidden"></div>' +
      '<div id="legend" class="legend"></div>' +
      '<div id="hint">滾輪縮放・拖曳平移・點節點暫選（再點一次取消）・F 置中</div>' +
      '<div id="toasts" class="toasts"></div>' +
      '<div id="modal" class="modal hidden"><div class="modal-card">' +
        '<div class="modal-title" id="modalTitle"></div>' +
        '<div class="modal-body" id="modalBody"></div>' +
        '<div class="modal-foot" id="modalFoot"></div>' +
      "</div></div>";
    while (wrap.firstChild) document.body.appendChild(wrap.firstChild);
    const $ = (id) => document.getElementById(id);
    const r = {
      hud: $("hud"), who: $("who"), modeBadge: $("modeBadge"),
      sp: $("sp"), spSub: $("spSub"), spent: $("spent"), spentSub: $("spentSub"), pend: $("pend"), pendSub: $("pendSub"),
      save: $("saveBtn"), cancel: $("cancelBtn"), reset: $("resetBtn"), fit: $("fitBtn"), slot: $("slotBtn"),
      status: $("status"), tip: $("tip"), legend: $("legend"), toasts: $("toasts"),
      modal: $("modal"), modalTitle: $("modalTitle"), modalBody: $("modalBody"), modalFoot: $("modalFoot"),
    };
    r.save.addEventListener("click", openSaveConfirm);
    r.cancel.addEventListener("click", cancelAll);
    r.reset.addEventListener("click", openResetConfirm);
    if (r.slot) r.slot.addEventListener("click", () => openSlotPanel(0));
    r.fit.addEventListener("click", () => { fitView(); markDirty(); });
    r.modal.addEventListener("click", (e) => { if (e.target === r.modal) closeModal(); });
    return r;
  }

  function buildLegend() {
    const seen = new Set();
    let chips = "";
    groups.forEach((g) => {
      if (seen.has(g.theme)) return;
      seen.add(g.theme);
      chips += '<span class="lg-item"><i class="lg-branch" style="background:' + g.theme.main + ";box-shadow:0 0 6px " + g.theme.main + '"></i>' + g.theme.name + "</span>";
    });
    ui.legend.innerHTML =
      '<div class="lg-row">' + chips + "</div>" +
      '<div class="lg-row">' +
        '<span class="lg-item"><i class="lg-st st-owned"></i>已學</span>' +
        '<span class="lg-item"><i class="lg-st st-pending"></i>待保存</span>' +
        '<span class="lg-item"><i class="lg-st st-avail"></i>可學</span>' +
        '<span class="lg-item"><i class="lg-st st-locked"></i>未相連</span>' +
      "</div>";
  }

  function refreshHud() {
    const pc = pendingCost();
    const has = pending.length > 0;
    ui.who.textContent = state.name || (mode() === "offline" ? "訪客" : "-");
    ui.modeBadge.classList.toggle("hidden", mode() !== "offline");
    ui.sp.textContent = has ? state.sp - pc : state.sp;
    ui.spSub.textContent = has ? "保存前 " + state.sp : "";
    ui.spent.textContent = state.spent;
    ui.spentSub.textContent = has ? "保存後 " + (state.spent + pc) : "";
    ui.pend.textContent = pending.length;
    ui.pendSub.textContent = has ? "共 " + pc + " 點" : "尚未暫選";
    ui.save.disabled = busy || !has;
    ui.cancel.disabled = busy || !has;
    ui.reset.disabled = busy;
    if (ui.slot) ui.slot.disabled = busy;
    ui.hud.classList.toggle("has-pending", has);
  }

  function setStatus(msg) {
    ui.status.textContent = msg || "";
    ui.status.classList.toggle("hidden", !msg);
  }

  function toast(msg, isErr) {
    const el = document.createElement("div");
    el.className = "toast" + (isErr ? " err" : "");
    el.textContent = msg;
    ui.toasts.appendChild(el);
    while (ui.toasts.children.length > 3) ui.toasts.firstChild.remove();
    requestAnimationFrame(() => el.classList.add("show"));
    setTimeout(() => { el.classList.remove("show"); setTimeout(() => el.remove(), 300); }, isErr ? 4200 : 2600);
  }

  function modal(opts) {
    ui.modalTitle.textContent = opts.title || "";
    ui.modalBody.innerHTML = opts.body || "";
    ui.modalFoot.innerHTML = "";
    let last = null;
    (opts.buttons || [{ text: "確定", cls: "btn btn-primary" }]).forEach((b) => {
      const el = document.createElement("button");
      el.className = b.cls || "btn";
      el.textContent = b.text;
      el.addEventListener("click", () => {
        if (b.onClick && b.onClick() === false) return;
        closeModal();
      });
      ui.modalFoot.appendChild(el);
      last = el;
    });
    ui.modal.classList.remove("hidden");
    hideTip();
    if (last) last.focus();
  }
  function modalProgress(title, text) {
    ui.modalTitle.textContent = title;
    ui.modalBody.innerHTML = '<div class="mprog"><div class="spinner"></div><div>' + esc(text) + "</div></div>";
    ui.modalFoot.innerHTML = "";
    ui.modal.classList.remove("hidden");
  }
  function closeModal() {
    if (busy) return;
    ui.modal.classList.add("hidden");
  }
  function modalOpen() { return !ui.modal.classList.contains("hidden"); }

  function updateTip(n, x, y) {
    if (!n || modalOpen()) { hideTip(); return; }
    const pre = previewSet();
    const rem = state.sp - pendingCost();
    const st = nodeStatus(n, pre, rem);
    const th = n.theme;
    const eff = effectText(n);
    let stText, stCls = "st-" + st;
    if (st === "root") stText = "天賦起點：從相鄰的節點開始點亮";
    else if (st === "owned") stText = "已學會";
    else if (st === "pending") stText = "待保存（第 " + (pending.indexOf(n.id) + 1) + " 個）・再點一次取消";
    else if (st === "avail") stText = "可學・點擊加入暫選";
    else if (st === "nopoint") stText = "點數不足（需要 " + n.cost + " 點，剩 " + rem + " 點）";
    else stText = "需要先學相鄰節點";
    let slotLine = "";
    if (n.type === "skillslot") {
      const sl = slotOf(n.slot);
      if (st === "owned" && sl && sl.skill) slotLine = sl.name + " Lv" + sl.lv + " / " + sl.max + "（點擊升級）";
      else if (st === "owned") slotLine = "尚未選技能（點擊選擇）";
      else if (mode() !== "bridge" && !state.job) slotLine = "只限進階二轉職業";
      else slotLine = "學會後可選一招" + (state.jobName ? "「" + state.jobName + "」" : "") + "三轉技能";
    }
    const tip = ui.tip;
    tip.style.setProperty("--c", th.main);
    tip.innerHTML =
      '<div class="tip-head"><span class="tip-type">' + esc(TYPE_LABEL[n.id === rootId ? "start" : n.type] || "天賦") + "</span>" +
        (n.id === rootId ? "" : '<span class="tip-branch">' + esc(th.name) + "</span>") + "</div>" +
      '<div class="tip-name">' + esc(n.name) + "</div>" +
      (eff ? '<div class="tip-eff"><span>效果</span>' + esc(eff) + "</div>" : "") +
      (slotLine ? '<div class="tip-row"><span>技能</span><b>' + esc(slotLine) + "</b></div>" : "") +
      (n.id === rootId ? "" : '<div class="tip-row"><span>花費</span><b>' + n.cost + " 點</b></div>") +
      '<div class="tip-state ' + stCls + '">' + esc(stText) + "</div>";
    tip.classList.remove("hidden");
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let left = x + 18, top = y + 18;
    if (left + w > W - 8) left = x - w - 18;
    if (top + h > H - 8) top = y - h - 18;
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, top) + "px";
  }
  function hideTip() { ui.tip.classList.add("hidden"); }

  function esc(s) {
    return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  // ---------- 繪圖 ----------
  const starFar = makeStarTile(512, 260, 0.9, 0.55, 7);
  const starNear = makeStarTile(640, 70, 1.6, 0.85, 1913);
  const patFar = ctx.createPattern(starFar, "repeat");
  const patNear = ctx.createPattern(starNear, "repeat");

  function makeStarTile(size, count, maxR, alpha, seed) {
    const c = document.createElement("canvas");
    c.width = c.height = size;
    const g = c.getContext("2d");
    let s = seed;
    const rnd = () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
    for (let i = 0; i < count; i++) {
      const x = rnd() * size, y = rnd() * size, r = rnd() * maxR + 0.3, a = alpha * (0.3 + rnd() * 0.7), hue = rnd();
      g.fillStyle = hue < 0.15 ? "rgba(255,220,170," + a + ")" : hue < 0.32 ? "rgba(170,190,255," + a + ")" : "rgba(230,236,255," + a + ")";
      g.beginPath();
      g.arc(x, y, r, 0, Math.PI * 2);
      g.fill();
    }
    return c;
  }

  function w2s(x, y) { return [x * view.scale + view.ox, y * view.scale + view.oy]; }
  function s2w(sx, sy) { return [(sx - view.ox) / view.scale, (sy - view.oy) / view.scale]; }
  function markDirty() { dirty = true; }

  function loop(t) {
    requestAnimationFrame(loop);
    if (!dirty && !(animating && t - lastDraw > 40)) return;
    dirty = false;
    lastDraw = t;
    draw(t);
  }

  function drawBackground() {
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, "#070a15");
    bg.addColorStop(1, "#0b1122");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);
    tilePattern(patFar, starFar.width, 0.05);
    tilePattern(patNear, starNear.width, 0.14);
  }
  function tilePattern(pat, size, par) {
    const ox = (((view.ox * par) % size) + size) % size - size;
    const oy = (((view.oy * par) % size) + size) % size - size;
    ctx.save();
    ctx.translate(ox, oy);
    ctx.fillStyle = pat;
    ctx.fillRect(0, 0, W + size * 2, H + size * 2);
    ctx.restore();
  }

  function drawWorldDecor() {
    const s = view.scale;
    groups.forEach((g) => {
      const [gx, gy] = w2s(g.x, g.y);
      const R = (g.r * 1.3 + 140) * s;
      const grd = ctx.createRadialGradient(gx, gy, 0, gx, gy, R);
      grd.addColorStop(0, "rgba(" + g.theme.glow + ",0.11)");
      grd.addColorStop(0.6, "rgba(" + g.theme.glow + ",0.04)");
      grd.addColorStop(1, "rgba(" + g.theme.glow + ",0)");
      ctx.fillStyle = grd;
      ctx.fillRect(gx - R, gy - R, R * 2, R * 2);
    });
    const root = byId[rootId];
    if (!root) return;
    const [cx, cy] = w2s(root.x, root.y);
    ctx.lineWidth = 1;
    ringRadii.forEach((rr, i) => {
      ctx.strokeStyle = i % 2 ? "rgba(200,180,120,0.05)" : "rgba(170,190,240,0.06)";
      ctx.setLineDash(i % 2 ? [4, 6] : []);
      ctx.beginPath();
      ctx.arc(cx, cy, rr * s, 0, Math.PI * 2);
      ctx.stroke();
    });
    ctx.setLineDash([]);
  }

  function onScreen(x, y, m) { return x > -m && y > -m && x < W + m && y < H + m; }

  function draw(t) {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawBackground();
    if (!nodes.length) return;
    drawWorldDecor();

    const s = view.scale;
    const pre = previewSet();
    const rem = state.sp - pendingCost();
    const stMap = new Map();
    let anyAnim = pending.length > 0;
    nodes.forEach((n) => {
      const st = nodeStatus(n, pre, rem);
      stMap.set(n.id, st);
      if (st === "avail") anyAnim = true;
    });
    animating = anyAnim;

    // 連線
    const isOn = (x) => x === "owned" || x === "root";
    const isPre = (x) => isOn(x) || x === "pending";
    const isOpen = (x) => x === "avail" || x === "nopoint";
    const buckets = { off: [], avail: [], owned: [], pending: [] };
    edges.forEach((e) => {
      const sa = stMap.get(e[0].id), sb = stMap.get(e[1].id);
      let k = "off";
      if (isOn(sa) && isOn(sb)) k = "owned";
      else if (isPre(sa) && isPre(sb)) k = "pending";
      else if ((isPre(sa) && isOpen(sb)) || (isPre(sb) && isOpen(sa))) k = "avail";
      buckets[k].push(e);
    });
    ctx.lineCap = "round";
    const line = (e) => {
      const a = w2s(e[0].x, e[0].y), b = w2s(e[1].x, e[1].y);
      if ((a[0] < 0 && b[0] < 0) || (a[1] < 0 && b[1] < 0) || (a[0] > W && b[0] > W) || (a[1] > H && b[1] > H)) return false;
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]);
      return true;
    };
    const edgeTheme = (e) => (e[0].id === rootId ? e[1] : e[0]).theme;

    ctx.lineWidth = Math.max(1, 2 * s);
    ctx.strokeStyle = "rgba(62,74,112,0.6)";
    buckets.off.forEach((e) => { if (line(e)) ctx.stroke(); });

    ctx.lineWidth = Math.max(1.2, 2.4 * s);
    ctx.globalAlpha = 0.45 + 0.2 * Math.sin(t / 500);
    buckets.avail.forEach((e) => { if (line(e)) { ctx.strokeStyle = edgeTheme(e).main; ctx.stroke(); } });
    ctx.globalAlpha = 1;

    buckets.owned.forEach((e) => {
      if (!line(e)) return;
      const th = edgeTheme(e);
      ctx.lineWidth = Math.max(4, 10 * s); ctx.strokeStyle = "rgba(" + th.glow + ",0.2)"; ctx.stroke();
      ctx.lineWidth = Math.max(1.8, 3.4 * s); ctx.strokeStyle = th.main; ctx.stroke();
      ctx.lineWidth = Math.max(0.8, 1.2 * s); ctx.strokeStyle = th.accent; ctx.stroke();
    });

    buckets.pending.forEach((e) => {
      if (!line(e)) return;
      ctx.lineWidth = Math.max(4, 9 * s); ctx.strokeStyle = "rgba(" + PENDING.glow + ",0.16)"; ctx.stroke();
      ctx.setLineDash([Math.max(4, 9 * s), Math.max(3, 6 * s)]);
      ctx.lineDashOffset = -t / 35;
      ctx.lineWidth = Math.max(1.6, 2.8 * s); ctx.strokeStyle = PENDING.ring; ctx.stroke();
      ctx.setLineDash([]);
    });

    // 節點（暗的先畫，亮的蓋上）
    const order = { locked: 0, nopoint: 1, avail: 2, owned: 3, root: 3, pending: 4 };
    const vis = [];
    nodes.forEach((n) => {
      const [x, y] = w2s(n.x, n.y);
      const r = radiusOf(n) * s;
      if (onScreen(x, y, r * 3 + 80)) vis.push({ n, x, y, r, st: stMap.get(n.id) });
    });
    vis.sort((a, b) => order[a.st] - order[b.st]);
    vis.forEach((v) => drawNode(v.n, v.st, v.x, v.y, v.r, t));
    vis.forEach((v) => drawLabel(v.n, v.st, v.x, v.y, v.r));
  }

  function shapePath(n, x, y, r) {
    ctx.beginPath();
    if (n.id === rootId) {
      for (let i = 0; i < 16; i++) {
        const a = -Math.PI / 2 + (i * Math.PI) / 8;
        const rr = i % 2 ? r * 0.6 : r;
        const px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr;
        if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py);
      }
      ctx.closePath();
    } else if (n.type === "keystone") {
      for (let i = 0; i < 8; i++) {
        const a = Math.PI / 8 + (i * Math.PI) / 4;
        const px = x + Math.cos(a) * r, py = y + Math.sin(a) * r;
        if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py);
      }
      ctx.closePath();
    } else if (n.type === "skillslot") {
      for (let i = 0; i < 6; i++) {
        const a = -Math.PI / 2 + (i * Math.PI) / 3;
        const px = x + Math.cos(a) * r, py = y + Math.sin(a) * r;
        if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py);
      }
      ctx.closePath();
    } else {
      ctx.arc(x, y, r, 0, Math.PI * 2);
    }
  }

  function glowAt(x, y, R, rgb, a) {
    const g = ctx.createRadialGradient(x, y, 0, x, y, R);
    g.addColorStop(0, "rgba(" + rgb + "," + a + ")");
    g.addColorStop(1, "rgba(" + rgb + ",0)");
    ctx.fillStyle = g;
    ctx.fillRect(x - R, y - R, R * 2, R * 2);
  }

  function drawNode(n, st, x, y, r, t) {
    const s = view.scale;
    const th = n.theme;
    const pulse = 0.5 + 0.5 * Math.sin(t / 420 + n.id);
    const big = isBig(n);
    const lw = Math.max(1.2, 2 * s);
    const lit = st === "owned" || st === "root";

    if (lit) glowAt(x, y, r * (n.type === "keystone" || n.id === rootId ? 3 : 2.4), th.glow, big ? 0.55 : 0.42);
    else if (st === "pending") glowAt(x, y, r * 2.6, PENDING.glow, 0.35 + 0.25 * pulse);
    else if (st === "avail") glowAt(x, y, r * 2.2, th.glow, 0.1 + 0.14 * pulse);

    // 大節點外框
    if (big) {
      const alpha = lit ? 1 : st === "pending" ? 0.95 : st === "avail" ? 0.7 : 0.28;
      ctx.globalAlpha = alpha;
      shapePath(n, x, y, r + Math.max(2.5, 4.5 * s));
      ctx.fillStyle = "#0a0d18";
      ctx.fill();
      ctx.lineWidth = Math.max(1, 1.6 * s);
      ctx.strokeStyle = GOLD;
      ctx.stroke();
      ctx.globalAlpha = 1;
    }

    shapePath(n, x, y, r);
    if (lit) {
      const g = ctx.createRadialGradient(x - r * 0.35, y - r * 0.35, r * 0.1, x, y, r);
      g.addColorStop(0, th.accent);
      g.addColorStop(0.55, th.main);
      g.addColorStop(1, th.dark);
      ctx.fillStyle = g;
    } else if (st === "pending") {
      const g = ctx.createRadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r);
      g.addColorStop(0, "#fff6d6");
      g.addColorStop(0.5, th.main);
      g.addColorStop(1, "#4a3512");
      ctx.fillStyle = g;
    } else {
      ctx.fillStyle = st === "avail" ? "#151c30" : st === "nopoint" ? "#131929" : "#0d1220";
    }
    ctx.fill();
    if (st === "avail" || st === "nopoint") {
      ctx.fillStyle = "rgba(" + th.glow + "," + (st === "avail" ? 0.2 : 0.07) + ")";
      ctx.fill();
    }

    ctx.lineWidth = lw;
    if (lit) {
      ctx.strokeStyle = th.accent;
      ctx.stroke();
    } else if (st === "pending") {
      ctx.strokeStyle = PENDING.ring;
      ctx.stroke();
      ctx.save();
      ctx.setLineDash([Math.max(3, 5 * s), Math.max(2, 4 * s)]);
      ctx.lineDashOffset = -t / 40;
      ctx.lineWidth = Math.max(1.2, 1.8 * s);
      ctx.beginPath();
      ctx.arc(x, y, r + Math.max(4, (big ? 9 : 5) * s), 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    } else if (st === "avail") {
      ctx.globalAlpha = 0.6 + 0.4 * pulse;
      ctx.strokeStyle = th.main;
      ctx.stroke();
      ctx.globalAlpha = 1;
    } else if (st === "nopoint") {
      ctx.strokeStyle = "rgba(210,120,120,0.6)";
      ctx.setLineDash([3, 3]);
      ctx.stroke();
      ctx.setLineDash([]);
    } else {
      ctx.lineWidth = Math.max(1, 1.4 * s);
      ctx.strokeStyle = "#2a3350";
      ctx.stroke();
    }

    // 圖示字
    const glyph = glyphOf(n);
    if (glyph && r >= 6) {
      const fs = Math.max(7, r * (glyph.length > 1 ? 0.72 : 1.05));
      ctx.font = "700 " + fs + 'px "Microsoft JhengHei", "PingFang TC", sans-serif';
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const col = lit ? "#ffffff" : st === "pending" ? "#fffbe8" : st === "avail" ? th.accent : st === "nopoint" ? "#7d6a6a" : "#3c4766";
      if (lit || st === "pending") {
        ctx.fillStyle = "rgba(0,0,0,0.55)";
        ctx.fillText(glyph, x + 1, y + 1.5);
      }
      ctx.fillStyle = col;
      ctx.fillText(glyph, x, y + 0.5);
    }

    // 暫選順序徽章
    if (st === "pending" && s >= 0.4) {
      const idx = pending.indexOf(n.id) + 1;
      const br = Math.max(6, 7.5 * s);
      const bx = x + r * 0.8, by = y - r * 0.8;
      ctx.beginPath();
      ctx.arc(bx, by, br, 0, Math.PI * 2);
      ctx.fillStyle = PENDING.ring;
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = "#5a4214";
      ctx.stroke();
      ctx.fillStyle = "#2a1d05";
      ctx.font = "800 " + Math.max(8, br * 1.2) + "px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(String(idx), bx, by + 0.5);
    }

    if (hoverId === n.id) {
      ctx.lineWidth = Math.max(1.2, 1.6 * s);
      ctx.strokeStyle = "rgba(255,255,255,0.85)";
      shapePath(n, x, y, r + Math.max(4, (big ? 8 : 5) * s));
      ctx.stroke();
    }
  }

  function drawLabel(n, st, x, y, r) {
    const s = view.scale;
    const big = isBig(n);
    if (big ? s < 0.45 : s < 1.1) return;
    const fs = Math.max(10, Math.min(15, (big ? 12.5 : 11) * s));
    ctx.font = (big ? "700 " : "500 ") + fs + 'px "Microsoft JhengHei", "PingFang TC", sans-serif';
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    const ty = y + r + (big ? 7 : 4) * s + 2;
    const col = st === "owned" || st === "root" ? n.theme.accent
      : st === "pending" ? PENDING.ring
      : st === "avail" ? "#d6def5"
      : st === "nopoint" ? "#8a8296" : "#56617f";
    ctx.lineWidth = 3;
    ctx.strokeStyle = "rgba(5,8,16,0.9)";
    ctx.strokeText(n.name, x, ty);
    ctx.fillStyle = col;
    ctx.fillText(n.name, x, ty);
  }

  // ---------- 視角 ----------
  function fitView() {
    if (!nodes.length) return;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    nodes.forEach((n) => {
      const r = radiusOf(n) + 14;
      minX = Math.min(minX, n.x - r - 30); maxX = Math.max(maxX, n.x + r + 30);
      minY = Math.min(minY, n.y - r); maxY = Math.max(maxY, n.y + r + 22);
    });
    const topPad = Math.min(H * 0.4, ui.hud.getBoundingClientRect().bottom + 16);
    const pad = 24, botPad = 56;
    const aw = Math.max(100, W - pad * 2), ah = Math.max(100, H - topPad - botPad);
    const sc = Math.max(0.12, Math.min(1.6, aw / (maxX - minX), ah / (maxY - minY)));
    view.scale = sc;
    minScale = Math.min(0.25, sc * 0.6);
    maxScale = Math.max(3, sc * 2);
    view.ox = pad + aw / 2 - ((minX + maxX) / 2) * sc;
    view.oy = topPad + ah / 2 - ((minY + maxY) / 2) * sc;
  }

  function resize() {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    const pw = W, ph = H;
    W = window.innerWidth;
    H = window.innerHeight;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    canvas.style.width = W + "px";
    canvas.style.height = H + "px";
    if (pw && ph) { view.ox += (W - pw) / 2; view.oy += (H - ph) / 2; }
    markDirty();
  }

  // ---------- 互動 ----------
  function pickNode(sx, sy) {
    let best = null, bestD = Infinity;
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      const [nx, ny] = w2s(n.x, n.y);
      const r = radiusOf(n) * view.scale + 4;
      const d = (sx - nx) ** 2 + (sy - ny) ** 2;
      if (d <= r * r && d < bestD) { best = n; bestD = d; }
    }
    return best;
  }

  canvas.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* 合成事件沒有實體指標 */ }
    drag = { x: e.clientX, y: e.clientY, ox: view.ox, oy: view.oy, moved: false };
    canvas.classList.add("grabbing");
  });
  canvas.addEventListener("pointermove", (e) => {
    lastMouse = { x: e.clientX, y: e.clientY };
    if (drag) {
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
      if (drag.moved) {
        view.ox = drag.ox + dx;
        view.oy = drag.oy + dy;
        hideTip();
        markDirty();
      }
      return;
    }
    const n = pickNode(e.clientX, e.clientY);
    const id = n ? n.id : null;
    if (id !== hoverId) { hoverId = id; markDirty(); }
    canvas.classList.toggle("pointer", !!n);
    updateTip(n, e.clientX, e.clientY);
  });
  canvas.addEventListener("pointerup", (e) => {
    if (drag && !drag.moved) {
      const n = pickNode(e.clientX, e.clientY);
      if (n) onNodeClick(n);
    }
    drag = null;
    canvas.classList.remove("grabbing");
  });
  canvas.addEventListener("pointercancel", () => { drag = null; canvas.classList.remove("grabbing"); });
  canvas.addEventListener("pointerleave", () => {
    if (drag) return;
    if (hoverId !== null) { hoverId = null; markDirty(); }
    hideTip();
  });
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    const [wx, wy] = s2w(e.clientX, e.clientY);
    view.scale = Math.min(maxScale, Math.max(minScale, view.scale * factor));
    view.ox = e.clientX - wx * view.scale;
    view.oy = e.clientY - wy * view.scale;
    hideTip();
    markDirty();
  }, { passive: false });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && modalOpen()) { closeModal(); return; }
    if (modalOpen() || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.key === "f" || e.key === "F") { fitView(); markDirty(); }
  });
  window.addEventListener("resize", () => { resize(); });
  window.addEventListener("beforeunload", (e) => {
    if (!pending.length) return;
    e.preventDefault();
    e.returnValue = "";
  });
})();
