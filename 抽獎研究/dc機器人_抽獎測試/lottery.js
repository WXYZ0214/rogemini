/**
 * 自由仙境每日抽獎（已併入正式 dc機器人\bot.js；測試與正式各持一份）
 * 開獎結果必須在「🏆抽獎得獎」列出每一位參加者與獎項；頭獎另發最新公告；閒聊只留一行指引。不要用第二個 Token 再啟動一份 Bot。
 *
 * 機率：rand(1,10000)（方案 B，2026-12-01 老闆核准；7 件均分 4%）
 *   1-10      = 黃金卡冊 39088              0.1%
 *   11-20     = 女神頸鍊(7日) 39631         0.1%
 *   21-30     = 雷神腰帶(7日) 39632         0.1%
 *   31-130    = 100 P點                     1%
 *   131-530   = 其餘 7 件時效神器合計 4%（均分；6 件各 57／10000＝0.57%，三十二朔月 58／10000＝0.58%）
 *     131-187 雷神之錘(7日) 39633
 *     188-244 史雷普尼爾之靴(7日) 39634
 *     245-301 阿斯富力咖(7日) 39635
 *     302-358 布林喜德(7日) 39636
 *     359-415 海爾伯樂神盾(7日) 39637
 *     416-472 耶夢加得法杖(7日) 39638
 *     473-530 神器 三十二朔月(7日) 39639
 *   531-10000 = 補給品                     94.7%（內容由領獎 NPC 再開）
 *
 * 1418 剛尼爾長矛未加入（老闆尚未裁定）。
 */
'use strict';

const ALBUM = 39088;
const RENT_SEC = 604800;

function taipeiParts(d = new Date()) {
  const fmt = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Taipei',
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
    hourCycle: 'h23',
  });
  const parts = {};
  for (const p of fmt.formatToParts(d)) {
    if (p.type !== 'literal') parts[p.type] = p.value;
  }
  return {
    year: +parts.year, month: +parts.month, day: +parts.day,
    hour: +parts.hour, minute: +parts.minute, second: +parts.second,
    dateStr: `${parts.year}-${parts.month}-${parts.day}`,
  };
}

