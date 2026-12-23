<?php
// 天賦網頁 API（同源 fetch）：?action=state（GET）／learn、reset、slot_pick、slot_up（POST + X-Talent-CSRF）
// 身份一律取自 session（由 index.php 以一次性 token 建立），不接受前端傳 char_id
declare(strict_types=1);
require __DIR__ . '/lib.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function talent_out(int $code, array $body): void
{
	http_response_code($code);
	echo json_encode($body, JSON_UNESCAPED_UNICODE);
	exit;
}

talent_session_start();
$cid = talent_session_char();
if ($cid <= 0) {
	talent_out(401, ['ok' => false, 'err' => 'NOSESSION']);
}

$action = (string)($_GET['action'] ?? '');
if ($action !== 'state') {
	if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
		talent_out(405, ['ok' => false, 'err' => 'BADREQ']);
	}
	$csrf = (string)($_SERVER['HTTP_X_TALENT_CSRF'] ?? '');
	if ($csrf === '' || !hash_equals((string)($_SESSION['talent_csrf'] ?? ''), $csrf)) {
		talent_out(403, ['ok' => false, 'err' => 'CSRF']);
	}
}
session_write_close();

try {
	switch ($action) {
		case 'state':
			talent_out(200, ['ok' => true] + talent_state($cid));
		case 'learn':
			$body = json_decode((string)file_get_contents('php://input'), true);
			$id = is_array($body) ? (int)($body['id'] ?? 0) : 0;
			$err = talent_learn($cid, $id);
			talent_out(200, ['ok' => $err === '', 'err' => $err, 'id' => $id] + talent_state($cid));
		case 'reset':
			$err = talent_reset($cid);
			talent_out(200, ['ok' => $err === '', 'err' => $err] + talent_state($cid));
		case 'slot_pick':
		case 'slot_up':
			// FreeRO 切 R／真三轉：停用 T1 技能格 API（正式切 R 當天再換 htdocs；見 README_R切換停用T1.md）
			$body = json_decode((string)file_get_contents('php://input'), true);
			$slot = is_array($body) ? (int)($body['slot'] ?? 0) : 0;
			talent_out(200, ['ok' => false, 'err' => 'SLOTOFF', 'slot' => $slot] + talent_state($cid));
		default:
			talent_out(400, ['ok' => false, 'err' => 'BADREQ']);
	}
} catch (Throwable $e) {
	error_log('[talent api] ' . $e->getMessage());
	talent_out(500, ['ok' => false, 'err' => 'SERVER']);
}
