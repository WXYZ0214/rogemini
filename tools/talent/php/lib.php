<?php
// 天賦網頁共用：DB 連線、節點圖、session、規則驗證（SQL 為唯一真相）
declare(strict_types=1);

if (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === realpath(__FILE__)) {
	http_response_code(403);
	exit;
}

ini_set('display_errors', '0');

const TALENT_SESSION_IDLE = 1800;

function talent_db(): PDO
{
	static $pdo = null;
	if ($pdo instanceof PDO) {
		return $pdo;
	}
	// 帳密沿用 htdocs/api/db_config.php（與 Pandas conf/inter_athena.conf 一致，.htaccess 已擋外部讀取）
	$cfg = require __DIR__ . '/../api/db_config.php';
	$dsn = sprintf('mysql:host=%s;port=%d;dbname=%s;charset=%s',
		$cfg['host'], (int)$cfg['port'], $cfg['db'], $cfg['charset'] ?? 'utf8mb4');
	$pdo = new PDO($dsn, $cfg['user'], $cfg['pass'], [
		PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
		PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
		PDO::ATTR_EMULATE_PREPARES => false,
	]);
	return $pdo;
}

// 節點圖：與網頁、gen_talent.py 同一份 talent_nodes.json
function talent_graph(): array
{
	static $g = null;
	if ($g !== null) {
		return $g;
	}
	$j = json_decode((string)file_get_contents(__DIR__ . '/talent_nodes.json'), true);
	if (!is_array($j) || !isset($j['nodes']) || !is_array($j['nodes'])) {
		throw new RuntimeException('talent_nodes.json 讀取失敗');
	}
	$nodes = [];
	foreach ($j['nodes'] as $n) {
		$nodes[(int)$n['id']] = [
			'cost' => (int)($n['cost'] ?? 0),
			'links' => array_map('intval', $n['links'] ?? []),
			'slot' => (int)($n['slot'] ?? 0),
			'ks' => ($n['type'] ?? '') === 'keystone',
			'req' => (int)($n['req'] ?? 0),
		];
	}
	return $g = [
		'root' => (int)($j['meta']['root'] ?? 1),
		'ks_max' => (int)($j['meta']['keystone_max'] ?? 3),
		'nodes' => $nodes,
	];
}

// 標記角色天賦有變更（2026-10-09 起遊戲端已不再讀取 talent_dirty，玩家重登或 @talent sync 才套用；保留寫入無害）
function talent_mark_dirty(PDO $db, int $cid): void
{
	$db->prepare('INSERT INTO `talent_dirty` (`char_id`,`ts`) VALUES (?,UNIX_TIMESTAMP()) ON DUPLICATE KEY UPDATE `ts`=VALUES(`ts`)')->execute([$cid]);
}

// 三轉技能格設定：與 NPC（gen_talent.py 產生）同一份 talent_skills.json
function talent_skillcfg(): array
{
	static $c = null;
	if ($c !== null) {
		return $c;
	}
	$j = json_decode((string)file_get_contents(__DIR__ . '/talent_skills.json'), true);
	if (!is_array($j) || !isset($j['skills'], $j['jobs'], $j['meta']['slot_nodes'], $j['meta']['upcost'])) {
		throw new RuntimeException('talent_skills.json 讀取失敗');
	}
	$jobs = [];
	foreach ($j['jobs'] as $job => $def) {
		$list = [];
		foreach ($def['list'] as $name) {
			$s = $j['skills'][$name];
			$list[(int)$s['id']] = ['id' => (int)$s['id'], 'name' => (string)$s['name'], 'max' => (int)$s['max'], 'desc' => (string)($s['desc'] ?? '')];
		}
		$jobs[(int)$job] = ['name' => (string)$def['name'], 'list' => $list];
	}
	$slots = [];
	foreach ($j['meta']['slot_nodes'] as $s => $node) {
		$slots[(int)$s] = (int)$node;
	}
	ksort($slots);
	$upcost = [];
	foreach ($j['meta']['upcost'] as $lv => $cost) {
		$upcost[(int)$lv] = (int)$cost;
	}
	$alias = [];
	foreach ($j['meta']['job_alias'] ?? [] as $a => $b) {
		$alias[(int)$a] = (int)$b;
	}
	return $c = ['jobs' => $jobs, 'slots' => $slots, 'upcost' => $upcost, 'alias' => $alias];
}

