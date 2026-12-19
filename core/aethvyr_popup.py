"""Read the installed popup controls. Keep media URLs local."""
import asyncio
import json

from core.input_protocol import InputError, choice, string

FIELDS = """shader uiScale highContrast reducedMotion simpleMode autoHideMs showStats ambientMode
quickLaunchBadge autoResume defaultSpeed qualityCap seekStep skipSeconds smartSkip autoFullscreen
resourceProfile maxBufferSec cacheSizeMB maxWorkers rangeAccel dvrMinutes""".split()


def popup_request(data):
    action = choice(data, "action", {
        "list", "reset", "scan", "launch", "set", "clear", "close", "download", "link", "resume",
        "toggle", "mute", "cinema", "shade", "mode", "library"})
    if action == "reset" and data.get("confirmed") is not True:
        raise InputError("confirmation_required","Confirm restoring player settings first.")
    request = {"action": action}
    if action == "link":
        from core.auth import web_url
        url = string(data, "url").strip()
        if not web_url(url):
            raise InputError("invalid_payload", "Enter a web video link")
        request["url"] = url
    if action == "mode":
        request["value"] = choice(data, "value", {"original", "light", "enhance"})
    if action == "shade":
        request["value"] = choice(data, "value", {"dim", "dark", "black"})
    if action in {"launch", "resume"}:
        request["token"] = string(data, "token", limit=64)
    if action == "set":
        request["key"] = choice(data, "key", FIELDS)
        request["value"] = string(data, "value", limit=64)
    return request


