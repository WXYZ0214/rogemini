<?php
// FreeRO_UI 懸浮窗狀態（測試服專用，2026-10-18 autofarmfix2）
// DLL 呼叫 s.php?t=<32 位 hex token>；map-server 把該玩家的狀態寫在網站根目錄外的
// <xampp>/afui_test_data/<md5(token)>.txt（網址：/api/afui_test/s.php；/api/ 不會被轉到 3338）。沒有 token 讀不到別人的資料；本檔不連資料庫。
header('Content-Type: text/plain; charset=us-ascii');
header('Cache-Control: no-store, no-cache, must-revalidate');
header('X-Content-Type-Options: nosniff');
$t = isset($_GET['t']) ? strtolower((string)$_GET['t']) : '';
if (!preg_match('/^[0-9a-f]{32}$/', $t)) {
    http_response_code(400);
    exit;
}
$root = rtrim(str_replace('\\', '/', $_SERVER['DOCUMENT_ROOT']), '/'); // C:/xampp/htdocs
// afparity：先找靜態資料夾 d/（afui_data_dir 改指到 htdocs/api/afui_test/d 後），再找舊位置（網站根目錄外）
$f = __DIR__ . '/d/' . md5($t) . '.txt';
if (!is_file($f))
    $f = dirname($root) . '/afui_test_data/' . md5($t) . '.txt';
if (!is_file($f)) {
    http_response_code(404);
    exit;
}
$body = @file_get_contents($f, false, null, 0, 16384);
if ($body === false) {
    http_response_code(503);
    exit;
}
echo $body;
