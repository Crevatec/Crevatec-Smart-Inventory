<?php
// Database settings come from environment variables, never from the code.
mysqli_report(MYSQLI_REPORT_ERROR | MYSQLI_REPORT_STRICT);
function crevatec_db(): mysqli {
    $user = getenv('CREVATEC_DB_USER');
    if (!$user) {
        http_response_code(500);
        exit("Set CREVATEC_DB_USER (and CREVATEC_DB_PASS) before starting PHP.\n");
    }
    try {
        return new mysqli(getenv('CREVATEC_DB_HOST') ?: 'localhost', $user,
            getenv('CREVATEC_DB_PASS') ?: '', getenv('CREVATEC_DB_NAME') ?: 'crevatec_inventory');
    } catch (mysqli_sql_exception $e) {
        http_response_code(500);
        exit("Crevatec System Error: database connection failed.\n");
    }
}
