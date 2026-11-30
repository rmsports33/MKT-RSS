<?php
/**
 * Plugin Name: Conexo Editorial Gate - Atomic CAS Commit
 * Description: Server-side compare-and-swap publish commit bound to a signed factual certificate. Additive only; does not replace or weaken the Gate core.
 * Version: 1.0.0
 * Requires PHP: 8.0
 *
 * Fail-closed. Never publishes without:
 *   - authenticated executor with publish capability
 *   - signed factual certificate (HMAC-SHA256, same CONEXO_EDITORIAL_GATE_KEY)
 *   - stored independent human approval for the exact draft hash
 *   - exact expected hash matching the row locked FOR UPDATE
 *   - unique operation_id (idempotent replay returns the same result)
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

function cxeg_cas_error( $reason, $status = 403 ) {
    return new WP_Error( 'cxeg_atomic_cas_blocked', $reason, array( 'status' => $status ) );
}

function cxeg_cas_key() {
    $key = defined( 'CONEXO_EDITORIAL_GATE_KEY' ) ? CONEXO_EDITORIAL_GATE_KEY : getenv( 'CONEXO_EDITORIAL_GATE_KEY' );
    return is_string( $key ) && strlen( $key ) >= 32 ? $key : null;
}

function cxeg_cas_message( array $body ): string {
    return wp_json_encode( $body, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE );
}

/** Canonical digest: byte-identical to Python draft_digest(sort_keys=True). */
function cxeg_cas_digest( $post ): string {
    $categories = array_map( 'intval', (array) $post['post_category'] );
    sort( $categories, SORT_NUMERIC );
    $fields = array(
        'categories' => $categories,
        'content' => (string) $post['post_content'],
        'featured_media' => (int) $post['meta_input']['_thumbnail_id'],
        'id' => (int) $post['ID'],
        'slug' => (string) $post['post_name'],
        'status' => 'draft',
        'title' => (string) $post['post_title'],
    );
    return hash( 'sha256', cxeg_cas_message( $fields ) );
}

function cxeg_cas_verify_certificate( $post, array $certificate, string $key ): bool {
    $expected = cxeg_cas_digest( $post );
    if ( ! hash_equals( $expected, (string) ( $certificate['draft_sha256'] ?? '' ) ) ) { return false; }
    if ( ( $certificate['decision'] ?? '' ) !== 'APROVADO' ) { return false; }
    if ( ( $certificate['version'] ?? null ) !== 1 ) { return false; }
    if ( ( $certificate['review_type'] ?? '' ) !== 'independent_human' ) { return false; }
    if ( ! is_string( $certificate['reviewer_id'] ?? null ) || ! trim( $certificate['reviewer_id'] ) ) { return false; }
    $issued = $certificate['issued_at'] ?? null;
    $expires = $certificate['expires_at'] ?? null;
    if ( ! is_int( $issued ) || ! is_int( $expires ) || $issued > time() || time() >= $expires || $expires - $issued > 86400 ) { return false; }
    $evidence = $certificate['evidence_refs'] ?? null;
    if ( ! is_array( $evidence ) || ! $evidence ) { return false; }
    foreach ( $evidence as $url ) {
        if ( ! is_string( $url ) || ! preg_match( '#^https://#i', $url ) || strlen( $url ) > 2048 ) { return false; }
    }
    $signature = $certificate['signature'] ?? null;
    if ( ! is_string( $signature ) || ! preg_match( '/^[a-f0-9]{64}$/D', $signature ) ) { return false; }
    $body = $certificate;
    unset( $body['signature'] );
    return hash_equals( hash_hmac( 'sha256', cxeg_cas_message( $body ), $key ), $signature );
}

