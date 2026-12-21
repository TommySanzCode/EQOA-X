async (page) => {
  await page.setViewportSize({width:1280,height:1000});
  await page.locator('#mode').selectOption('world');
  await page.locator('#reset').click();
  await page.waitForFunction(()=>document.body.dataset.texturedTriangles==='1096');
  await page.screenshot({path:'output/playwright/eqoa-world-room206.png',fullPage:true});
  await page.locator('#wire').check();
  await page.screenshot({path:'output/playwright/eqoa-world-room206-wire.png',fullPage:true});
  await page.locator('#wire').uncheck();
  return {ready:await page.locator('body').getAttribute('data-ready'),texturedTriangles:await page.locator('body').getAttribute('data-textured-triangles')};
}
