#pragma once
// Private menu renderer, included from field.cpp after field_hud.inc.
namespace menu_location {
// ZoneName, linked CLIENT 0050FC88. These WORDS indexes and the bounds at
// 0053EDB8 are from the supplied ELF. The six grids occupy 568 bytes and
// keep opening Start independent of the separately streamed map files.
// 0053EEA0
constexpr unsigned short tunaria[] = {
     641,  641,  641,  641,  641,  641,  641,  641,  641, 1152, 1153, 1176, 1051,
    1046, 1057, 1058, 1074, 1075,  364, 1097, 1123, 1124, 1151, 1154, 1175, 1042,
    1047, 1056, 1059, 1073, 1076, 1096, 1098, 1122, 1125, 1150,  361, 1174, 1045,
    1047, 1055, 1060, 1072, 1077, 1095,  608, 1121, 1126, 1149, 1155, 1173, 1047,
    1047, 1054, 1061, 1071, 1078, 1094, 1099, 1120, 1127, 1148, 1156, 1172, 1047,
    1047, 1053, 1062,  602, 1079, 1093, 1100, 1119, 1128, 1147, 1157, 1171, 1047,
    1047, 1052, 1063, 1070, 1080, 1092, 1101, 1118, 1129, 1146, 1158,  358, 1047,
    1047,  357, 1064, 1069, 1081, 1091, 1102, 1117, 1130, 1145, 1159, 1170, 1047,
    1047, 1050, 1065, 1068, 1082, 1090, 1103, 1116, 1131, 1144, 1160, 1047, 1047,
    1048,  366, 1066, 1067, 1083, 1089, 1104, 1115, 1132, 1143, 1161, 1047, 1047,
    1049, 1049,  641,  641,  641, 1088, 1105, 1114, 1133, 1142, 1162, 1047, 1047,
     641,  641,  641,  641,  641, 1087, 1106, 1113, 1134, 1141, 1163, 1169, 1047,
     641,  641,  641,  641,  641, 1086, 1107, 1112, 1135, 1140, 1164, 1168, 1047,
     641,  641,  641,  641,  641, 1085, 1108, 1111, 1136, 1139, 1165, 1167, 1047,
     641,  641,  641,  641,  641, 1084, 1109, 1110, 1137, 1138, 1166,  363, 1047,
     641,  641,  641,  641,  641, 1047, 1047, 1047, 1047, 1047, 1047, 1047, 1047,
};
// 0053F040
constexpr unsigned short rathe[] = {
     641, 1177, 1181, 1185,
     641, 1178, 1182, 1186,
     641, 1179, 1183, 1187,
     641, 1180, 1184, 1188,
};
// 0053F060
constexpr unsigned short odus[] = {
     641, 1441, 1451, 1446, 1456,  641,
     641, 1442, 1447, 1452, 1457,  641,
     641, 1443, 1448, 1453, 1458,  641,
     641, 1444, 1449, 1454, 1459,  641,
     641, 1445, 1450, 1455, 1460,  641,
     641,  641,  641,  641,  641,  641,
     641,  641,  641,  641,  641,  641,
};
// 0053F0B8
constexpr unsigned short lavastorm[] = {
     641,  641,  641,
     641, 1461, 1462,
};
// 0053F0C8
constexpr unsigned short sky[] = {
     641,  641,
     641, 1463,
     641, 1463,
};
// 0053F0D8
constexpr unsigned short secrets[] = {
     641, 1785,
     641,  641,
     641, 1786,
};

struct Grid {
    const unsigned short *labels;
    int cols,rows;
};
constexpr Grid grids[] = {
    {tunaria,13,16}, {rathe,4,4}, {odus,6,7},
    {lavastorm,3,2}, {sky,2,3}, {secrets,2,3}
};

// VIWndMainMenu::Wrap, linked CLIENT 004B9EE8. The original two 32-wide
// UTF-16 rows use a 150-pixel limit. All referenced English names are ASCII.
// Break before spaces, after hyphens, and keep a final character that just
// reached the width when there is no more input.
using Rows = char[2][64];
inline void wrap(Rows &out,const char *text){
    memset(out,0,sizeof out);
    for(int line=0;line<2&&*text;++line){
        char *row=out[line];
        int n=0,cut=0;
        bool hyphen=false;
        const char *start=text;
        while(*text&&n<31){
            const char c=*text++;
            if(c=='\n')break;
            if(c==' '||c=='-'){
                hyphen=c=='-'&&*text;
                cut=n+int(hyphen);
            }
            row[n++]=c;
            if(field_display::length(row)<150)continue;
            break;
        }
        if(!*text)return;
        if(n&&text[-1]!='\n'&&cut>0){
            row[cut]=0;
            text=start+cut+int(!hyphen);
        }
    }
}

// World base objects 8220 in all six supplied ESFs have a 2,000-unit
// cell and origin (1,000,0,1,000). In the linked client, 004BA158 calls
// CalcWorldGridOffset before subtracting one from both grid indices.
inline int third(float offset){
    return offset < -333.34f ? 0 : offset <= 333.34f ? 1 : 2;
}
inline void format(Rows &out,unsigned world,float x,float z){
    if(world>=sizeof grids/sizeof *grids || !(x>=-1000000.f&&x<=1000000.f&&z>=-1000000.f&&z<=1000000.f)){
        wrap(out,"***"); // Retail's single-cell fallback, also used for missing coordinates.
        return;
    }
    const Grid &grid=grids[world];
    const int col=int(x/2000.f),row=int(z/2000.f);
    const bool named=col>=1&&col<=grid.cols&&row>=1&&row<=grid.rows;
    const char *name=ui::word(named?grid.labels[(row-1)*grid.cols+col-1]:641);
    // North is decreasing Z. The center uses the literal direction "C".
    constexpr unsigned short directions[3][3]={ // 00536F80
        {1426,1422,1427}, {1425,1430,1424}, {1428,1423,1429}
    };
    const int dx=third(x-float(col)*2000.f-1000.f);
    const int dz=third(z-float(row)*2000.f-1000.f);
    const char *dir=ui::word(directions[dz][dx]);
    char label[128];
    snprintf(label,sizeof label,"%s%s%s%s",name,*dir?" (":"",dir,*dir?")":"");
    wrap(out,label);
}

inline void lines(Rows &out){
    // Use the exposed camera origin. Near a boundary it can differ from the
    // original committed camera position if view effects are active.
    format(out,s.player.world,view.camera_origin[0],view.camera_origin[2]);
}
}