/** 下一場開獎的台北日（20:00 前算今天，已過 20:00 算明天） */
function nextDrawDate(d = new Date()) {
  const t = taipeiParts(d);
  if (t.hour < 20) return t.dateStr;
  const utc = Date.UTC(t.year, t.month - 1, t.day) + 24 * 3600 * 1000;
  const n = taipeiParts(new Date(utc));
  // 上面用 UTC 日期加一天在台北（無夏令）就是明天
  const dt = new Date(Date.UTC(t.year, t.month - 1, t.day + 1));
  const y = dt.getUTCFullYear();
  const m = String(dt.getUTCMonth() + 1).padStart(2, '0');
  const day = String(dt.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function todayDate(d = new Date()) {
  return taipeiParts(d).dateStr;
}

/** 其餘 7 件時效神器（合計 4%）。最後一件多 1／10000，因 400 無法被 7 整除。 */
const EXTRA_GODS = [
  { item: 39633, name: '雷神之錘(7日)', lo: 131, hi: 187 },
  { item: 39634, name: '史雷普尼爾之靴(7日)', lo: 188, hi: 244 },
  { item: 39635, name: '阿斯富力咖(7日)', lo: 245, hi: 301 },
  { item: 39636, name: '布林喜德(7日)', lo: 302, hi: 358 },
  { item: 39637, name: '海爾伯樂神盾(7日)', lo: 359, hi: 415 },
  { item: 39638, name: '耶夢加得法杖(7日)', lo: 416, hi: 472 },
  { item: 39639, name: '神器 三十二朔月(7日)', lo: 473, hi: 530 },
];

function rollOnce(randFn = null) {
  const r = randFn ? randFn() : (1 + Math.floor(Math.random() * 10000));
  if (r >= 1 && r <= 10) return { tier: 1, item: ALBUM, qty: 1, name: '黃金卡冊', r };
  if (r <= 20) return { tier: 2, item: 39631, qty: 1, name: '女神頸鍊(7日)', r };
  if (r <= 30) return { tier: 3, item: 39632, qty: 1, name: '雷神腰帶(7日)', r };
  if (r <= 130) return { tier: 4, item: 0, qty: 100, name: '100 P點', r };
  if (r <= 530) {
    const g = EXTRA_GODS.find((x) => r >= x.lo && r <= x.hi) || EXTRA_GODS[EXTRA_GODS.length - 1];
    return { tier: 6, item: g.item, qty: 1, name: g.name, r };
  }
  return { tier: 5, item: 0, qty: 1, name: '補給品', r };
}

const slashCommand = {
  name: '每日抽獎',
  description: '報名今晚 20:00 每日抽獎（需綁定；自 12/4 起須當日推廣回報）',
};

/** 開獎日（YYYY-MM-DD）起須先完成當日推廣回報（#PROMO_REPORT_DATE）才可報名 */
const PROMO_REQUIRED_FROM = '2026-12-04';

function drawDateToYmd(drawDate) {
  return Number(String(drawDate).replace(/-/g, ''));
}

/** 帳號是否已於「該開獎日」完成推文管理人回報（與 draw_date 同一 YYYYMMDD） */
async function hasPromoReport(db, accountId, drawDate) {
  const ymd = drawDateToYmd(drawDate);
  const [[row]] = await db.query(
    "SELECT value FROM acc_reg_num WHERE account_id=? AND `key`='#PROMO_REPORT_DATE' AND `index`=0 LIMIT 1",
    [accountId]
  );
  return !!(row && Number(row.value) === ymd);
}

/**
 * 報名。db 需為 mysql2 promise pool。
 */
async function enter(db, discordId) {
  const [[link]] = await db.query('SELECT account_id FROM discord_link WHERE discord_id=?', [discordId]);
  if (!link) return { ok: false, reason: 'unbound' };
  const drawDate = nextDrawDate();
  if (drawDate >= PROMO_REQUIRED_FROM) {
    const okPromo = await hasPromoReport(db, link.account_id, drawDate);
    if (!okPromo) return { ok: false, reason: 'no_promo', drawDate };
  }
  try {
    await db.query(
      'INSERT INTO lottery_entry (draw_date, discord_id, account_id) VALUES (?,?,?)',
      [drawDate, discordId, link.account_id]
    );
  } catch (e) {
    if (e && e.code === 'ER_DUP_ENTRY') return { ok: false, reason: 'already', drawDate };
    throw e;
  }
  return { ok: true, drawDate, account_id: link.account_id };
}

/**
 * 20:00 開獎。以 lottery_draw_run 主鍵防重抽；只處理尚無 result 的報名。
 * 開獎後由 startScheduler／maybeRunAndAnnounce 發文。
 */
async function runDraw(db, d = new Date()) {
  const t = taipeiParts(d);
  if (t.hour < 20) return { skipped: true, reason: 'before_20', date: t.dateStr };
  const drawDate = t.dateStr;

  try {
    await db.query(
      "INSERT INTO lottery_draw_run (draw_date, status, started_at) VALUES (?, 'running', NOW())",
      [drawDate]
    );
  } catch (e) {
    if (e && e.code === 'ER_DUP_ENTRY') {
      const [[run]] = await db.query('SELECT * FROM lottery_draw_run WHERE draw_date=?', [drawDate]);
      if (run && run.status === 'done') return { skipped: true, reason: 'already_done', date: drawDate };
      // status=running：續跑尚未寫入 result 的人
    } else {
      throw e;
    }
  }

  const [entries] = await db.query('SELECT * FROM lottery_entry WHERE draw_date=?', [drawDate]);
  let jackpots = 0;
  const results = [];
  for (const e of entries) {
    const [[exist]] = await db.query(
      'SELECT id FROM lottery_result WHERE draw_date=? AND discord_id=? LIMIT 1',
      [drawDate, e.discord_id]
    );
    if (exist) continue;
    const prize = rollOnce();
    if (prize.tier !== 4 && prize.tier !== 5) jackpots += 1;
    await db.query(
      `INSERT INTO lottery_result
        (draw_date, discord_id, account_id, prize_tier, prize_item, prize_qty, prize_name, rolled_at)
       VALUES (?,?,?,?,?,?,?,NOW())`,
      [drawDate, e.discord_id, e.account_id, prize.tier, prize.item, prize.qty, prize.name]
    );
    results.push({ ...e, prize });
  }
  await db.query(
    "UPDATE lottery_draw_run SET status='done', finished_at=NOW(), entrants=?, jackpots=? WHERE draw_date=?",
    [entries.length, jackpots, drawDate]
  );
  return { skipped: false, date: drawDate, entrants: entries.length, jackpots, results };
}


const DISCORD_MSG_MAX = 1900;

function prizeNameOf(row) {
  if (row.prize && row.prize.name) return row.prize.name;
  return row.prize_name || '獎品';
}
function prizeTierOf(row) {
  if (row.prize && row.prize.tier != null) return row.prize.tier;
  return row.prize_tier;
}
function discordIdOf(row) {
  return row.discord_id || row.discordId;
}
function isJackpot(row) {
  const t = prizeTierOf(row);
  return t !== 4 && t !== 5;
}

/** 把行清單切成不超過 Discord 字數上限的多則訊息 */
function splitLinesToMessages(header, lines, contPrefix) {
  const chunks = [];
  let buf = [header];
  let len = header.length;
  for (const line of lines) {
    const add = 1 + line.length;
    if (buf.length && len + add > DISCORD_MSG_MAX) {
      chunks.push(buf.join('\n'));
      const cont = `${contPrefix}（續）`;
      buf = [cont, line];
      len = cont.length + 1 + line.length;
    } else {
      buf.push(line);
      len += add;
    }
  }
  if (buf.length) chunks.push(buf.join('\n'));
  if (chunks.length > 1) {
    const n = chunks.length;
    chunks[0] = chunks[0].replace(header, `${header}（1/${n}）`);
    for (let i = 1; i < n; i++) {
      chunks[i] = chunks[i].replace('（續）', `（續 ${i + 1}/${n}）`);
    }
  }
  return chunks;
}

/** 🏆抽獎得獎：列出每一位參加者與獎項（必要時拆成多則） */
function buildResultMessages(drawDate, results) {
  if (!results.length) {
    return [`【每日抽獎】${drawDate} 開獎結果：今天沒有人報名。`];
  }
  const header = `【每日抽獎】${drawDate} 開獎結果（共 ${results.length} 人）`;
  const lines = results.map((row) => `<@${discordIdOf(row)}>：${prizeNameOf(row)}`);
  return splitLinesToMessages(header, lines, `【每日抽獎】${drawDate} 開獎結果`);
}

/** 最新公告：只列頭獎／時效神器（無頭獎則傳回空陣列，不發） */
function buildJackpotMessages(drawDate, results) {
  const jacks = results.filter(isJackpot);
  if (!jacks.length) return [];
  const header = `【每日抽獎】${drawDate} 頭獎（共 ${jacks.length} 位）`;
  const lines = jacks.map((row) => `<@${discordIdOf(row)}> 抽中【${prizeNameOf(row)}】`);
  return splitLinesToMessages(header, lines, `【每日抽獎】${drawDate} 頭獎`);
}



// 頻道：完整名單只發「🏆抽獎得獎」；頭獎另發最新公告；閒聊只留一行指引。禁止發到掉寶頻道。
// 可用 .env 覆寫（bot.js 已載入 dotenv）；沒填則用下面預設。
function chId(envKey, fallback) {
  const v = String(process.env[envKey] || '').trim();
  return v || fallback;
}
const GUIDE_CHANNEL_ID = chId('LOTTERY_GUIDE_CHANNEL_ID', '1577209706357727303'); // 🎁抽獎教學
const RESULT_CHANNEL_ID = chId('LOTTERY_RESULT_CHANNEL_ID', '1577209708022861834'); // 🏆抽獎得獎
const CHAT_CHANNEL_ID = chId('LOTTERY_CHAT_POINTER_CHANNEL_ID', '1533617279789568110'); // 💬◟閒聊茶廳（只發一行指引）
const ANN_CHANNEL_ID = chId('LOTTERY_ANN_CHANNEL_ID', '1541668883482677259'); // 🔥最新公告🔥
const DROP_CHANNEL_ID = chId('DROP_CHANNEL_ID', '1559416326383079434'); // 禁止使用

async function loadResults(db, drawDate) {
  const [rows] = await db.query(
    'SELECT * FROM lottery_result WHERE draw_date=? ORDER BY id',
    [drawDate]
  );
  return rows;
}

async function sendChunks(client, channelId, messages) {
  if (String(channelId) === DROP_CHANNEL_ID) {
    throw new Error('refusing to post lottery results to drop channel');
  }
  const ch = await client.channels.fetch(channelId);
  for (const msg of messages) {
    await ch.send({ content: msg, allowedMentions: { parse: ['users'] } });
  }
}

/** 得獎頻道公布全名單；有頭獎再發最新公告；閒聊只留一行指引。已 announced 則跳過，避免重開 Bot 重發。 */
async function announceDraw(client, db, drawDate) {
  const [[run]] = await db.query('SELECT * FROM lottery_draw_run WHERE draw_date=?', [drawDate]);
  if (run && Number(run.announced) === 1) {
    return { skipped: true, reason: 'already_announced', date: drawDate };
  }
  const results = await loadResults(db, drawDate);
  const resultMsgs = buildResultMessages(drawDate, results);
  const jackMsgs = buildJackpotMessages(drawDate, results);
  await sendChunks(client, RESULT_CHANNEL_ID, resultMsgs);
  if (jackMsgs.length) await sendChunks(client, ANN_CHANNEL_ID, jackMsgs);
  const pointer = `【每日抽獎】${drawDate} 開獎結果已公布，請到 <#${RESULT_CHANNEL_ID}> 查看每位參加者抽到的獎。`;
  await sendChunks(client, CHAT_CHANNEL_ID, [pointer]);
  await db.query('UPDATE lottery_draw_run SET announced=1 WHERE draw_date=?', [drawDate]);
  return { skipped: false, date: drawDate, result: resultMsgs.length, jackpotMsgs: jackMsgs.length, people: results.length };
}

let _tickLock = false;
async function maybeRunAndAnnounce(client, db, d = new Date()) {
  const t = taipeiParts(d);
  if (t.hour < 20) return { skipped: true, reason: 'before_20', date: t.dateStr };
  if (_tickLock) return { skipped: true, reason: 'busy' };
  _tickLock = true;
  try {
    const drawn = await runDraw(db, d);
    const date = drawn.date || t.dateStr;
    const ann = await announceDraw(client, db, date);
    return { drawn, ann };
  } finally {
    _tickLock = false;
  }
}

function startScheduler(client, db) {
  const tick = async () => {
    try { await maybeRunAndAnnounce(client, db); }
    catch (e) { console.error('lottery tick', e); }
  };
  setInterval(tick, 30 * 1000);
  setTimeout(tick, 15 * 1000);
  console.log('lottery scheduler: 20:00 Taipei; full list -> 抽獎得獎; jackpots -> 最新公告; pointer -> 閒聊茶廳');
}

module.exports = {
  ALBUM, RENT_SEC, EXTRA_GODS, DISCORD_MSG_MAX, PROMO_REQUIRED_FROM, taipeiParts, nextDrawDate, todayDate, drawDateToYmd, hasPromoReport, rollOnce, slashCommand, enter, runDraw,
  buildResultMessages, buildJackpotMessages, splitLinesToMessages, isJackpot,
  GUIDE_CHANNEL_ID, RESULT_CHANNEL_ID, CHAT_CHANNEL_ID, ANN_CHANNEL_ID, loadResults, announceDraw, maybeRunAndAnnounce, startScheduler,
};
