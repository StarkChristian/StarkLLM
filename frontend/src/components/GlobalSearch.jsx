import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import styles from './GlobalSearch.module.css';
import {
  Search, X, MessageCircle, FolderOpen, FileText, Database,
  ArrowRight, Loader, Command, PlusCircle, Settings, Cpu,
  Sparkles, Brain, Trash2, Layers
} from 'lucide-react';
import { serverDate } from '../utils/time';
import { UI_LOCALE, count } from '../utils/locale';
import { isolate, inputDirection } from '../utils/bidi';
import { searchEverything, shownChatTitle } from '../utils/givenNames';
import { t } from '../i18n';
import HelpButton from './HelpButton';
import DialogBox from './DialogBox';

function useDebounce(value, delay) {
  const [debouncedValue, setDebouncedValue] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedValue(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debouncedValue;
}

export default function GlobalSearch({
  token,
  workspaces = [],
  activeWorkspace = null,
  chats = [],
  currentModel = '',
  onClose,
  onNavigate,
  onNewChat,
  onSelectWorkspace,
  onOpenSettings,
  onOpenDocuments,
  onOpenModelHub,
  onOpenPromptTemplates,
  onOpenMemoryManager,
  onOpenKnowledgeBase,
  onClearChat,
}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedIndex, setSelectedIndex] = useState(0);

  const debouncedQuery = useDebounce(query, 260);
  const inputRef = useRef(null);
  const containerRef = useRef(null);

  // Focus input on mount
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  // Built-in Quick Palette Commands
  const commands = useMemo(() => [
    {
      id: 'cmd-new-chat',
      title: t('New Conversation'),
      subtitle: activeWorkspace ? t('New chat in "{workspace}"', { workspace: isolate(activeWorkspace.name) }) : t('Start a new conversation'),
      icon: PlusCircle,
      badge: t('Action'),
      kbd: 'N',
      run: () => onNewChat && onNewChat()
    },
    {
      id: 'cmd-model-hub',
      title: t('Model Hub & Switcher'),
      subtitle: currentModel ? t('Active: {model}', { model: isolate(currentModel) }) : t('Browse and pull local Ollama models'),
      icon: Cpu,
      badge: t('Model'),
      kbd: 'M',
      run: () => onOpenModelHub && onOpenModelHub()
    },
    {
      id: 'cmd-documents',
      title: t('Manage Documents & Connectors'),
      subtitle: t('Upload files, add GitHub repositories, web pages, YouTube, notes'),
      icon: FolderOpen,
      badge: t('Documents'),
      kbd: 'D',
      run: () => onOpenDocuments && onOpenDocuments()
    },
    {
      id: 'cmd-prompts',
      title: t('Prompt Templates & Personas'),
      subtitle: t('Ready-made prompts for coding, review and briefings'),
      icon: Sparkles,
      badge: t('Prompts'),
      kbd: 'P',
      run: () => onOpenPromptTemplates && onOpenPromptTemplates()
    },
    {
      id: 'cmd-memory',
      title: t('Neural Semantic Memory'),
      subtitle: t('Facts and preferences StarkLLM remembers across chats'),
      icon: Brain,
      badge: t('Memory'),
      kbd: 'B',
      run: () => onOpenMemoryManager && onOpenMemoryManager()
    },
    {
      id: 'cmd-settings',
      title: t('Settings & Local API Server'),
      subtitle: t('OpenAI-compatible API, Cursor/VSCode connection, API keys'),
      icon: Settings,
      badge: t('System'),
      kbd: 'S',
      run: () => onOpenSettings && onOpenSettings()
    },
    {
      id: 'cmd-kb',
      title: t('Global Knowledge Base'),
      subtitle: t('Folders shared by all workspaces'),
      icon: Database,
      badge: t('Storage'),
      kbd: 'K',
      run: () => onOpenKnowledgeBase && onOpenKnowledgeBase()
    },
    {
      id: 'cmd-clear',
      title: t('Clear Active Chat'),
      subtitle: t('Remove the messages of the current chat'),
      icon: Trash2,
      badge: t('Chat'),
      kbd: 'C',
      run: () => onClearChat && onClearChat()
    }
  ], [activeWorkspace, currentModel, onNewChat, onOpenModelHub, onOpenDocuments, onOpenPromptTemplates, onOpenMemoryManager, onOpenSettings, onOpenKnowledgeBase, onClearChat]);

  // Filter commands by query
  const filteredCommands = useMemo(() => {
    if (!query.trim()) return commands;
    const q = query.toLowerCase().trim();
    return commands.filter(c => 
      c.title.toLowerCase().includes(q) || 
      c.subtitle.toLowerCase().includes(q) ||
      c.badge.toLowerCase().includes(q)
    );
  }, [commands, query]);

  // Server-side search API
  useEffect(() => {
    if (!debouncedQuery.trim()) {
      setResults(null);
      setError(null);
      setSelectedIndex(0);
      return;
    }

    let isSubscribed = true;
    const search = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await searchEverything(debouncedQuery.trim(), t, async (q) => {
          const res = await fetch(`/api/v1/search/global?q=${encodeURIComponent(q)}`, { headers: { Authorization: `Bearer ${token}` } });
          if (!res.ok) throw new Error(`Search failed (${res.status})`);
          return res.json();
        }, workspaces);
        if (isSubscribed) {
          setResults(data);
          setSelectedIndex(0);
        }
      } catch (e) {
        if (isSubscribed) {
          setError(e.message);
          setResults(null);
        }
      } finally {
        if (isSubscribed) setLoading(false);
      }
    };

    search();
    return () => { isSubscribed = false; };
  }, [debouncedQuery, token]);

  // Flat list of selectable items for keyboard navigation
  const flatItems = useMemo(() => {
    const list = [];

    // 1. Matching commands
    filteredCommands.forEach(cmd => {
      list.push({ ...cmd, _type: 'command' });
    });

    if (!query.trim()) {
      // 2. Workspaces list (quick switcher)
      if (workspaces && workspaces.length > 0) {
        workspaces.forEach(ws => {
          list.push({
            id: `ws-${ws.id}`,
            _type: 'workspace_quick',
            name: ws.name,
            icon: FolderOpen,
            badge: ws.id === activeWorkspace?.id ? t('Active') : t('Workspace'),
            ws
          });
        });
      }

      // 3. Recent chats
      if (chats && chats.length > 0) {
        chats.slice(0, 5).forEach(c => {
          list.push({
            id: `chat-${c.id}`,
            _type: 'chat_quick',
            title: shownChatTitle(c.title, t),
            icon: MessageCircle,
            badge: t('Recent'),
            chat: c
          });
        });
      }
    } else if (results) {
      // 4. Server search results
      if (results.workspaces) {
        results.workspaces.forEach(r => list.push({ ...r, _type: 'search_result', _group: 'workspaces' }));
      }
      if (results.chats) {
        results.chats.forEach(r => list.push({ ...r, _type: 'search_result', _group: 'chats' }));
      }
      if (results.documents) {
        results.documents.forEach(r => list.push({ ...r, _type: 'search_result', _group: 'documents' }));
      }
    }

    return list;
  }, [filteredCommands, query, workspaces, activeWorkspace, chats, results]);

  // Ensure selectedIndex is within bounds
  useEffect(() => {
    if (selectedIndex >= flatItems.length) {
      setSelectedIndex(Math.max(0, flatItems.length - 1));
    }
  }, [flatItems.length, selectedIndex]);

  const handleItemSelect = useCallback((item) => {
    onClose();
    if (item._type === 'command') {
      item.run();
    } else if (item._type === 'workspace_quick') {
      if (onSelectWorkspace) onSelectWorkspace(item.ws);
    } else if (item._type === 'chat_quick') {
      if (onNavigate) onNavigate({ type: 'chat', id: item.chat.id, workspace_id: item.chat.workspace_id });
    } else if (item._type === 'search_result') {
      if (onNavigate) onNavigate(item);
    }
  }, [onClose, onSelectWorkspace, onNavigate]);

  // Keyboard navigation
  const handleKeyDown = useCallback((e) => {
    if (e.key === 'Escape') {
      onClose();
      return;
    }

    if (flatItems.length === 0) return;

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex(i => (i + 1) % flatItems.length);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex(i => (i - 1 + flatItems.length) % flatItems.length);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const item = flatItems[selectedIndex];
      if (item) handleItemSelect(item);
    }
  }, [flatItems, selectedIndex, handleItemSelect, onClose]);

  // Close on backdrop click
  const handleBackdropClick = (e) => {
    if (containerRef.current && !containerRef.current.contains(e.target)) {
      onClose();
    }
  };

  const totalResultsCount = results
    ? (results.workspaces?.length || 0) + (results.chats?.length || 0) + (results.documents?.length || 0)
    : 0;

  return (
    <div className={styles.backdrop} onClick={handleBackdropClick}>
      <DialogBox className={styles.modal} innerRef={containerRef} onKeyDown={handleKeyDown} onClose={onClose} closeOnEscape={false} label={t('Search everything…')}>

        {/* ── Search Input ── */}
        <div className={styles.inputRow}>
          {loading ? (
            <Loader size={18} className={styles.searchIconSpinner} />
          ) : (
            <Command size={18} className={styles.searchIcon} />
          )}
          <input
            ref={inputRef}
            type="text"
            className={styles.input}
            placeholder={t('Type a command or search chats, docs, code...')}
            value={query}
            dir={inputDirection(query)}
            onChange={e => setQuery(e.target.value)}
            aria-label={t('Command palette and global search')}
            spellCheck={false}
            autoComplete="off"
          />
          {query && (
            <button className={styles.clearBtn} onClick={() => setQuery('')} title={t('Clear')}>
              <X size={14} />
            </button>
          )}
          <HelpButton topic="search#search" label={t('Search everything…')} />
          <button className={styles.closeKbd} onClick={onClose} title={t('Close (Esc)')}>
            <kbd>{t('Esc')}</kbd>
          </button>
        </div>

        {/* ── Body ── */}
        <div className={styles.body}>

          {/* Quick Actions / Commands */}
          {filteredCommands.length > 0 && (
            <div className={styles.group}>
              <div className={styles.groupLabel}>
                <Command size={12} />
                <span>{t('Commands & Quick Actions')}</span>
                <span className={styles.groupCount}>{count(filteredCommands.length)}</span>
              </div>
              {filteredCommands.map(cmd => {
                const idx = flatItems.findIndex(x => x.id === cmd.id);
                const isSelected = idx === selectedIndex;
                const Icon = cmd.icon;
                return (
                  <button
                    key={cmd.id}
                    className={`${styles.resultItem} ${isSelected ? styles.resultSelected : ''}`}
                    onClick={() => handleItemSelect({ ...cmd, _type: 'command' })}
                    onMouseEnter={() => setSelectedIndex(idx)}
                  >
                    <div className={styles.resultIcon}>
                      <Icon size={15} />
                    </div>
                    <div className={styles.resultBody}>
                      <span className={styles.resultTitle}>{cmd.title}</span>
                      <span className={styles.contentSnippet}>{cmd.subtitle}</span>
                    </div>
                    <span className={styles.commandBadge}>{cmd.badge}</span>
                    {cmd.kbd && (
                      <span className={styles.shortcutKbd}>{cmd.kbd}</span>
                    )}
                    <ArrowRight size={13} className={styles.resultArrow} />
                  </button>
                );
              })}
            </div>
          )}

          {/* If no query: Workspaces list */}
          {!query.trim() && workspaces && workspaces.length > 0 && (
            <div className={styles.group}>
              <div className={styles.groupLabel}>
                <Layers size={12} />
                <span>{t('Switch Workspace')}</span>
                <span className={styles.groupCount}>{count(workspaces.length)}</span>
              </div>
              {workspaces.map(ws => {
                const idx = flatItems.findIndex(x => x.id === `ws-${ws.id}`);
                const isSelected = idx === selectedIndex;
                return (
                  <button
                    key={`ws-${ws.id}`}
                    className={`${styles.resultItem} ${isSelected ? styles.resultSelected : ''}`}
                    onClick={() => handleItemSelect({ id: `ws-${ws.id}`, _type: 'workspace_quick', ws })}
                    onMouseEnter={() => setSelectedIndex(idx)}
                  >
                    <div className={styles.resultIcon}>
                      <FolderOpen size={15} />
                    </div>
                    <div className={styles.resultBody}>
                      <span className={styles.resultTitle} dir="auto">{ws.name}</span>
                      {ws.description && <span className={styles.contentSnippet}>{ws.description}</span>}
                    </div>
                    {ws.id === activeWorkspace?.id ? (
                      <span className={styles.activeBadge}>{t('Active')}</span>
                    ) : (
                      <span className={styles.workspaceBadge}>{t('Workspace')}</span>
                    )}
                    <ArrowRight size={13} className={styles.resultArrow} />
                  </button>
                );
              })}
            </div>
          )}

          {/* If no query: Recent Chats */}
          {!query.trim() && chats && chats.length > 0 && (
            <div className={styles.group}>
              <div className={styles.groupLabel}>
                <MessageCircle size={12} />
                <span>{t('Recent Conversations')}</span>
                <span className={styles.groupCount}>{count(Math.min(5, chats.length))}</span>
              </div>
              {chats.slice(0, 5).map(c => {
                const idx = flatItems.findIndex(x => x.id === `chat-${c.id}`);
                const isSelected = idx === selectedIndex;
                return (
                  <button
                    key={`chat-${c.id}`}
                    className={`${styles.resultItem} ${isSelected ? styles.resultSelected : ''}`}
                    onClick={() => handleItemSelect({ id: `chat-${c.id}`, _type: 'chat_quick', chat: c })}
                    onMouseEnter={() => setSelectedIndex(idx)}
                  >
                    <div className={styles.resultIcon}>
                      <MessageCircle size={15} />
                    </div>
                    <div className={styles.resultBody}>
                      <span className={styles.resultTitle}>{shownChatTitle(c.title, t)}</span>
                      {c.updated_at && (
                        <span className={styles.resultMeta}>
                          {serverDate(c.updated_at).toLocaleDateString(UI_LOCALE)}
                        </span>
                      )}
                    </div>
                    <span className={styles.chatBadge}>{t('Chat')}</span>
                    <ArrowRight size={13} className={styles.resultArrow} />
                  </button>
                );
              })}
            </div>
          )}

          {/* Search Error */}
          {error && (
            <div className={styles.errorState}>
              <span>⚠️ {error}</span>
            </div>
          )}

          {/* Search Results */}
          {query.trim() && results && totalResultsCount > 0 && (
            <div className={styles.results}>
              {/* Workspaces results */}
              {results.workspaces && results.workspaces.length > 0 && (
                <div className={styles.group}>
                  <div className={styles.groupLabel}>
                    <FolderOpen size={12} />
                    <span>{t('Workspaces')}</span>
                    <span className={styles.groupCount}>{count(results.workspaces.length)}</span>
                  </div>
                  {results.workspaces.map(item => {
                    const idx = flatItems.findIndex(x => x.id === item.id && x._group === 'workspaces');
                    const isSelected = idx === selectedIndex;
                    return (
                      <button
                        key={`ws-res-${item.id}`}
                        className={`${styles.resultItem} ${isSelected ? styles.resultSelected : ''}`}
                        onClick={() => handleItemSelect({ ...item, _type: 'search_result' })}
                        onMouseEnter={() => setSelectedIndex(idx)}
                      >
                        <div className={styles.resultIcon}><FolderOpen size={15} /></div>
                        <div className={styles.resultBody}>
                          <span className={styles.resultTitle} dir="auto">{item.name || item.title}</span>
                          {item.content_snippet && <span className={styles.contentSnippet} dir="auto">{item.content_snippet}</span>}
                        </div>
                        <span className={styles.workspaceBadge}>{t('Workspace')}</span>
                        <ArrowRight size={13} className={styles.resultArrow} />
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Chats results */}
              {results.chats && results.chats.length > 0 && (
                <div className={styles.group}>
                  <div className={styles.groupLabel}>
                    <MessageCircle size={12} />
                    <span>{t('Chats')}</span>
                    <span className={styles.groupCount}>{count(results.chats.length)}</span>
                  </div>
                  {results.chats.map(item => {
                    const idx = flatItems.findIndex(x => x.id === item.id && x._group === 'chats');
                    const isSelected = idx === selectedIndex;
                    return (
                      <button
                        key={`chat-res-${item.id}`}
                        className={`${styles.resultItem} ${isSelected ? styles.resultSelected : ''}`}
                        onClick={() => handleItemSelect({ ...item, _type: 'search_result' })}
                        onMouseEnter={() => setSelectedIndex(idx)}
                      >
                        <div className={styles.resultIcon}><MessageCircle size={15} /></div>
                        <div className={styles.resultBody}>
                          <span className={styles.resultTitle} dir="auto">{item.title}</span>
                          {item.content_snippet && <span className={styles.contentSnippet} dir="auto">{item.content_snippet}</span>}
                          {item.workspace_name && (
                            <span className={styles.resultMeta}>
                              {item.workspace_name}
                              {item.match_type === 'content' && <span className={styles.matchBadge}>{t('in messages')}</span>}
                            </span>
                          )}
                        </div>
                        <span className={styles.chatBadge}>{t('Chat')}</span>
                        <ArrowRight size={13} className={styles.resultArrow} />
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Documents results */}
              {results.documents && results.documents.length > 0 && (
                <div className={styles.group}>
                  <div className={styles.groupLabel}>
                    <FileText size={12} />
                    <span>{t('Documents')}</span>
                    <span className={styles.groupCount}>{count(results.documents.length)}</span>
                  </div>
                  {results.documents.map(item => {
                    const idx = flatItems.findIndex(x => x.id === item.id && x._group === 'documents');
                    const isSelected = idx === selectedIndex;
                    return (
                      <button
                        key={`doc-res-${item.id}`}
                        className={`${styles.resultItem} ${isSelected ? styles.resultSelected : ''}`}
                        onClick={() => handleItemSelect({ ...item, _type: 'search_result' })}
                        onMouseEnter={() => setSelectedIndex(idx)}
                      >
                        <div className={styles.resultIcon}>
                          {item.doc_type === 'knowledge_base' ? <Database size={15} /> : <FileText size={15} />}
                        </div>
                        <div className={styles.resultBody}>
                          <span className={styles.resultTitle} dir="auto">{item.title || item.name}</span>
                          {item.content_snippet && <span className={styles.contentSnippet} dir="auto">{item.content_snippet}</span>}
                          {item.workspace_name && (
                            <span className={styles.resultMeta}>
                              {item.workspace_name}
                              {item.match_type === 'content' && <span className={styles.matchBadge}>{t('in content')}</span>}
                              {item.doc_type === 'knowledge_base' && <span className={styles.kbBadge}>{t('Knowledge Base')}</span>}
                            </span>
                          )}
                        </div>
                        <span className={styles.docBadge}>{t('Doc')}</span>
                        <ArrowRight size={13} className={styles.resultArrow} />
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* No results for query */}
          {query.trim() && filteredCommands.length === 0 && results && totalResultsCount === 0 && !loading && (
            <div className={styles.emptyState}>
              <Search size={28} className={styles.emptyIcon} />
              <p className={styles.emptyTitle}>{t('No matching commands or results')}</p>
              <p className={styles.emptyHint}>{t('Try a different search keyword or press Esc to return.')}</p>
            </div>
          )}
        </div>

        {/* ── Footer ── */}
        <div className={styles.footer}>
          <div className={styles.footerHints}>
            <span><kbd>↑</kbd><kbd>↓</kbd> {t('Navigate')}</span>
            <span><kbd>↵</kbd> {t('Select')}</span>
            <span><kbd>{t('Esc')}</kbd> {t('Close')}</span>
          </div>
          {query.trim() && totalResultsCount > 0 && (
            <span className={styles.footerCount}>
              {totalResultsCount === 1 ? t('1 result found') : t('{count} results found', { count: totalResultsCount })}
            </span>
          )}
        </div>
      </DialogBox>
    </div>
  );
}
