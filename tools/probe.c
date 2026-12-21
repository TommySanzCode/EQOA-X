/* Offline host diagnostic. Synthetic callbacks drive the reconstructed
   lifetime and animation code on projections of all disc character tables. */
#include "eqoa_actions.h"
#include "eqoa_lifecycle.h"
#include <inttypes.h>
#include <stdio.h>

typedef struct {
    uint32_t offset;
    int32_t race, skeleton, count;
    EqoaTrigger trigger[6];
    EqoaPlayEntry playlist[EQOA_PLAYLIST_SIZE];
    int32_t selected;
    int failed;
} Fixture;

static int32_t capture(void *ptr, EqoaSprite *sprite, int32_t slot, int32_t channel)
{
    (void)sprite;
    (void)channel;
    Fixture *f = ptr;
    f->selected = slot;
    return 1; /* Synthetic SetAnimation reply. No playback. */
}

static void construct(void *ptr, EqoaLifetime *life)
{
    (void)ptr;
    *life = (EqoaLifetime){0};
}

static int32_t initialize(void *ptr, EqoaLifetime *life, const char *first, const char *second)
{
    (void)life;
    (void)first;
    (void)second;
    Fixture *f = ptr;
    eqoa_set_default_entries(f->playlist, f->race);
    eqoa_set_anim_priorities(f->playlist);
    eqoa_set_anim_sound_channels(f->playlist, f->skeleton);
    return 0;
}

static void frame(void *ptr, EqoaLifetime *life)
{
    Fixture *f = ptr;
    EqoaSprite sprite = {.type=5, .trigger_count=f->count, .triggers=f->trigger,
                         .skeleton_type=f->skeleton, .slots={{8,-1},{8,-1}}};
    EqoaSprite *sprites[] = {&sprite};
    EqoaScene scene = {sprites, capture, ptr};
    EqoaActor actor = {0};
    EqoaSpellDriver driver = {.actor=&actor};
    for (int slot = 0; slot < 2; ++slot) {
        EqoaAttackEvent event = {.selector=slot};
        f->selected = -1;
        if (eqoa_play_attack(&driver, &event, &scene) != 0 ||
            f->selected < 0 || f->selected >= EQOA_PLAYLIST_SIZE) {
            f->failed = 1;
            break;
        }
        EqoaPlayEntry *entry = &f->playlist[f->selected];
        printf("%" PRIu32 "\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n",
               f->offset, slot, f->selected, entry->animation[0], entry->sound[0],
               driver.trigger_indices[0],driver.trigger_indices[1],
               driver.trigger_indices[2],driver.trigger_indices[3]);
    }
    eqoa_request_restart(life);
}

static void close_client(void *ptr, EqoaLifetime *life) { (void)ptr; (void)life; }
static void destroy(void *ptr, EqoaLifetime *life, int32_t mode)
{
    (void)life;
    if (mode != 2) ((Fixture *)ptr)->failed = 1;
}

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "Usage: frontiers_probe analysis/bin/characters.bin\n");
        return 2;
    }
    FILE *fp = fopen(argv[1],"rb");
    if (!fp) return 2;
    int rc = 1;
    puts("sprite\tattachment\tslot\tclip\tsound\tfx1\tfx2\tfx3\tfx4");
    for (unsigned i=0; i<568; ++i) {
        Fixture f = {0};
        uint32_t ids[6];
        if (fread(&f.offset,4,1,fp)!=1 || fread(&f.race,4,1,fp)!=1 ||
            fread(&f.skeleton,4,1,fp)!=1 || fread(&f.count,4,1,fp)!=1 ||
            f.count<0 || f.count>6 || fread(ids,4,6,fp)!=6 ||
            fread(f.playlist,sizeof f.playlist,1,fp)!=1)
            goto done;
        for (int j=0; j<f.count; ++j)
            f.trigger[j] = (EqoaTrigger){ids[j],1};
        EqoaLifetime life;
        const EqoaLifecycleHooks hooks = {&f,construct,initialize,frame,close_client,destroy};
        if (eqoa_run_lifecycle(&life,&hooks,"","") != EQOA_RESTART_SLUS || f.failed)
            goto done;
    }
    if (fgetc(fp)==EOF && !ferror(fp) && !ferror(stdout)) rc = 0;
done:
    fclose(fp);
    return rc;
}
