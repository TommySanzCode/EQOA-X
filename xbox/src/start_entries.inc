// CLIENT 0051B508 (Frontiers), 0051B7B8 (base), 0051B2D0 (Auction).
// The release menu omits the TEST row. Hold this shape until Start closes.
namespace start_entries {
constexpr unsigned auction_page=sizeof menus/sizeof menus[0];
constexpr Item root_items[]={
    menu0[0],menu0[1],menu0[2],menu0[3],{-1,-1,-1,1617,-1,auction_page,0,0},
    menu0[4],menu0[5],menu0[6],menu0[7],menu0[8]};
constexpr Item auction_items[]={
    {-1,-1,-1,1673,-1,-1,int(0xa8010000u),0},
    {-1,-1,-1,1674,-1,-1,int(0xa8020000u),0},
    {-1,-1,-1,1675,-1,-1,int(0xa8030000u),0}};
constexpr Menu with_auction{root_items,10},catalog{auction_items,3};
static_assert(menus[0].count==9&&menu0[3].word==417&&menu0[4].word==418);
bool enabled;
bool available(){return s.retail_caps&&(s.live_flags&1)&&s.market.ready;}
void begin(){enabled=available();}
bool in_auction(){return l.page==Page::menu&&l.which==auction_page;}
const Menu &current(){
    if(in_auction())return catalog;
    return enabled&&!l.which?with_auction:menus[l.which];
}
}
