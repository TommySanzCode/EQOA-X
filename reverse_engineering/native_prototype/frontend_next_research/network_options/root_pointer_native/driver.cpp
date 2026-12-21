#include "pointer.hpp"
#include <cstdio>
#include <cstring>
#include <type_traits>
#include <fcntl.h>
#include <io.h>
using namespace eqoa::ntgui_pointer;
static_assert(sizeof(State)==48&&sizeof(Queue)==4024);
static_assert(std::is_trivially_copyable_v<State> && std::is_trivially_copyable_v<Queue>);
bool read(void* data,std::size_t n){return std::fread(data,1,n,stdin)==n;}
bool write(const void* data,std::size_t n){return std::fwrite(data,1,n,stdout)==n;}
int main(){
 if(_setmode(_fileno(stdin),_O_BINARY)<0||_setmode(_fileno(stdout),_O_BINARY)<0)return 7;
 Word cases=0;if(!read(&cases,4)||cases>100000)return 1;
 for(Word c=0;c<cases;++c){
  State s{};Queue q{};Word operations=0;
  if(!read(&s,sizeof(s))||!read(&q,sizeof(q))||!read(&operations,4)||operations>10000)return 2;
  for(Word i=0;i<operations;++i){
   Word op[5];if(!read(op,sizeof(op)))return 3;
   Status status=Status::Ok;
   if(op[0]==0)accumulate(s,{op[1],op[2],op[3],op[4]});
   else if(op[0]==1)status=produce(s,q,op[1]);else return 4;
   Word result=static_cast<Word>(status);
   if(!write(&result,4)||!write(&s,sizeof(s))||!write(&q,sizeof(q)))return 5;
  }
 }
 return std::fgetc(stdin)==EOF?0:6;
}
