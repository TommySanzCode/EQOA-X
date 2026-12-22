# SPDX-License-Identifier: AGPL-3.0-or-later
"""Attach per-character quest revisions to the pinned Go reader at build time."""
from pathlib import Path

DIR = Path(__file__).resolve().parent


def apply(server, output, replacements):
    """Extend an existing Go build overlay without rewriting the upstream checkout."""
    handlers = Path(server) / 'internal' / 'handlers'
    destination = Path(output) / 'xbox-versions'
    destination.mkdir(parents=True, exist_ok=True)
    bodies = {}

    def edit(name, before, after, count=1):
        if name not in bodies:
            source = str(handlers / (name + '.go'))
            bodies[name] = Path(replacements.get(source, source)).read_text(encoding='utf-8')
        body = bodies[name]
        if body.count(before) != count:
            raise ValueError(f'Quest revision hook mismatch in {name}.go for {before[:80]!r}')
        bodies[name] = body.replace(before, after)

    edit('mercenarymenu','if data[1] != 1 || len(data) < 12 {','''if data[1]==2 {
        h.xboxMerc(sess,p,slot,data)
        return nil
    }
    if data[1] != 1 || len(data) < 12 {''')

    # The private Xbox gateway accepts a longer spell description. A
    # stock world-only process must keep the PS2's 256-byte field.
    edit('ps2opcodes','func writeWideString(', '''var XboxSpellTextBytes = 256

func writeWideString(''')
    edit('ps2opcodes','writeWideString(w, sp.SpellDesc, 256)',
         'writeWideString(w, sp.SpellDesc, XboxSpellTextBytes)')
    # Keep the current catalog for offers/prerequisites. Character progress
    # carries its own quest ID, so resolve that ID via the run's revision.
    readers = {
        'questcoachway': 1, 'questevents': 4, 'questgm': 1, 'questheadmarks': 1,
        'questmarks': 2, 'questnear': 2, 'questpointers': 2, 'questprogress': 1,
        'questraisedkill': 1, 'questresume': 1, 'questroom': 1, 'questrune': 1,
        'quests': 5, 'quests_notyet': 1, 'questspawnretry': 1, 'questsurvive': 1,
        'questtrials': 1, 'skypass': 1,
    }
    for name, count in readers.items():
        edit(name, 'q.cat.byID[cq.QuestID]', 'q.xboxRunQuest(cq)', count)
    edit('quests', 'type QuestEngine struct {', '''type QuestEngine struct {
    xbox xboxVersions''')
    # Stage the spell lookup before taking the quest lock, then publish the
    # combined list only once the new catalog has passed validation.
    edit('questscrolls', 'publishPersonalSpells(all []*database.Quest) error {',
         'preparePersonalSpells() (func([]*database.Quest),error) {')
    edit('questscrolls', 'return err', 'return nil, err', 2)
    edit('questscrolls', 'awards := questAwardItems(all)', '''return func(all []*database.Quest) {
    awards := questAwardItems(all)''')
    edit('questscrolls', 'q.db.SetPersonalSpells(ids)\n\treturn nil', 'q.db.SetPersonalSpells(ids)\n    }, nil')
    edit('quests', 'if err := q.publishPersonalSpells(cat.all); err != nil {',
         'bindSpells, err := q.preparePersonalSpells()\n    if err != nil {')
    edit('quests', 'thanksgivingQuests.Store(&turkey)', '')
    edit('quests', 'items := questItemsOf(cat.all)\n\tq.questItems.Store(&items)', '''images, err := xboxFreeze(cat.all)
    if err != nil { return err }''')
    edit('quests', 'q.mu.Lock()\n\tq.cat = cat', '''q.mu.Lock()
    revisions, versionErr := q.xboxPublish(images)
    if versionErr != nil {
        q.mu.Unlock()
        return fmt.Errorf("publish quest revisions: %w", versionErr)
    }
    q.cat = cat
    q.xbox = revisions
    thanksgivingQuests.Store(&turkey)
    bindSpells(q.xboxAll())
    q.xboxIndex()
    items := questItemsOf(q.xboxAll())
    q.questItems.Store(&items)''')
    edit('quests', 'q.dropSrc = dropSources(q.store, cat.all)', 'q.dropSrc = dropSources(q.store, q.xboxAll())')
    edit('quests', 'q.sellerSrc = sellers', '''q.sellerSrc = sellers
    if len(q.xbox.older) > 0 { q.sellerSrc = sellerSources(q.store, q.xboxAll()) }''')
    edit('quests', 'step int, gm bool) string {\n\tst := qu.First()', '''step int, gm bool) string {
    if !gm && step==0 {
        if _,ok:=c.resume[qu.ID];ok { qu=q.xboxFor(c.serverID,qu.ID) }
    }
    st := qu.First()''')
    edit('quests', 'cq.Step, cq.Count, cq.Slot, cq.Picks = st.Step, 0, c.nextSlot(), picks',
         '''if !resumed {
        if gm { q.forgetResumeLocked(c, qu.ID) }
        delete(q.xbox.pins,xboxRun{c.serverID,qu.ID})
    }
    cq.Step, cq.Count, cq.Slot, cq.Picks = st.Step, 0, c.nextSlot(), picks''')
    # Reject stale offerings. Step and reward prompts remain valid because
    # their choices are resolved against the same definition that asked.
    edit('quests', 'type questBox struct {', '''type questBox struct {
    versions []int''')
    edit('quests', 'c.box = &questBox{id: id, choices: choices}', '''c.box = &questBox{id: id, choices: choices,versions:make([]int,len(choices))}
    for i, ch := range choices { c.box.versions[i]=q.xboxRevision(q.xboxActive(c,ch.quest)) }''')
    edit('quests', 'qu := q.cat.byID[ch.quest]', '''qu := q.xboxActive(c,ch.quest)
    if int(option)<len(b.versions) && b.versions[option]!=q.xboxRevision(qu) {
        q.tellLocked(c, sess, "", "This offer has changed. Speak to the quest giver again.")
        return true
    }''')
    for name,count in (('quests',5),('questboard',1)):
        edit(name,'q.cat.givers[foldName(giver)]','q.xboxGivers(c,foldName(giver))',count)
    edit('quests_notyet','q.cat.givers[foldName(npc.Name)]','q.xboxGivers(c,foldName(npc.Name))')
    edit('questmarks','giverQuests := func(g string)', 'givers=q.xboxGiverNames(c,givers)\n    giverQuests := func(g string)')
    edit('questmarks','return cands[g]', 'return q.xboxOffers(c,cands[g],g,false)')
    edit('questmarks','return q.cat.givers[g]', 'return q.xboxGivers(c,g)')
    edit('questplaceoffer', 'if len(q.cat.places) == 0 {', 'if len(q.cat.places) == 0 && len(q.xbox.older)==0 {')
    edit('questplaceoffer', 'range q.cat.places {', 'range q.xboxOffers(c,q.cat.places,"",true) {',2)
    edit('questplaceoffer', 'q.texts[qu.ID]', 'q.xboxText(qu)')
    edit('quests','if qu := q.cat.byID[id]; qu != nil && !qu.Repeatable {',
         'if qu := q.xboxFor(c.serverID,id); qu != nil && !qu.Repeatable {')
    edit('quests','for id, g := range q.cat.byID {', '''for id := range q.cat.byID {
            g := q.xboxFor(c.serverID,id)''')
    # Bulk repeat prompts cannot use an earlier version's price table.
    edit('questbulk', 'if sess == nil || p == nil || c.bulking', 'if q.cat.byID[qu.ID]!=qu || sess == nil || p == nil || c.bulking')
    edit('questgm', 'cq := c.quests[questID]\n\tvar sess', '''cq := c.quests[questID]
    if cq!=nil && cq.Active(){ qu=q.xboxRunQuest(cq) }
    var sess''')
    edit('questgm', 'return "at once: the next talk, kill or step uses it"', 'return "at once for new offers. Existing quests keep their previous steps."')
    edit('questgm', 'return fmt.Sprintf("at once: the next talk, kill or step uses it, and %d journal(s) were redrawn", redrawn)',
         'return fmt.Sprintf("at once for new offers. Existing quests keep their previous steps. Redrew %d journals.", redrawn)')
    edit('questgm', 'type QuestState struct {', '''type QuestState struct {
    Revision int \x60json:"revision"\x60''')
    edit('questgm', 's.Name, s.Enabled, s.Steps = qu.Name', 's.Revision=q.xboxRevision(qu)\n\ts.Name, s.Enabled, s.Steps = qu.Name')
    edit('questtrials','qu, cq := q.cat.byID[quest], c.quests[quest]','qu, cq := q.xboxActive(c,quest), c.quests[quest]')
    edit('questtarget','q.cat.byID[s.quest]','q.xboxFor(owner, s.quest)')
    edit('questspawnretry','q.cat.byID[k.Quest]','q.xboxFor(id,k.Quest)')
    edit('questdeath','q.cat.byID[r.quest]','q.xboxFor(p.CharServerID,r.quest)')
    edit('questwalls','for qid, cq := range c.quests {','for _, cq := range c.quests {')
    edit('questwalls','openSteps(q.cat.byID[qid], cq)','openSteps(q.xboxRunQuest(cq), cq)')
    edit('questtrade','qu := q.cat.byID[questID]', 'qu := q.xboxActive(q.charLocked(p.CharServerID),questID)')
    edit('questencounter','q.cat.byID[l.quest]','q.xboxRunQuest(cq)')
    edit('questencounter','if len(q.cat.encounters) == 0 {','if len(q.cat.encounters) == 0 && len(q.xbox.older)==0 {')
    edit('questencounter','for _, l := range q.cat.encounters {','for _, l := range q.xboxEncounters(c) {')
    edit('questtrips','for _, qu := range q.cat.unlockers[k] {','''if q.xboxTrip(c,k,false) {return "",false}
    for _, qu := range q.cat.unlockers[k] {''')
    edit('questtrips','for _, qu := range q.cat.unlockers[tripKey(npc, to)] {','''if q.xboxTrip(c,tripKey(npc,to),true){return true}
    for _, qu := range q.cat.unlockers[tripKey(npc, to)] {
        if q.xbox.pins[xboxRun{c.serverID,qu.ID}]!=nil {continue}''')
    # Step-trigger actions must resolve against the member, not the group
    # leader, before reading the event and the reward.
    for step in ('step','to'):
        prev = f'''st := qu.Step({step})
\tif st == nil {{
\t\tlog.Printf("Quests: a trigger's quest{'step' if step=='step' else 'set'} names step %d of %q, which it has not", {step}, qu.Name)
\t\treturn 0
\t}}
\tn := 0'''
        edit('questhold',prev,'n := 0')
    edit('questhold','if why := q.heldStepLocked(m.sess', '''qu:=q.xboxRunQuest(cq)
        st:=qu.Step(step)
        if st==nil {continue}
        if why := q.heldStepLocked(m.sess''')
    edit('questhold', 'log.Printf("Quests: %s\'s %q set from step %d to %d (a trigger\'s questset)"', '''qu:=q.xboxRunQuest(cq)
        st:=qu.Step(to)
        if st==nil {continue}
        log.Printf("Quests: %s's %q set from step %d to %d (a trigger's questset)"''')

    # An archived loot rule is personal to pinned runs. The newest public
    # definition alone supplies open drops and pre-farming. Existing corpse
    # rolls already stored by the engine remain untouched.
    edit('questpreloot','for _, qu := range q.cat.all {','for _, qu := range q.xboxAll() {')
    edit('questpreloot','drops := q.openDropLocked(qu, st, pat, k.NPCName)', '''latest := q.cat.byID[qu.ID] == qu
        drops := latest && q.openDropLocked(qu, st, pat, k.NPCName)''')
    edit('questpreloot','case onLootStep(c, qu, st):','case q.xboxActive(c,qu.ID)==qu && onLootStep(c, qu, st):')
    edit('questpreloot','case !drops && qu.Enabled &&','case latest && q.xboxActive(c,qu.ID)==qu && !drops && qu.Enabled &&')
    edit('questmarks','for _, qu := range q.cat.all {','for _, qu := range q.xboxAll() {')
    for name, count in (('questmarks',5),('questprogress',1)):
        edit(name,'q.texts[qu.ID]','q.xboxText(qu)',count)
    # The Archivist now inspects all tiers to recognize a proposed plan.
    # Resolve both its slots and definitions through the same character.
    edit('questpathbook','q.isPathLocked(database.TransferClassSlugs[p.Class], key)',
         'q.isPathLocked(q.charLocked(p.CharServerID),database.TransferClassSlugs[p.Class], key)')
    edit('questpathbook','isPathLocked(class, key string)', 'isPathLocked(c *questChar,class, key string)')
    for name in ('questpathbook','questpathoptions'):
        edit(name,'for id, slot := range q.cat.pathRewardSlots {','for id, slot := range q.xboxSlots(c) {')
    for name,count in (('questpathbook',3),('questpathclaims',4),('questpathoptions',4),('rehabpaths',2)):
        edit(name,'q.cat.byID[id]','q.xboxFor(c.serverID,id)',count)
    for name,count in (('questpathbook',1),('questpathclaims',3),('questpathoptions',2),('rehabpaths',2)):
        edit(name,'q.cat.pathRewardSlots[id]','q.xboxSlotFor(c,id)',count)
    for name,count in (('questpathbook',1),('questpathclaims',2),('quests',1)):
        edit(name,'q.cat.pathRewardSlots[qu.ID]','q.xboxSlot(qu)',count)
    edit('questpathbook','for id, found := range q.cat.pathRewardSlots {','for id, found := range q.xboxSlots(c) {')
    edit('questpathbook','q.cat.pathRewardSlots[quest]','q.xboxSlotFor(q.charLocked(p.CharServerID),quest)')
    edit('questpathoptions','q.cat.pathRewardSlots[st.Quest]','q.xboxSlotFor(c,st.Quest)')
    edit('questresume','q.cat.pathRewardSlots[cq.QuestID]','q.xboxSlot(qu)')
    edit('rehabepic','q.cat.byID[id]','q.xboxFor(serverID,id)')
    edit('skypass','q.cat.byID[a.QuestID]','q.xboxRunQuest(a)')
    edit('skypass','q.cat.byID[s[0]]','q.xboxActive(c,s[0])',2)
    edit('raidportal','q.cat.byID[questID]','q.xboxActive(q.charLocked(p.CharServerID),questID)')
    edit('questpathoptions','q.cat.byID[questID]', 'q.xboxFor(serverID,questID)')
    edit('questpointers','lastStep(q.cat.byID[id])','lastStep(q.xboxFor(c.serverID,id))')
    edit('quests','choice := q.cat.byID[id]','choice := q.xboxFor(c.serverID,id)')
    edit('quests','other := q.cat.byID[qid]','other := q.xboxFor(c.serverID,qid)')
    edit('quests','qu := q.cat.byID[given]','qu := q.xboxFor(c.serverID,given)')

    # Match the revision used when the character opened the exchange.
    # Keep the pointer check and the book and inventory transaction guards.
    edit('rehab','qu := qe.cat.byID[before.QuestID]','qu := qe.xboxFor(p.CharServerID,before.QuestID)')
    # Two weapon variants of one spell count as one known reward. Keep
    # the existing review requirement for distinct unexplained spell sets.
    edit('rehab','"slices"', '"slices"\n    "maps"')
    edit('rehab','unexplained := 0','''unexplained := 0
    type xboxGrant struct{ ids map[int]bool; keys map[string]bool }
    var seenGrants []xboxGrant''')
    edit('rehab','if all && !explained {','''if all && !explained {
            if slices.ContainsFunc(seenGrants,func(v xboxGrant)bool{
                return maps.Equal(v.ids,ids)&&maps.Equal(v.keys,keys)
            }) {continue}
            seenGrants=append(seenGrants,xboxGrant{ids,keys})''')

    # A tagged level 49 path spell can also have a merchant scroll.
    # Apply the same exclusivity to the Archivist's grant and swap menus.
    edit('archivistpaths','if !ok || s.Level > archivistPathCap || seen[id] || arch.soldTo(class, s.Name) {',
         '''_, tagged := r.optionLines[id]
        if !ok || s.Level > archivistPathCap || seen[id] || (!tagged && arch.soldTo(class,s.Name)) {''')
    edit('archivistside','own := masteryOwn(qe, arch, class, race)',
         '''own := masteryOwn(qe, arch, class, race)
    tagged := map[int]bool{}
    if level >= archivistPathCap {
        for _, r := range qe.pathRewards(class) {
            for id := range r.optionLines {tagged[id]=true}
        }
    }''')
    edit('archivistside','if !own[s.SpellID] {','if !own[s.SpellID] && !tagged[s.SpellID] {')
    edit('equip','if c, ok := consumableOf(&row.Pattern); ok {',
         '''if row.EquipLoc<0 && xboxReachHint(sess,player.CharServerID,row.Pattern.PatternID,row.Pattern.ItemName) {
            return nil
        }
        if c, ok := consumableOf(&row.Pattern); ok {''')
    edit('consume','case mealDesc.MatchString(p.ItemDesc):',
         'case mealDesc.MatchString(p.ItemDesc) || xboxFood(p):')
    edit('consume','case drinkDesc.MatchString(p.ItemDesc):',
         'case drinkDesc.MatchString(p.ItemDesc) || (p.PatternID==1013 && p.ItemName=="weak herbs"):')
    edit('potion','pe.SetBody(r.Body)', 'xboxPotionRules(&pe,r)\n\tpe.SetBody(r.Body)')
    edit('potion','switch {\n\tcase neverSpent(&row.Pattern) || pe.Def.Unlimited:',
         '''// Old unactivated gems have no saved charge count. Last uses remove the
    // row, so a valid depleted item cannot be refilled this way.
    if row.Charges==0 && xboxChargedGem(row.Pattern.PatternID) {
        row.Charges=h.inventoryStore.ItemCharges(row.Pattern.PatternID)
    }
    switch {
    case neverSpent(&row.Pattern) || pe.Def.Unlimited:''')
    edit('scribe','func spellKey(name string) string {', '''func spellKey(name string) string {
    if strings.EqualFold(strings.TrimSpace(name), "Circle of Dead Hills") { return "dead hills port" }''')
    edit('scribe','scrollSpellFor(names, p.ItemName, p.LevelReq, has)',
         'xboxScribeSpell(names,p,player.Class,has)')
    edit('scribe','return int32(p.ItemIcon) == scrollIcon && p.EquipSlot == -1',
         '''return int32(p.ItemIcon) == scrollIcon && p.EquipSlot == -1 &&
            !(p.PatternID==968055 && p.ItemName=="Guise of the Believer") && !xboxPattern(p)''')
    edit('equip','if isScroll(&row.Pattern) {','''if xboxPattern(&row.Pattern) {
            SendClientMessage(sess,"This pattern is a crafting ingredient. Keep it for the recipe.")
            return nil
        }
        if isScroll(&row.Pattern) {''')
    edit('buyback','if price, ok := prices[wares[i].Pattern.PatternID]; ok {',
         '''p := &wares[i].Pattern
        p.LevelReq = xboxScrollLevel(p,player.Class)
        if price, ok := prices[wares[i].Pattern.PatternID]; ok {''')
    # Empty merchants may still buy gear and return buybacks. Retain the
    # normal window, quest priority and any greeting authored for the NPC.
    edit('merchant','h.sendMerchantList(sess, id, greeting, l, nil)', '''if greeting == merchantGreeting && len(l.wares)==0 && len(l.lines)==0 {
        greeting = "I have nothing for sale, but I can buy from you."
    }
    h.sendMerchantList(sess, id, greeting, l, nil)''')
    # A cape-aware community client has a variable-size shop. Keep disc
    # sessions at 40 and don't expand their inventory or buy-back limits.
    edit('buyback','room := merchantListCap - len(l.wares)', 'room := max(0,merchantListCap - len(l.wares))')
    edit('buyback','if len(wares) > merchantListCap {\n\t\twares = wares[:merchantListCap]',
         '''limit := merchantListCap
    if capes && heirloomShop(npc) { limit = 64 }
    if len(wares) > limit {
        wares = wares[:limit]''')
    edit('merchant','price := merchantPrice(p.ItemCost)', '''if why := xboxScrollPurchase(player, p); why != "" {
        SendClientMessage(sess, why)
        return false
    }
    price := merchantPrice(p.ItemCost)''')
    edit('quests','choiceBulk      // "Hand in all"', 'choiceXboxContinue\n\tchoiceBulk      // "Hand in all"')
    edit('quests','case choiceStep, choicePick:', 'case choiceStep, choicePick, choiceXboxContinue:')
    edit('quests','if ch.kind == choicePick {', 'if ch.kind == choicePick || ch.kind == choiceXboxContinue {')
    edit('quests','q.atNPCLocked(sess, p, c, qu, cq, st, true, pick)',
         'q.xboxAtNPC(sess, p, c, qu, cq, st, true, pick, ch.kind == choiceXboxContinue)')
    sig = 'func (q *QuestEngine) atNPCLocked(sess *session.Session, p *entity.Player, c *questChar, qu *database.Quest, cq *database.CharQuest, st *database.QuestStep, answered bool, pick int) {'
    edit('quests',sig,sig+'''
        q.xboxAtNPC(sess, p, c, qu, cq, st, answered, pick, false)
    }
    '''+sig.replace('atNPCLocked','xboxAtNPC').replace('pick int)', 'pick int, confirmed bool)'))
    before = 'q.optionFactionsLocked(sess, p, opt) // the standings an option changes (questtrials.go)\n\t}'
    edit('quests',before,''' }
    var candidate *database.ClassReward
    if opt!=nil { candidate=&opt.Reward }
    if !q.xboxRewardReady(p, qu, st, candidate) {
        q.tellLocked(c, sess, st.Target, xboxRewardMissing)
        return
    }
    if why:=q.xboxLoreRefusal(sess,p,qu,st,candidate);why!="" {
        q.tellLocked(c,sess,st.Target,why)
        return
    }
    if !confirmed && p!=nil && qu.ID==101277 && st.Step==3 && st.Kind==database.StepGive && len(st.ByClass[p.Class].Items)==0 && len(st.RewardItems)==0 {
        choices:=[]questChoice{
            {kind:choiceNothing, label:"Keep my items."},
            {kind:choiceXboxContinue,quest:qu.ID,step:st.Step,option:pick,label:"Finish without equipment."},
        }
        q.askLocked(sess,c,st.Target,"There is no equipment reward for your class here. Do you still want to hand in the pieces?",questAskChoice,choices)
        return
    }
    if !confirmed && xboxConfirmCustom(p, st) {
        choices:=[]questChoice{
            {kind:choiceNothing, label:"Keep my items."},
            {kind:choiceXboxContinue,quest:qu.ID,step:st.Step,option:pick,label:"Continue without a class spell."},
        }
        q.askLocked(sess,c,st.Target,"Totemcallers learn their spells by level. This hand-in will not teach a class spell. Continue?",questAskChoice,choices)
        return
    }
    if opt!=nil {
        '''+before)
    guard = 'if short := q.packShortLocked(sess, q.handInTakes(p, st), stepGains(p, qu, st, nil)); short != "" {'
    edit('questhold',guard,'''if !q.xboxRewardReady(p,qu,st,nil) {
        q.tellLocked(c,sess,st.Target,xboxRewardMissing)
        return xboxRewardMissing
    }
    if why:=q.xboxLoreRefusal(sess,p,qu,st,nil);why!="" {
        q.tellLocked(c,sess,st.Target,why)
        return why
    }
    '''+guard)
    guard = 'short := q.packShortLocked(sess, nil, stepGains(p, qu, st, nil))'
    edit('questroom', guard, '''if !q.xboxRewardReady(p, qu, st, nil) {
        q.reachBusyLocked(sess, c, qu, xboxRewardMissing, time.Now())
        return true
    }
    ''' + guard)

    for name, body in bodies.items():
        target = destination / (name + '.go')
        if not target.is_file() or target.read_text(encoding='utf-8') != body:
            target.write_text(body, encoding='utf-8', newline='\n')
        replacements[str(handlers / target.name)] = str(target)
    for source in DIR.glob('*.go'):
        replacements[str(handlers / source.name)] = str(source)

