// SPDX-License-Identifier: AGPL-3.0-or-later
package main

import (
	"database/sql"
	"fmt"
	"strings"
)

// Community fallback catalogs. The source of each list is the trade/town
// rule in eqoa-server/tools/stock_merchants.py. Retail stock is unknown.
// Copy into each merchant's own key so an edit cannot change another shop.
func xboxTownShops(tx *sql.Tx) error {
	var available int
	if e := tx.QueryRow("SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('merchant_stock','gm_audit')").Scan(&available); e != nil {
		return e
	}
	if available != 2 {
		return nil
	}
	const goods = "8316,8314,8317,8318,8424,8315,8768,8611,8431,8325,8357,8769"
	for _, shop := range []struct {
		id      int
		name    string
		from    int
		catalog string
	}{
		{163843, "Merchant Zuk", 101511, goods},
		{163891, "Merchant Kas", 101511, goods},
		{163879, "Grocer Rilsek", 106233, "1932,1933,1263,1934,1935,1936,1937,1938,1939,1940,1312,1941,1942,700312"},
		{163881, "Smithy Quels", 106165, "1894,1895,1896,1897,1898,1899,1900,1902,1903,1904,1901"},
	} {
		// A source must be complete, in the recorded order and still priced. A
		// deliberately cleared or excluded store must remain empty.
		r, err := tx.Exec(`UPDATE npcs SET npc_id=id
 WHERE id=?1 AND npc_name=?2 AND world=0 AND npc_type=129 AND npc_id=0
 AND NOT EXISTS(SELECT 1 FROM npcs WHERE npc_id=?1)
 AND NOT EXISTS(SELECT 1 FROM npcitem WHERE npcid=?1)
 AND NOT EXISTS(SELECT 1 FROM merchant_stock WHERE what IN ('left out','npc_id') AND key=?1)
 AND NOT EXISTS(SELECT 1 FROM gm_audit WHERE tbl='npcitem' AND (
    CAST(json_extract(CASE WHEN json_valid(rowkey) THEN rowkey END,'$.npcid') AS INTEGER)=?1 OR
    CAST(json_extract(CASE WHEN json_valid("before") THEN "before" END,'$.npcid') AS INTEGER)=?1 OR
    CAST(json_extract(CASE WHEN json_valid("after") THEN "after" END,'$.npcid') AS INTEGER)=?1))
 AND ?4=(SELECT group_concat(item.patternid) FROM
     (SELECT patternid FROM npcitem WHERE npcid=?3 ORDER BY listnumber,itemid) AS item)
 AND NOT EXISTS(SELECT 1 FROM npcitem m LEFT JOIN itempattern p ON p.patternid=m.patternid
     WHERE m.npcid=?3 AND COALESCE(p.itemcost,0)<=0)`, shop.id, shop.name, shop.from, shop.catalog)
		if err != nil {
			return err
		}
		n, err := r.RowsAffected()
		if err != nil {
			return err
		}
		if n == 0 {
			continue
		}
		add, err := tx.Exec(`INSERT INTO npcitem(npcid,stackleft,remainHP,remaincharge,patternid,equiploc,location,listnumber)
   SELECT ?,1,0,0,patternid,-1,1,row_number() OVER(ORDER BY listnumber,itemid)-1
   FROM npcitem WHERE npcid=? ORDER BY listnumber,itemid`, shop.id, shop.from)
		if err != nil {
			return err
		}
		count, err := add.RowsAffected()
		if err != nil {
			return err
		}
		if count != int64(1+strings.Count(shop.catalog, ",")) {
			return fmt.Errorf("incomplete catalog at %d", shop.id)
		}
	}
	return nil
}
