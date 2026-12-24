<?php
/**
*************************************************************************
* PROJECT: Crevatec Smart Inventory
* LEVEL: 03-Professional (PHP and MySQL with login)
* POWERED BY CREVATEC | DEVELOPED BY OLAKUNLE SUNDAY OLALEKAN
*************************************************************************
**/
require __DIR__ . '/db.php';
session_start(['cookie_httponly' => true, 'cookie_samesite' => 'Strict']);
$db = crevatec_db();
$_SESSION['csrf'] ??= bin2hex(random_bytes(32));

function h($text) { return htmlspecialchars((string) $text, ENT_QUOTES, 'UTF-8'); }
function field($key) { return is_string($_POST[$key] ?? null) ? trim($_POST[$key]) : ''; }
function whole($text, $min) { return filter_var($text, FILTER_VALIDATE_INT, ['options' => ['min_range' => $min, 'max_range' => 1000000000]]); }
function go($message) { $_SESSION['flash'] = $message; header('Location: ' . strtok($_SERVER['REQUEST_URI'], '?')); exit; }

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    if (!hash_equals($_SESSION['csrf'], field('csrf'))) { http_response_code(403); exit('Form expired. Reload the page.'); }
    $action = field('action');
    if ($action === 'login') {
        $name = field('username');
        $stmt = $db->prepare('SELECT id, password_hash FROM users WHERE username = ?');
        $stmt->bind_param('s', $name);
        $stmt->execute();
        $user = $stmt->get_result()->fetch_assoc();
        if ($user && password_verify((string) ($_POST['password'] ?? ''), $user['password_hash'])) {
            session_regenerate_id(true);
            $_SESSION['user'] = $name;
            go('Signed in.');
        }
        go('Wrong username or password.');
    }
    if (empty($_SESSION['user'])) { http_response_code(401); exit('Sign in first.'); }
    if ($action === 'logout') { $_SESSION = []; session_destroy(); header('Location: ' . strtok($_SERVER['REQUEST_URI'], '?')); exit; }
    if ($action === 'add') {
        $name = field('name');
        $qty = whole(field('qty'), 0);
        $price = field('price');
        if ($name === '' || strlen($name) > 160 || $qty === false || !preg_match('/^\d{1,7}(\.\d{1,2})?$/', $price)) {
            go('Not saved. Enter a name, a whole quantity of 0 or more, and a price of 0 or more.');
        }
        $price = (float) $price;
        $value = $qty * $price;
        $stmt = $db->prepare('INSERT INTO stock (item_name, qty, price, total_val) VALUES (?, ?, ?, ?)');
        $stmt->bind_param('sidd', $name, $qty, $price, $value);
        $stmt->execute();
        go("$name added.");
    }
    if ($action === 'sell') {
        $id = whole(field('id'), 1);
        $qty = whole(field('qty'), 1);
        if ($id === false || $qty === false) { go('Enter a whole quantity of 1 or more.'); }
        $db->begin_transaction();
        $stmt = $db->prepare('UPDATE stock SET qty = qty - ?, total_val = qty * price WHERE id = ? AND qty >= ?');
        $stmt->bind_param('iii', $qty, $id, $qty);
        $stmt->execute();
        if ($stmt->affected_rows !== 1) { $db->rollback(); go('Not enough stock for that sale.'); }
        $stmt = $db->prepare('INSERT INTO sales (stock_id, qty, unit_price) SELECT id, ?, price FROM stock WHERE id = ?');
        $stmt->bind_param('ii', $qty, $id);
        $stmt->execute();
        $db->commit();
        go('Sale recorded.');
    }
}
$message = $_SESSION['flash'] ?? '';
unset($_SESSION['flash']);
$token = '<input type="hidden" name="csrf" value="' . h($_SESSION['csrf']) . '">';
?>

<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Crevatec Pro | Enterprise Inventory</title>
    <style>
        body { font-family: 'Segoe UI', sans-serif; background: #f4f7f6; color: #2C3E50; padding: 40px; }
        .container { max-width: 900px; margin: auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
        .header-bar { background: #2C3E50; color: white; padding: 20px; border-radius: 8px 8px 0 0; margin: -30px -30px 20px -30px; }
        input { padding: 12px; margin: 5px 0; border: 1px solid #ccc; border-radius: 4px; width: 100%; box-sizing: border-box; }
        button { background: #e67e22; color: white; border: none; padding: 15px; width: 100%; cursor: pointer; font-weight: bold; border-radius: 4px; transition: 0.3s; }
        button:hover { background: #d35400; }
        table { width: 100%; border-collapse: collapse; margin-top: 30px; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }
        th { background: #f8f9fa; }
    </style>
</head>
<body>

<div class="container">
    <div class="header-bar">
        <h2 style="margin:0;">Crevatec Enterprise Inventory</h2>
        <small>Professional Tier | PHP and MySQL</small>
    </div>

    <p><strong><?= h($message) ?></strong></p>

<?php if (empty($_SESSION['user'])): ?>
    <form method="POST">
        <?= $token ?>
        <input name="username" required placeholder="Username">
        <input name="password" type="password" required placeholder="Password">
        <button name="action" value="login">Sign in</button>
    </form>
<?php else: ?>
    <form method="POST">
        <?= $token ?>
        <p>Signed in as <?= h($_SESSION['user']) ?></p>
        <button name="action" value="logout">Sign out</button>
    </form>
    <form method="POST">
        <?= $token ?>
        <input name="name" required maxlength="160" placeholder="Product Name">
        <input name="qty" type="number" min="0" step="1" required placeholder="Quantity">
        <input name="price" type="number" min="0" step="0.01" required placeholder="Unit Price">
        <button name="action" value="add">Sync to Crevatec Database</button>
    </form>

    <h3>Enterprise Records:</h3>
    <table>
        <thead><tr><th>Product</th><th>Quantity</th><th>Unit Price</th><th>Total Value</th><th>Record a sale</th></tr></thead>
        <tbody>
        <?php $rows = $db->query('SELECT * FROM stock ORDER BY id DESC');
        if ($rows->num_rows === 0): ?>
            <tr><td colspan="5">No records found in database.</td></tr>
        <?php endif; foreach ($rows as $row): ?>
            <tr>
                <td><?= h($row['item_name']) ?></td>
                <td><?= (int) $row['qty'] ?></td>
                <td>NGN <?= number_format($row['price'], 2) ?></td>
                <td><strong>NGN <?= number_format($row['total_val'], 2) ?></strong></td>
                <td><form method="POST">
                    <?= $token ?>
                    <input type="hidden" name="id" value="<?= (int) $row['id'] ?>">
                    <input name="qty" type="number" min="1" step="1" required placeholder="Units">
                    <button name="action" value="sell">Sell</button>
                </form></td>
            </tr>
        <?php endforeach; ?>
        </tbody>
    </table>
<?php endif; ?>
</div>

</body>
</html>
