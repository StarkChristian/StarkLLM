// The dialogs and side panels at the end of the app window, moved out of App.jsx as they were (2.11 split, step 1).
// App passes the names they use; nothing here keeps its own state.
import SideQuestion from './SideQuestion';
import WorkspaceNameModal from './WorkspaceNameModal';
import DocumentManager from './DocumentManager';
import MemoryManager from './MemoryManager';
import GlobalSearch from './GlobalSearch';
import SummaryModal from './SummaryModal';
import WorkspaceKBModal from './WorkspaceKBModal';
import HouseholdModal from './HouseholdModal';
import Trash from './Trash';
import ModelHubModal from './ModelHubModal';
import StudioModal from './StudioModal';
import OpenWith from './OpenWith';

export default function AppModals({
  activeChatId, activeView, activeWorkspace, chats, chooseModel, currentModel, fetchHouseholdInvites,
  fetchWorkspaceDocs, fetchWorkspaces, getHeaders, handleCopySummary, handleFileUpload, handleNavigateFromSearch,
  handleNewChat, handleNewWorkspace, handleSelectWorkspace, loadChat, messages, newWsName, offline, sessionEnded,
  setActiveView, setActiveWorkspace, setMessages, setNewWsName, setSettingsKey, setSettingsSection,
  setShowDocManager, setShowGlobalSearch, setShowHousehold, setShowKbModal, setShowMemoryManager, setShowModelHub,
  setShowStudio, setShowSummaryModal, setShowWsModal, setWorkspaces, showDocManager, showGlobalSearch, showHousehold,
  showKbModal, showMemoryManager, showModelHub, showStudio, showSummaryModal, showWsModal, startDocPolling,
  summaryChatTitle, summaryCopied, summaryError, summaryLoading, summaryText, toast, token, workspaceDocs,
  workspaces, wsNameInputRef
}) {
  return (
    <>
      <HouseholdModal
        isOpen={showHousehold}
        onClose={() => setShowHousehold(false)}
        token={token}
        onChanged={() => { fetchWorkspaces(0); fetchHouseholdInvites(); }}
      />

      <WorkspaceKBModal
        isOpen={showKbModal}
        onClose={() => setShowKbModal(false)}
        activeWorkspace={activeWorkspace}
        token={token}
        onWorkspaceUpdated={(updatedWs) => {
          setActiveWorkspace(updatedWs);
          setWorkspaces(prev => prev.map(w => w.id === updatedWs.id ? updatedWs : w));
        }}
      />

      {/* Workspace name modal */}
      {showWsModal && (
        <WorkspaceNameModal
          workspaces={workspaces}
          value={newWsName}
          onChange={setNewWsName}
          onConfirm={() => handleNewWorkspace(newWsName)}
          onCancel={() => setShowWsModal(false)}
          inputRef={wsNameInputRef}
        />
      )}

      <Trash token={token} onSignedOut={sessionEnded} />

      {/* Document Manager Modal */}
      {showDocManager && activeWorkspace && (
        <DocumentManager
          isOpen={showDocManager}
          onClose={() => setShowDocManager(false)}
          workspaceId={activeWorkspace.id}
          documents={workspaceDocs}
          onUpload={handleFileUpload}
          onDocumentsChanged={() => { fetchWorkspaceDocs(activeWorkspace.id); startDocPolling(activeWorkspace.id); }}
          onOpenSettings={() => { setShowDocManager(false); setActiveView('settings'); }}
          token={token}
          offline={offline}
        />
      )}

      {/* Memory Manager Modal */}
      {showMemoryManager && activeWorkspace && (
        <MemoryManager
          workspace={activeWorkspace}
          token={token}
          onClose={() => setShowMemoryManager(false)}
          onOpenChat={(id) => { setShowMemoryManager(false); loadChat(id); }}
          onOpenSettings={(section) => { setShowMemoryManager(false); setSettingsSection(section); setSettingsKey((k) => k + 1); setActiveView('settings'); }}
        />
      )}

      {/* Global Search & Command Palette Modal */}
      {showGlobalSearch && (
        <GlobalSearch
          token={token}
          workspaces={workspaces}
          activeWorkspace={activeWorkspace}
          chats={chats}
          currentModel={currentModel}
          onClose={() => setShowGlobalSearch(false)}
          onNavigate={handleNavigateFromSearch}
          onNewChat={() => {
            setShowGlobalSearch(false);
            handleNewChat();
          }}
          onSelectWorkspace={(ws) => {
            setShowGlobalSearch(false);
            handleSelectWorkspace(ws);
          }}
          onOpenSettings={() => {
            setShowGlobalSearch(false);
            setSettingsSection(null); setSettingsKey((k) => k + 1); // the overview, also when Settings is open already
            setActiveView('settings');
          }}
          onOpenDocuments={() => {
            setShowGlobalSearch(false);
            setShowDocManager(true);
          }}
          onOpenModelHub={() => {
            setShowGlobalSearch(false);
            setShowModelHub(true);
          }}
          onOpenPromptTemplates={() => {
            setShowGlobalSearch(false);
            setSettingsSection('instructions'); setSettingsKey((k) => k + 1);
            setActiveView('settings');
          }}
          onOpenMemoryManager={() => {
            setShowGlobalSearch(false);
            setShowMemoryManager(true);
          }}
          onOpenKnowledgeBase={() => {
            setShowGlobalSearch(false);
            setActiveView('knowledge-base');
          }}
          onClearChat={() => {
            setShowGlobalSearch(false);
            setMessages([]);
          }}
        />
      )}

      {/* a file opened with StarkLLM in Explorer; the pause: changing the workspace ends a running poll first */}
      <OpenWith token={token} workspaces={workspaces} activeWorkspace={activeWorkspace} model={currentModel} headers={getHeaders} toast={toast}
        onAdded={(ws) => { handleSelectWorkspace(ws); setTimeout(() => startDocPolling(ws.id), 500); }} />

      {/* Chat Summary Modal */}
      {showSummaryModal && (
        <SummaryModal
          chatTitle={summaryChatTitle}
          summary={summaryText}
          loading={summaryLoading}
          error={summaryError}
          onClose={() => setShowSummaryModal(false)}
          onCopy={handleCopySummary}
          copied={summaryCopied}
        />
      )}

      {/* StarkLLM Model Hub Modal */}
      <ModelHubModal
        isOpen={showModelHub}
        onClose={() => setShowModelHub(false)}
        token={token}
        offline={offline}
        currentModel={currentModel}
        onModelSelect={chooseModel}
      />

      {/* AI Studio Modal - Offline Document Synthesis */}
      <StudioModal
        isOpen={showStudio}
        onClose={() => setShowStudio(false)}
        workspaceId={activeWorkspace?.id}
        token={token}
        selectedModel={currentModel}
        offline={offline}
      />

      {/* A side question about a selected text: beside the chat, never part of it (components/SideQuestion.jsx) */}
      <SideQuestion token={token} workspaceId={activeWorkspace?.id} chatId={activeChatId} chatVisible={activeView === 'chat'} messages={messages} model={currentModel} />
    </>
  );
}
