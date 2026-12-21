async (page) => {
  await page.setViewportSize({width:1280,height:1000});
  await page.locator('#mode').selectOption('skin');
  await page.locator('#frame').fill('0');
  await page.screenshot({path:'output/playwright/eqoa-skinned-frame0.png',fullPage:true});
  await page.locator('#frame').fill('6');
  await page.screenshot({path:'output/playwright/eqoa-skinned-frame6.png',fullPage:true});
  return {ready:await page.locator('body').getAttribute('data-ready'),frame:await page.locator('#frame').inputValue()};
}
