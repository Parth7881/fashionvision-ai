// Local browser test only. The file URL is the only navigation allowed.
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright-core');
const target = pathToFileURL(path.join(__dirname, 'target.html')).href;
const shots = process.env.GRID_TEST_OUTPUT;

async function check(browser, width, height, deviceScaleFactor) {
  const context = await browser.newContext({viewport:{width,height}, deviceScaleFactor, offline:true});
  try {
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.setDefaultTimeout(4500);
    const canvas = page.locator('canvas');
    const pixels = () => canvas.evaluate(c => c.toDataURL());
    const capture = async name => {
      if(shots) await page.screenshot({path:path.join(shots, width+'-'+name+'.png')});
    };
    await page.goto(target+'#scale');
    const reference = await pixels();
    await page.goto(target+'#guide');
    await page.locator('#begin').click();
    await page.locator('[data-mode="dots"][aria-pressed="true"]').waitFor();
    const box = await canvas.boundingBox();
    const side = Math.floor(height*deviceScaleFactor/11);
    const run = page.locator('#run');
    const first = await run.textContent();
    assert.match(first, new RegExp('^'+side+'-[0-9A-F]{6}$'));
    assert.ok(Math.abs(box.width*deviceScaleFactor - side*11)<0.1);
    const panel = await page.locator('#controls').boundingBox();
    assert.ok(panel.x+panel.width <= box.x+0.1);
    const marked = await pixels();
    assert.ok(marked!==reference);
    await capture('dots');
    await page.keyboard.press('w');
    assert.equal(await run.textContent(),first);
    const row = await pixels();
    assert.ok(row!==reference && row!==marked);
    assert.deepEqual(await canvas.boundingBox(),box);
    await capture('width');
    await page.keyboard.press('h');
    assert.equal(await page.locator('[data-mode="height"][aria-pressed="true"]').count(),1);
    assert.equal(await run.textContent(),first);
    assert.deepEqual(await canvas.boundingBox(),box);
    const column=await pixels();
    assert.ok(column!==row && column!==marked && column!==reference);
    assert.deepEqual(await canvas.evaluate(c=>{
      const copy=document.createElement('canvas');
      copy.width=copy.height=c.width;
      const ctx=copy.getContext('2d'), pitch=c.width/11;
      ctx.drawImage(c,0,0);
      return [1,10].map(y=>Array.from(ctx.getImageData(5.5*pitch,y*pitch,1,1).data).slice(0,3));
    }),[[0,102,93],[167,56,6]]);
    await capture('height');
    await page.locator('[data-mode="camera"]').click();
    assert.ok(await run.isHidden());
    assert.ok(await pixels()===reference, 'The camera pattern changed');
    assert.deepEqual(await canvas.boundingBox(),box);
    await capture('camera');
    await page.mouse.click(width/2,height/2);
    assert.ok(await pixels()===marked);
    await page.keyboard.press('c');
    assert.ok(await pixels()===reference);
    await page.keyboard.press('d');
    assert.equal(await run.textContent(),first);
    assert.ok(await pixels()===marked);
    await page.setViewportSize({width,height:height-48});
    await page.locator('#intro').waitFor();
    assert.ok(await canvas.isHidden());
    assert.match(await page.locator('#alert').textContent(),/badla/);
    assert.equal(await run.textContent(),'');
    await page.locator('#begin').click();
    await canvas.waitFor();
    assert.notEqual(await run.textContent(),first);
    // Simulate pinch zoom without a layout resize.
    await page.evaluate(()=>{
      Object.defineProperty(visualViewport,'scale',{value:1.2,configurable:true});
      visualViewport.dispatchEvent(new Event('resize'));
    });
    assert.ok(await canvas.isHidden());
    assert.equal(await run.textContent(),'');
    assert.ok(await page.locator('#begin').isDisabled());
    await page.evaluate(()=>{
      delete visualViewport.scale;
      visualViewport.dispatchEvent(new Event('resize'));
    });
    await page.locator('#begin').click();
    await canvas.waitFor();
    await page.evaluate(() => document.exitFullscreen());
    await page.locator('#intro').waitFor();
    assert.ok(await canvas.isHidden());
    assert.equal(await run.textContent(),'');
    await page.goto(target);
    await canvas.waitFor();
    assert.ok(await page.locator('#controls').isHidden());
    const plain=await pixels();
    await page.goto(target+'#vertical');
    await page.locator('#full').click();
    await page.locator('#full').waitFor({state:'hidden'});
    assert.deepEqual(await canvas.evaluate(c=>{
      const ctx=c.getContext('2d'), p=c.width/11;
      return [[4.5,1.5],[4.5,9.5],[2.5,1.6],[8.5,9.4]].map(
        ([x,y])=>ctx.getImageData(x*p,y*p,1,1).data[0]);
    }),[0,0,255,255]);
    await capture('vertical');
    await page.evaluate(() => document.exitFullscreen());
    await page.goto(target);
    assert.equal(await pixels(),plain);
    await page.goto(target+'#guide');
    await page.evaluate(() => {
      document.documentElement.requestFullscreen = async () => {throw Error('denied')};
    });
    await page.locator('#begin').click();
    assert.ok(await canvas.isHidden());
    assert.match(await page.locator('#alert').textContent(),/permission/);
    assert.deepEqual(errors,[]);
    console.log('PASS',width,height,deviceScaleFactor);
  } finally {
    await context.close();
  }
}

(async () => {
  const browser=await chromium.launch({channel:'chrome',headless:true,chromiumSandbox:true});
  try {
    for(const size of [[1366,768,1],[1920,1080,1],[1280,720,1.5],[1024,576,1.25]]) {
      await check(browser,...size);
    }
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1});
