/** Conservative automatic/host-turn recall veto only. */
const MODIFIERS = '(?:再|继续|主动|反复|频繁|总是|一直|老是|又|重新|刻意|特意|再一次|让我|使我|叫我|帮我|跟我|向我|给我|把我|让我去){0,7}';
const VERBS = '(?:提(?:起|及|醒)?|聊(?:起)?|谈(?:起)?|说(?:起)?|回忆|回想|想起|联想|提醒|重提|翻(?:出|起|旧账))';
const STOP = new RegExp('(?:别|不要|不必|不用|不许|请勿|别再|不想)'+MODIFIERS+VERBS+
  '|不想(?:再|继续)?(?:听到?|想起)|停止(?:主动|继续)?(?:回忆|回想|提起|提醒)'+
  "|\\b(?:stop|don['’]t|do not|never)\\s+(?:(?:keep|again|actively|repeatedly)\\s+){0,3}(?:mention(?:ing)?|bring(?:ing)? up|recall(?:ing)?)\\b",'iu');
export const stopRecallCue=text=>typeof text==='string'&&STOP.test(text);

// A refusal survives additional user messages in the same host turn.
// Runtime/model/context events never lift it. A fresh claimed user turn may.
export function createRecallVeto() {
  const active=new Map(),epochs=new Map();
  const realText=message=>message?.role==='user'&&message.source?.kind==='user'
    ? (message.content||[]).filter(b=>b.type==='text').map(b=>b.text||'').join(' ') : null;
  const blocked=session=>typeof session?.id==='string'&&active.has(session.id);
  const stamp=session=>epochs.get(session?.id)||0;
  function stop(id,turn) {
    epochs.set(id,(epochs.get(id)||0)+1);
    active.set(id,{turn,ended:false});
  }
  function claim(session,message,turn) {
    const text=realText(message),id=session?.id;
    if(typeof id!=='string'||text===null)return;
    const prior=active.get(id);
    if(stopRecallCue(text))stop(id,turn);
    else if(prior&&(prior.ended||(prior.turn!==undefined&&prior.turn!==turn)))active.delete(id);
  }
  function record(session,event) {
    const id=session?.id;
    if(typeof id!=='string')return;
    const prior=active.get(id);
    if(event?.type==='turn/end'&&prior){prior.ended=true;return;}
    const t=realText(event?.data);
    if(event?.type!=='user/message'||t===null)return;
    if(stopRecallCue(t)){if(!prior||prior.ended)stop(id,undefined);}
    else if(prior?.ended)active.delete(id);
  }
  function clear(){active.clear();epochs.clear();}
  return {blocked,stamp,claim,record,clear};
}
