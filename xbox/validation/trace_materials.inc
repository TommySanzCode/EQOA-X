// A diagnostic replay deliberately repeats one camera across every slot.
// Keep the first 40-step sequence as the expected per-call material order.
// On a mismatch, store both sets of GPU inputs. No pixels, network data,
// or player identifiers are collected here.
enum { MAT_FRAMES=40, MAT_LIMIT=384, MAT_EVENTS=192 };
typedef struct MaterialInput {
    uint32_t hash,kind,offset,tests,tint,format,wrap,filter,rgba[16];
} MaterialInput;
typedef struct MaterialDiff {
    uint32_t camera,frame,index,policy;
    MaterialInput before,after;
} MaterialDiff;
volatile struct {
    uint32_t version,inputs,differences,errors;
    MaterialDiff sample[MAT_EVENTS];
} material_trace={1,0,0,0};
static MaterialInput *first_sweep;
static void trace_material(unsigned index,uint32_t hash,unsigned kind,unsigned offset,unsigned tests,
                           unsigned tint,unsigned format,unsigned wrap,unsigned filter,const float *rgba){
    if(!current)return;
    if(!first_sweep)first_sweep=VirtualAlloc(NULL,MAT_FRAMES*MAT_LIMIT*sizeof(MaterialInput),
                                           MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
    if(!first_sweep||index>=MAT_LIMIT){material_trace.errors++;return;}
    MaterialInput *expected=first_sweep+MAT_LIMIT*(current->frame%MAT_FRAMES)+index;
    MaterialInput now={hash,kind,offset,tests,tint,format,wrap,filter};
    __builtin_memcpy(now.rgba,rgba,64);
    material_trace.inputs++;
    if(!current->camera&&current->frame<MAT_FRAMES){*expected=now;return;}
    if(!memcmp(expected,&now,sizeof now))return;
    uint32_t i=material_trace.differences++;
    if(i>=MAT_EVENTS)return;
    volatile MaterialDiff *d=material_trace.sample+i;
    d->camera=current->camera;d->frame=current->frame;d->policy=current->policy;d->index=index;
    d->before=*expected;d->after=now;
}
