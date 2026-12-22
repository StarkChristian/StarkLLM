import React, { useState, useEffect, useRef } from 'react';
import styles from './ToolCallCard.module.css';
import { Terminal, Check, X, AlertTriangle, Play, Loader2, Send } from 'lucide-react';
import { toolResultMessage, shouldSendResult, filledArguments, cancelledResult, isFailedResult } from '../utils/toolResult';
import { tIn } from '../i18n';
import { directionOf } from '../i18n/locales.js';
import { list } from '../utils/locale';
import { isExternalTool, externalToolLabel, mcpBridge } from '../utils/mcpBridge';
import { routeTool, unknownToolText } from '../utils/toolRoute';
import { parseToolCallJson, brokenCallText, brokenCallName, brokenStopText, isCreateCall, MALFORMED_CAP } from '../utils/toolCallJson';
import { reachCode, reachText, guessPage, n8nPages } from '../utils/n8nReach';
import { TierBadge } from './McpServers';
import N8nTutorChoice from './N8nTutorChoice';
import { tutorOfferFor, offerOrCreate } from '../utils/n8nTutor';

// the user's own n8n (desktop/n8n.js): its tools run without a question, except switching on and deleting
const isN8nTool = (name) => String(name || '').startsWith('ext__n8n__');
const N8N_CONFIRM = {
  activate_workflow: (t) => t('This switches the workflow on in n8n: from then on it runs by itself on its trigger.'),
  delete_workflow: (t) => t('This deletes the workflow in n8n (n8n moves it to its archive). StarkLLM saves a backup first.'),
};
// why n8n asks before it builds or runs a workflow in this chat, and what the workflow does as far as the call and n8n
// show it (desktop/n8n.js check, desktop/outside-data.js describe)
function n8nOutsideLines(outside, t) {
  if (!outside || typeof outside !== 'object') return [];
  const lines = [t('StarkLLM asks because this chat has read text from outside (web, mail, documents or the result of a workflow). Such text can hide orders for the assistant.')];
  if (outside.name) lines.push(t('New workflow: “{name}”', { name: String(outside.name) }));
  const types = Array.isArray(outside.types) ? outside.types.map(String) : [];
  const hosts = Array.isArray(outside.hosts) ? outside.hosts.map(String) : [];
  if (types.length) lines.push(t('Steps in it: {types}', { types: list(types) }));
  if (hosts.length) lines.push(t('It can send data to: {hosts}', { hosts: list(hosts) }));
  return lines;
}

// which workflow the card asks about, as n8n has it now (desktop/n8n-core.js target; Topol, 12 Dec 2026: only an id)
function n8nTargetLines(target, t) {
  if (!target || typeof target !== 'object') return [];
  const lines = [];
  if (!target.missing && target.name) {
    lines.push(t('Workflow: “{name}” (id {id})', { name: target.name, id: target.workflowId || '' }));
    if (target.deleted) lines.push(t('It is deleted in n8n: StarkLLM creates it again from this backup as a new workflow, switched off.'));
    return lines;
  }
  if (target.archived) return [t('This workflow is already deleted (in n8n\'s archive).')];
  lines.push(t('n8n does not know this workflow.'));
  const near = Array.isArray(target.closest) ? target.closest : [];
  if (near.length) lines.push(t('Closest names: {names}', { names: list(near.map((w) => `“${w.name}” (${w.id})`)) }));
  return lines;
}

// read tools allowed for the session run by themselves once, in the newest answer only (not again on a re-render or
// when an older chat is opened)
const MAX_AUTO_RUNS = 8; // in a row for one question; then the card asks again
const autoRan = new Set();
const autoKey = (chatId, raw) => `${chatId || ''}|${raw || ''}`;
function alreadyRan(key) {
  if (autoRan.has(key)) return true;
  try { return window.sessionStorage.getItem(`starkllm-autoran:${key}`) === '1'; } catch { return false; }
}
function markRan(key) {
  autoRan.add(key);
  try { window.sessionStorage.setItem(`starkllm-autoran:${key}`, '1'); } catch { /* memory only */ }
}

