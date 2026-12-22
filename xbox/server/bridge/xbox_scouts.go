package main

import (
	"database/sql"
	"fmt"
)

// The level 41 exchange is on Ionma's existing conversation tree but neither
// stock database supplies its token. Keep the independently versioned Superior
// quest intact. This is an adaptation of the level tiers and scout assistance
// in https://eqoa.forumotion.com/t160-captain-scilond-anniversary-quest.
// Which captains can send help, and the extra replies, are inferred.
func xboxGreaterScouts(tx *sql.Tx) error {
	result, err := tx.Exec(`
INSERT INTO quests(questid,name,enabled,giver,minlevel,maxlevel,classes,races,requires,repeatable,offer,accept,decline,declined,
started,source,notes,events,factionreq,excludes,asks,daygroup,marks,untrusted,offerworld,offerx,offery,offerz,offerradius,offerheight)
SELECT 121285,'Captain Scilond''s Scouts (Greater)',1,giver,41,50,classes,races,requires,repeatable,offer,accept,decline,declined,
started,'EQOA-X anniversary / Greater / 1','Reconstruction of the level 41 tier. Based on quest 101285 (Jadiction/EQOA-Data, MIT, and community server) and the anniversary guide. Giant camps have scout assistance. Exchange at Ionma Oschba, quest 109747.',
events,factionreq,excludes,asks,daygroup,marks,untrusted,offerworld,offerx,offery,offerz,offerradius,offerheight
FROM quests
WHERE questid=101285 AND enabled=1 AND name='Captain Scilond''s Scouts' AND giver='Captain Scilond'
 AND minlevel=51 AND maxlevel=60 AND source LIKE 'EQOA-Data Misc/captain-scilond-anniversary/%'
 AND NOT EXISTS(SELECT 1 FROM quests WHERE questid=121285 OR (giver='Captain Scilond' AND minlevel<=50 AND name LIKE '%Scouts%'))
 AND NOT EXISTS(SELECT 1 FROM queststeps WHERE questid=121285 OR rewarditems LIKE '%747436%' OR events LIKE '%747436%')
 AND (SELECT count(*) FROM queststeps WHERE questid=101285 AND step BETWEEN 1 AND 28)=28
 AND (SELECT count(*) FROM queststeps WHERE questid=101285 AND step IN (8,12,16) AND kind='talk' AND choices='')=3
 AND EXISTS(SELECT 1 FROM queststeps WHERE questid=101285 AND step=28 AND target='Captain Scilond' AND events='[{"on":"done","do":"give","items":"701436"}]')
 AND EXISTS(SELECT 1 FROM quests WHERE questid=109747 AND enabled=1 AND giver='Ionma Oschba')
 AND EXISTS(SELECT 1 FROM queststeps WHERE questid=109747 AND step=1 AND items='747436' AND choices LIKE '%"items":"1007"%')
 AND EXISTS(SELECT 1 FROM itempattern WHERE patternid=747436 AND itemname='Token of Greater Benediction')
 AND EXISTS(SELECT 1 FROM itempattern WHERE patternid=1007 AND itemname='Greater Corrosive Stick' AND levelreq=41)
`)
	if err != nil {
		return err
	}
	if n, err := result.RowsAffected(); err != nil || n != 1 {
		return err
	}
	result, err = tx.Exec(`
INSERT INTO queststeps(questid,step,kind,target,npcid,items,tunar,count,world,x,y,z,radius,journal,answer,says,waiting,notyet,reminder,xp,rewardtunar,rewarditems,factions,spells,events,chance,byclass,choices,height,anyorder,exactbase)
SELECT 121285,step,kind,target,npcid,items,tunar,count,world,x,y,z,radius,journal,answer,
CASE WHEN step=28 THEN 'All seven reports! Take this Token of Greater Benediction to Ionma Oschba.'
 WHEN step IN (8,12,16) THEN '' ELSE says END,
waiting,notyet,reminder,xp,rewardtunar,rewarditems,factions,spells,
CASE WHEN step=28 THEN '[{"on":"done","do":"give","items":"747436"}]' ELSE events END,chance,byclass,
CASE WHEN step IN (8,12,16) THEN
 json_object('ask','The giants here are dangerous. Will you scout their camp yourself?', 'options',
 json_array(json_object('answer','Send one of your scouts.','skip',3,'says','I will send a scout. Report to the next captain.'),
 json_object('answer','I will go.','says',says)))
 ELSE choices END,height,anyorder,exactbase FROM queststeps WHERE questid=101285 AND step BETWEEN 1 AND 28`)
	if err != nil {
		return err
	}
	if n, err := result.RowsAffected(); err != nil {
		return err
	} else if n != 28 {
		return fmt.Errorf("Greater scout route has %d of 28 steps", n)
	}
	return nil
}
