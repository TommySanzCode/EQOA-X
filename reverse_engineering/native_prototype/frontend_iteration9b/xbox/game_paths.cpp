#include "game_paths.hpp"
#include <cstring>
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif
namespace eqoa_runtime_xbox {
namespace {
GamePaths paths;
bool prefix(const char* bytes,const char* expected,std::size_t n){
    for(std::size_t i=0;i<n;++i){unsigned char a=bytes[i],b=expected[i];if(a>='A'&&a<='Z')a+=32;if(b>='A'&&b<='Z')b+=32;if(a!=b)return false;}return true;
}
template<std::size_t N> bool child(char(&out)[N],const char* base,std::size_t n,const char* suffix){
    const auto extra=std::strlen(suffix);if(n+1+extra>=N)return false;
    std::memcpy(out,base,n);out[n]='\\';std::memcpy(out+n+1,suffix,extra+1);return true;
}
}
bool game_paths_from_image(const char* bytes,std::size_t length,GamePaths& out){
    out=GamePaths{};
    if(!bytes||!length)return false;
    if(length>=sizeof out.image){out.error=GamePathError::TooLong;return false;}
    if(length<10||!prefix(bytes,"\\Device\\",8)){out.error=GamePathError::InvalidImagePath;return false;}
    std::size_t component=8,last=0;
    for(std::size_t i=8;i<=length;++i){
        if(i<length){const unsigned char c=bytes[i];if(c<32||c==127||c=='/'||c==':'){out.error=GamePathError::InvalidImagePath;return false;}}
        if(i==length||bytes[i]=='\\'){
            const auto size=i-component;
            if(!size||(size==1&&bytes[component]=='.')||(size==2&&bytes[component]=='.'&&bytes[component+1]=='.')){out.error=GamePathError::InvalidImagePath;return false;}
            if(i<length)last=i;
            component=i+1;
        }
    }
    if(!last){out.error=GamePathError::InvalidImagePath;return false;}
    std::memcpy(out.image,bytes,length);out.image[length]=0;
    if(last>=sizeof out.directory||!child(out.log,bytes,last,"EQOA_RUN.TXT")||
        !child(out.movie,bytes,last,"movies\\eqoa.pss")||!child(out.storage,bytes,last,"BASLUS-20744EQONLINE")||
        !child(out.bgm,bytes,last,"bgm")){
        out.error=GamePathError::TooLong;return false;
    }
    std::memcpy(out.directory,bytes,last);out.directory[last]=0;
    out.valid=true;out.error=GamePathError::None;return true;
}
bool game_paths_initialize(){
#ifdef XBOX
    return game_paths_from_image(XeImageFileName->Buffer,XeImageFileName->Length,paths);
#else
    paths=GamePaths{};return false;
#endif
}
const GamePaths& game_paths(){return paths;}
const char* game_path_error_name(GamePathError error){
    switch(error){case GamePathError::None:return "ok";case GamePathError::Unavailable:return "kernel image path unavailable";
    case GamePathError::TooLong:return "image directory or child path exceeds bounded capacity";
    case GamePathError::InvalidImagePath:return "kernel image path is not a supported absolute NT file path";}
    return "unknown image path error";
}
}
