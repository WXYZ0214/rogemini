<?php
// 天賦網頁入口：?t=<token>（遊戲內 @talent web 產生，一次性、短效）→ 建 session → 轉址去掉 token → 顯示天賦樹
declare(strict_types=1);
require __DIR__ . '/lib.php';

header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: no-referrer');

talent_session_start();
$err = '';
if (isset($_GET['t'])) {
	try {
		if (talent_consume_token((string)$_GET['t'])) {
			header('Location: ./', true, 303);
			exit;
		}
		$err = '連結無效、已過期或已使用過。請回遊戲重新輸入 @talent web 取得新連結。';
	} catch (Throwable $e) {
		error_log('[talent index] ' . $e->getMessage());
		$err = '伺服器暫時無法處理，請稍後再試。';
	}
} elseif (talent_session_char() <= 0) {
	$err = '請在遊戲內輸入 @talent web 取得你的個人連結。';
}

if ($err !== '') {
	http_response_code(403);
	?><!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<title>天賦樹</title>
<link rel="stylesheet" href="talent.css" />
</head>
<body class="errpage">
<div class="errbox">
  <h1>無法開啟天賦樹</h1>
  <p><?= talent_h($err) ?></p>
</div>
</body>
</html>
<?php
	exit;
}
?><!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="talent-api" content="api.php" />
<meta name="talent-csrf" content="<?= talent_h((string)$_SESSION['talent_csrf']) ?>" />
<meta name="talent-name" content="<?= talent_h((string)$_SESSION['talent_name']) ?>" />
<title>天賦樹 - <?= talent_h((string)$_SESSION['talent_name']) ?></title>
<link rel="stylesheet" href="talent.css?v=20261203b" />
</head>
<body>
<canvas id="tree"></canvas>
<script src="talent.js?v=20261203b"></script>
</body>
</html>
