import React, { useState, useRef, useEffect, useLayoutEffect, useMemo } from 'react';
import { SidebarTokenMeter } from './ChatMemory';
import BrandMark from './BrandMark';
import BrowserButton from './BrowserButton';
import styles from './Sidebar.module.css';
import {
  LayoutDashboard, MessageSquare, Database, Settings,
  Plus, LogOut, Monitor, ChevronRight, Trash2, Check, X,
  MessageCircle, ChevronDown, FileText, FolderOpen, BrainCircuit,
  Pencil, Search, Pin, PinOff, AlignLeft, SearchCheck,
  FolderPlus, Folder, MoveRight, Cpu, Sparkles, Palette, Inbox, Users, CircleHelp
} from 'lucide-react';
import { SidebarStatusDot } from './SystemStatusWidget';
import { keyName, shortcutText } from '../utils/shortcuts';
import EmptyState from './EmptyState';
import { AVAILABLE_THEMES, applyTheme, getCurrentTheme, themeText } from '../utils/themes';
import { serverDate } from '../utils/time';
import { UI_LOCALE, count } from '../utils/locale';
import { t } from '../i18n';
import { openHelp } from '../utils/help';
import { pageDirection, textDirection, inputDirection } from '../utils/bidi';
import { fitWords, textMeasure } from '../utils/fitTitle';

const NAV_ITEMS = [
  { id: 'dashboard',      label: t('Dashboard'),      icon: LayoutDashboard },
  { id: 'inbox',          label: t('Inbox'),           icon: Inbox },
  { id: 'chat',           label: t('Chat'),            icon: MessageSquare },
  { id: 'knowledge-base', label: t('Knowledge Base'),  icon: Database },
  { id: 'settings',       label: t('Settings'),        icon: Settings },
];

// The title of a chat in the list: it takes the free width of its row, and a title too long for it is shortened at a
// word with "…" (utils/fitTitle.js), measured again when the row changes its width (the sidebar, the row's buttons on
// hover, the fonts). The full title is the tooltip and what a screen reader reads.
function ChatTitle({ text }) {
  const ref = useRef(null);
  const [shown, setShown] = useState(text);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const fit = () => setShown(fitWords(text, el.clientWidth - 1, textMeasure(el)));
    fit();
    const watch = typeof ResizeObserver === 'function' ? new ResizeObserver(fit) : null;
    if (watch) watch.observe(el);
    let live = true;
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (live) fit(); });
    return () => { live = false; if (watch) watch.disconnect(); };
  }, [text]);
  return (
    <span ref={ref} className={styles.chatTitleText} title={text}>
      <span aria-hidden="true">{shown}</span>
      <span className="sr-only">{text}</span>
    </span>
  );
}