SCRIPT = r"""
async (url, keys, request) => {
  if (location.href !== url || !globalThis.VelostreamShared ||
      !document.querySelector('#s-shader')?.options.length) return null;
  const S = globalThis.VelostreamShared;
  const stored = await chrome.storage.local.get(S.SETTINGS_KEY);
  let settings = S.mergeSettings(stored[S.SETTINGS_KEY]);
  const send = message => chrome.runtime.sendMessage(message);
  if (request.action === 'reset') {
    const result = await send({action:'SETTINGS_PATCH', patch:S.DEFAULT_SETTINGS});
    if (!result?.ok) return {error:'Aethvyr settings could not be restored.'};
    settings = result.settings || S.DEFAULT_SETTINGS;
  }
  const fields = [];
  const form = document.querySelector('#settings-form');
  for (const key of keys) {
    const el = form.elements.namedItem(key);
    if (!el || !(el.type === 'checkbox' || el.options)) continue;
    const toggle = el.type === 'checkbox';
    const options = toggle ? [] : Array.from(el.options, o => [o.value, o.textContent.trim()]);
    if (request.key === key) {
      const v = request.value;
      if (!(toggle ? ['true','false'].includes(v) : options.some(o => o[0] === v)))
        return {error:'Choose an available setting.'};
      const value = toggle ? v === 'true' : el.dataset.type === 'number' ? Number(v) : v;
      const result = await send({action:'SETTINGS_PATCH',patch:{[key]:value}});
      if (!result?.ok) return {error:'Aethvyr could not save that setting.'};
      settings = result.settings || S.mergeSettings((await chrome.storage.local.get(S.SETTINGS_KEY))[S.SETTINGS_KEY]);
    }
    fields.push({key,options,value:settings[key],label:el.labels[0]?.textContent.trim() || key});
  }
  if (request.key && !fields.some(f => f.key === request.key)) return {error:'Setting unavailable.'};
  const [tab] = await chrome.tabs.query({active:true,currentWindow:true});
  const reply = {fields,streams:[],history:[],classic:true};
  const fingerprint = async value => btoa(String.fromCharCode(...new Uint8Array(
    await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value)))));
  const history = (await chrome.storage.local.get(S.HISTORY_KEY))[S.HISTORY_KEY] || {};
  const entries = Object.entries(history).filter(([,entry]) => entry && !entry.done && entry.t > 15)
    .sort((a,b) => (b[1].updatedAt||0)-(a[1].updatedAt||0)).slice(0,15);
  for (const [key,entry] of entries) {
    const target = [entry.page,entry.url].find(value => /^https?:\/\//i.test(value));
    if (!target) continue;
    const token = await fingerprint(JSON.stringify([key,target]));
    if (request.action === 'resume' && request.token === token) {
      await chrome.tabs.update(tab.id,{url:target});
      return reply;
    }
    reply.history.push({token,title:String(entry.title || 'Video').slice(0,100),minutes:Math.floor(entry.t/60)});
  }
  if (request.action === 'resume') return {error:'Refresh your watch history first.'};
  if (request.action === 'library') {
    await chrome.tabs.update(tab.id, {url:chrome.runtime.getURL('popup/library.html')});
    return reply;
  }
  if (!tab || !/^https?:/.test(tab.url)) return ['list','set','reset'].includes(request.action) ? reply : {error:'Open a website video first.'};
  const tabId = tab.id;
  const actions = {clear:'CLEAR_STREAMS',close:'CLOSE_PLAYER',download:'EXPORT_STREAM',link:'LAUNCH_URL'};
  if (Object.hasOwn(actions,request.action)) {
    const response = await send({action:actions[request.action],tabId,url:request.url});
    if (!response?.ok) return {error:'Aethvyr could not complete this action on this page.'};
  }
  if (request.action === 'scan') await send({action:'RESCAN',tabId});
  let info = await send({action:'GET_STREAMS',tabId});
  if (request.action === 'scan') {
    for (let i=0; i<4 && !info?.streams?.length; i++) {
      await new Promise(resolve => setTimeout(resolve,200));
      info = await send({action:'GET_STREAMS',tabId});
    }
  }
  let state, frameId;
  for (const id of new Set([0,...(info?.videoFrames || [])])) {
    const mode = await chrome.tabs.sendMessage(tabId,{action:'CINEMA_STATE'},{frameId:id}).catch(()=>null);
    if (mode?.available && !info?.player) { state = mode; frameId = id; break; }
  }
  const frame = msg => chrome.tabs.sendMessage(tabId,msg,{frameId}).catch(()=>null);
  const modes = {cinema:'CINEMA_TOGGLE',shade:'CINEMA_SHADE',mode:'NATIVE_MODE'};
  if (Object.hasOwn(modes, request.action)) {
    if (!state) return {error:'Start a website video first.'};
    const changed = await frame({action:modes[request.action],mode:request.value,shade:request.value || state.shade});
    if (!changed || changed.ok === false) return {error:'Website player unavailable.'};
    state = await frame({action:'CINEMA_STATE'});
  }
  if (state) reply.native = {mode:state.mode,cinema:!!state.active,shade:state.shade};
  const privateContext = !!tab.incognito;
  const sessions = await send({action:'PLAYBACK_SESSIONS',privateContext});
  const session = sessions?.sessions?.find(s=>s.tabId===tabId);
  reply.player = !!session;
  if (['toggle','mute'].includes(request.action)) {
    const command = request.action;
    const done = session ? await send({action:'PLAYER_CONTROL',tabId,command,privateContext})
                         : state && await frame({action:'NATIVE_CONTROL',command});
    if (!done?.ok) return {error:'Start Aethvyr or enable lightweight shortcuts first.'};
  }
  const stats = await send({action:'GET_STATS',tabId});
  if (stats?.ok) {
    const current = stats.session || stats.global || {};
    reply.activity = {bitrate:S.formatBitrate(current.bandwidth||0),
      workers:current.activeWorkers || current.activeDownloads || 0, cache:S.formatBytes(current.cacheBytes||0),
      ahead:Math.round((current.bufferAhead||0)+(current.cachedAhead||0))};
  }
  const streams = info?.ok ? (info.streams || []) : [];
  for (const s of streams) {
    const token = await fingerprint(JSON.stringify([tabId,tab.url,s.id]));
    reply.streams.push({token,ad:!!s.isAd,height:Number(s.probe?.maxHeight)||0,type:['hls','dash','mp4','webm'].includes(s.type) ? s.type : 'video'});
  }
  if (request.action === 'launch') {
    const stream = streams[reply.streams.findIndex(s => s.token === request.token)];
    if (!stream) return {error:'Video changed. Refresh and select the video again.'};
    const result = await send({action:'LAUNCH_PLAYER',tabId,streamId:stream.id});
    if (!result?.ok) return {error:'Aethvyr could not open this video. Continue with the website player or select another video.'};
    reply.fallback = ['native','original'].includes(result.mode);
  }
  return reply;
}
"""


async def popup(browser, extension_id, request):
    from core.cdp_bridge import CDPError

    page = f"chrome-extension://{extension_id}/popup/popup.html"
    args = ", ".join(json.dumps(v) for v in (page, FIELDS, request))
    target = None
    try:
        target = (await browser.request("Target.createTarget", {"url": page, "background": True}))["targetId"]
        session = (await browser.request("Target.attachToTarget", {"targetId": target, "flatten": True}))["sessionId"]
        for _ in range(25):
            response = await browser.request("Runtime.evaluate", {
                "expression": f"({SCRIPT})({args})", "awaitPromise": True, "returnByValue": True,
            }, session_id=session, timeout=12)
            if "exceptionDetails" in response:
                break
            result = response.get("result", {}).get("value")
            if isinstance(result, dict):
                if "error" in result:
                    raise InputError("operation-failed", result["error"])
                return {"result": result}
            await asyncio.sleep(.1)
    except CDPError as exc:
        raise InputError("operation-failed", "Aethvyr connection interrupted.") from exc
    finally:
        if target:
            try:
                await browser.request("Target.closeTarget", {"targetId": target})
            except CDPError:
                pass
    raise InputError("operation-failed", "Aethvyr settings unavailable. Try refreshing.")
