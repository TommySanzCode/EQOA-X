/* New portable C scalar skinning, translated from the verified host routine.
 * Matrices are row-major; row-vector position w=1, normal w=0.
 * Include after Vertex, meshes.h, and skin_data.h. No platform calls.
 */
#ifndef EQOA_SKIN_MATH_H
#define EQOA_SKIN_MATH_H

static void eqoa_skin_vertices(Vertex *output,const float current[EQOA_SKIN_BONES][16])
{
    float blend[EQOA_SKIN_BONES][16];
    const float weight_scale=1.0f/127.0f; /* exact binary32 bits 0x3c010204 */
    const float normal_scale=1.0f/128.0f;
    for(unsigned b=0;b<EQOA_SKIN_BONES;b++)
        for(unsigned r=0;r<4;r++)for(unsigned c=0;c<4;c++) {
            float sum=0;
            for(unsigned k=0;k<4;k++)sum+=eqoa_inverse_bind[b][r*4+k]*current[b][k*4+c];
            blend[b][r*4+c]=sum;
        }
    for(unsigned i=0;i<EQOA_SKIN_VERTICES;i++) {
        const EqoaInfluence *influence=&eqoa_influences[i];
        const Vertex *source=&eqoa_vertices_1[i];
        const float p[4]={source->pos[0],source->pos[1],source->pos[2],1};
        const float n[3]={influence->normal[0]*normal_scale,influence->normal[1]*normal_scale,influence->normal[2]*normal_scale};
        float sum_p[3]={0,0,0},sum_n[3]={0,0,0};
        for(unsigned k=0;k<4;k++) {
            if(!influence->weights[k])continue; /* finite-input scalar simplification */
            const float weight=influence->weights[k]*weight_scale;
            const float *matrix=blend[influence->bones[k]];
            for(unsigned c=0;c<3;c++) {
                float tp=0,tn=0;
                for(unsigned r=0;r<4;r++)tp+=p[r]*matrix[r*4+c];
                for(unsigned r=0;r<3;r++)tn+=n[r]*matrix[r*4+c];
                sum_p[c]+=tp*weight;sum_n[c]+=tn*weight;
            }
        }
        const float length=sqrtf(sum_n[0]*sum_n[0]+sum_n[1]*sum_n[1]+sum_n[2]*sum_n[2]);
        for(unsigned c=0;c<3;c++) {
            output[i].pos[c]=sum_p[c];
            output[i].normal[c]=length>0?sum_n[c]/length:0;
        }
        output[i].texcoord[0]=source->texcoord[0];output[i].texcoord[1]=source->texcoord[1];
    }
}

/* Fixed animation-wide bounds prevent a moving camera scale between samples. */
static void eqoa_skin_bounds(Vertex *scratch,float center[3],float *span)
{
    float low[3]={1e12f,1e12f,1e12f},high[3]={-1e12f,-1e12f,-1e12f};
    for(unsigned f=0;f<EQOA_SKIN_FRAMES;f++) {
        eqoa_skin_vertices(scratch,eqoa_current[f]);
        for(unsigned i=0;i<EQOA_SKIN_VERTICES;i++)for(unsigned c=0;c<3;c++) {
            const float v=scratch[i].pos[c];
            if(v<low[c])low[c]=v;
            if(v>high[c])high[c]=v;
        }
    }
    *span=0;
    for(unsigned c=0;c<3;c++) {
        center[c]=(low[c]+high[c])*0.5f;
        if(high[c]-low[c]>*span)*span=high[c]-low[c];
    }
}
#endif
