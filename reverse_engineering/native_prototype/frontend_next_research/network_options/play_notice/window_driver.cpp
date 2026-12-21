#include "window_model.hpp"
#include <iostream>
#include <string>
using namespace eqoa::play_notice;
int main(){int x,y,width,rows,font,row;std::string sequence;while(std::cin>>x>>y>>width>>rows>>font>>row>>sequence){
    WindowModel w;
    for(char op:sequence){if(op=='I'){if(!window_init(w,x,y,width,rows,font))return 2;}else window_set_title(w,op=='T');
        std::cout<<w.x<<','<<w.y<<','<<w.width<<','<<w.rows<<','<<w.margin<<','<<w.height<<','<<w.title_nonempty<<','<<window_left(w)<<','<<window_top(w)<<','<<row_center(w,row)<<';';
    }
    std::cout<<'\n';
}}
