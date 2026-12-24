<?php
// Run from the command line: php 03-create-user.php yourname
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
require __DIR__ . '/db.php';
$name = trim($argv[1] ?? '');
echo "Password (at least 12 characters, shown as you type): ";
$password = rtrim((string) fgets(STDIN), "\r\n");
if ($name === '' || strlen($password) < 12) { exit("\nGive a username and a password of 12+ characters.\n"); }
$hash = password_hash($password, PASSWORD_DEFAULT);
$db = crevatec_db();
$stmt = $db->prepare("INSERT INTO users (username, password_hash) VALUES (?, ?)");
$stmt->bind_param('ss', $name, $hash);
try { $stmt->execute(); echo "\nUser created.\n"; }
catch (mysqli_sql_exception $e) { echo $e->getCode() === 1062 ? "\nThat username already exists.\n" : "\nCould not create the user: {$e->getMessage()}\n"; exit(1); }
