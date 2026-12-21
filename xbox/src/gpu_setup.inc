        p = pb_begin();
        p = pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
        // pb_target_back_buffer() sets CONTROL0 to 0x00110001 each frame.
        // field.vp already supplies projected window Z and uses W only for
        // perspective-correct textures. Select fixed Z24, not W buffering.
        p = pb_push1(p,NV097_SET_CONTROL0,NV097_SET_CONTROL0_STENCIL_WRITE_ENABLE |
                     NV097_SET_CONTROL0_TEXTURE_PERSPECTIVE_ENABLE);
        // Original strips suppress reversed faces at VU1 0x019b.
        // Only indexed world and actor meshes use the converted winding.
        p = pb_push1(p,NV097_SET_FRONT_FACE,NV097_SET_FRONT_FACE_V_CCW);
        p = pb_push1(p,NV097_SET_CULL_FACE,NV097_SET_CULL_FACE_V_BACK);
        p = pb_push1(p,NV097_SET_CULL_FACE_ENABLE,0);
        // field.vp writes the fog contribution into the secondary colour.
        // NV2A discards that channel when specular colour is disabled.
        p = pb_push1(p,NV097_SET_SPECULAR_ENABLE,1);
        p = pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,1);
        p = pb_push1(p,NV097_SET_DEPTH_FUNC,0x203);
        p = pb_push1(p,NV097_SET_DEPTH_MASK,1);
        p = pb_push1(p,NV097_SET_ALPHA_TEST_ENABLE,0);
        p = pb_push1(p,NV097_SET_BLEND_ENABLE,0);
        p = pb_push1(p,NV20_TCL_PRIMITIVE_3D_TX_ENABLE(1),0x0003ffc0);
        p = pb_push1(p,NV20_TCL_PRIMITIVE_3D_TX_ENABLE(2),0x0003ffc0);
        p = pb_push1(p,NV20_TCL_PRIMITIVE_3D_TX_ENABLE(3),0x0003ffc0);
        p = pb_push1(p, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID, 96);
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_model, 16*4); p+=16;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_view, 16*4); p+=16;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_proj, 16*4); p+=16;
        pb_push(p++,NV097_SET_VERTEX_DATA_ARRAY_FORMAT,16);
        for(int i = 0; i < 16; i++) *(p++) = 2;
        pb_end(p);
        bind_stream(stream_stride);
        field_flush();
        p=pb_begin();
        #include "base.inl"
        // RC0 alpha = texture.a * primary.a + secondary.a * 1.
        // field.vp reserves secondary alpha for the fogged fraction of
        // multiplicative detail. Other draws (including HUD) add zero.
        p=pb_push1(p,NV097_SET_COMBINER_ALPHA_ICW,
            MASK(NV097_SET_COMBINER_ALPHA_ICW_A_SOURCE,8u)|NV097_SET_COMBINER_ALPHA_ICW_A_ALPHA|
            MASK(NV097_SET_COMBINER_ALPHA_ICW_B_SOURCE,4u)|NV097_SET_COMBINER_ALPHA_ICW_B_ALPHA|
            MASK(NV097_SET_COMBINER_ALPHA_ICW_C_SOURCE,5u)|NV097_SET_COMBINER_ALPHA_ICW_C_ALPHA|
            MASK(NV097_SET_COMBINER_ALPHA_ICW_D_MAP,1u)|NV097_SET_COMBINER_ALPHA_ICW_D_ALPHA);
        p=pb_push1(p,NV097_SET_COMBINER_ALPHA_OCW,MASK(NV097_SET_COMBINER_ALPHA_OCW_SUM_DST,12u));
        pb_end(p);