export default function Sidebar({
  workspaces,
  activeWorkspace,
  onSelectWorkspace,
  onNewWorkspace,
  onOpenHousehold,
  householdInvites = 0,
  activeView,
  onViewChange,
  inboxCount = 0,
  onLogout,
  username,
  token,
  // Multi-chat props
  chats,
  activeChatId,
  onSelectChat,
  onNewChat,
  onDeleteChat,
  onRenameChat,
  onPinChat,
  // Search props (lifted to App)
  chatSearchQuery,
  setChatSearchQuery,
  // Workspace documents props
  workspaceDocs = [],
  onDeleteDocument,
  onManageDocuments,
  onManageMemories,
  // Global search
  onGlobalSearch,
  // Folder props
  chatFolders = [],
  onCreateFolder,
  onRenameFolder,
  onDeleteFolder,
  onMoveChat,
  // Model Hub
  currentModel,
  onOpenModelHub,
  onOpenStudio,
  writingChatIds = [], offline = false, webTask = null,
}) {
  // The single local user of the desktop app has no account: nothing to sign out of.
  const isLocal = username === 'local';
  const isChat = activeView === 'chat';
  const [deletingChatId, setDeletingChatId] = useState(null);
  const [deletingDocId, setDeletingDocId] = useState(null);
  const [deletingFolderId, setDeletingFolderId] = useState(null);
  const [wsDropdownOpen, setWsDropdownOpen] = useState(false);
  const [docsCollapsed, setDocsCollapsed] = useState(false);
  const [editingChatId, setEditingChatId] = useState(null);
  const [editTitle, setEditTitle] = useState('');
  
  const [collapsedFolders, setCollapsedFolders] = useState({});
  const [editingFolderId, setEditingFolderId] = useState(null);
  const [editFolderTitle, setEditFolderTitle] = useState('');
  const [movingChatId, setMovingChatId] = useState(null);
  const [showThemeMenu, setShowThemeMenu] = useState(false);
  const [currentTheme, setCurrentTheme] = useState(() => getCurrentTheme());

  const wsDropdownRef = useRef(null);
  const editInputRef = useRef(null);
  const searchInputRef = useRef(null);
  const folderEditInputRef = useRef(null);
  const themePopoverRef = useRef(null);

  // Close theme popover when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (themePopoverRef.current && !themePopoverRef.current.contains(e.target)) {
        setShowThemeMenu(false);
      }
    };
    if (showThemeMenu) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [showThemeMenu]);

  const handleSelectTheme = (themeId) => {
    setCurrentTheme(themeId);
    applyTheme(themeId);
    setShowThemeMenu(false);
  };

  // Group chats
  const groupedChats = useMemo(() => {
    const groups = {
      unassigned: [],
      folders: {}
    };
    chatFolders.forEach(f => {
      groups.folders[f.id] = { ...f, chats: [] };
    });

    chats.forEach(c => {
      if (c.folder_id && groups.folders[c.folder_id]) {
        groups.folders[c.folder_id].chats.push(c);
      } else {
        groups.unassigned.push(c);
      }
    });
    return groups;
  }, [chats, chatFolders]);

  const displayChats = chats;

  // Auto-focus the rename input when editing starts
  useEffect(() => {
    if (editingChatId && editInputRef.current) {
      editInputRef.current.focus();
      editInputRef.current.select();
    }
  }, [editingChatId]);

  const startRename = (e, chat) => {
    e.stopPropagation();
    setEditingChatId(chat.id);
    setEditTitle(chat.title || '');
    setDeletingChatId(null); // cancel any pending delete
  };

  const submitRename = (e) => {
    e?.stopPropagation?.();
    if (editTitle.trim() && editTitle.trim() !== (chats.find(c => c.id === editingChatId)?.title || '')) {
      onRenameChat(editingChatId, editTitle.trim());
    }
    setEditingChatId(null);
  };

  const cancelRename = (e) => {
    e?.stopPropagation?.();
    setEditingChatId(null);
  };

  const handleRenameKeyDown = (e) => {
    if (e.key === 'Enter') submitRename(e);
    if (e.key === 'Escape') cancelRename(e);
  };

  // Format timestamp nicely
  const formatTime = (ts) => {
    if (!ts) return '';
    const d = serverDate(ts);
    const now = new Date();
    const isToday = d.toDateString() === now.toDateString();
    const yesterday = new Date(now);
    yesterday.setDate(now.getDate() - 1);
    const isYesterday = d.toDateString() === yesterday.toDateString();
    const time = d.toLocaleTimeString(UI_LOCALE, { hour: '2-digit', minute: '2-digit' });
    if (isToday) return time;
    if (isYesterday) return t('Yesterday');
    return d.toLocaleDateString(UI_LOCALE, { month: 'short', day: 'numeric' });
  };

  // Close workspace dropdown when clicking outside
  useEffect(() => {
    const handler = (e) => {
      if (wsDropdownRef.current && !wsDropdownRef.current.contains(e.target)) {
        setWsDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const handleDeleteChat = (e, chatId) => {
    e.stopPropagation();
    setDeletingChatId(chatId);
  };

  const confirmDeleteChat = (e, chatId) => {
    e.stopPropagation();
    onDeleteChat(chatId);
    setDeletingChatId(null);
  };

  const cancelDeleteChat = (e) => {
    e.stopPropagation();
    setDeletingChatId(null);
  };

  const handleDeleteDoc = (e, docId) => {
    e.stopPropagation();
    setDeletingDocId(docId);
  };

  const confirmDeleteDoc = (e, docId) => {
    e.stopPropagation();
    onDeleteDocument(docId);
    setDeletingDocId(null);
  };

  const cancelDeleteDoc = (e) => {
    e.stopPropagation();
    setDeletingDocId(null);
  };

  const startRenameFolder = (e, folder) => {
    e.stopPropagation();
    setEditingFolderId(folder.id);
    setEditFolderTitle(folder.name || '');
    setDeletingFolderId(null);
  };

  const submitRenameFolder = (e) => {
    e?.stopPropagation?.();
    if (editFolderTitle.trim() && editFolderTitle.trim() !== (chatFolders.find(f => f.id === editingFolderId)?.name || '')) {
      onRenameFolder(editingFolderId, editFolderTitle.trim());
    }
    setEditingFolderId(null);
  };

  const cancelRenameFolder = (e) => {
    e?.stopPropagation?.();
    setEditingFolderId(null);
  };

  const handleFolderRenameKeyDown = (e) => {
    if (e.key === 'Enter') submitRenameFolder(e);
    if (e.key === 'Escape') cancelRenameFolder(e);
  };

  const handleNewFolderPrompt = () => {
    const name = window.prompt("Enter new folder name:");
    if (name && name.trim()) {
      onCreateFolder(name.trim());
    }
  };

  const renderChatItem = (chat) => {
    return (
      <div
        key={chat.id}
        className={`${styles.chatItem} ${activeChatId === chat.id ? styles.chatActive : ''}`}
      >
        {deletingChatId === chat.id ? (
          /* ── Delete confirmation row ── */
          <div className={styles.deleteConfirm}>
            <span className={styles.deletePrompt}>{t('Delete?')}</span>
            <button className={styles.confirmBtn} onClick={(e) => confirmDeleteChat(e, chat.id)} title={t('Confirm')}>
              <Check size={11} />
            </button>
            <button className={styles.cancelBtn} onClick={cancelDeleteChat} title={t('Cancel')}>
              <X size={11} />
            </button>
          </div>
        ) : editingChatId === chat.id ? (
          /* ── Inline rename row ── */
          <div className={styles.renameRow}>
            <input
              ref={editInputRef}
              className={styles.renameInput}
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
              onKeyDown={handleRenameKeyDown}
              onBlur={submitRename}
              maxLength={80}
              aria-label={t('Rename chat')}
            />
            <button className={styles.confirmBtn} onClick={submitRename} title={t('Save')} onMouseDown={e => e.preventDefault()}>
              <Check size={11} />
            </button>
            <button className={styles.cancelBtn} onClick={cancelRename} title={t('Cancel')} onMouseDown={e => e.preventDefault()}>
              <X size={11} />
            </button>
          </div>
        ) : (
          /* ── Normal chat row ── */
          <>
            <button
              className={styles.chatSelectBtn}
              onClick={() => onSelectChat(chat)}
              onDoubleClick={(e) => startRename(e, chat)}
              aria-current={activeChatId === chat.id ? 'true' : undefined}
            >
              {writingChatIds.includes(chat.id)
                ? <span className={styles.chatWriting} role="img" aria-label={t('StarkLLM is writing the answer…')} title={t('StarkLLM is writing the answer…')} />
                : <MessageCircle size={13} className={styles.chatIcon} />}
              <div className={styles.chatInfo}>
                {/* the title's direction: most of its words, like the message box and the bubbles (utils/bidi.js) */}
                <span className={styles.chatName} dir={chat.title && chat.title !== 'New Chat' ? (textDirection(chat.title, pageDirection()) || 'auto') : undefined}>
                  {chat.is_pinned && <Pin size={10} className={styles.pinnedIcon} aria-label={t('Pinned')} role="img" />}
                  <ChatTitle text={!chat.title ? t('Untitled') : chat.title === 'New Chat' ? t('New Chat') : chat.title} />
                </span>
                <div className={styles.chatMeta}>
                  {chat.content_match && chatSearchQuery.trim() && (
                    <span className={styles.contentMatchBadge} title={t('Matched in message content')}>
                      <AlignLeft size={9} />
                      {t('in messages')}
                    </span>
                  )}
                  {chat.created_at && (
                    <span className={styles.chatTime}>{formatTime(chat.created_at)}</span>
                  )}
                </div>
              </div>
            </button>
            <div className={styles.chatActions}>
              <button
                className={styles.chatActionBtn}
                onClick={(e) => { e.stopPropagation(); onPinChat(chat.id, chat.is_pinned); }}
                title={chat.is_pinned ? t('Unpin chat') : t('Pin chat')}
              >
                {chat.is_pinned ? <PinOff size={11} /> : <Pin size={11} />}
              </button>
              
              <div style={{ position: 'relative' }}>
                <button
                  className={`${styles.chatActionBtn} ${movingChatId === chat.id ? styles.chatActionActive : ''}`}
                  onClick={(e) => { e.stopPropagation(); setMovingChatId(movingChatId === chat.id ? null : chat.id); }}
                  title={t('Move to folder')}
                  aria-expanded={movingChatId === chat.id}
                >
                  <MoveRight size={11} />
                </button>
                {movingChatId === chat.id && (
                  <div className={styles.moveDropdown} onClick={(e) => e.stopPropagation()} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setMovingChatId(null); } }}>
                    <div className={styles.moveDropdownHeader}>{t('Move to...')}</div>
                    <button className={styles.moveDropdownItem} onClick={() => { onMoveChat(chat.id, null); setMovingChatId(null); }}>
                      <Folder size={12} /> {t('Uncategorized')}
                    </button>
                    {chatFolders.map(f => (
                      <button key={f.id} className={styles.moveDropdownItem} onClick={() => { onMoveChat(chat.id, f.id); setMovingChatId(null); }}>
                        <Folder size={12} /> <bdi>{f.name}</bdi>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <button
                className={styles.chatActionBtn}
                onClick={(e) => startRename(e, chat)}
                title={t('Rename chat')}
              >
                <Pencil size={11} />
              </button>
              <button
                className={styles.chatActionBtn + ' ' + styles.chatActionDanger}
                onClick={(e) => handleDeleteChat(e, chat.id)}
                title={t('Delete chat')}
              >
                <Trash2 size={11} />
              </button>
            </div>
          </>
        )}
      </div>
    );
  };

  return (
    <aside className={styles.container} aria-label={t('Sidebar')}>
      {/* ── Brand header ── */}
      <button
        className={styles.brandBtn}
        onClick={() => onViewChange('dashboard')}
        title={t('Go to Dashboard')}
      >
        <BrandMark small className={styles.brandLogo} />
        <span className={styles.brandName}>StarkLLM</span>
      </button>

      {/* ── Global Search ── */}
      <button
        className={styles.globalSearchBtn}
        onClick={onGlobalSearch}
        title={shortcutText(t('Global Search (Ctrl+K)'))}
      >
        <Search size={14} className={styles.globalSearchIcon} />
        <span className={styles.globalSearchLabel}>{t('Search everything…')}</span>
        <kbd className={styles.globalSearchKbd} aria-hidden="true">{keyName('Ctrl')} K</kbd>
      </button>

      <BrowserButton offline={offline} task={webTask} />
      {/* ── Top navigation ── */}
      <nav className={styles.nav} aria-label={t('Main navigation')}>
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            data-tour={id}
            className={`${styles.navItem} ${activeView === id ? styles.navActive : ''}`}
            onClick={() => onViewChange(id)}
            aria-current={activeView === id ? 'page' : undefined}
          >
            <Icon size={18} className={styles.navIcon} />
            <span>{label}</span>
            {id === 'inbox' && inboxCount > 0 && (
              <span className={styles.navBadge} title={t('{count} new letters', { count: inboxCount })}><span aria-hidden="true">{count(inboxCount)}</span><span className="sr-only">{t('{count} new letters', { count: inboxCount })}</span></span>
            )}
            {activeView === id && <ChevronRight size={14} className={styles.navChevron} />}
          </button>
        ))}
      </nav>

      {/* ── Workspace Selector (compact dropdown) ── */}
      {isChat && (
        <div className={styles.wsSelector} data-tour="workspaces" ref={wsDropdownRef} onKeyDown={(e) => { if (e.key === 'Escape' && wsDropdownOpen) { e.stopPropagation(); setWsDropdownOpen(false); } }}>
          <div className={styles.wsSelectorHeader}>
            <span className={styles.sectionLabel}>{t('Workspace')}</span>
            {onOpenHousehold && (
              <button
                className={styles.addBtnSmall}
                onClick={onOpenHousehold}
                title={householdInvites > 0 ? t('{count} invitations to a shared workspace', { count: householdInvites }) : t('Shared workspaces')}
                style={{ marginInlineStart: 'auto', position: 'relative' }}
              >
                <Users size={12} />
                {householdInvites > 0 && <span className={styles.navBadge} style={{ position: 'absolute', top: -6, insetInlineEnd: -8 }}>{count(householdInvites)}</span>}
              </button>
            )}
            <button
              className={styles.addBtnSmall}
              onClick={onNewWorkspace}
              title={t('New Workspace')}
            >
              <Plus size={12} />
            </button>
          </div>
          <button
            className={styles.wsDropdownTrigger}
            onClick={() => setWsDropdownOpen(prev => !prev)}
            aria-expanded={wsDropdownOpen}
            aria-label={t('Workspace: {name}', { name: activeWorkspace?.name || t('Select workspace…') })}
          >
            <FolderOpen size={14} className={styles.wsDropdownIcon} />
            <span className={styles.wsDropdownLabel}>
              {activeWorkspace?.name || t('Select workspace…')}
            </span>
            <ChevronDown
              size={14}
              className={`${styles.wsDropdownChevron} ${wsDropdownOpen ? styles.wsChevronOpen : ''}`}
            />
          </button>
          {wsDropdownOpen && (
            <div className={styles.wsDropdownMenu}>
              {workspaces.length === 0 && (
                <div style={{ padding: '8px' }}>
                  <EmptyState 
                    icon={FolderOpen} 
                    title={t('No workspaces')} 
                    action={{ label: t('New Workspace'), onClick: onNewWorkspace }} 
                    size="sm" 
                  />
                </div>
              )}
              {workspaces.map(ws => (
                <button
                  key={ws.id}
                  className={`${styles.wsDropdownItem} ${activeWorkspace?.id === ws.id ? styles.wsDropdownActive : ''}`}
                  aria-current={activeWorkspace?.id === ws.id ? 'true' : undefined}
                  onClick={() => {
                    onSelectWorkspace(ws);
                    onViewChange('chat');
                    setWsDropdownOpen(false);
                  }}
                >
                  {ws.shared ? <Users size={13} aria-label={t('Shared workspace')} /> : <FolderOpen size={13} />}
                  <span dir="auto">{ws.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Chat sessions ── */}
      {isChat && activeWorkspace && (
        <div className={styles.chatSection}>
          <div className={styles.sectionHeaderRow}>
            <span className={styles.sectionLabel}>{t('Chats')}</span>
            <div style={{ display: 'flex', gap: '4px' }}>
              <button
                className={styles.addBtnSmall}
                onClick={handleNewFolderPrompt}
                title={t('New Folder')}
              >
                <FolderPlus size={12} />
              </button>
              <button
                className={styles.addBtnSmall}
                onClick={onNewChat}
                title={t('New Chat')}
              >
                <Plus size={12} />
              </button>
            </div>
          </div>
          {/* ── Search Box ── */}
          <div className={styles.searchBox}>
            <Search size={13} className={styles.searchIcon} />
            <input
              ref={searchInputRef}
              type="text"
              className={styles.searchInput}
              placeholder={t('Search chats & messages…')}
              value={chatSearchQuery}
              dir={inputDirection(chatSearchQuery)}
              onChange={e => setChatSearchQuery(e.target.value)}
              aria-label={t('Search chats')}
            />
            {chatSearchQuery && (
              <button
                className={styles.searchClear}
                onClick={() => { setChatSearchQuery(''); searchInputRef.current?.focus(); }}
                title={t('Clear search')}
              >
                <X size={11} />
              </button>
            )}
          </div>
          <div className={styles.chatList}>
            {displayChats.length === 0 && chatSearchQuery.trim() ? (
              <div className={styles.searchEmptyState}>
                <Search size={20} className={styles.searchEmptyIcon} />
                <span>{t('No chats match')}</span>
                <span className={styles.searchEmptyQuery}>"{chatSearchQuery}"</span>
              </div>
            ) : displayChats.length === 0 ? (
                <EmptyState 
                  icon={MessageSquare} 
                  title={t('No chats yet')} 
                  action={{ label: t('Start a Chat'), onClick: onNewChat }} 
                  size="sm" 
                />
            ) : null}

            {chatSearchQuery.trim() ? (
              /* Flat list if searching */
              displayChats.map(renderChatItem)
            ) : (
              /* Grouped list if not searching */
              <>
                {chatFolders.map(folder => {
                  const isCollapsed = collapsedFolders[folder.id];
                  const folderChats = groupedChats.folders[folder.id].chats;
                  return (
                    <div key={folder.id} className={styles.folderContainer}>
                      {editingFolderId === folder.id ? (
                         <div className={styles.renameRow} style={{ margin: '4px 8px' }}>
                           <input
                             ref={folderEditInputRef}
                             className={styles.renameInput}
                             value={editFolderTitle}
                             onChange={(e) => setEditFolderTitle(e.target.value)}
                             onKeyDown={handleFolderRenameKeyDown}
                             onBlur={submitRenameFolder}
                             maxLength={50}
                             aria-label={t('Rename folder')}
                             autoFocus
                           />
                           <button className={styles.confirmBtn} onClick={submitRenameFolder} title={t('Save')} onMouseDown={e => e.preventDefault()}>
                             <Check size={11} />
                           </button>
                           <button className={styles.cancelBtn} onClick={cancelRenameFolder} title={t('Cancel')} onMouseDown={e => e.preventDefault()}>
                             <X size={11} />
                           </button>
                         </div>
                      ) : (
                        <div className={styles.folderHeader}>
                          <button
                            type="button"
                            className={styles.folderToggle}
                            onClick={() => setCollapsedFolders(prev => ({ ...prev, [folder.id]: !prev[folder.id] }))}
                            onDoubleClick={(e) => startRenameFolder(e, folder)}
                            aria-expanded={!isCollapsed}
                          >
                            <ChevronDown size={12} className={`${styles.folderChevron} ${isCollapsed ? styles.collapsed : ''}`} />
                            <Folder size={12} className={styles.folderIcon} />
                            <span className={styles.folderName} dir="auto">{folder.name}</span>
                          </button>
                          
                          <div className={styles.folderActions} onClick={e => e.stopPropagation()}>
                            {deletingFolderId === folder.id ? (
                              <div className={styles.deleteConfirm} style={{ background: 'transparent' }}>
                                <button className={styles.confirmBtn} onClick={(e) => { e.stopPropagation(); onDeleteFolder(folder.id); setDeletingFolderId(null); }} title={t('Confirm Delete')}>
                                  <Check size={11} />
                                </button>
                                <button className={styles.cancelBtn} onClick={(e) => { e.stopPropagation(); setDeletingFolderId(null); }} title={t('Cancel')}>
                                  <X size={11} />
                                </button>
                              </div>
                            ) : (
                              <>
                                <button
                                  className={styles.chatActionBtn}
                                  onClick={(e) => startRenameFolder(e, folder)}
                                  title={t('Rename folder')}
                                >
                                  <Pencil size={11} />
                                </button>
                                <button
                                  className={styles.chatActionBtn + ' ' + styles.chatActionDanger}
                                  onClick={(e) => { e.stopPropagation(); setDeletingFolderId(folder.id); }}
                                  title={t('Delete folder (chats will be uncategorized)')}
                                >
                                  <Trash2 size={11} />
                                </button>
                              </>
                            )}
                          </div>
                        </div>
                      )}
                      
                      {!isCollapsed && (
                        <div className={styles.folderContent}>
                          {folderChats.length === 0 ? (
                            <div className={styles.emptyFolderHint}>{t('Empty folder')}</div>
                          ) : (
                            folderChats.map(renderChatItem)
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
                
                {/* Unassigned chats at the bottom */}
                {groupedChats.unassigned.map(renderChatItem)}
              </>
            )}
          </div>
        </div>
      )}

      {/* ── Workspace Documents (collapsible) ── */}
      {isChat && activeWorkspace && (
        <div className={styles.docSection}>
          <button
            className={styles.sectionHeaderRow}
            onClick={() => setDocsCollapsed(prev => !prev)}
            aria-expanded={!docsCollapsed}
          >
            <span className={styles.sectionLabel}>
              {t('Documents')}{workspaceDocs.length > 0 ? ` (${count(workspaceDocs.length)})` : ''}
            </span>
            <ChevronDown
              size={12}
              className={`${styles.collapseChevron} ${docsCollapsed ? styles.collapsed : ''}`}
            />
          </button>
          {!docsCollapsed && (
            <div className={styles.docList}>
              <button 
                className={styles.manageDocsBtn} 
                onClick={onManageDocuments}
              >
                <FolderOpen size={14} />
                {t('Manage Documents')}
              </button>
              <button 
                className={styles.manageDocsBtn} 
                onClick={onManageMemories}
              >
                <BrainCircuit size={14} />
                {t('Long-Term Memory')}
              </button>
            </div>
          )}
        </div>
      )}

      {/* ── Active Model & Model Hub ── */}
      <div className={styles.modelSection}>
        <button className={styles.modelHubBtn} onClick={onOpenModelHub} title={t('Open StarkLLM Model Hub')}>
          <Cpu size={18} className={styles.modelIcon} />
          <div className={styles.modelDetails}>
            <span className={styles.modelLabel}>{t('AI Model')}</span>
            <span className={styles.modelValue}>{currentModel ? <bdi>{currentModel}</bdi> : t('Select Model...')}</span>
          </div>
          <Sparkles size={14} className={styles.modelSparkle} />
        </button>
        <SidebarTokenMeter token={token} chatId={activeChatId} model={currentModel} writing={(writingChatIds || []).includes(activeChatId)} />
      </div>

      {/* ── AI Studio Quick Launch ── */}
      {activeWorkspace && (
        <div className={styles.modelSection} style={{ paddingTop: 0 }}>
          <button
            className={styles.modelHubBtn}
            onClick={onOpenStudio}
            title={t('Open AI Studio - Podcast, Briefing, Study Guide')}
            style={{ background: 'var(--studio-bg)', borderColor: 'var(--studio-border)' }}
          >
            <Sparkles size={18} className={styles.modelIcon} style={{ color: 'var(--studio-icon)' }} />
            <div className={styles.modelDetails}>
              <span className={styles.modelLabel}>{t('AI Studio')}</span>
              <span className={styles.modelValue} style={{ color: 'var(--studio-text)', whiteSpace: 'normal' }}>{t('Podcast • Briefing • Quiz')}</span>
            </div>
          </button>
        </div>
      )}

      {/* ── User footer ── */}
      <div className={styles.footer}>
        <div className={styles.userInfo}>
          <div className={styles.avatar} aria-hidden="true">
            {isLocal ? <Monitor size={14} /> : (username ? username[0].toUpperCase() : '?')}
          </div>
          <span className={styles.username}>{isLocal ? t('This PC') : (username ? <bdi>{username}</bdi> : t('User'))}</span>
          <SidebarStatusDot token={token} />
        </div>
        <div className={styles.footerActions} ref={themePopoverRef} onKeyDown={(e) => { if (e.key === 'Escape' && showThemeMenu) { e.stopPropagation(); setShowThemeMenu(false); } }}>
          <button
            className={styles.themeToggleBtn}
            onClick={() => openHelp()}
            title={t('Open the help centre (F1)')}
            data-help-open
          >
            <CircleHelp size={16} aria-hidden="true" />
          </button>
          <button
            className={styles.themeToggleBtn}
            data-tour="theme"
            onClick={() => setShowThemeMenu(prev => !prev)}
            title={t('Color Theme')}
            aria-expanded={showThemeMenu}
          >
            <Palette size={16} />
          </button>

          {showThemeMenu && (
            <div className={styles.themePopover} role="group" aria-label={t('Color Theme')}>
              <div className={styles.themePopoverHeader}>
                <span>{t('Color Theme')}</span>
                <Palette size={12} />
              </div>
              {AVAILABLE_THEMES.map(th => (
                <button
                  key={th.id}
                  className={`${styles.themePopoverItem} ${currentTheme === th.id ? styles.themePopoverItemActive : ''}`}
                  onClick={() => handleSelectTheme(th.id)}
                  aria-pressed={currentTheme === th.id}
                >
                  <div className={styles.themeItemLeft}>
                    <span className={styles.themeMiniDot} style={{ background: th.accent }} aria-hidden="true" />
                    <span>{themeText(th.id).name}</span>
                  </div>
                  {currentTheme === th.id && <Check size={14} />}
                </button>
              ))}
            </div>
          )}

          {!isLocal && (
            <button className={styles.logoutBtn} onClick={onLogout} title={t('Log out')}>
              <LogOut size={16} />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
