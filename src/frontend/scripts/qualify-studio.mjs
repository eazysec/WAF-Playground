
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright'

const frontend = fileURLToPath(new URL('../', import.meta.url))
const output = resolve(process.env.STUDIO_EVIDENCE ?? '../../docs/preuves/reprise-lot-01-d5-20261212')
const browserPath = process.env.STUDIO_CHROME
const axePath = process.env.STUDIO_AXE
const baselinePath = process.env.STUDIO_BASELINE_DIST
const origin = 'http://127.0.0.1:41739'
const baselineOrigin = 'http://127.0.0.1:41741'
const preview = origin + '/investigation/studio'
const sizes = [[1280,720], [1366,768], [1920,1080], [2560,1440]]
const states = ['blocked', 'detected', 'allowed', 'unknown']
const relevant = {blocked:'decide', detected:'forward', allowed:'received', unknown:'received'}
const routes = ['/', '/engines','/scenarios','/campaigns','/monitor','/events','/investigation','/benchmark','/rule-lab','/learning','/reports','/adapters','/settings','/investigation/studio']
const result = {checks:[], errors:[], warnings:[], outbound:[], responses:[], sizes:{}, accessibility:[], performance:{}, screenshots:[]}
const started = []

async function serve(url, outDir) {
  const port = new URL(url).port
  const args = ['node_modules/vite/bin/vite.js', 'preview', '--host', '127.0.0.1', '--port', port, '--strictPort', '--bypass-lock']
  if (outDir) args.push('--outDir', outDir)
  const child = spawn(process.execPath, args, {cwd:frontend, stdio:['ignore','inherit','inherit']})
  started.push(child)
  for (let attempt = 0; attempt < 50; attempt++) {
    if (child.exitCode != null) throw new Error('Vite preview exited at ' + url)
    try { if ((await fetch(url)).ok) return } catch { /* wait for loopback */ }
    await new Promise(resolve => setTimeout(resolve, 100))
  }
  throw new Error('Vite preview did not start at ' + url)
}
const pass = label => result.checks.push(label)
const studioReady = async page => {
  await page.goto(preview)
  await page.locator('.d5-studio').waitFor()
}
async function screenshot(page, name, fullPage = false) {
  await page.screenshot({path:resolve(output, 'captures', name+'.jpg'), type:'jpeg', quality:92, fullPage})
  result.screenshots.push(name+'.jpg')
}
async function browserPage(browser, label, viewport, motion = 'no-preference') {
  const context = await browser.newContext({viewport, locale:'fr-FR', reducedMotion:motion, serviceWorkers:'block'})
  const requests = []
  await context.route('**/*', route => {
    const url = new URL(route.request().url())
    if (url.origin === origin || url.origin === baselineOrigin) return route.continue()
    result.outbound.push({label, url:url.href})
    return route.abort('blockedbyclient')
  })
  const page = await context.newPage()
  page.on('pageerror', error => result.errors.push({label, error:String(error)}))
  page.on('console', message => {
    if (message.type() === 'error') result.errors.push({label, error:message.text()})
    if (message.type() === 'warning') result.warnings.push({label, warning:message.text()})
  })
  page.on('requestfailed', request => result.errors.push({label, url:request.url(), error:request.failure()?.errorText}))
  page.on('request', request => requests.push(request.url()))
  page.on('websocket', socket => result.outbound.push({label, socket:socket.url()}))
  page.setDefaultTimeout(5000)
  return {page, context, requests}
}
async function choose(page, state) {
  await page.locator('.d5-scenarios [data-scenario=' + state + ']').click()
  assert.equal(await page.locator('.d5-studio').getAttribute('data-verdict'), state)
}
async function geometry(page) {
  return page.evaluate(() => {
    const box = el => {
      const r = el.getBoundingClientRect()
      return { x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height }
    }
    const parts = Object.fromEntries(['.d5-topology','.d5-timeline','.d5-inspector','.d5-replay','.d5-http-card.request','.d5-http-card.response','.d5-equipment.runner','.d5-equipment.waf','.d5-equipment.target']
      .map(s => [s, document.querySelector(s)]).filter(([,el]) => el)
      .map(([s,el]) => [s,box(el)]))
    const clipped = [...document.querySelectorAll('.d5-event-label strong,.d5-http-card code')].filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 2).map(el => el.textContent)
    return {width:window.innerWidth, height:window.innerHeight, scroll:document.documentElement.scrollWidth,
      heightScroll:document.documentElement.scrollHeight, parts, clipped,
      objectObject:document.body.innerText.includes('[object Object]')}
  })
}
async function runAxe(page, label) {
  if (!axePath) return
  await page.addScriptTag({path:resolve(axePath)})
  const observed = await page.evaluate(async () => {
    const scan = await window.axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})
    return {violations: scan.violations.map(entry => ({id:entry.id,impact:entry.impact,nodes:entry.nodes.map(node => ({target:node.target,summary:node.failureSummary}))})),
      manual:scan.incomplete.map(item => ({id:item.id,count:item.nodes.length}))}
  })
  result.accessibility.push({label,...observed})
}
async function CDPBenchmark(browser, mode, url) {
  const { page, context } = await browserPage(browser,'perf-' + mode,{width:1920,height:1080})
  const client = await context.newCDPSession(page)
  const browserClient = await browser.newBrowserCDPSession()
  await client.send('Performance.enable')
  const metrics = async () => Object.fromEntries((await client.send('Performance.getMetrics')).metrics.map(({name,value}) => [name,value]))
  const rendererCpu = async () => (await browserClient.send('SystemInfo.getProcessInfo')).processInfo
    .filter(process => process.type === 'renderer').reduce((total,process) => total + process.cpuTime, 0)
  const read = async () => ({heap:(await client.send('Runtime.getHeapUsage')).usedSize,metrics:await metrics(),cpu:await rendererCpu()})
  const readyStart=performance.now()
  await page.goto(url)
  const stateButton = mode === 'baseline' ? page.getByRole('button',{name:'Détecté',exact:true}) : page.locator('.d5-scenarios [data-scenario=detected]')
  await stateButton.waitFor()
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  const readyMs = performance.now() - readyStart
  await page.waitForTimeout(1000)
  const resultRows = []
  for (let n=0;n<3;n++) {
    await page.waitForTimeout(350)
    const start = await read()
    const started = performance.now()
    const frameLog = page.evaluate(() => new Promise(resolve => {
      const frames=[]; let first
      function frame(time) {
        first ??= time
        frames.push(time)
        if (time-first<2100) requestAnimationFrame(frame)
        else resolve(frames.slice(1).map((current,i) => current-frames[i]))
      }
      requestAnimationFrame(frame)
    }))
    const action = mode === 'replay' ? page.getByRole('button',{name:'Lecture',exact:true}) : stateButton
    if (mode === 'replay') {
      await page.getByRole('combobox',{name:'Vitesse'}).selectOption('4')
      await page.getByRole('button',{name:'Redémarrer',exact:true}).click()
    }
    const clickStart = performance.now()
    await action.click()
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(resolve)))
    const actionMs = performance.now() - clickStart
    if (mode !== 'replay') {
      await page.getByRole('button',{name:'Bloqué',exact:true}).click()
    }
    const frames = (await frameLog).sort((a,b) => a-b)
    const end = await read()
    const elapsedMs = performance.now() - started
    const toMs = (name) => (end.metrics[name]-start.metrics[name])*1000
    resultRows.push({elapsedMs, actionMs, rendererCpuMs:(end.cpu-start.cpu)*1000, taskMs:toMs('TaskDuration'),
      layoutMs:toMs('LayoutDuration'), recalculationMs:toMs('RecalcStyleDuration'), scriptMs:toMs('ScriptDuration'),
      heapMiB:end.heap/1048576, p95FrameMs:frames[Math.floor(.95*frames.length)], frames:frames.length,
      intervalsOver34Ms:frames.filter(value => value>34).length})
  }
  result.performance[mode]={readyMs, runs:resultRows}
  await context.close()
  await browserClient.detach()
}