// in the chat's language when the card is shown (t: the card's own, see below)
const TOOL_DESCRIPTIONS = {
  list_workspace_files: (t) => t('Lists the documents of the current workspace (read only).'),
  search_local_kb: (t) => t('Searches your Knowledge Base and returns where the passages are (read only).'),
  fetch_cited_chunk: (t) => t('Fetches the exact text chunk for a cited document locator from local Chroma store.')
};

export default function ToolCallCard({
  rawCallText,
  parsedCall,
  isBrokenJson,
  workspaceId,
  token,
  onToolExecuted,
  onSendToolResult,
  chatId,
  isLatest,
  content = false, // documents, mails or web pages are in this chat
  fresh = true, // the answer was written just now, not loaded with an old chat
  toolRuns = 0, // results of tools since the user's last question
  malformed = 0, // malformed calls answered since the user's last question (ChatArea)
  asked = '', // the user's latest question (an n8n create fills what the call left out from it; desktop/n8n-fill.js)
  onTutor = null, // the n8n tutor: build the workflow in front of the user in the n8n editor (utils/n8nTutor.js); -> how it ended
  lang = '' // the language of the answer (ChatArea answerLanguage): the card speaks it, not the interface's (owner, 16 Dec 2026)
}) {
  // every text of this card in the chat's language; the interface language when the answer's is not known (tIn)
  const t = (text, values) => tIn(lang, text, values);
  const [editedArgs, setEditedArgs] = useState(() => {
    if (parsedCall && parsedCall.arguments) {
      try {
        return JSON.stringify(parsedCall.arguments, null, 2);
      } catch {
        return "{}";
      }
    }
    return "{}";
  });

  const [callId, setCallId] = useState(null);
  const [gatePending, setGatePending] = useState(true);
  const [jsonError, setJsonError] = useState(null);
  const [status, setStatus] = useState('pending'); // 'pending' | 'running' | 'executed' | 'cancelled' | 'error'
  const [execResult, setExecResult] = useState(null);
  const [execError, setExecError] = useState(null);
  // the tool answered, but it reported an error or did not run (wrong arguments): never shown as "Executed"
  const [failed, setFailed] = useState(false);
  const pendingRegisteredRef = useRef(false);
  // the rules of the desktop app for this call (docs/connections.md): risk tier, session allowance, second tick
  const [policy, setPolicy] = useState(null);
  const [checked, setChecked] = useState(false);
  const [allowForSession, setAllowForSession] = useState(false);
  const [autoRun, setAutoRun] = useState(false);
  // a required path the model left out, filled by the desktop app with the connection's only folder (§52)
  const [filledNote, setFilledNote] = useState(null);
  // the result goes to the assistant by itself after the run (§52); the button stays for a failed send
  const [sent, setSent] = useState(false);
  const sentRef = useRef(false);
  // n8n: what StarkLLM read back after the change, and the backup it can go back to
  const [n8nInfo, setN8nInfo] = useState(null);
  const [restore, setRestore] = useState(null); // { status: 'running' | 'done' | 'error', text }
  // the n8n tutor can build this create in the n8n editor: { offer, state } (N8nTutorChoice); the card then does not run by itself
  const [tutor, setTutor] = useState(null);
  const [brokenGo, setBrokenGo] = useState(false); // a malformed create: no offer, or the user chose the background
  const tutorAsked = useRef(false); // the desktop app was asked for that offer: before it, a create never runs by itself
  // onTutor is null while the answer is still being written: the button waits, the offer does not
  const tutorInEditor = !onTutor ? null : async () => {
    // the values the user changed in the card count here too; without designed steps for them the card runs as before
    const offer = isBrokenJson ? tutor.offer : await tutorOfferFor(JSON.parse(editedArgs), asked);
    if (!offer) { setTutor(null); return; }
    setTutor((x) => ({ ...x, state: 'running' }));
    const end = await onTutor(offer, lang);
    setTutor((x) => (x ? { ...x, state: end === 'done' ? 'done' : 'unfinished' } : x));
  };

  // a bare n8n name goes to n8n (which steers a hidden one); a name that is no tool gets no card to confirm (toolRoute.js)
  const route = routeTool(parsedCall?.name || '', Boolean(mcpBridge()));
  const toolName = route.name;
  const [notThere, setNotThere] = useState(false); // routed to n8n, but n8n is not connected
  const unknown = route.unknown || notThere;
  // a tool of one of the user's MCP servers (R6): run by the desktop app after the yes below, not by the engine
  const external = isExternalTool(toolName) && !unknown;

  // n8n could not be reached: the page the user needs opened once (utils/n8nReach.js); checked again on coming back
  const [reach, setReach] = useState(null); // { text, back }
  const [recheck, setRecheck] = useState(0);
  const reachRef = useRef(false);
  const openReach = (code) => {
    const pages = n8nPages();
    if (!code || !pages || !pages.openPage || !isLatest || !fresh || reachRef.current) return false;
    reachRef.current = true;
    setReach({ text: reachText(t, guessPage(code)), back: false });
    pages.openPage(code).then((o) => {
      if (o && o.connected) { // signed in again in n8n's page (OAuth): connected
        setReach({ text: t('n8n answers again. Run this step again.'), back: true });
        setStatus((s) => (s === 'error' ? 'pending' : s));
        setRecheck((n) => n + 1);
        return;
      }
      const text = reachText(t, o);
      if (text) setReach((x) => ({ ...(x || {}), text }));
    }).catch(() => {});
    return true;
  };
  useEffect(() => {
    if (!reach || reach.back) return undefined;
    const pages = n8nPages();
    if (!pages || !pages.health) return undefined;
    const onBack = () => {
      pages.health().then((v) => {
        if (!v || !v.connected) return;
        reachRef.current = false;
        setReach({ text: t('n8n answers again. Run this step again.'), back: true });
        setExecError(null);
        setNotThere(false);
        setStatus((s) => (s === 'error' ? 'pending' : s));
        setRecheck((n) => n + 1);
      }).catch(() => {});
    };
    window.addEventListener('focus', onBack);
    return () => window.removeEventListener('focus', onBack);
  }, [reach, recheck]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!external && !route.routed) return;
    if (isBrokenJson) return;
    const b = mcpBridge();
    if (!b || !b.check) return;
    b.check(toolName, chatId, (parsedCall && parsedCall.arguments) || {}, content).then((r) => {
      if (!r || !r.ok) {
        if (isN8nTool(toolName) && reachCode(r) && openReach(reachCode(r))) return; // the card waits for n8n
        if (route.routed) setNotThere(true);
        return;
      }
      const filled = filledArguments(r);
      if (filled) {
        setEditedArgs(filled.text);
        setFilledNote(filled);
      }
      // a create the tutor can show: the user chooses first (the editor, or the background as before)
      if (isLatest && fresh && isN8nTool(toolName) && externalToolLabel(toolName) === 'create_workflow_simple') {
        tutorOfferFor((parsedCall && parsedCall.arguments) || {}, asked).then((offer) => { tutorAsked.current = true; if (offer) setTutor({ offer, state: 'offer' }); setPolicy(r); });
        return;
      }
      setPolicy(r);
    }).catch(() => {});
  }, [external, isBrokenJson, toolName, chatId, recheck]); // eslint-disable-line react-hooks/exhaustive-deps

  const n8n = isN8nTool(toolName);
  const n8nAction = n8n ? externalToolLabel(toolName) : '';
  const runRef = useRef(null);
  useEffect(() => {
    if (!policy || tutor || !policy.sessionAllowed || !isLatest || !fresh || toolRuns >= MAX_AUTO_RUNS || status !== 'pending') return;
    if (n8nAction === 'create_workflow_simple' && !tutorAsked.current) return; // the user's click, or the offer first
    const key = autoKey(chatId, rawCallText);
    if (alreadyRan(key)) return;
    markRan(key);
    setAutoRun(true);
    if (runRef.current) runRef.current(true);
  }, [policy, isLatest]); // eslint-disable-line react-hooks/exhaustive-deps
  const steer = Boolean(policy && policy.n8n && policy.n8n.steer); // hidden in this n8n: nothing runs there (n8n.js steer)
  const toolDesc = steer ? t('Not available in your n8n now ({tool}): nothing runs in n8n; the assistant is told what is available.', { tool: n8nAction })
    : n8n ? t('A tool of your n8n ({tool}).', { tool: n8nAction }) : external ? t('A tool of an MCP server you added ({tool}). It runs on this PC only after you press Confirm and run.', { tool: externalToolLabel(toolName) })
    : TOOL_DESCRIPTIONS[toolName] ? TOOL_DESCRIPTIONS[toolName](t) : t('Local read-only tool.');

  // Execution Gate: register pending tool call server-side on mount
  useEffect(() => {
    if (isBrokenJson || !parsedCall || !parsedCall.name || pendingRegisteredRef.current || isExternalTool(toolName) || route.unknown) {
      setGatePending(false);
      return;
    }

    pendingRegisteredRef.current = true;
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    fetch('/api/v1/mcp/create-pending', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        tool_name: parsedCall.name,
        arguments: parsedCall.arguments || {},
        workspace_id: workspaceId
      })
    })
      .then(async (res) => {
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `Server rejected tool call (${res.status})`);
        }
        return res.json();
      })
      .then((data) => {
        if (data.call_id) {
          setCallId(data.call_id);
        }
        setGatePending(false);
      })
      .catch((err) => {
        console.warn('Execution gate registration error:', err.message);
        setExecError(err.message);
        setGatePending(false);
      });
  }, [parsedCall, isBrokenJson, workspaceId, token]); // eslint-disable-line react-hooks/exhaustive-deps

  // a tool that does not exist: nothing to confirm; the model is told once (in the newest answer only)
  useEffect(() => {
    if (!unknown || !isLatest || !fresh || !onSendToolResult || sentRef.current) return;
    sentRef.current = true;
    try {
      onSendToolResult(toolResultMessage(t('Result of the tool {tool}:', { tool: externalToolLabel(toolName) }), unknownToolText(externalToolLabel(toolName))));
      setSent(true);
    } catch {
      sentRef.current = false;
    }
  }, [unknown, isLatest]); // eslint-disable-line react-hooks/exhaustive-deps

  // a call that is no JSON even after mending (utils/toolCallJson.js): the model is told once, in the newest answer
  // only, so it can send it again (S04/S05, 16 Dec 2026: the card said "Malformed" and the chat stopped there)
  useEffect(() => {
    if (!isBrokenJson || !isLatest || !fresh || !onSendToolResult || sentRef.current || toolRuns >= MAX_AUTO_RUNS) return;
    // a malformed create the app may build itself (below): the offer of the tutor first, as for a good call
    if (!brokenGo && asked && isCreateCall(rawCallText)) {
      if (tutorAsked.current) return;
      tutorAsked.current = true;
      offerOrCreate({ bridge: mcpBridge(), chatId, content, asked, show: (offer) => setTutor({ offer, state: 'offer' }), create: () => setBrokenGo(true) });
      return;
    }
    sentRef.current = true;
    const read = parseToolCallJson(rawCallText || '');
    const tellModel = (result) => {
      try {
        onSendToolResult(toolResultMessage(t('Result of the tool {tool}:', { tool: brokenCallName(rawCallText) }), result));
        setSent(true);
      } catch {
        sentRef.current = false;
      }
    };
    const broken = malformed >= MALFORMED_CAP ? brokenStopText(read.error || 'not a tool call with a name') : brokenCallText(read.error || 'not a tool call with a name');
    // a malformed create of an n8n workflow (Topol film v3, 17 Dec 2026): when the user's message names one known
    // news source and one time, the app builds the news template itself from it (desktop/n8n-fill.js); it runs like
    // the call would have (switched off, no question; after content of other sources it needs the tick and is skipped)
    // (18 Dec 2026: also a web address with one time or "every N minutes", and a call whose first "name" is a step's;
    // after MALFORMED_CAP malformed calls the model is told to stop and ask once)
    const bridge = mcpBridge();
    if ((brokenCallName(rawCallText) === 'create_workflow_simple' || isCreateCall(rawCallText)) && asked && bridge && bridge.call) {
      bridge.call('ext__n8n__create_workflow_simple', {}, { confirmed: false, checked: false, chatId, content, asked })
        .then((r) => tellModel(r && r.ok && r.n8n && r.n8n.verified && r.n8n.filled ? r.result : broken))
        .catch(() => tellModel(broken));
      return;
    }
    tellModel(broken);
  }, [isBrokenJson, isLatest, brokenGo]); // eslint-disable-line react-hooks/exhaustive-deps

  if (isBrokenJson && tutor) {
    return (
      <div className={styles.toolCard} lang={lang || undefined} dir={lang ? directionOf(lang) : undefined}>
        <N8nTutorChoice state={tutor.state} lang={lang} onBackground={() => { setTutor(null); setBrokenGo(true); }} onEditor={tutorInEditor} />
      </div>
    );
  }

  if (isBrokenJson) {
    return (
      <div className={`${styles.statusChip} ${styles.statusChipError}`}>
        <AlertTriangle size={14} />
        <span>{t('⚠️ Malformed Tool Call JSON from model')}</span>
      </div>
    );
  }

  if (!parsedCall || !parsedCall.name) {
    return null;
  }

  if (unknown) {
    return (
      <div className={`${styles.statusChip} ${styles.statusChipError}`} role="status">
        <AlertTriangle size={14} />
        <span>{t('The assistant asked for a tool that does not exist here ({tool}). Nothing ran; the assistant was told.', { tool: externalToolLabel(toolName) })}</span>
      </div>
    );
  }

  const handleArgsChange = (val) => {
    setEditedArgs(val);
    try {
      JSON.parse(val);
      setJsonError(null);
    } catch (err) {
      setJsonError(t('Invalid JSON syntax: ') + err.message);
    }
  };

  const handleCancel = async () => {
    setStatus('cancelled');
    if (callId) {
      const headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;
      try {
        await fetch('/api/v1/mcp/cancel', {
          method: 'POST',
          headers,
          body: JSON.stringify({ call_id: callId })
        });
      } catch (err) {
        console.warn('Failed to cancel pending call:', err);
      }
    }
    // the chat goes on: the assistant is told the tool did not run and answers without it (2.8.0 rc1: no answer at all)
    if (isLatest && onSendToolResult && !sentRef.current) {
      sentRef.current = true;
      const label = external ? externalToolLabel(toolName) : toolName;
      try {
        onSendToolResult(toolResultMessage(t('Result of the tool {tool}:', { tool: label }), cancelledResult()));
      } catch {
        sentRef.current = false;
      }
    }
  };

  // auto: a read tool allowed for this session, started by the card itself (no click)
  const handleConfirmRun = async (auto = false) => {
    let argsObj = {};
    try {
      argsObj = JSON.parse(editedArgs);
    } catch {
      setJsonError(t('Cannot run: JSON is invalid.'));
      return;
    }

    if (external) {
      const bridge = mcpBridge();
      if (!bridge) { setExecError(t('Tools of MCP servers work in the StarkLLM desktop app only.')); setStatus('error'); return; }
      setStatus('running');
      setExecError(null);
      if (auto !== true && allowForSession && policy && policy.canAllowSession && bridge.allowSession) await bridge.allowSession(toolName, chatId);
      const r = await bridge.call(toolName, argsObj, { confirmed: auto !== true, checked, chatId, content, asked });
      if (!r || !r.ok) {
        const why = r && r.error;
        // the desktop app asked in its own dialog and the user said no: the card waits as before
        if (why === 'cancelled' || why === 'busy') { setStatus('pending'); return; } // busy: another question is open, nobody was asked
        if (n8n && reachCode(r)) {
          reachRef.current = false; // a new failure in this card may open the page again
          if (openReach(reachCode(r)) || reach) { setStatus('error'); return; }
        }
        setExecError(why === 'tool-off' ? t('This tool is turned off in Settings › Apps and tools.') : why === 'not-running' ? t('The tool server is not running.') : why === 'offline' ? t('StarkLLM is fully offline: tool servers are off.')
          : why === 'needs-check' ? t('Please tick the box to confirm that you checked the arguments.') : why === 'tool-blocked' ? t('This tool is always off for your safety.')
            : why === 'needs-approval' ? t('This tool needs your confirmation.')
              : r && r.code === 'unreachable' ? t('n8n does not answer. Is n8n running?') : r && r.code === 'unauthorized' ? t("n8n refused the token. Create a new token in n8n and paste it in StarkLLM's n8n settings.")
                : r && r.code === 'signin-needed' ? t('n8n no longer accepts the sign-in. Sign in to n8n again.')
                : (r && r.message) || t('Execution error'));
        setStatus(why === 'needs-check' || why === 'needs-approval' ? 'pending' : 'error');
        return;
      }
      setExecResult(r.result);
      const didNot = Boolean(r.toolError || r.invalid) || isFailedResult(r.result);
      setFailed(didNot);
      if (r.n8n) setN8nInfo(r.n8n);
      setStatus('executed');
      if (onToolExecuted && !didNot) onToolExecuted(toolName, argsObj, r.result);
      sendResult(r.result);
      return;
    }

    if (!callId) {
      setExecError(t('Execution Gate Error: No authorized server-side pending call ID.'));
      setStatus('error');
      return;
    }

    setStatus('running');
    setExecError(null);

    try {
      const headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const res = await fetch('/api/v1/mcp/execute', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          call_id: callId,
          arguments: argsObj
        })
      });

      const data = await res.json();
      if (!res.ok || data.success === false) {
        throw new Error(data.error || data.detail || `Tool execution failed (${res.status})`);
      }

      setExecResult(data.result);
      setStatus('executed');
      if (onToolExecuted) {
        onToolExecuted(toolName, argsObj, data.result);
      }
      sendResult(data.result);
    } catch (err) {
      setExecError(err.message || t('Execution error'));
      setStatus('error');
    }
  };

  runRef.current = handleConfirmRun;
  const tier = external && policy && !steer ? policy.tier : '';
  const blockedByCheck = Boolean(policy && policy.needsCheck && !checked);

  // the result as the user's next message: a short line in the user's language, then the result. It goes on by
  // itself after the run the user confirmed (§52: a second click was needed before); once only.
  function sendResult(result) {
    if (!shouldSendResult({ executed: true, hasResult: result !== undefined && result !== null && result !== '', canSend: Boolean(onSendToolResult), alreadySent: sentRef.current })) return;
    sentRef.current = true;
    const label = external ? externalToolLabel(toolName) : toolName;
    try {
      onSendToolResult(toolResultMessage(t('Result of the tool {tool}:', { tool: label }), result));
      setSent(true);
    } catch {
      sentRef.current = false; // the button below sends it again
    }
  }
  const handleSendToChat = () => { if (execResult) sendResult(execResult); };
  // n8n: back to the backup made before this change (desktop/n8n-core.js restore_backup), read back from n8n
  const handleRestore = async () => {
    const bridge = mcpBridge();
    if (!bridge || !n8nInfo || !n8nInfo.backupId) return;
    setRestore({ status: 'running', text: '' });
    const r = await bridge.call('ext__n8n__restore_backup', { backupId: n8nInfo.backupId }, { confirmed: true, chatId, content });
    if (r && r.ok) setRestore({ status: r.n8n && r.n8n.verified ? 'done' : 'error', text: r.result });
    else setRestore({ status: 'error', text: (r && r.message) || t('Execution error') });
  };

  return (
    <div className={styles.toolCard} lang={lang || undefined} dir={lang ? directionOf(lang) : undefined}>
      <div className={styles.toolHeader}>
        <div className={styles.toolTitleWrap}>
          <Terminal size={16} color="#d4af37" />
          <span className={styles.toolBadge}>{t('Local Tool Call')}</span>
          <span className={styles.toolName}>{toolName}</span>
          {tier && <TierBadge tier={tier} lang={lang} />}
        </div>

        {status === 'cancelled' && (
          <span className={`${styles.statusChip} ${styles.statusChipCancelled}`}>
            <X size={12} /> {t('Cancelled')}
          </span>
        )}
        {status === 'executed' && !failed && (
          <span className={`${styles.statusChip} ${styles.statusChipSuccess}`}>
            <Check size={12} /> {t('Executed')}
          </span>
        )}
        {(status === 'error' || (status === 'executed' && failed)) && (
          <span className={`${styles.statusChip} ${styles.statusChipError}`}>
            <AlertTriangle size={12} /> {t('Execution Error')}
          </span>
        )}
      </div>

      <div className={styles.toolDesc}>{toolDesc}</div>

      {status === 'pending' && (
        <>
          <div className={styles.argsLabel}>
            <span>{t('Arguments (Editable):')}</span>
            <span className={styles.argsLabelNote}>
              {!external && !callId && gatePending ? t('Authorizing...') : ''}
            </span>
          </div>
          <textarea
            className={styles.argsTextarea}
            aria-label={t('Arguments (Editable):')}
            value={editedArgs}
            onChange={(e) => handleArgsChange(e.target.value)}
            rows={Math.min(8, editedArgs.split('\n').length + 1)}
            disabled={!external && gatePending}
          />
          {filledNote && (
            <div className={styles.argsLabelNote}>
              {filledNote.folder
                ? t('The assistant gave no folder. StarkLLM filled in the folder of this connection: {folder}', { folder: filledNote.folder })
                : t('The assistant left out {args}. StarkLLM filled it in.', { args: list(filledNote.filled) })}
            </div>
          )}
          {jsonError && <div className={styles.argsError} role="alert">{jsonError}</div>}
          {execError && <div className={styles.argsError} role="alert">{execError}</div>}
          {n8n && N8N_CONFIRM[n8nAction] && (
            <div className={styles.argsError}>
              <AlertTriangle size={13} /> {N8N_CONFIRM[n8nAction](t)}
            </div>
          )}
          {n8n && policy && policy.n8n && n8nTargetLines(policy.n8n.target, t).map((line) => (
            <div key={line} className={styles.argsLabelNote} dir="auto"><strong>{line}</strong></div>
          ))}
          {n8n && policy && policy.n8n && n8nOutsideLines(policy.n8n.outside, t).map((line, i) => (
            <div key={line} className={i === 0 ? styles.argsError : styles.argsLabelNote} dir="auto">{i === 0 && <AlertTriangle size={13} />} {line}</div>
          ))}
          {tier === 'exec' && !n8n && (
            <div className={styles.argsError}>
              <AlertTriangle size={13} /> {t('This tool can run programs, send or delete. Please check every argument above before you run it.')}
            </div>
          )}
          {policy && policy.needsCheck && (
            <div className={styles.argsError}>
              {t('Content from {source} was read into this chat. It may contain hidden instructions. Run this only if you asked for exactly this.', { source: policy.taintedBy })}
              <label style={{ display: 'flex', gap: 6, alignItems: 'center', marginTop: 4 }}>
                <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} /> {t('I have checked the arguments and want this to run.')}
              </label>
            </div>
          )}
          {policy && policy.canAllowSession && (
            <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: '0.82rem', marginTop: 4 }}>
              <input type="checkbox" checked={allowForSession} onChange={(e) => setAllowForSession(e.target.checked)} /> {t('Allow this reading tool without asking until StarkLLM is closed')}
            </label>
          )}

          {tutor && (
            <N8nTutorChoice state={tutor.state} lang={lang} onBackground={() => { setTutor(null); handleConfirmRun(true); }} onEditor={jsonError || blockedByCheck ? null : tutorInEditor} />
          )}
          {!tutor && <div className={styles.btnRow}>
            <button className={styles.cancelBtn} onClick={handleCancel}>
              <X size={13} style={{ marginInlineEnd: '4px', verticalAlign: 'middle' }} /> {t('Cancel')}
            </button>
            <button
              className={styles.confirmBtn}
              onClick={() => handleConfirmRun(false)}
              disabled={Boolean(jsonError) || blockedByCheck || (!external && (gatePending || !callId))}
            >
              <Play size={13} /> {t('Confirm and run')}
            </button>
          </div>}
        </>
      )}

      {status === 'running' && (
        <div className={`${styles.statusChip} ${styles.statusChipSuccess}`} style={{ color: '#d4af37' }}>
          <Loader2 size={14} className="spin" /> {t('Running {tool} on this PC…', { tool: external ? externalToolLabel(toolName) : toolName })}
        </div>
      )}

      {status === 'executed' && execResult && (
        <div>
          {autoRun && <div className={styles.argsLabelNote}>{n8n ? t('n8n: ran without asking. StarkLLM saves a backup before every change.') : t('Allowed for this session: it ran without asking.')}</div>}
          {n8nAction === 'create_workflow_simple' && n8nInfo && n8nInfo.workflowId && (
            <div className={styles.argsLabelNote}>{t('Made from simple steps, without code. It stays switched off until you say yes to switching it on.')}</div>
          )}
          {n8nInfo && n8nInfo.protected && (
            <div className={styles.argsError}><AlertTriangle size={13} /> {t('This n8n is protected: it allows only reading and production runs, so StarkLLM cannot create or change workflows. The n8n admin can lift the protection in n8n; then try again.')}</div>
          )}
          {n8nInfo && tier !== 'read' && !n8nInfo.needsInput && (
            <div className={styles.argsLabelNote} style={{ color: n8nInfo.verified ? '#10b981' : 'var(--danger, #ef4444)' }}>
              {n8nInfo.verified ? t('Read back from n8n: verified.') : t('Not verified: StarkLLM could not read this back from n8n as done.')}
            </div>
          )}
          <div className={styles.argsLabel} style={{ color: failed ? 'var(--danger, #ef4444)' : '#10b981', marginTop: '0.4rem' }}>
            {t('Result of the tool:')}
          </div>
          <div className={styles.resultBox}>
            {typeof execResult === 'object' ? JSON.stringify(execResult, null, 2) : String(execResult)}
          </div>
          {n8nInfo && n8nInfo.backupId && !['restore_backup', 'delete_workflow'].includes(n8nAction) && (
            <div style={{ marginTop: '0.5rem' }}>
              {!restore && (
                <button type="button" className={styles.cancelBtn} onClick={handleRestore}>{t('Restore the version before this change')}</button>
              )}
              {restore && restore.status === 'running' && <div className={styles.argsLabelNote}><Loader2 size={12} className="spin" /> {t('Restoring…')}</div>}
              {restore && restore.status !== 'running' && <div className={restore.status === 'done' ? styles.resultBox : styles.argsError}>{restore.text}</div>}
            </div>
          )}
          {onSendToolResult && sent && (
            <div className={styles.argsLabelNote} style={{ marginTop: '0.4rem' }}>
              <Check size={12} /> {t('The result was sent to the assistant.')}
            </div>
          )}
          {onSendToolResult && !sent && (
            <div className={styles.btnRow} style={{ marginTop: '0.6rem' }}>
              <button className={styles.confirmBtn} onClick={handleSendToChat}>
                <Send size={13} /> {t('Send the result to the assistant')}
              </button>
            </div>
          )}
        </div>
      )}

      {reach && (
        <div className={reach.back ? styles.argsLabelNote : styles.argsError} role="status" style={{ marginTop: '0.5rem' }}>
          {reach.text}
        </div>
      )}

      {status === 'error' && execError && !reach && (
        <div className={styles.argsError} style={{ marginTop: '0.5rem' }}>
          <strong>{t('Error:')}</strong> {execError}
        </div>
      )}
    </div>
  );
}