// 角色職業 → 技能格職業代碼（騎乘職業換成本職）；非進階二轉回 0。轉職時 map-server 會立即存檔，char.class 為最新
function talent_job(PDO $db, int $cid): int
{
	$cfg = talent_skillcfg();
	$st = $db->prepare('SELECT `class` FROM `char` WHERE `char_id`=?');
	$st->execute([$cid]);
	$c = (int)$st->fetchColumn();
	$c = $cfg['alias'][$c] ?? $c;
	return isset($cfg['jobs'][$c]) ? $c : 0;
}

// 技能格狀態：slot => ['skill','lv']（只列有選技能的格）
function talent_slot_rows(PDO $db, int $cid): array
{
	$st = $db->prepare('SELECT `slot`,`skill_id`,`skill_lv` FROM `talent_skill` WHERE `char_id`=?');
	$st->execute([$cid]);
	$out = [];
	foreach ($st->fetchAll() as $r) {
		$out[(int)$r['slot']] = ['skill' => (int)$r['skill_id'], 'lv' => (int)$r['skill_lv']];
	}
	return $out;
}

function talent_session_start(): void
{
	$path = rtrim(str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME'] ?? '/')), '/') . '/';
	session_name('TALENTSID');
	session_set_cookie_params([
		'lifetime' => 0,
		'path' => $path,
		'httponly' => true,
		'samesite' => 'Lax',
	]);
	session_start();
	if (isset($_SESSION['talent_last']) && time() - (int)$_SESSION['talent_last'] > TALENT_SESSION_IDLE) {
		$_SESSION = [];
	}
	$_SESSION['talent_last'] = time();
}

function talent_session_char(): int
{
	return (int)($_SESSION['talent_cid'] ?? 0);
}

// 一次性 token 換 session；成功回 true
function talent_consume_token(string $token): bool
{
	if (!preg_match('/^[0-9a-f]{32,64}$/', $token)) {
		return false;
	}
	$db = talent_db();
	$st = $db->prepare('UPDATE `talent_token` SET `used`=1 WHERE `token`=? AND `used`=0 AND `expire`>=?');
	$st->execute([$token, time()]);
	if ($st->rowCount() !== 1) {
		return false;
	}
	$st = $db->prepare('SELECT `account_id`,`char_id`,`char_name` FROM `talent_token` WHERE `token`=?');
	$st->execute([$token]);
	$row = $st->fetch();
	if (!$row || (int)$row['char_id'] <= 0) {
		return false;
	}
	session_regenerate_id(true);
	$_SESSION = [
		'talent_cid' => (int)$row['char_id'],
		'talent_aid' => (int)$row['account_id'],
		'talent_name' => (string)$row['char_name'],
		'talent_csrf' => bin2hex(random_bytes(16)),
		'talent_last' => time(),
	];
	return true;
}

function talent_state(int $cid): array
{
	$db = talent_db();
	$st = $db->prepare('SELECT `sp`,`spent`,`reset_credit` FROM `talent_points` WHERE `char_id`=?');
	$st->execute([$cid]);
	$p = $st->fetch() ?: ['sp' => 0, 'spent' => 0, 'reset_credit' => 1];
	$owned = talent_owned($db, $cid);
	$cfg = talent_skillcfg();
	$job = talent_job($db, $cid);
	$rows = talent_slot_rows($db, $cid);
	$slots = [];
	foreach ($cfg['slots'] as $s => $node) {
		$r = $rows[$s] ?? null;
		$sk = ($r && $job && isset($cfg['jobs'][$job]['list'][$r['skill']])) ? $cfg['jobs'][$job]['list'][$r['skill']] : null;
		$slots[] = [
			'slot' => $s,
			'node' => $node,
			'open' => in_array($node, $owned, true),
			'skill' => $r ? $r['skill'] : 0,
			'lv' => $r ? ($sk ? min($r['lv'], $sk['max']) : $r['lv']) : 0,
			'max' => $sk ? $sk['max'] : 0,
			'name' => $sk ? $sk['name'] : '',
			'valid' => $r === null || $sk !== null,
		];
	}
	return [
		'sp' => (int)$p['sp'],
		'spent' => (int)$p['spent'],
		'reset_credit' => (int)$p['reset_credit'],
		'reset_zeny' => 10000,
		'owned' => $owned,
		'job' => $job,
		'job_name' => $job ? $cfg['jobs'][$job]['name'] : '',
		'slots' => $slots,
		'skills' => $job ? array_values($cfg['jobs'][$job]['list']) : [],
		'upcost' => $cfg['upcost'],
	];
}

function talent_owned(PDO $db, int $cid): array
{
	$st = $db->prepare('SELECT `node_id` FROM `talent_data` WHERE `char_id`=? ORDER BY `node_id`');
	$st->execute([$cid]);
	return array_map('intval', $st->fetchAll(PDO::FETCH_COLUMN));
}

// 學習節點：與遊戲端 F_TalentLearn 同規則（存在、非 root、未學、連到 root 或已學、點數足夠）；成功回 ''，失敗回錯誤碼
function talent_learn(int $cid, int $id): string
{
	$g = talent_graph();
	$db = talent_db();
	$db->beginTransaction();
	try {
		$st = $db->prepare('SELECT `sp`,`spent` FROM `talent_points` WHERE `char_id`=? FOR UPDATE');
		$st->execute([$cid]);
		$p = $st->fetch();
		$owned = talent_owned($db, $cid);
		$err = '';
		if (!isset($g['nodes'][$id])) {
			$err = 'NOEXIST';
		} elseif ($id === $g['root']) {
			$err = 'ROOT';
		} elseif (in_array($id, [801, 802, 803], true)) {
			// FreeRO 切 R／真三轉：停用節點 801–803（正式切 R 當天再換 htdocs）
			$err = 'SLOTOFF';
		} elseif (in_array($id, $owned, true)) {
			$err = 'OWNED';
		} elseif ($g['nodes'][$id]['slot'] > 0 && talent_job($db, $cid) === 0) {
			$err = 'NOJOB';
		} elseif ($g['nodes'][$id]['ks'] && count(array_filter($owned, fn($o) => !empty($g['nodes'][$o]['ks']))) >= $g['ks_max']) {
			$err = 'KSMAX';
		} elseif ($g['nodes'][$id]['req'] > 0 && array_sum(array_map(fn($o) => $g['nodes'][$o]['cost'] ?? 0, $owned)) < $g['nodes'][$id]['req']) {
			$err = 'NOREQ';
		} else {
			$linked = false;
			foreach ($g['nodes'][$id]['links'] as $nb) {
				if ($nb === $g['root'] || in_array($nb, $owned, true)) {
					$linked = true;
					break;
				}
			}
			$cost = $g['nodes'][$id]['cost'];
			if (!$linked) {
				$err = 'NOLINK';
			} elseif (!$p || (int)$p['sp'] < $cost) {
				$err = 'NOPOINT';
			} else {
				$db->prepare('INSERT INTO `talent_data` (`char_id`,`node_id`) VALUES (?,?)')->execute([$cid, $id]);
				$db->prepare('UPDATE `talent_points` SET `sp`=`sp`-?, `spent`=`spent`+? WHERE `char_id`=?')->execute([$cost, $cost, $cid]);
				talent_mark_dirty($db, $cid);
			}
		}
		$db->commit();
		return $err;
	} catch (Throwable $e) {
		$db->rollBack();
		throw $e;
	}
}

// 洗點：只能用免費次數（talent_points.reset_credit）；用完要回遊戲內付費洗點（網頁不能扣 Zeny）。成功回 ''，失敗回錯誤碼
function talent_reset(int $cid): string
{
	$db = talent_db();
	$db->beginTransaction();
	try {
		$st = $db->prepare('SELECT `sp`,`spent`,`reset_credit` FROM `talent_points` WHERE `char_id`=? FOR UPDATE');
		$st->execute([$cid]);
		$p = $st->fetch();
		$err = '';
		if (!$p) {
			$err = 'NOTHING';
		} elseif ((int)$p['spent'] <= 0 && !talent_owned($db, $cid) && !talent_slot_rows($db, $cid)) {
			$err = 'NOTHING';
		} elseif ((int)$p['reset_credit'] <= 0) {
			$err = 'NOFREE';
		} else {
			$db->prepare('DELETE FROM `talent_data` WHERE `char_id`=?')->execute([$cid]);
			$db->prepare('DELETE FROM `talent_skill` WHERE `char_id`=?')->execute([$cid]);
			$db->prepare('UPDATE `talent_points` SET `sp`=`sp`+`spent`, `spent`=0, `reset_credit`=`reset_credit`-1 WHERE `char_id`=?')->execute([$cid]);
			talent_mark_dirty($db, $cid);
		}
		$db->commit();
		return $err;
	} catch (Throwable $e) {
		$db->rollBack();
		throw $e;
	}
}

// 技能格選技能（Lv1、不花點）：格已開、職業可用、技能在清單、這格空著、別格沒選過同一招；成功回 ''
function talent_slot_pick(int $cid, int $slot, int $skill): string
{
	// FreeRO 切 R／真三轉：停用技能格選技（正式切 R 當天再換 htdocs）
	return 'SLOTOFF';
	$cfg = talent_skillcfg();
	$db = talent_db();
	$db->beginTransaction();
	try {
		$st = $db->prepare('SELECT `sp` FROM `talent_points` WHERE `char_id`=? FOR UPDATE');
		$st->execute([$cid]);
		$err = '';
		$job = talent_job($db, $cid);
		$rows = talent_slot_rows($db, $cid);
		if (!$st->fetch()) {
			$err = 'NOPOINT';
		} elseif (!isset($cfg['slots'][$slot])) {
			$err = 'BADSLOT';
		} elseif (!in_array($cfg['slots'][$slot], talent_owned($db, $cid), true)) {
			$err = 'NOSLOT';
		} elseif ($job === 0) {
			$err = 'NOJOB';
		} elseif (!isset($cfg['jobs'][$job]['list'][$skill])) {
			$err = 'BADSKILL';
		} elseif (isset($rows[$slot])) {
			$err = 'FILLED';
		} else {
			foreach ($rows as $r) {
				if ($r['skill'] === $skill) {
					$err = 'DUP';
				}
			}
			if ($err === '') {
				$db->prepare('INSERT INTO `talent_skill` (`char_id`,`slot`,`skill_id`,`skill_lv`) VALUES (?,?,?,1)')->execute([$cid, $slot, $skill]);
				talent_mark_dirty($db, $cid);
			}
		}
		$db->commit();
		return $err;
	} catch (Throwable $e) {
		$db->rollBack();
		throw $e;
	}
}

// 技能格升 1 級：花 upcost[新等級] 點（計入 spent，洗點全額返還）；成功回 ''
function talent_slot_up(int $cid, int $slot): string
{
	// FreeRO 切 R／真三轉：停用技能格升級（正式切 R 當天再換 htdocs）
	return 'SLOTOFF';
	$cfg = talent_skillcfg();
	$db = talent_db();
	$db->beginTransaction();
	try {
		$st = $db->prepare('SELECT `sp` FROM `talent_points` WHERE `char_id`=? FOR UPDATE');
		$st->execute([$cid]);
		$p = $st->fetch();
		$err = '';
		$job = talent_job($db, $cid);
		$rows = talent_slot_rows($db, $cid);
		$r = $rows[$slot] ?? null;
		$sk = ($r && $job && isset($cfg['jobs'][$job]['list'][$r['skill']])) ? $cfg['jobs'][$job]['list'][$r['skill']] : null;
		if (!isset($cfg['slots'][$slot])) {
			$err = 'BADSLOT';
		} elseif (!$r) {
			$err = 'EMPTY';
		} elseif (!$sk) {
			$err = 'NOJOB';
		} elseif ($r['lv'] >= $sk['max']) {
			$err = 'MAXLV';
		} else {
			$cost = $cfg['upcost'][$r['lv'] + 1] ?? 0;
			if ($cost <= 0 || !$p || (int)$p['sp'] < $cost) {
				$err = 'NOPOINT';
			} else {
				$db->prepare('UPDATE `talent_skill` SET `skill_lv`=`skill_lv`+1 WHERE `char_id`=? AND `slot`=?')->execute([$cid, $slot]);
				$db->prepare('UPDATE `talent_points` SET `sp`=`sp`-?, `spent`=`spent`+? WHERE `char_id`=?')->execute([$cost, $cost, $cid]);
				talent_mark_dirty($db, $cid);
			}
		}
		$db->commit();
		return $err;
	} catch (Throwable $e) {
		$db->rollBack();
		throw $e;
	}
}

function talent_h(string $s): string
{
	return htmlspecialchars($s, ENT_QUOTES, 'UTF-8');
}
