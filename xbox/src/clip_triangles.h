#pragma once
// Both paths keep their transformed vertices on the CPU until a triangle
// needs them. An object that touches the near plane can use cached lighting
// and mappings while sharing the same intersections as animated models.
static inline unsigned clip_triangle(const unsigned t[3],unsigned n,unsigned nused,int *single_batch){
    if(n>762){submit(n);n=0;*single_batch=0;}
    if(gpu_next+6>vertex_limit){
        submit(n);n=0;*single_batch=0;wait_and_wrap();
        memset(remap,0,nused*sizeof(*remap));
    }
    for(unsigned q=0;q<3;q++){
        unsigned a=t[q];
        if(remap[a])continue;
        if(depths[a]>=near_plane)remap[a]=1+emit(&model[a]);
    }
    if(remap[t[0]]&&remap[t[1]]&&remap[t[2]]){
        frame_index_words[n++]=remap[t[0]]-1;
        frame_index_words[n++]=remap[t[1]]-1;
        frame_index_words[n++]=remap[t[2]]-1;
        return n;
    }
    unsigned poly[4],count=0;
    for(int q=0;q<3;q++){
        unsigned a=t[q],b=t[(q+1)%3];
        if(remap[a])poly[count++]=remap[a]-1;
        if((remap[a]!=0)!=(remap[b]!=0)){
            Vertex clip=near_edge(&model[a],depths[a],&model[b],depths[b],near_plane);
            poly[count++]=emit(&clip);
        }
    }
    for(unsigned a=1;a+1<count;a++){
        frame_index_words[n++]=poly[0];frame_index_words[n++]=poly[a];frame_index_words[n++]=poly[a+1];
    }
    return n;
}


// Large translucent room faces can span the entire fog range. Clamping
// visibility only at the original corners makes a 125-unit water tile
// stay dark past the 20-unit submerged limit. Intersect every depth band
// with the original edges, keeping opposite edge walks bit-identical.
static unsigned sheet_triangle(const unsigned t[3],unsigned n,unsigned nused,int *single_batch){
    float z0=depths[t[0]],z1=depths[t[1]],z2=depths[t[2]];
    float low=fminf(z0,fminf(z1,z2)),high=fmaxf(z0,fmaxf(z1,z2));
    const float start=fmaxf(near_plane,lighting.near_z),end=lighting.far_z;
    if(!(end>start)||high<=start||low>=end)return clip_triangle(t,n,nused,single_batch);
    float cut[7];
    unsigned count=0;
    cut[count++]=near_plane;
    if(start>near_plane)cut[count++]=start;
    if(lighting.submerged)for(unsigned j=1;j<4;j++)
        cut[count++]=start+(end-start)*(.25f*j);
    cut[count++]=end;
    if(high>end)cut[count++]=high;
    for(unsigned band=1;band<count;band++){
        float a=cut[band-1],b=cut[band];
        if(low>b)continue;
        if(high<a)break;
        // A triangle intersected with two parallel half spaces has
        // at most five corners. Include an exact endpoint only once.
        Vertex v[5];
        unsigned k=0;
        for(unsigned j=0;j<3;j++){
            unsigned x=t[j],y=t[(j+1)%3];
            float u=depths[x],w=depths[y];
            if(u>=a&&u<=b)v[k++]=model[x];
            if(u<a&&w>a)v[k++]=near_edge(&model[x],u,&model[y],w,a);
            if((u<b&&w>b)||(u>b&&w<b))v[k++]=near_edge(&model[x],u,&model[y],w,b);
            if(u>a&&w<a)v[k++]=near_edge(&model[x],u,&model[y],w,a);
        }
        if(k>=3){
            if(n+3*(k-2)>768||gpu_next+k>vertex_limit){
                submit(n);n=0;*single_batch=0;
                if(gpu_next+k>vertex_limit){
                    wait_and_wrap();
                    memset(remap,0,nused*sizeof(*remap));
                }
            }
            unsigned first=gpu_next;
            for(unsigned j=0;j<k;j++)emit(v+j);
            for(unsigned j=1;j+1<k;j++){
                frame_index_words[n++]=first;
                frame_index_words[n++]=first+j;
                frame_index_words[n++]=first+j+1;
            }
        }
        if(high<=b)break;
    }
    return n;
}

static void clip_scenery(const Draw *d,const uint16_t *ix,unsigned nused,unsigned mask,unsigned steps){
    memset(remap,0,nused*sizeof *remap);
    for(unsigned i=0;i<d->mesh->passes;i++){
        Surface selected;
        const Surface *s=near_texture_pass(surfaces(d->mesh)+i,i,mask,steps,&selected);
        if(skip_pass(d,i)){ix+=s->indices;continue;}
        unsigned n=0;
        int bound_material=0,single_batch=1;
        for(unsigned j=0;j<s->indices;j+=3,ix+=3){
            unsigned t[3]={ix[0],ix[1],ix[2]};
            if(depths[t[0]]<near_plane&&depths[t[1]]<near_plane&&depths[t[2]]<near_plane)continue;
            if(!bound_material){material(MEDIA_WORLD,s,d->place,d->tint,NULL);bound_material=1;}
            n=clip_triangle(t,n,nused,&single_batch);
        }
        submit(n);
    }
}
