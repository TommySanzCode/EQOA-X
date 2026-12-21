async (page) => {
  await page.setViewportSize({width:1280,height:1000});
  await page.locator('#mode').selectOption('skin');
  await page.locator('#reset').click();
  await page.locator('#frame').fill('0');
  await page.waitForFunction(()=>document.body.dataset.texturedTriangles==='212');
  await page.screenshot({path:'output/playwright/eqoa-textured-skin-frame0.png',fullPage:true});
  await page.locator('#frame').fill('9');
  await page.screenshot({path:'output/playwright/eqoa-textured-skin-frame9.png',fullPage:true});
  return {ready:await page.locator('body').getAttribute('data-ready'),texturedTriangles:await page.locator('body').getAttribute('data-textured-triangles')};
}
