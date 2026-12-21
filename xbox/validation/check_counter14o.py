"""Replay 14o from the reviewed source snapshot with the original controller expectations."""
from pathlib import Path
import counter_replay as replay

snapshot=Path(__file__).resolve().parent/'runs/boot-focus/fix14o/records/reviewed'
if not snapshot.is_dir():
    raise SystemExit("Build 14o reviewed source snapshot required")
replay.run(r'''
void reply(unsigned count,unsigned coins,unsigned mask=A,bool joined=true){
    // commerce.rs 0x00b7. In a separate poll, the header may arrive after the lists.
    FieldSelection focus;g.pressed=mask;
    unsigned cash[]={coins,1800};
    assert(decode(BALANCE,cash,8));
    assert(decode(SHOP,stock,sizeof stock));
    assert(decode(INVENTORY,pack,count*sizeof(Gear)));
    if(joined)header(SHOP,22,"Updated");
    focus.sync();dispatch();press(g.pressed);
    if(!joined){header(SHOP,22,"Updated");dispatch();press();}
}
void check(unsigned action,unsigned index,unsigned count){
    assert(outgoing==12&&number(tx)==(action<<16|12));
    assert(number(tx,4)==index&&number(tx,8)==count);outgoing=0;
}
int main(){
    s.connected=s.trusted=s.host.version=s.signed_in=1;g.inside=true;
    for(unsigned i=0;i<16;i++){
        auto &it=pack[i];it.id=100+i;it.count=it.limit=1;it.equip=-1;it.price=2;
        stock[i]=it;stock[i].id=0;stock[i].limit=4;
    }
    pack[8].price=48;pack[10].price=20;
    reply(11,4981);assert(l.page==Page::store&&l.which==SHOP&&opens==1);
    press(PAD_DOWN);press(A);press(PAD_RT);press(PAD_DOWN);press(PAD_DOWN);
    assert(l.page==Page::listing&&l.which==SELL_ITEM&&l.cursor==8);l.first=3;
    press(A);press(A);check(SELL_ITEM,108,1);press(A);assert(!outgoing);
    pack[8]=pack[9];pack[9]=pack[10];reply(10,5029,A,false);
    assert(l.page==Page::listing&&l.cursor==8&&l.first==3&&!outgoing&&opens==1);
    assert(!strcmp(s.greeting,"Updated")&&s.coin==5029&&g.depth==2);
    press(A);press(A);check(SELL_ITEM,109,1);pack[8]=pack[9];reply(9,5031);
    assert(l.page==Page::listing&&l.cursor==8&&l.which==SELL_ITEM&&opens==1);
    press(A);press(A);check(SELL_ITEM,110,1);reply(8,5051);
    assert(l.page==Page::listing&&l.cursor==7&&l.first==3&&s.coin==5051);
    pack[7].count=5;reply(8,5051);press(A);press(PAD_RIGHT);press(A);
    check(SELL_ITEM,107,2);pack[7].count=3;reply(8,5055);assert(l.cursor==7);
    // Changing a quote while the quantity screen is open must never send it.
    press(A);std::swap(pack[7],pack[4]);reply(8,5055);press(A);
    assert(!outgoing&&l.page==Page::listing&&l.cursor==4);
    press(A);press(A);check(SELL_ITEM,107,1);unsigned decline[]={10,0};
    assert(decode(SOUND_CUE,decline,8));press(A);assert(!shop_order::ticket.op&&!outgoing);
    press(B);assert(l.page==Page::store&&l.cursor==1);
    press(PAD_UP);press(A);press(PAD_RT);press(A);press(A);check(BUY_ITEM,6,1);
    reply(8,5053);assert(l.page==Page::listing&&l.which==BUY_ITEM&&l.cursor==6);
    press(A);stock[6].price++;reply(8,5053);press(A);assert(!outgoing&&l.page==Page::listing);
    press(A);press(A);check(BUY_ITEM,6,1);press(start);check(CLOSE_COUNTER,0,0);
    reply(9,5050);assert(l.page==Page::play&&opens==1);
    assert(command(INTERACT,22,0));check(INTERACT,22,0);reply(9,5050);
    assert(l.page==Page::store&&opens==2);press(A);press(A);
    header(SHOP,23);dispatch();assert(l.page==Page::store&&s.store_id==23&&opens==3);
    header(0,0);header(SHOP,23);dispatch();assert(opens==4);
    header(0,0);dispatch();assert(l.page==Page::play);
    header(VAULT,23);dispatch();press(A);press(A);press(A);check(DEPOSIT_ITEM,100,1);
    assert(decode(VAULT,stock,0));press(A);assert(l.page==Page::listing&&l.which==DEPOSIT_ITEM);
    header(VAULT,23);dispatch();assert(l.page==Page::store);
    header(LOOT,23);dispatch();unsigned serial=s.store_seq;
    header(LOOT,23);dispatch();assert(s.store_seq==serial+1);
    root(Page::mailbox);auto &m=s.contacts;m.letters=2;m.inbox[1].id=9;
    strcpy(m.inbox[1].from,"Freya");l.cursor=1;SocialFocus letter(l.cursor);
    mail_request(2);m.letters=3;std::swap(m.inbox[1],m.inbox[2]);
    m.action=m.status=2;++m.revision;letter.sync();contact_receive();assert(l.cursor==2);
    root(Page::factions);auto &p=s.progress;l.cursor=7;p.entries=10;
    p.points.action=6;p.points.result=1;
    advance_request(6);++p.revision;progress_receive();assert(l.cursor==7);
    advance_request(6);++p.revision;p.entries=4;progress_receive();assert(l.cursor==3);
    advance_request(6,1);++p.revision;p.page=1;progress_receive();assert(l.cursor==0);
    puts("PASS consecutive sales, refreshed prices, split replies, Back, late replies, new windows, bank, loot, mail and factions.");
}
''',snapshot)
