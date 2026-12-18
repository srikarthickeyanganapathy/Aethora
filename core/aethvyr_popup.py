"""Read the installed popup controls. Keep media URLs local."""
import asyncio
import json

from core.input_protocol import InputError, choice, string

FIELDS = """shader uiScale highContrast reducedMotion simpleMode autoHideMs showStats ambientMode
quickLaunchBadge autoResume defaultSpeed qualityCap seekStep skipSeconds smartSkip autoFullscreen
resourceProfile maxBufferSec""".split()


def popup_request(data):
    action = choice(data, "action", {"list", "scan", "launch", "set"})
    request = {"action": action}
    if action == "launch":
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
  const reply = {fields,streams:[],classic:true};
  if (!tab || !/^https?:/.test(tab.url)) return request.action === 'launch' ? {error:'Open the video again.'} : reply;
  const tabId = tab.id;
  if (request.action === 'scan') await send({action:'RESCAN',tabId});
  let info = await send({action:'GET_STREAMS',tabId});
  if (request.action === 'scan') {
    for (let i=0; i<4 && !info?.streams?.length; i++) {
      await new Promise(resolve => setTimeout(resolve,200));
      info = await send({action:'GET_STREAMS',tabId});
    }
  }
  const streams = info?.ok ? (info.streams || []) : [];
  for (const s of streams) {
    const bytes = new TextEncoder().encode(JSON.stringify([tabId,tab.url,s.id]));
    const token = btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))));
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
