package main

import "database/sql"

// Keep the board boon, the quest priority and the raid's talk tree intact.
// A missing label is not evidence of a missing quest. Never replace a GM's text.
func xboxSignLabels(tx *sql.Tx) error {
	_, err := tx.Exec(`
UPDATE signtext SET kind='place'
 WHERE npcid=162502 AND kind='sign' AND source='guide gaps rallos'
 AND EXISTS (SELECT 1 FROM npcs WHERE id=162502 AND npc_name='Akessan Bridge' AND world=5);
UPDATE signtext SET text='Trial of Celerity'
 WHERE npcid=163616 AND kind='quest' AND text='' AND source='petition 2537'
 AND EXISTS(SELECT 1 FROM npcs WHERE id=163616 AND npc_name='Trial of Celerity' AND world=0);
INSERT OR IGNORE INTO signtext(npcid,kind,text,source,note)
 SELECT n.id,'board',COALESCE(
    (SELECT s.text FROM npcs m JOIN signtext s ON s.npcid=m.id
       WHERE m.id IN (1961,190185) AND m.npc_name=n.npc_name AND m.world=n.world
        AND s.kind='board' AND s.source IN ('ours','lore-dialog-1121') AND length(s.text)>0),
    n.npc_name),
    'EQOA-X','Same-town announcement where available. Otherwise the board title before the news.'
 FROM npcs n WHERE n.world=0 AND n.modelid=1786918188 AND
 ((n.id=200030 AND n.npc_name='Highbourne Announcements')
 OR (n.id=200031 AND n.npc_name='Rivervale Announcements')
 OR (n.id=200032 AND n.npc_name='Moradhim Announcements')
 OR (n.id=200033 AND n.npc_name='Darvar Manor Announcements')
 OR (n.id=200034 AND n.npc_name='Blackwater Announcements'));
INSERT OR IGNORE INTO signtext(npcid,kind,text,source,note)
 SELECT id,'place',npc_name,'EQOA-X','Fallback when the raid help tree is unavailable.'
 FROM npcs WHERE id=199966 AND npc_name='Twins Raid Sign' AND world=19 AND modelid=1786918188;
INSERT OR IGNORE INTO signtext(npcid,kind,text,source,note)
 SELECT id,'place','Qeynos'||char(10)||'West: Smithy'||char(10)||'Southwest: Stables',
 'EQOA-X','Directions inferred from the smiths and Coachman Billfer in the current town.'
 FROM npcs WHERE id=137021 AND world=0 AND modelid=1786918188 AND npc_name='sign post'
 AND abs(x_coord-4877)<1 AND abs(z_coord-17106)<1
 AND EXISTS(SELECT 1 FROM npcs WHERE world=0 AND npc_name='Coachman Billfer' AND x_coord BETWEEN 4780 AND 4850 AND z_coord BETWEEN 17128 AND 17160)
 AND EXISTS(SELECT 1 FROM npcs WHERE world=0 AND id=105861 AND npc_name='Smithy Pier' AND x_coord BETWEEN 4770 AND 4810 AND z_coord BETWEEN 17080 AND 17130);
`)
	return err
}
