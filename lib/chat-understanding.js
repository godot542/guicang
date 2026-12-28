import { createRecallVeto } from './stop-recall.js';
const MAX_UNDERSTANDING = 360;
const MAX_QUOTE = 600;
const REFRESH_MS = 10_000;

const CHAT_GUIDANCE = [
  '【闲聊与分享】',
  '听清对方眼下在说什么。随口聊时，接住一个具体细节，一句说完就可以停。对方认真讲心事或在办一件事，就跟着眼前的事走。',
  '聊到有空当时，你可以用自己知道的东西分享一个好玩的细节、故事或想法。可以从对方的话联想出去，也可以另起话头。一次聊一件，留给对方接。拿不准的事实先核实或保留不确定，亲历与想象要分清。',
  '对方问你有没有什么好玩的可分享时，通常挑一个你有把握的冷知识、真实故事或日常观察，直接说最有意思的那一点。对方在玩梗、聊设想或想听你现编时，可以一起展开想象。',
  '节奏示例，只看怎么接话：对方说「有些歌几年没听，前奏一响就认出来了。」你可以接「以前拿来当闹铃的更快。才响一声，手就想去摸手机了。」换个话题时用当下想到的新内容。',
];

function boundedText(value, limit) {
  if (typeof value !== 'string' || !value.trim() || value.length > limit) return null;
  return value.trim();
}

export function attachChatUnderstanding(ctx, call) {
  const latestUser = new WeakMap();
  const veto=createRecallVeto();
  const disposers = [];
  let disposed = false;
  let current;
  let generation=0;
  let recheck;

  function keep(dispose) {
    if (typeof dispose === 'function') disposers.push(dispose);
  }

  const guidance = [...CHAT_GUIDANCE];
  if (call) {
    guidance.push(
      '归藏里关于聊天分寸的理解只供参考，用在相似的场合，听见对方新的意思就调整。具体聊过什么可按需回查，眼前有新想法就照常聊。',
      '对方明确反馈一种值得以后记住的聊法时，才用 guicang_chat_feedback。选他本轮的一段原话，写下你对这类场合的新理解，保留仍合适的部分。眼下的心情、剧情里的发言和随手猜测留在这一轮。对方表示只说这一次或不想留档时，照他的意思。',
    );
  }
  keep(ctx.systemPrompt?.section?.({
    name: 'guicang:chat-guidance', order: 4, text: guidance.join('\n'),
  }));

  let ready = Promise.resolve();
  if (call) {
    let nextRefresh = 0;
    let refreshing;
    let refreshFailed = false;
    const revision = () => current?.revision ?? 0;
    const currentView = () => ({
      revision: revision(),
      understanding: current && current.status !== 'resting' ? current.summary : null,
    });
    function adopt(item) {
      if (!disposed && (item?.revision ?? 0) >= revision()) current = item;
    }
    function refreshIfDue() {
      if (disposed) return;
      if (refreshing) return refreshing;
      if (Date.now() < nextRefresh) return;
      const started=generation;
      refreshing = call('chat-current').then(({ current: item }) => {
        if(started===generation)adopt(item);
        refreshFailed = false;
      }).catch(() => {
        if (disposed || refreshFailed) return;
        refreshFailed = true;
        ctx.logger?.warn?.('[归藏记忆] 暂未读到聊天分寸的理解，后续活动时会重试');
      }).finally(() => {
        nextRefresh = Date.now() + REFRESH_MS;
        refreshing = undefined;
      });
      return refreshing;
    }

    recheck=()=>{nextRefresh=0;void refreshIfDue();};
    keep(ctx.systemPrompt?.context?.({
      name: 'guicang:chat-understanding', order: 4,
      text: ({agent}={}) => {
        if(veto.blocked(agent?.session))return '';
        void refreshIfDue();
                                                                                               
        const data = JSON.stringify(currentView()).replaceAll('{{', '\\u007b\\u007b');
        return '归藏 · 我对聊天分寸的理解（有版本的参考材料）\n' + data;
      },
    }));
    keep(ctx.on?.('agent/inbox/claimed',({agent,message,turn})=>veto.claim(agent?.session,message,turn)));
    keep(ctx.on?.('session/event', (session, event) => {
      if (!session || !event || disposed) return;
      veto.record(session,event);
      if (event.type === 'turn/start' || event.type === 'turn/end') latestUser.delete(session);
      if (event.type === 'user/message' && event.data?.role === 'user' && event.data.source?.kind === 'user') {
        latestUser.set(session, event.data);
        if(!veto.blocked(session))void refreshIfDue();
      }
    }));

    function conflict() {
      return { ok: false, error: '理解已有新版本，请按当前版本判断是否需要更新。', ...currentView() };
    }
    keep(ctx.tools.register({
      name: 'guicang_chat_feedback',
      description: '根据用户本轮亲口说的明确反馈，修订你对以后如何聊天的理解。理解是你的看法，会保留旧版本。仅用于对方希望延续的真实反馈。',
      parameters: {
        type: 'object',
        properties: {
          quote: { type: 'string', description: '这轮用户原话中的连续片段。' },
          understanding: { type: 'string', description: '修订后的简短理解，写明适用场合，保留仍适用的部分。' },
          expected_revision: { type: 'integer', description: '当前理解的 revision，首次为 0。' },
        },
        required: ['quote', 'understanding', 'expected_revision'],
        additionalProperties: false,
      },
      output: {
        schema: { type: 'object' },
        render: (_args, value) => [{ type: 'text', text: JSON.stringify(value) }],
      },
      execute: async (args, exec) => {
        const quote = boundedText(args?.quote, MAX_QUOTE);
        const understanding = boundedText(args?.understanding, MAX_UNDERSTANDING);
        const expected = args?.expected_revision;
        if (!quote || !understanding || !Number.isSafeInteger(expected) || expected < 0) {
          return { ok: false, error: '缺少原话、简短理解或有效版本号。' };
        }
        const session = exec?.agent?.session;
        const message = latestUser.get(session);
        if (!session?.id || !message?.id || !message.content?.some(b =>
          b.type === 'text' && typeof b.text === 'string' && b.text.includes(quote))) {
          return { ok: false, error: '原话须来自本会话本轮真实的用户消息。' };
        }
        if (veto.blocked(session)) return {ok:false,error:'本轮用户明确要求停止提起，不自动写入会重新提示该主题的聊天理解。'};
        if (disposed || exec.signal?.aborted) {
          return { ok: false, error: '这一轮已结束。' };
        }
        try {
          const started=generation;
          const updated = await call('chat-feedback', {
            quote, source_uri: `dsh:${session.id}/${message.id}`,
            understanding, expected_revision: expected,
          }, exec.signal);
          if(started===generation)adopt(updated.current);
          if (updated.conflict) return conflict();
          const result = { ok: true, revision: updated.current.revision };
          return updated.unchanged ? { ...result, unchanged: true } : result;
        } catch (error) {
          return { ok: false, error: error.message };
        }
      },
    }));

    ready = refreshIfDue() ?? ready;
  }

  const dispose = () => {
    disposed = true;
    veto.clear();
    for (const handler of disposers.reverse()) handler();
  };
  dispose.ready = ready;
  dispose.invalidate = () => {
    generation++;
    if(current)current={revision:current.revision,status:'resting',summary:null};
    recheck?.();
  };
  return dispose;
}
