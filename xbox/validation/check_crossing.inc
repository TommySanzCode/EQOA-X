// Traverse original triangles directly and compare final indexed geometry.
// Exercise both winding directions, the draw boundary, moving lights, UVs,
// zero coverage, full coverage and the first-vertex wrap.
static void verify_crossing(void){
    unsigned checked=0;
    draw.place=positions+12;
    Surface *overlay=&model.passes[1];
    const Surface saved=*overlay;
    for(unsigned mode=0;mode<3;mode++){
        if(mode==2){
            overlay->scroll[0]=.23f;overlay->uv[1]=.7f;overlay->first=0;
        }
        clear_scenery();
        for(unsigned sample=0;sample<31;sample++){
            ticks=301*sample;
            lighting.lights=mode?sample%9:0;
            lighting.ambient[2]+=.0007f;
            m_view[14]=-9.895f-sample*.5f;
            writes=materials=0;gpu_next=vertex_limit-5;
            assert(draw_scenery(&draw,matrices[12]));
            unsigned at=0,coats=0;
            for(unsigned k=0;k<2;k++){
                const Surface *s=model.passes+k;
                unsigned before=at;
                for(unsigned j=0;j<s->indices;j+=3){
                    Vertex tri[3],out[4];
                    float z[3];
                    for(unsigned c=0;c<3;c++){
                        const PackedVertex *p=&model.raw[model.ix[s->first+j+c]];
                        Vertex *v=tri+c;
                        vertex_pose(v,p,&draw);
                        v->normal[3]=1;
                        vertex_light(v,p,&draw);
                        for(unsigned t=0;t<2;t++)
                            v->texcoord[t]=p->uv[0]*s->uv[t]+p->uv[1]*s->uv[t+2]+checked_translation(s,t);
                        z[c]=camera_depth(v->pos);
                    }
                    unsigned count=0;
                    for(unsigned c=0;c<3;c++){
                        unsigned next=(c+1)%3;
                        if(z[c]>=near_plane)out[count++]=tri[c];
                        if((z[c]>=near_plane)!=(z[next]>=near_plane))
                            out[count++]=near_edge(tri+next,z[next],tri+c,z[c],near_plane);
                    }
                    for(unsigned u=2;u<count;u++){
                        const Vertex *fan[]={out,out+u-1,out+u};
                        for(unsigned c=0;c<3;c++){
                            assert(at<writes&&data[at]<gpu_next);
                            assert(!memcmp(fan[c],buffer+data[at],sizeof(Vertex)));
                            ++at;
                        }
                    }
                }
                coats+=at!=before;
            }
            assert(writes==at&&coats==materials);
            checked+=at;
        }
    }
    assert(checked&&writes==0);
    *overlay=saved;
    m_view[14]=0;lighting.lights=0;clear_scenery();
    printf("cached near plane matched %u final vertex references across 93 lighting, UV and camera combinations\n",checked);
}
