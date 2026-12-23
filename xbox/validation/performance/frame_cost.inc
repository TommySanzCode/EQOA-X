// Append to the offline replay after reading the NPCs in city.cpp.
// Keep the camera moving during each sample so the exact stationary
// horizon cache cannot hide any of the moving view's preparation cost.
        float x=eye[0],z=eye[2];
        using Clock=std::chrono::steady_clock;
        for(unsigned k=0;k<12;k++){
            const float forward[]={cosf(yaw),pitch,sinf(yaw)};
            eye[0]=x+(float(k)-5.5f)*.055f*forward[0];
            eye[2]=z+(float(k)-5.5f)*.055f*forward[2];
            RwlFrame v{};camera_look(&v,eye,forward,0);
            memcpy(v.walker,eye,12);camera_range(&v,world);
            sky_prepare(&v,world,12500+33*k,20.f,0,nullptr);
            lighting.lights=1;
            lighting.point[0]={{eye[0],eye[1]+3,eye[2]},.05f,{1,.69f,.36f}};
            view_budget::Range budget{};
            budget.cap=clip;
            lighting.clip_z=budget.apply(v.far_value,lighting.near_z,lighting.far_z,lighting.submerged!=0);
            const auto start=Clock::now();
#ifdef TEST_ACTOR_COVER
            lighting.haze=budget.haze();
            media_horizon(eye,budget.native);
#endif
            cpu_start(&v,12500+33*k);
            media_render(eye,v.combined,budget.native);
            video_world_done();
            const auto after_world=Clock::now();
            actors_begin(12500+33*k,eye,v.combined);
            for(unsigned i=0;i<n;i++)actors_submit(a+i);
            video_world_done();
            const auto after_actors=Clock::now();
            media_render_water();
            cpu_finish();
            const auto end=Clock::now();
            auto us=[](auto a,auto b){return std::chrono::duration<double,std::micro>(b-a).count();};
            if(k>=4)printf("%s,%u,%u,%u,%u,%u,%.3f,%.3f,%.3f\n",tag,k,world,cpu_count(14),cpu_count(16),
                cpu_count(13),us(start,after_world),us(after_world,after_actors),us(start,end));
        }
    }
    fclose(in);
}
