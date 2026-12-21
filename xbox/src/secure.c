// The Xbox trusts a specific community certificate after the player
// confirms its fingerprint. No account fields are sent before confirmation.
#include "secure.h"
#include "bearssl.h"
#include "jitterentropy.h"
#include <string.h>
typedef struct {
    const br_x509_class *vtable;
    br_x509_decoder_context decoder;
    br_sha256_context sha;
    unsigned char pin[32],hash[32];
    unsigned pinned,changed,certs;
    const br_x509_pkey *key;
} Identity;
static Identity server;
static br_ssl_client_context client;
static br_x509_minimal_context x509;
static unsigned char buffer[BR_SSL_BUFSIZE_BIDI];
static int entropy_ready,active;
void secure_erase(void *p,size_t n){volatile unsigned char *q=p;while(n--)*q++=0;}
static void chain(const br_x509_class **ctx,const char *name){
    Identity *s=(Identity*)ctx;
    s->certs=0;s->key=NULL;
}
static void start_cert(const br_x509_class **ctx,uint32_t size){
    Identity *s=(Identity*)ctx;
    if(s->certs)return;
    br_x509_decoder_init(&s->decoder,NULL,NULL);
    br_sha256_init(&s->sha);
}
static void append_cert(const br_x509_class **ctx,const unsigned char *p,size_t n){
    Identity *s=(Identity*)ctx;
    if(s->certs)return;
    br_x509_decoder_push(&s->decoder,p,n);
    br_sha256_update(&s->sha,p,n);
}
static void end_cert(const br_x509_class **ctx){
    Identity *s=(Identity*)ctx;
    if(s->certs++)return;
    s->key=br_x509_decoder_get_pkey(&s->decoder);
    br_sha256_out(&s->sha,s->hash);
}
static unsigned end_chain(const br_x509_class **ctx){
    Identity *s=(Identity*)ctx;
    if(!s->certs||!s->key)return BR_ERR_X509_EMPTY_CHAIN;
    // Current community hosts can issue P-384 identities. Keep supporting
    // existing P-256 identities and compare the complete pinned certificate.
    if(s->key->key_type!=BR_KEYTYPE_EC)return BR_ERR_X509_UNSUPPORTED;
    int curve=s->key->key.ec.curve;
    if(curve!=BR_EC_secp256r1&&curve!=BR_EC_secp384r1)return BR_ERR_X509_UNSUPPORTED;
    if(s->pinned&&memcmp(s->pin,s->hash,32)){
        s->changed=1;
        return BR_ERR_X509_NOT_TRUSTED;
    }
    return 0;
}
static const br_x509_pkey *key(const br_x509_class *const *ctx,unsigned *usages){
    const Identity *s=(const Identity*)ctx;
    if(usages)*usages=BR_KEYTYPE_SIGN;
    return s->key;
}
static const br_x509_class identity_methods={
    sizeof(Identity),chain,start_cert,append_cert,end_cert,end_chain,key
};
int secure_changed(void){return server.changed;}
int secure_failure(void){return br_ssl_engine_last_error(&client.eng);}
const unsigned char *secure_fingerprint(void){return server.hash;}
void secure_end(void){
    active=0;
    secure_erase(&client,sizeof client);secure_erase(&server,sizeof server);
    secure_erase(&x509,sizeof x509);secure_erase(buffer,sizeof buffer);
}
int secure_begin(const char *host,const unsigned char *expected){
    static const uint16_t suites[]={BR_TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256};
    secure_end();
    unsigned char seed[48];
    if(!entropy_ready){
        if(jent_entropy_init_ex(0,JENT_DISABLE_INTERNAL_TIMER)!=0)return 0;
        entropy_ready=1;
    }
    struct rand_data *random=jent_entropy_collector_alloc(0,JENT_DISABLE_INTERNAL_TIMER);
    if(!random)return 0;
    int n=jent_read_entropy(random,(char*)seed,sizeof seed);
    jent_entropy_collector_free(random);
    if(n!=sizeof seed){secure_erase(seed,sizeof seed);return 0;}
    server.vtable=&identity_methods;
    if(expected){memcpy(server.pin,expected,32);server.pinned=1;}
    br_ssl_client_init_full(&client,&x509,NULL,0);
    br_ssl_engine_set_x509(&client.eng,&server.vtable);
    br_ssl_engine_set_versions(&client.eng,BR_TLS12,BR_TLS12);
    br_ssl_engine_set_suites(&client.eng,suites,1);
    br_ssl_engine_set_all_flags(&client.eng,BR_OPT_NO_RENEGOTIATION);
    br_ssl_engine_set_buffer(&client.eng,buffer,sizeof buffer,1);
    br_ssl_engine_inject_entropy(&client.eng,seed,sizeof seed);
    secure_erase(seed,sizeof seed);
    active=br_ssl_client_reset(&client,host,0);
    return active;
}
int secure_io(Wire read_bytes,Wire write_bytes){
    if(!active)return -1;
    for(int i=0;i<12;i++){
        br_ssl_engine_context *e=&client.eng;
        unsigned state=br_ssl_engine_current_state(e);
        if(state&BR_SSL_CLOSED)return -1;
        int progressed=0;
        size_t n;
        if(state&BR_SSL_SENDREC){
            unsigned char *p=br_ssl_engine_sendrec_buf(e,&n);
            int sent=write_bytes(p,n);
            if(sent<0)return -1;
            if(sent>0){br_ssl_engine_sendrec_ack(e,sent);progressed=1;}
        }
        if(br_ssl_engine_current_state(e)&BR_SSL_RECVREC){
            unsigned char *p=br_ssl_engine_recvrec_buf(e,&n);
            int got=read_bytes(p,n);
            if(got<0)return -1;
            if(got>0){br_ssl_engine_recvrec_ack(e,got);progressed=1;}
        }
        if(!progressed)break;
    }
    return 0;
}
int secure_write(const void *data,unsigned bytes){
    if(!active||!bytes)return 0;
    size_t n;
    unsigned char *p=br_ssl_engine_sendapp_buf(&client.eng,&n);
    if(!p||!n)return 0;
    if(n>bytes)n=bytes;
    memcpy(p,data,n);br_ssl_engine_sendapp_ack(&client.eng,n);
    br_ssl_engine_flush(&client.eng,0);
    return (int)n;
}
int secure_read(void *data,unsigned bytes){
    if(!active||!bytes)return 0;
    size_t n;
    unsigned char *p=br_ssl_engine_recvapp_buf(&client.eng,&n);
    if(!p||!n)return 0;
    if(n>bytes)n=bytes;
    memcpy(data,p,n);br_ssl_engine_recvapp_ack(&client.eng,n);
    return (int)n;
}
