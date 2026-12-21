async page => {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  const check = (ok, why) => { if (!ok) throw new Error(why); };
  const ready = () => page.locator('body[data-ready=yes]').waitFor({timeout:5000});
  const read = selector => page.locator(selector).textContent();
  const value = () => page.locator('#index').inputValue();
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  await page.setViewportSize({width:1280,height:900});
  await page.reload();
  await ready();
  check(await fits(), 'desktop overflow');
  check(await read('#fans') === '196' && await read('#tris') === '636', 'room detail totals');
  await page.screenshot({path:'output/playwright/frontiers-render.png', fullPage:true});
  const counts = [];
  for (let i=0;i<11;i++) {
    await page.selectOption('#frame', String(i));
    await ready();
    const n = Number(await read('#packets'));
    check(n === (i===0 ? 443 : i===1 ? 493 : 90), 'packet count '+i);
    check((await read('#registers')).includes('TEX0'), 'material registers '+i);
    check(await page.locator('#vertices tr').count() >= 3, 'vertices '+i);
    counts.push(n);
    await page.locator('#index').fill('1');
    await page.click('#prev');
    check(Number(await value()) === n, 'previous wrap');
    await page.click('#next');
    check(await value() === '1', 'next wrap');
  }
  await page.selectOption('#frame','1');
  await ready();
  await page.check('#mesh');
  await page.uncheck('#focus');
  const box = await page.locator('#screen').boundingBox();
  for (const [x,y] of [[.5,.5],[.4,.65],[.62,.45],[.23,.42],[.5,.8]]) {
    await page.mouse.click(box.x+x*box.width,box.y+y*box.height);
    if (await page.isChecked('#focus')) break;
  }
  check(await page.isChecked('#focus'), 'triangle pick');
  await page.setViewportSize({width:390,height:840});
  check(await fits(), 'mobile overflow');
  await page.screenshot({path:'output/playwright/frontiers-render-mobile.png',fullPage:true});
  check(errors.length===0,errors.join(', '));
  return {counts,picked:await read('#which'),errors};
}
