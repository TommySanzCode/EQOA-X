async (page) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.setViewportSize({width:1280,height:760});
  await page.reload();
  await page.locator('body[data-ready=yes] canvas[data-triangles="212"]').waitFor();
  const button = name => page.getByRole('button',{name,exact:true});
  const assert = (ok,message) => { if(!ok) throw new Error(message) };
  const time = async ms => {
    await page.locator('#seek').fill(String(ms));
    assert(await page.locator('#stamp').textContent()===(ms/1000).toFixed(3)+' s','scene time');
  };
  const hashes = new Set();
  for (const ms of [0,125,1625,1875,3125,4100,4500,4950,5350]) {
    await time(ms);
    hashes.add((await page.locator('canvas').screenshot()).toString('base64'));
    if(ms===1625) assert((await page.locator('#channels').textContent()).includes('50%'),'half blend');
    if(ms===1875){
      assert((await page.locator('#event').textContent()).includes('play'),'sound event');
      await page.screenshot({path:'output/playwright/frontiers-playback.png',fullPage:true});
    }
  }
  assert(hashes.size>=8,'insufficient motion');
  await button('Reverse').click();
  assert((await page.locator('#channels').textContent()).includes('-0.80'),'reverse speed');
  await button('+25 ms').click();
  assert(await page.locator('#seek').inputValue()==='4925','step');
  await page.getByLabel('Armor',{exact:true}).uncheck();
  assert(await page.locator('canvas').getAttribute('data-triangles')==='0','armor off');
  await page.getByLabel('Armor',{exact:true}).check();
  await page.getByLabel('Bones').uncheck();
  await button('Attack 35').click();
  await page.getByLabel('Sound',{exact:true}).check();
  await button('Play').click();
  await page.locator('#event').filter({hasText:'1875 ms'}).waitFor({timeout:6000});
  await button('Pause').click();
  assert(await page.getByLabel('Sound',{exact:true}).isChecked(),'audio disabled');
  await page.getByLabel('Bones').check();
  await page.setViewportSize({width:390,height:845});
  await time(3125);
  await page.screenshot({path:'output/playwright/frontiers-playback-mobile.png',fullPage:true});
  assert(await page.locator('body').evaluate(e=>e.scrollWidth<=window.innerWidth),'mobile overflow');
  assert(!errors.length,errors.join(', '));
  return {distinctViews:hashes.size,step:true,reverse:true,playPause:true,errors};
}
