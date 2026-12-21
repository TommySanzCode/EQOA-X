// Injected for go test only. Uses the supplied community world's normal XP path.
package entity

import (
    "net"
    "testing"
    "github.com/eqoa/server/internal/session"
)

func TestAllClassAdvancement14g(t *testing.T) {
    // Compare the server curve to ExpForLevel as used in the Xbox HUD.
    for l:=1; l<MaxLevel; l++ {
        n:=l+1
        rate:=l*28+25
        if n>=51 {rate=l*27+20}
        if CharXPDict[l]!=n*n*n*rate {t.Fatalf("level %d: XP bar mismatch", l)}
    }
    for class:=0;class<15;class++ {
        w:=NewWorld()
        mgr:=session.NewManager()
        w.SessionManager=mgr
        s:=mgr.CreateSession(&net.UDPAddr{IP:net.IPv4(127,0,0,1),Port:7102},1,1,1,2,true)
        p:=&Player{ServerID:1002,Name:"Trainee",Level:1,Class:class,BaseSta:50,BaseWis:50,BaseInt:50,TotalTP:TrainingPointsDue(1)}
        p.RecalcStats(true)
        w.Players[p.ServerID]=p
        s.SetECSEntity(p)
        s.SetCharacterInWorld(true)
        for l:=1;l<MaxLevel;l++ {
            p.XPInLevel=CharXPDict[l]-2
            p.TotalXP=TotalXP(l,p.XPInLevel)
            p.HP,p.Power=3,2
            before:=p.UnusedTP
            w.awardXP(s,p,1)
            if p.Level!=l||p.UnusedTP!=before||p.HP!=3||p.Power!=2{
                t.Fatalf("class %d level %d early reward",class,l)
            }
            w.awardXP(s,p,1)
            if p.Level!=l+1||p.XPInLevel!=0||p.UnusedTP!=before+TrainingPointsDue(l+1)-TrainingPointsDue(l)||
                p.HP!=p.MaxHPNow()||p.Power!=p.MaxPowerNow(){
                t.Fatalf("class %d level %d reached %d xp %d points %d->%d health %d/%d power %d/%d",class,l,p.Level,p.XPInLevel,before,p.UnusedTP,p.HP,p.MaxHPNow(),p.Power,p.MaxPowerNow())
            }
            s.Queue().GetPending()
        }
    }
}
