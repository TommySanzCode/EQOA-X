// Host adapter for the one title bank used by lobby.cpp. No console paths.
#pragma once
#include <cassert>
#include <cstdio>
#include <cstring>
extern const char *title_bank;
namespace client {
struct File {
    FILE *fp;
    unsigned bytes;
    bool open(const char *name) {
        assert(!std::strcmp(name, "data\\title.ui"));
        fp=std::fopen(title_bank,"rb");
        if(!fp)return false;
        assert(!std::fseek(fp,0,SEEK_END));
        bytes=unsigned(std::ftell(fp));
        return true;
    }
    bool read(unsigned offset,void *dest,unsigned size) {
        return !std::fseek(fp,offset,SEEK_SET)&&std::fread(dest,1,size,fp)==size;
    }
    void close() {assert(fp&&!std::fclose(fp));fp=nullptr;}
};
}
