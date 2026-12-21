// Passed as a Playwright CLI run-code function, not a Playwright test suite.
async (page) => {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const view = page.locator('#mode'), asset = page.locator('#asset');
  const clip = page.locator('#clip'), frame = page.locator('#frame');
  const samples = [];
  await view.selectOption('mesh');
  const meshCount = await asset.locator('option').count();
  for (let i = 0; i < meshCount; i++) {
    await asset.selectOption(String(i));
    await page.waitForFunction(() => [...document.querySelectorAll('#textures img')].every(i => i.complete && i.naturalWidth > 0));
    samples.push(await page.evaluate(() => ({
      selection: document.querySelector('#stats').textContent,
      ready: document.body.dataset.ready,
      loadedTexturePreviews: document.querySelectorAll('#textures img').length,
      canvas: document.querySelector('#scene').toDataURL().length
    })));
  }
  await page.locator('#wire').check();
  await page.locator('#wire').uncheck();
  await view.selectOption('skeleton');
  let clipChecks = 0;
  for (let i = 0; i < 5; i++) {
    await asset.selectOption(String(i));
    const count = await clip.locator('option').count();
    for (let j = 0; j < count - 1; j++) {
      await clip.selectOption(String(j));
      await frame.fill(await frame.getAttribute('max'));
      if (await page.locator('body').getAttribute('data-ready') !== 'true')
        throw new Error('Render failed');
      clipChecks++;
    }
  }
  await asset.selectOption('0');
  await clip.selectOption('0');
  await frame.fill('0');
  await page.locator('#play').click();
  await page.waitForFunction(() => Number(document.querySelector('#frame').value) > 0);
  await page.locator('#play').click();
  await frame.fill('0');
  await view.selectOption('skin');
  await page.waitForFunction(()=>document.body.dataset.texturedTriangles==='212');
  const skinClip=await clip.inputValue(), skinImages=[];
  for(let i=0;i<12;i++) {
    await frame.fill(String(i));
    if(await page.locator('body').getAttribute('data-ready')!=='true') throw new Error('Skin render failed');
    if(await page.locator('body').getAttribute('data-textured-triangles')!=='212') throw new Error('Texture triangle missing');
    skinImages.push(await page.locator('#scene').evaluate(c=>c.toDataURL()));
  }
  if(new Set(skinImages).size<2) throw new Error('Skin frames do not change rendered pixels');
  await clip.selectOption('-1');
  if(!(await frame.isDisabled())) throw new Error('Bind mode left frame enabled');
  await clip.selectOption(skinClip);
  await frame.fill('0');
  await page.locator('#wire').check();
  await page.locator('#wire').uncheck();
  await page.locator('#play').click();
  await page.waitForFunction(()=>Number(document.querySelector('#frame').value)>0);
  await page.locator('#play').click();
  await frame.fill('0');
  const texturedCanvas=await page.locator('#scene').evaluate(c=>c.toDataURL());
  await page.locator('#textured').uncheck();
  const solidCanvas=await page.locator('#scene').evaluate(c=>c.toDataURL());
  if(texturedCanvas===solidCanvas)throw new Error('Texture toggle did not change pixels');
  if(await page.locator('body').getAttribute('data-textured-triangles')!=='0')throw new Error('Texture disable failed');
  await page.locator('#textured').check();
  await view.selectOption('world');
  await page.waitForFunction(()=>Number(document.body.dataset.texturedTriangles)>100);
  if(!(await frame.isDisabled())||!(await clip.isDisabled())||!(await page.locator('#play').isDisabled()))
    throw new Error('Static world left animation controls enabled');
  const worldView=await page.evaluate(()=>({stats:document.querySelector('#stats').textContent,
    texturedTriangles:Number(document.body.dataset.texturedTriangles),ready:document.body.dataset.ready,
    previews:document.querySelectorAll('#textures img').length}));
  const worldTextured=await page.locator('#scene').evaluate(c=>c.toDataURL());
  await page.locator('#textured').uncheck();
  if(worldTextured===await page.locator('#scene').evaluate(c=>c.toDataURL()))throw new Error('World texture toggle has no effect');
  await page.locator('#textured').check();
  await page.locator('#wire').check();
  if(worldTextured===await page.locator('#scene').evaluate(c=>c.toDataURL()))throw new Error('World wireframe has no effect');
  await page.locator('#wire').uncheck();
  await page.locator('#reset').click();
  const images = await page.locator('img').evaluateAll(imgs => imgs.map(i => ({
    alt: i.alt, loaded: i.complete && i.naturalWidth > 0
  })));
  if (errors.length || samples.some(s => s.ready !== 'true' || s.canvas < 1000)
      || images.some(i => !i.loaded)) throw new Error(JSON.stringify({errors,samples,images}));
  const viewport = page.viewportSize();
  await page.setViewportSize({width: 540, height: 900});
  const mobile = await page.evaluate(() => ({width: innerWidth, contentWidth: document.documentElement.scrollWidth,
    ready: document.body.dataset.ready}));
  if (mobile.contentWidth > mobile.width || mobile.ready !== 'true') throw new Error(JSON.stringify(mobile));
  if (viewport) await page.setViewportSize(viewport);
  await page.evaluate(() => window.scrollTo(0,0));
  return {geometryViews: samples,storedClipChecks: clipChecks,playPause: 'passed',
    skinFrames:skinImages.length,distinctSkinFrames:new Set(skinImages).size,skinBindWirePlay:'passed',
    texturedTrianglesPerFrame:212,textureToggle:'passed',
    worldView,worldTextureWireReset:'passed',images,narrowViewport: mobile,uncaughtErrors: errors};
}
