async page => {
  const errors=[];
  page.on("pageerror", e=>errors.push(e.message));
  const assert=(ok,why)=>{if(!ok) throw new Error(why)};
  const read=sel=>page.locator(sel).textContent();
  const fits=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth);
  const set=k=>page.selectOption('#fixture',String(k));
  await page.setViewportSize({width:1280,height:880});
  await page.reload();
  await page.locator('body[data-ready=yes]').waitFor({timeout:3000});
  assert((await read('#counts')).startsWith('7 visits · 3 accepted'),'visible doorway');
  await page.screenshot({path:'output/playwright/scene.png',fullPage:true});
  await page.locator('#calls tr').nth(1).click();
  assert(await page.locator('#actor').inputValue()==='2','select by call');
  await set(11);
  assert((await read('#counts')).startsWith('7 visits · 2 accepted'),'hidden draw');
  assert((await read('#state')).includes('0x01'),'visibility bit');
  await page.click('#query');
  assert((await read('#counts')).startsWith('7 visits · 3 accepted'),'query hidden');
  await set(12);
  assert((await read('#calls')).includes('too_far'),'lower passage range');
  await page.click('#render');
  await page.setViewportSize({width:390,height:844});
  for (const k of [10,11,12,0]){
    await set(k);
    assert(await fits(),'mobile overflow '+k);
  }
  const states=new Set();
  for(let i=0;i<10;i++){
    await page.locator('#time').fill(String(i));
    states.add(await read('#state'));
    assert((await read('#ms'))===String(i*25)+' ms','time');
    assert((await read('#calls')).includes('accepted'),'motion visible');
  }
  assert(states.size===9,'final repeated pose');
  await page.screenshot({path:'output/playwright/scene-mobile.png',fullPage:true});
  assert(!errors.length,errors.join(', '));
  return {fixtures:4,samples:10,distinct:states.size,errors};
}