let browser
try {
  await mkdir(resolve(output,'captures'),{recursive:true})
  await serve(origin)
  if (baselinePath) await serve(baselineOrigin, resolve(baselinePath))
  browser = await chromium.launch(browserPath ? {executablePath:browserPath} : {})
  result.browser = browser.version()
  for (const [width,height] of sizes) {
    const key=width+'x'+height
    const {page,context,requests} = await browserPage(browser,key,{width,height})
    await studioReady(page)
    const loadedRequests = requests.length
    const statesAtSize = {}
    for (const state of states) {
      await choose(page,state)
      const before = await geometry(page)
      assert.equal(before.scroll,width,key + ' horizontal overflow in ' + state)
      assert.equal(before.objectObject,false)
      assert.deepEqual(before.clipped,[],key + ' clipped label in ' + state)
      assert.ok(before.parts['.d5-topology'].width > width*.7)
      const map = before.parts['.d5-topology']
      for (const [name,box] of Object.entries(before.parts)) {
        if (!name.includes('http-card') && !name.includes('equipment')) continue
        assert.ok(box.x >= map.x && box.right <= map.right && box.y >= map.y && box.bottom <= map.bottom, name + ' clipped at ' + key)
      }
      await screenshot(page,key+'-'+state)
      const events=page.locator('.d5-event-board button')
      const markers=page.locator('.d5-replay-markers button')
      const count=await events.count()
      assert.equal(await markers.count(),count)
      for (let i=0;i<count;i++) {
        const id=await events.nth(i).getAttribute('data-event')
        await markers.nth(i).click()
        assert.equal(await events.nth(i).getAttribute('aria-current'),'step')
        assert.equal(await markers.nth(i).getAttribute('aria-current'),'step')
        assert.equal(await page.locator('.d5-topology .d5-equipment[aria-pressed=true]').count(),1)
        if (state==='blocked') assert.notEqual(await page.locator('.d5-wire-state').getAttribute('data-segment'),'traversed')
        if (id===relevant[state]) await screenshot(page,key+'-'+state+'-rejeu')
      }
      statesAtSize[state] = {geometry:before, visitedSteps:count}
    }
    assert.equal(requests.length,loadedRequests,key + ' unexpected request while switching or replaying')
    result.sizes[key]=statesAtSize
    pass(key+' · four scenarios, all steps, no network on interaction')
    await context.close()
  }

  const {page,context,requests} = await browserPage(browser,'actions',{width:1366,height:768})
  await studioReady(page)
  const loaded = requests.length
  const nav = page.getByRole('navigation',{name:'Vues du Studio'})
  const inspector = page.getByRole('complementary',{name:'Inspecteur contextuel'})
  const chooseTab = name => inspector.getByRole('button',{name,exact:true}).click()
  for (const [phase,segment,receipt,origin] of [
    ['blocked','not-executed','not-reached','waf'],
    ['afterForward','traversed','unknown','waf'],
    ['onResponse','traversed','reached','waf'],
    ['phaseUnknown','unknown','unknown','unknown'],
  ]) {
    await page.getByRole('combobox',{name:'Phase de blocage'}).selectOption(phase)
    assert.equal(await page.locator('.d5-wire-state').getAttribute('data-segment'),segment)
    assert.equal(await page.locator('.d5-topology').getAttribute('data-receipt'),receipt)
    assert.equal(await page.locator('.d5-http-card.response').getAttribute('data-source'),origin)
    assert.deepEqual((await geometry(page)).clipped,[],phase + ' clipped step')
    if (phase !== 'blocked') await screenshot(page,'1366x768-'+phase)
  }
  await choose(page,'blocked')
  await page.locator('button.d5-equipment.waf').focus()
  await page.keyboard.press('Enter')
  assert.equal(await inspector.getByRole('button',{name:'WAF',exact:true}).getAttribute('aria-pressed'),'true')
  assert.match(await inspector.locator('.d5-rule-list').innerText(),/949110[\s\S]*Évaluation du seuil/)
  assert.match(await inspector.locator('.d5-rule-list').innerText(),/930130[\s\S]*\+5 pts/)
  await choose(page,'unknown')
  await chooseTab('WAF')
  assert.match(await inspector.innerText(),/Détection indéterminée/)
  assert.doesNotMatch(await inspector.innerText(),/trafic autorisé sans log/)
  await chooseTab('Réponse')
  assert.match(await inspector.innerText(),/Origine inconnue/)
  assert.doesNotMatch(await inspector.innerText(),/X-WAF-Rule/)
  assert.equal(await page.locator('.d5-topology .d5-channel.response.traversed').count(),0)
  await choose(page,'blocked')
  await chooseTab('Requête')
  assert.match(await inspector.innerText(),/Théorique/)
  await choose(page,'detected')
  assert.match(await inspector.innerText(),/Observé \(simulation\)/)
  pass('four blocking phases, rule contribution and evaluation, unknown origin, theoretical and observed evidence')

  await nav.getByRole('button',{name:'Topologie',exact:true}).click()
  assert.equal(await page.locator('.d5-workspace').getAttribute('data-view'),'topology')
  assert.equal(await page.locator('.d5-timeline').count(),0)
  await nav.getByRole('button',{name:'Graphe causal',exact:true}).click()
  assert.ok(await page.locator('.react-flow__edge').count() > 0)
  await page.locator('.react-flow__node[data-id=rules]').click()
  assert.equal(await inspector.getByRole('button',{name:'Preuves',exact:true}).getAttribute('aria-pressed'),'true')
  await screenshot(page,'1366x768-graphe-causal')
  await nav.getByRole('button',{name:'Chronologie',exact:true}).click()
  assert.equal(await page.locator('[data-event=rules]').getAttribute('aria-current'),'step')
  await page.getByRole('button',{name:'Journal d’événements',exact:true}).click()
  assert.ok(await page.locator('.d5-event-log li').count()>0)
  await page.getByRole('button',{name:'Synthèse pédagogique',exact:true}).click()
  assert.match(await page.locator('.d5-summary-text').innerText(),/compromission/)
  await nav.getByRole('button',{name:'Preuves',exact:true}).click()
  assert.equal(await page.locator('.d5-workspace').getAttribute('data-view'),'evidence')
  assert.equal(await inspector.getByRole('button',{name:'Preuves',exact:true}).getAttribute('aria-pressed'),'true')
  await nav.getByRole('button',{name:'Investigation',exact:true}).click()
  await page.getByRole('button',{name:'Chronologie d’inspection',exact:true}).click()
  pass('equipment keyboard selection, five views, causal event selection and timeline/inspector sync')

  await page.getByRole('combobox',{name:'Langue'}).selectOption('en')
  assert.equal(await page.locator('html').getAttribute('lang'),'en')
  assert.equal(await page.locator('[data-event=rules]').getAttribute('aria-current'),'step')
  await screenshot(page,'1366x768-anglais')
  const replay = page.getByRole('contentinfo',{name:'Visual replay'})
  await replay.getByRole('button',{name:'Restart',exact:true}).click()
  await replay.getByRole('button',{name:'Next step',exact:true}).press('ArrowRight')
  assert.equal(await page.locator('.d5-replay-markers button[aria-current=step]').getAttribute('aria-label'),'2. WAF receipt')
  await replay.getByRole('button',{name:'Previous step',exact:true}).click()
  await page.getByRole('combobox',{name:'Speed'}).selectOption('4')
  await replay.getByRole('button',{name:'Play',exact:true}).click()
  await page.waitForFunction(()=>document.querySelector('.d5-replay-markers button[aria-current=step]')?.getAttribute('aria-label')?.startsWith('2.'))
  await replay.getByRole('button',{name:'Pause',exact:true}).click()
  const frozen = await page.locator('.d5-replay-markers button[aria-current=step]').getAttribute('aria-label')
  await page.waitForTimeout(355)
  assert.equal(await page.locator('.d5-replay-markers button[aria-current=step]').getAttribute('aria-label'),frozen)
  await replay.getByRole('button',{name:'Fullscreen',exact:true}).click()
  await page.waitForFunction(()=>document.fullscreenElement?.classList.contains('d5-studio'))
  await replay.getByRole('button',{name:'Exit fullscreen',exact:true}).click()
  await page.waitForFunction(()=>!document.fullscreenElement && document.activeElement?.getAttribute('aria-label')==='Fullscreen')
  await page.getByRole('button',{name:'Reduce animations',exact:true}).click()
  assert.equal(await page.locator('.d5-studio').getAttribute('data-motion'),'off')
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.waitForFunction(()=>document.querySelector('.d5-motion')?.disabled === true)
  assert.equal(requests.length,loaded)
  pass('language retained selection, keyboard shortcut, speed, play/pause, fullscreen and motion preference')
  await context.close()

  const narrow = await browserPage(browser,'reflow',{width:320,height:720},'reduce')
  await studioReady(narrow.page)
  assert.equal((await geometry(narrow.page)).scroll,320)
  assert.equal(await narrow.page.locator('.d5-mobile-events').isVisible(),true)
  await screenshot(narrow.page,'320x720-reflow',true)
  await narrow.context.close()
  pass('320px CSS reflow, full content and list alternative visible')

  const smoke = await browserPage(browser,'routes',{width:1366,height:768})
  for (const route of routes) {
    const response=await smoke.page.goto(origin+route, {waitUntil:'networkidle'})
    if (route=== '/investigation/studio') await smoke.page.locator('.d5-studio').waitFor()
    assert.equal(response.status(),200)
    assert.ok((await smoke.page.locator('#root').innerText()).trim())
    result.responses.push([route,response.status()])
  }
  await smoke.page.goto(origin+'/investigation', {waitUntil:'networkidle'})
  await smoke.page.getByRole('link',{name:'Prévisualiser le Studio D5'}).click()
  await smoke.page.locator('.d5-studio').waitFor()
  await smoke.page.locator('.d5-brand').click()
  await smoke.page.waitForURL(origin+'/investigation')
  await smoke.page.waitForLoadState('networkidle')
  await smoke.context.close()
  pass('fourteen routes and navigation to/from the legacy investigation')

  const access = await browserPage(browser,'axe',{width:1366,height:768},'reduce')
  await studioReady(access.page)
  for (const state of states) { await choose(access.page,state); await runAxe(access.page,state) }
  for (const view of ['Graphe causal','Chronologie','Preuves']) {
    await access.page.getByRole('navigation').getByRole('button',{name:view,exact:true}).click()
    await runAxe(access.page,view)
  }
  await access.context.close()
  if (baselinePath) await CDPBenchmark(browser,'baseline',baselineOrigin+'/investigation')
  await CDPBenchmark(browser,'studio',preview)
  await CDPBenchmark(browser,'replay',preview)
  assert.deepEqual(result.errors,[])
  assert.deepEqual(result.outbound,[])
  assert.deepEqual(result.accessibility.flatMap(entry=>entry.violations.map(violation=>[entry.label,violation.id])),[])
  pass('no JavaScript/console errors or external page requests, automated WCAG checks')
} catch(error) {
  result.failure=error.stack
  process.exitCode=1
} finally {
  if (browser) await browser.close()
  for (const process of started) process.kill()
  await writeFile(resolve(output,'navigateur.json'),JSON.stringify(result,null,2)+'\n')
  if (result.failure) console.error(result.failure)
  else console.log(result.checks.length+' groups passed; '+result.screenshots.length+' screenshots')
}

