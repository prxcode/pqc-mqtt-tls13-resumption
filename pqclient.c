// pqclient.c - MQTT-over-TLS 1.3 measurement client for the PQC testbed.
// One run = TCP connect -> TLS 1.3 handshake -> MQTT CONNECT/CONNACK ->
//           PUBLISH (QoS 1, 32-byte payload)/PUBACK -> DISCONNECT -> close.
// Usage:
//   pqclient <host> <port> <ca.pem> <full_groups> <mode> <res_groups> <N> <label>
//     mode = full      : every run is a full handshake with <full_groups>
//     mode = res       : one priming full handshake, then N resumed runs
//                        (psk_dhe_ke) offering <res_groups> as key share
//     mode = res_ke    : as res, but the client also allows psk_ke
//                        (SSL_OP_ALLOW_NO_DHE_KEX); server decides
// Output: one CSV line per measured run on stdout.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <openssl/err.h>
#include <openssl/ssl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static SSL_SESSION *g_sess = NULL;
static long g_tx = 0, g_rx = 0;

static double now_ms(clockid_t c) {
    struct timespec ts;
    clock_gettime(c, &ts);
    return ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
}

static int new_sess_cb(SSL *ssl, SSL_SESSION *s) {
    (void)ssl;
    if (g_sess) SSL_SESSION_free(g_sess);
    g_sess = s;
    return 1; // we keep the reference
}

static long bio_cb(BIO *b, int oper, const char *argp, size_t len, int argi,
                   long argl, int ret, size_t *processed) {
    (void)b; (void)argp; (void)len; (void)argi; (void)argl;
    if (ret > 0 && processed) {
        if (oper == (BIO_CB_WRITE | BIO_CB_RETURN)) g_tx += (long)*processed;
        if (oper == (BIO_CB_READ | BIO_CB_RETURN)) g_rx += (long)*processed;
    }
    return ret;
}

static int ssl_read_n(SSL *ssl, unsigned char *buf, int n) {
    int got = 0;
    while (got < n) {
        int r = SSL_read(ssl, buf + got, n - got);
        if (r <= 0) return -1;
        got += r;
    }
    return 0;
}

static int one_run(SSL_CTX *ctx, const char *host, int port, const char *groups,
                   int resume, const char *label, int print) {
    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET;
    sa.sin_port = htons(port);
    inet_pton(AF_INET, host, &sa.sin_addr);

    int fd = socket(AF_INET, SOCK_STREAM, 0);
    int one = 1;
    setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);

    double t0 = now_ms(CLOCK_MONOTONIC);
    if (connect(fd, (struct sockaddr *)&sa, sizeof sa) != 0) { perror("connect"); return -1; }
    double t1 = now_ms(CLOCK_MONOTONIC);

    SSL *ssl = SSL_new(ctx);
    SSL_set1_groups_list(ssl, groups);
    SSL_set_tlsext_host_name(ssl, "broker");
    SSL_set1_host(ssl, "broker");
    if (resume && g_sess) SSL_set_session(ssl, g_sess);
    BIO *bio = BIO_new_socket(fd, BIO_NOCLOSE);
    BIO_set_callback_ex(bio, bio_cb);
    SSL_set_bio(ssl, bio, bio);
    g_tx = g_rx = 0;

    double c0 = now_ms(CLOCK_THREAD_CPUTIME_ID);
    if (SSL_connect(ssl) != 1) { ERR_print_errors_fp(stderr); return -1; }
    double c1 = now_ms(CLOCK_THREAD_CPUTIME_ID);
    double t2 = now_ms(CLOCK_MONOTONIC);
    long hs_tx = g_tx, hs_rx = g_rx;

    // MQTT 3.1.1 CONNECT, clean session, keep-alive 60 s, client id "pqc-node"
    unsigned char conn[] = {0x10, 20, 0, 4, 'M', 'Q', 'T', 'T', 4, 0x02, 0, 60,
                            0, 8, 'p', 'q', 'c', '-', 'n', 'o', 'd', 'e'};
    SSL_write(ssl, conn, sizeof conn);
    unsigned char ack[4];
    if (ssl_read_n(ssl, ack, 4) || ack[0] != 0x20 || ack[3] != 0) { fprintf(stderr, "bad CONNACK\n"); return -1; }

    // PUBLISH QoS 1, topic "sensors/t1", packet id 1, 32-byte payload
    unsigned char pub[2 + 2 + 10 + 2 + 32];
    int k = 0;
    pub[k++] = 0x32; pub[k++] = 2 + 10 + 2 + 32;
    pub[k++] = 0; pub[k++] = 10; memcpy(pub + k, "sensors/t1", 10); k += 10;
    pub[k++] = 0; pub[k++] = 1;
    memset(pub + k, 'A', 32); k += 32;
    SSL_write(ssl, pub, k);
    if (ssl_read_n(ssl, ack, 4) || ack[0] != 0x40) { fprintf(stderr, "bad PUBACK\n"); return -1; }
    double t3 = now_ms(CLOCK_MONOTONIC);

    unsigned char disc[] = {0xE0, 0};
    SSL_write(ssl, disc, 2);
    SSL_shutdown(ssl);
    double c2 = now_ms(CLOCK_THREAD_CPUTIME_ID);

    int reused = SSL_session_reused(ssl);
    const char *g = SSL_get0_group_name(ssl);
    if (print)
        printf("%s,%d,%s,%.3f,%.3f,%.3f,%.3f,%.3f,%ld,%ld,%ld,%ld\n", label, reused,
               g ? g : "none", t1 - t0, t2 - t1, t3 - t0, c1 - c0, c2 - c0, hs_tx, hs_rx,
               g_tx, g_rx);
    SSL_free(ssl);
    close(fd);
    return reused;
}

int main(int argc, char **argv) {
    if (argc != 9) { fprintf(stderr, "usage: see source\n"); return 2; }
    const char *host = argv[1], *ca = argv[3], *full_g = argv[4], *mode = argv[5],
               *res_g = argv[6], *label = argv[8];
    int port = atoi(argv[2]), n = atoi(argv[7]);

    SSL_CTX *ctx = SSL_CTX_new(TLS_client_method());
    SSL_CTX_set_min_proto_version(ctx, TLS1_3_VERSION);
    SSL_CTX_load_verify_locations(ctx, ca, NULL);
    SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER, NULL);
    SSL_CTX_set_session_cache_mode(ctx, SSL_SESS_CACHE_CLIENT | SSL_SESS_CACHE_NO_INTERNAL_STORE);
    SSL_CTX_sess_set_new_cb(ctx, new_sess_cb);
    if (strcmp(mode, "res_ke") == 0) SSL_CTX_set_options(ctx, SSL_OP_ALLOW_NO_DHE_KEX);

    int resume = strcmp(mode, "full") != 0;
    if (resume && one_run(ctx, host, port, full_g, 0, label, 0) < 0) return 1; // priming
    for (int i = 0; i < n; i++) {
        int r = one_run(ctx, host, port, resume ? res_g : full_g, resume, label, 1);
        if (r < 0) return 1;
        if (resume && !r) fprintf(stderr, "warning: resumption failed on run %d\n", i);
    }
    return 0;
}