function cxeg_atomic_commit( WP_REST_Request $request ) {
    global $wpdb;

    if ( ! current_user_can( 'publish_posts' ) || ! current_user_can( 'edit_others_posts' ) ) {
        return cxeg_cas_error( 'Capacidade insuficiente.' );
    }
    $key = cxeg_cas_key();
    if ( $key === null ) { return cxeg_cas_error( 'Chave do Gate indisponível.', 503 ); }

    $id = $request->get_param( 'post_id' );
    $expected = $request->get_param( 'expected_sha256' );
    $operation = $request->get_param( 'operation_id' );
    $certificate = $request->get_param( 'certificate' );
    if ( ! is_int( $id ) || $id < 1 || ! is_string( $expected ) || ! preg_match( '/^[a-f0-9]{64}$/D', $expected )
         || ! is_string( $operation ) || ! preg_match( '/^[A-Za-z0-9_-]{16,128}$/D', $operation )
         || ! is_array( $certificate ) ) {
        return cxeg_cas_error( 'Parâmetros inválidos.', 422 );
    }

    $op_option = 'cxeg_cas_op_' . $operation;
    $previous = get_option( $op_option, false );
    if ( is_array( $previous ) ) {
        if ( ( $previous['actor_id'] ?? 0 ) === get_current_user_id() && isset( $previous['result'] ) ) {
            return $previous['result'];
        }
        return cxeg_cas_error( 'Operação já utilizada; inspecionar antes de repetir.', 409 );
    }

    $approval = get_option( 'cxeg_review_' . $id, false );
    if ( ! is_array( $approval ) || ( $approval['decision'] ?? '' ) !== 'approved'
         || ! hash_equals( (string) ( $approval['snapshot_sha256'] ?? '' ), $expected ) ) {
        return cxeg_cas_error( 'Aprovação humana não encontrada para esta versão.', 409 );
    }
    if ( ! function_exists( 'cxeg_quality_valid' ) || ! cxeg_quality_valid( $id, $expected ) ) {
        return cxeg_cas_error( 'Parecer de qualidade vigente ausente.', 409 );
    }

    // Reserve the operation atomically BEFORE any transaction.
    if ( ! add_option( $op_option, array( 'actor_id' => get_current_user_id(), 'state' => 'RESERVED' ), '', false ) ) {
        return cxeg_cas_error( 'Operação concorrente recusada.', 409 );
    }

    try {
        $wpdb->query( 'START TRANSACTION' );
        $row = $wpdb->get_row( $wpdb->prepare(
            "SELECT ID, post_status, post_title, post_content, post_name, post_author
             FROM {$wpdb->posts} WHERE ID = %d FOR UPDATE", $id ), ARRAY_A );
        if ( ! is_array( $row ) || $row['post_status'] !== 'draft' ) {
            $wpdb->query( 'ROLLBACK' );
            return cxeg_cas_error( 'Post não é rascunho; publicação abortada.', 409 );
        }
        $post = array(
            'ID' => (int) $row['ID'], 'post_status' => $row['post_status'],
            'post_title' => $row['post_title'], 'post_content' => $row['post_content'],
            'post_name' => $row['post_name'], 'post_category' => array_map( 'intval', wp_get_post_categories( $id ) ),
            'meta_input' => array( '_thumbnail_id' => (int) get_post_thumbnail_id( $id ) ),
        );
        $actual = cxeg_cas_digest( $post );
        if ( ! hash_equals( $expected, $actual ) ) {
            $wpdb->query( 'ROLLBACK' );
            return cxeg_cas_error( 'Versão mudou sob lock; publicação abortada.', 409 );
        }
        if ( ! cxeg_cas_verify_certificate( $post, $certificate, $key ) ) {
            $wpdb->query( 'ROLLBACK' );
            return cxeg_cas_error( 'Certificado factual inválido para esta versão.', 409 );
        }
        // Authorize the core SQL guard for this exact transaction.
        $GLOBALS['cxeg_context'] = array( 'post' => array( 'post_status' => 'publish' ), 'consumed' => true );
        $updated = $wpdb->update( $wpdb->posts, array( 'post_status' => 'publish' ),
            array( 'ID' => $id, 'post_status' => 'draft' ), array( '%s' ), array( '%d', '%s' ) );
        unset( $GLOBALS['cxeg_context'] );
        if ( $updated !== 1 ) {
            $wpdb->query( 'ROLLBACK' );
            return cxeg_cas_error( 'CAS falhou; nenhuma linha publicada.', 409 );
        }
        $wpdb->query( 'COMMIT' );
        clean_post_cache( $id );
        $fresh = get_post( $id );
        if ( ! $fresh || $fresh->post_status !== 'publish' ) {
            return cxeg_cas_error( 'Readback pós-commit divergente; inspecionar.', 409 );
        }
        $result = array( 'committed' => true, 'post_id' => (int) $id,
            'status' => 'publish', 'operation_id' => $operation,
            'expected_sha256' => $expected );
        update_option( $op_option, array( 'actor_id' => get_current_user_id(),
            'state' => 'COMPLETE', 'result' => $result ), false );
        return $result;
    } catch ( Throwable $error ) {
        $wpdb->query( 'ROLLBACK' );
        return cxeg_cas_error( 'Falha na transação; operação reservada para inspeção.', 409 );
    }
}

function cxeg_cas_register() {
    register_rest_route( 'conexo/v1', '/editorial/atomic-commit', array(
        'methods' => 'POST',
        'permission_callback' => function () {
            return current_user_can( 'publish_posts' ) && current_user_can( 'edit_others_posts' );
        },
        'callback' => 'cxeg_atomic_commit',
    ) );
}
add_action( 'rest_api_init', 'cxeg_cas_register' );
