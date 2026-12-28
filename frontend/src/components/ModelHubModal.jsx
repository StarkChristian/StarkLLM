import React, { useState, useEffect, useRef } from 'react';
import styles from './ModelHubModal.module.css';
import { 
  Cpu, 
  Download, 
  Trash2, 
  Check, 
  X, 
  HardDrive, 
  Sparkles, 
  AlertCircle,
  CheckCircle2,
  WifiOff,
  Loader2
} from 'lucide-react';
import { useToast } from './Toast';
import ModelFitBadge from './ModelFitBadge';
import ModelLanguageNote from './ModelLanguageNote';
import WebTaskFitBadge from './WebTaskFitBadge';
import { webTaskBridge } from '../utils/webTask';
import { engineText } from '../utils/engineTexts';
import { t, language } from '../i18n';
import HelpButton from './HelpButton';
import { UI_LOCALE, bytes, count, sizeOf } from '../utils/locale';
import DialogBox from './DialogBox';
import { createDownloadTracker, sameModel, sortForThisPc, sizeText } from '../utils/modelFit';
import { readPull, PULL_UNFINISHED, OLLAMA_TOO_OLD } from '../utils/modelPull';
import { isUncensoredName, noneOffered, uncensoredList, withoutUncensored } from '../utils/uncensored';
import UncensoredSection, { HealthLine } from './UncensoredSection';
import UncensoredPage from './UncensoredPage';
import ConfirmDialog from './ConfirmDialog';
import UncensoredMark from './UncensoredMark';
import CloudMark from './CloudMark';
import { placeOf } from '../utils/modelPlace';
import { splitByLanguage } from '../utils/modelLanguage';
import { sentenceParts, cardPlace, namedModels } from '../utils/modelCardLink';
import { lessMotion } from '../utils/chatScroll';
import { isolate } from '../utils/bidi';
import { poorGroupTitle, poorGroupReason } from '../utils/modelLanguageText';
import { durationText, recommendationSentence, hardwareSummary } from '../utils/modelFitText';
import KnotSpinner from './KnotSpinner';

// offline: the privacy switch is not on Connected, so no model is downloaded (models on this PC still work)
// a count that is not known yet: a small turning mark, read out as "Loading…"
function CountLoading() {
  return <span className={styles.countBadge} role="status" aria-label={t('Loading…')}><Loader2 size={11} className={styles.countSpin} aria-hidden="true" /></span>;
}

export default function ModelHubModal({ isOpen, onClose, token, offline = false, currentModel, onModelSelect }) {
  const toast = useToast();
  const [activeTab, setActiveTab] = useState('explore'); // 'installed' | 'explore'
  const [catalog, setCatalog] = useState([]);
  // the uncensored models are not in the list above: they have a closed section of their own at the end
  const [uncensored, setUncensored] = useState([]);
  const [askUncensored, setAskUncensored] = useState(null); // the name of the model the second question is about
  const [readIt, setReadIt] = useState(false);
  const [page, setPage] = useState(false); // the own page "Uncensored" inside this window (a back button leads here again)
  const wasPage = useRef(false);
  const [installedModels, setInstalledModels] = useState([]);
  // how each installed model suits web tasks (desktop app only): { name: 'good' | 'limited' | 'unsuitable' | '' }
  const [webTaskFits, setWebTaskFits] = useState({});
  // false until the first answer of the engine: the counts show "loading" instead of 0 (Portuguese smoke test: "0/0")
  const [loaded, setLoaded] = useState(false);
  const [activeCategory, setActiveCategory] = useState('All');
  const [customModelName, setCustomModelName] = useState('');
  // the model picker: this PC's hardware and the chat and image model recommended for it (engine: /models/hardware)
  const [hardware, setHardware] = useState(null);
  const [recommendation, setRecommendation] = useState(null);
  // the card a model id of the recommendation points to: shown and marked for a moment, never chosen by that click
  const [pointed, setPointed] = useState(null); // { name, n }
  const bodyRef = useRef(null);
  // the models are shared by all accounts: only the administrator installs and deletes them (the engine refuses everyone
  // else). null while unknown, so the buttons do not flash up for an account that may not use them.
  const [canManage, setCanManage] = useState(null);

  // Pull progress state
  const [pullingModel, setPullingModel] = useState(null);
  const [pullProgress, setPullProgress] = useState({
    status: '',
    completed: 0,
    total: 0,
    percent: 0,
    secondsLeft: null
  });

  // a download goes on while the window is closed: the window covers the top bar, and the privacy switch there is what
  // ends a download. So closing is always possible, and the window shows the download again when it is opened.
  const openRef = useRef(isOpen);
  useEffect(() => { openRef.current = isOpen; }, [isOpen]);

  // after the tab and the filter show the card: bring it on the screen, put the keyboard on the card itself (not on
  // its button, so Enter chooses nothing) and mark it for a moment
  useEffect(() => {
    if (!pointed) return undefined;
    const card = [...(bodyRef.current?.querySelectorAll('[data-model-id]') || [])].find((el) => el.dataset.modelId === pointed.name);
    if (card) {
      const group = card.closest('details');
      if (group) group.open = true;
      card.scrollIntoView({ block: 'center', behavior: lessMotion() ? 'auto' : 'smooth' });
      card.focus({ preventScroll: true });
    }
    const timer = setTimeout(() => setPointed(null), 2600);
    return () => clearTimeout(timer);
  }, [pointed]);
  const offlineRef = useRef(offline);
  useEffect(() => { offlineRef.current = offline; }, [offline]);

  const getHeaders = () => ({
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {})
  });

  const loadData = async () => {
    try {
      const [catRes, instRes, hwRes] = await Promise.all([
        fetch(`/api/v1/chat/models/catalog?language=${language()}`, { headers: getHeaders() }),
        fetch(`/api/v1/chat/models/detailed?language=${language()}`, { headers: getHeaders() }),
        fetch(`/api/v1/chat/models/hardware?language=${language()}`, { headers: getHeaders() })
      ]);

      if (catRes.ok) {
        const catData = await catRes.json();
        setCatalog(sortForThisPc(withoutUncensored(catData.catalog)));
        setUncensored(uncensoredList(catData.catalog, catData.gpu_class));
      }

      if (hwRes.ok) {
        const hwData = await hwRes.json();
        setHardware(hwData.hardware || null);
        setRecommendation(hwData.recommendation || null);
        setCanManage(hwData.can_manage === true);
      }

      if (instRes.ok) {
        const instData = await instRes.json();
        setInstalledModels(instData.models || []);
      }
    } catch (err) {
      console.error('Failed to load Model Hub data:', err);
    }
    setLoaded(true);
  };

  useEffect(() => {
    if (isOpen) {
      loadData();
    }
  }, [isOpen]);

  const installedNames = installedModels.map((m) => m.name).join('\n');
  useEffect(() => {
    const bridge = webTaskBridge();
    if (!isOpen || !installedNames || !bridge || typeof bridge.modelFits !== 'function') return undefined;
    let live = true;
    Promise.resolve().then(() => bridge.modelFits(installedNames.split('\n'))).then((r) => { if (live) setWebTaskFits((r && r.fits) || {}); }).catch(() => {});
    return () => { live = false; };
  }, [isOpen, installedNames]);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key !== 'Escape') return;
      if (askUncensored) return; // the question on top answers "no" by itself (ConfirmDialog)
      if (page) setPage(false); // on the own page Escape goes back first, the next one closes the window
      else onClose();
    };
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
      return () => window.removeEventListener('keydown', handleKeyDown);
    }
  }, [isOpen, onClose, page, askUncensored]);

  // closing the window ends the page; coming back from the page puts the focus on the entry card again
  useEffect(() => { if (!isOpen) setPage(false); }, [isOpen]);
  useEffect(() => {
    if (wasPage.current && !page) {
      const entry = document.querySelector('[data-testid="uncensored-entry"]');
      if (entry) entry.focus();
    }
    wasPage.current = page;
  }, [page]);

  // an uncensored model (also one typed in by hand) is installed only after the second question
  const requestInstall = (modelName) => {
    const target = (modelName || '').trim();
    if (!target || offline) return;
    // a model of the closed section typed in by hand on a PC it is not offered to: the same reason as on the page
    if (noneOffered(uncensored) && uncensored.some((m) => m.name.toLowerCase() === target.toLowerCase())) {
      toast.error(t('There is no such model here for computers without a graphics card or with less than 8 GB of graphics memory: the small one we tested gave answers that can endanger life.'));
      return;
    }
    if (isUncensoredName(target)) { setReadIt(false); setAskUncensored(target); return; }
    handlePullModel(target);
  };

  const handlePullModel = async (modelName, acknowledged = false) => {
    const target = modelName.trim();
    if (!target || offline) return;

    setPullingModel(target);
    setPullProgress({ status: t('Starting the download...'), completed: 0, total: 0, percent: 0, secondsLeft: null });
    // the speed comes from this download's own first seconds: no extra request to test it
    const tracker = createDownloadTracker();

    try {
      const response = await fetch('/api/v1/chat/models/pull', {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ model_name: target, acknowledged_uncensored: acknowledged })
      });

      if (!response.ok) {
        const refused = response.status === 403 ? await response.json().catch(() => null) : null;
        throw new Error((refused && engineText(refused.detail)) || `Failed to initiate pull: ${response.statusText}`);
      }

      // throws when Ollama reports an error, and when the download ends without Ollama's final "success"
      await readPull(response.body.getReader(), (data) => {
        // one figure for the whole model: Ollama reports each file of it (a few small ones and one large one)
        tracker.feed(data);
        const sum = tracker.state();

        setPullProgress({
          status: data.status || t('Downloading...'),
          completed: sum.completed,
          total: sum.total,
          percent: sum.percent,
          secondsLeft: sum.secondsLeft
        });
      });

      toast.success(t('Model {model} is installed.', { model: target }));
      // with the window closed the user may be in the middle of a chat: its model stays (the first model is always chosen)
      // an uncensored model is never selected by itself: the user selects it
      if (onModelSelect && !isUncensoredName(target) && (openRef.current || !currentModel)) {
        onModelSelect(target);
      }
      setCustomModelName('');
      await loadData();
    } catch (err) {
      console.error('Pull failed:', err);
      const tooOld = err.need && err.have
        ? t('This model needs Ollama {need} or newer. This computer has Ollama {have}. Please update Ollama (ollama.com/download), then install the model again.', { need: err.need, have: err.have })
        : t('This model needs a newer Ollama. Please update Ollama (ollama.com/download), then install the model again.');
      const reason = err.code === PULL_UNFINISHED ? t('the connection ended before the model was complete')
        : err.code === OLLAMA_TOO_OLD ? tooOld : err.message;
      // ended by the privacy switch: the sentence of the window in the user's language, not the engine's English one
      if (offlineRef.current || /^Fully offline mode is on:/.test(err.message || '')) {
        toast.error(t('Downloading models is off while StarkLLM is fully offline. Models that are already on this computer can be used.'));
      } else {
        toast.error(t('Download failed: {error}', { error: reason }));
      }
    } finally {
      setPullingModel(null);
    }
  };

  const handleDeleteModel = async (modelName) => {
    if (!window.confirm(t('Delete {model}? This frees disk space.', { model: modelName }))) {
      return;
    }

    try {
      const res = await fetch(`/api/v1/chat/models/${encodeURIComponent(modelName)}`, {
        method: 'DELETE',
        headers: getHeaders()
      });

      if (res.ok) {
        toast.success(t('Model {model} is deleted.', { model: modelName }));
        await loadData();
      } else {
        const err = await res.json();
        toast.error(t('Delete failed: {error}', { error: engineText(err.detail) || t('Unknown error') }));
      }
    } catch (err) {
      console.error('Delete failed:', err);
      toast.error(t('Network error while deleting model'));
    }
  };

  if (!isOpen) return null;

  // the catalog of the engine (llm_service.RECOMMENDED) describes its models in English
  const modelDescription = (m) => ({
    'qwen3:4b-instruct': t('Alibaba’s compact Qwen 3 model: fast on the processor or a small graphics card, good with documents and many languages.'),
    'qwen3:8b': t('The medium Qwen 3 model: careful answers from documents, for a graphics card with 12 GB or more.'),
    'qwen3:14b': t('The large Qwen 3 model: the most careful answers of the list, for a graphics card with 16 to 24 GB.'),
    'gemma3:4b': t('Google’s small Gemma 3 model: answers questions about photos, scans and screenshots.'),
    'qwen2.5vl:7b': t('A Qwen image model that reads text in photos and scans well, for a graphics card with 12 GB or more.'),
    'gemma3:12b': t('The larger Gemma 3 model: more careful answers about photos and scans, for a graphics card with 16 GB or more.'),
    'llama3.2:3b': t('Meta’s compact model for fast chat, e-mails and light work with local documents.'),
    'deepseek-r1:8b': t('An open reasoning model, strong in mathematics, logic and analysis.'),
    'qwen2.5-coder:7b': t('A local model for programming, with Python, JavaScript, Go, Rust and more.'),
    'mistral:7b': t('A popular Mistral model that understands long texts and works well with the knowledge base.'),
    'phi3.5:3.8b': t('A small Microsoft model with good reasoning and writing, and fast answers.'),
    'nomic-embed-text:latest': t('The model that turns document passages into vectors for the search of the knowledge base.'),
  }[m.name] || m.description);
  const modelTagline = (m) => ({
    'qwen3:4b-instruct': t('Small and fast, good answers on every computer'),
    'qwen3:8b': t('Balanced quality and speed'),
    'qwen3:14b': t('Careful answers for a large graphics card'),
    'gemma3:4b': t('Reads images, small and fast'),
    'qwen2.5vl:7b': t('Reads images and documents precisely'),
    'gemma3:12b': t('Reads images, for a large graphics card'),
    'llama3.2:3b': t('Very fast and light, for every computer'),
    'deepseek-r1:8b': t('Careful reasoning, step by step'),
    'qwen2.5-coder:7b': t('Writing, fixing and explaining code'),
    'mistral:7b': t('Steady and precise, good with documents'),
    'phi3.5:3.8b': t('Small and efficient, from Microsoft'),
    'nomic-embed-text:latest': t('Precise search of your documents'),
  }[m.name] || m.tagline);
  const categories = ['All', 'General / Fast', 'Reasoning / Math', 'Coding', 'General / RAG', 'Vision', 'Compact', 'Embedding'];
  const categoryLabel = (c) => ({ All: t('All'), 'General / Fast': t('General / Fast'), 'Reasoning / Math': t('Reasoning / Math'), Coding: t('Coding'),
    'General / RAG': t('General / documents'), Vision: t('Images'), Compact: t('Compact'), Embedding: t('Embedding') }[c] || c);
  const inUse = installedModels.find((m) => sameModel(m.name, currentModel));
  const recommendedText = recommendationSentence(recommendation, hardware, inUse && { name: inUse.name, fit: inUse.fit, grade: inUse.language_grade });
  const pcText = hardwareSummary(hardware);
  const linked = namedModels(recommendation, inUse).filter((name) => cardPlace(name, catalog, installedModels));
  const showCard = (name) => {
    const place = cardPlace(name, catalog, installedModels);
    if (!place) return;
    setActiveTab(place.tab);
    if (place.tab === 'explore') setActiveCategory('All');
    setPointed((p) => ({ name: place.name, n: (p?.n || 0) + 1 }));
  };
  // a model id inside a sentence: a link to its card (the id is the link's name; it sits left to right in every language)
  const withCardLinks = (text) => sentenceParts(text, linked).map((part, i) => (part.model
    ? <button key={i} type="button" dir="ltr" className={styles.cardLink} aria-controls="models-list" onClick={() => showCard(part.model)}>{part.model}</button>
    : <React.Fragment key={i}>{part.text}</React.Fragment>));
  const isPointed = (name) => pointed?.name === name;

  const filteredCatalog = activeCategory === 'All' 
    ? catalog 
    : catalog.filter(m => m.category === activeCategory);
  // models that are poor in the user's language stand apart, closed: nobody installs one by mistake
  const { offered, poor } = splitByLanguage(filteredCatalog);

  const catalogCard = (model) => (
    <div key={model.name} data-model-id={model.name} tabIndex={-1} role="group" aria-label={`${model.title} (${model.name})`}
      className={`${styles.card} ${model.recommended ? styles.recommendedCard : ''} ${isPointed(model.name) ? styles.pointedCard : ''}`}>
      <div>
        {model.recommended && (
          <span className={styles.recommendedBadge}>
            <Sparkles size={11} /> {model.recommended === 'vision' ? t('Recommended for images on this computer') : t('Recommended for this computer')}
          </span>
        )}
        <div className={styles.cardTop}>
          <div>
            <h3 className={styles.cardName}>{model.title}</h3>
            {/* the id the recommendation and the chat's model list use */}
            {model.name !== model.title && <code className={styles.cardId} dir="ltr">{model.name}</code>}
          </div>
          {model.is_installed && (
            <span className={styles.installedBadge}>
              <Check size={12} /> {t('Installed')}
            </span>
          )}
        </div>
        <div className={styles.tagline}>{modelTagline(model)}</div>
        <p className={styles.description}>{modelDescription(model)}</p>
        
        <div className={styles.metaRow}>
          <span className={styles.metaBadge}>
            <HardDrive size={11} /> {model.is_installed ? sizeOf(model.size) : t('Download: {size}', { size: sizeOf(model.size) })}
          </span>
        </div>
        <ModelFitBadge fit={model.fit} />
        <ModelLanguageNote grade={model.language_grade} />
        <div style={{ height: 12 }} />
      </div>

      <div className={styles.cardActions}>
        <span className={styles.metaBadge} style={{ textTransform: 'uppercase' }}>
          {categoryLabel(model.category)}
        </span>
        {model.is_installed ? (
          <button 
            className={styles.installBtn}
            onClick={() => {
              if (onModelSelect) onModelSelect(model.name);
              toast.success(t('Now using {model}', { model: model.name }));
              onClose();
            }}
          >
            <CheckCircle2 size={14} /> {t('Select as Active')}
          </button>
        ) : canManage && (
          <button
            className={styles.installBtn}
            onClick={() => handlePullModel(model.name)}
            disabled={!!pullingModel || offline}
            aria-describedby={offline ? 'models-offline' : undefined}
          >
            <Download size={14} /> {t('Install Model')}
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className={styles.overlay} onClick={(e) => e.target === e.currentTarget && onClose()}>
      <DialogBox className={styles.modal} onClose={onClose} closeOnEscape={false}
        labelledBy={page ? undefined : 'dlg-models-title'} label={page ? t('Uncensored models') : undefined}>
        {page ? (
          <UncensoredPage
            models={uncensored}
            canManage={canManage}
            offline={offline}
            busy={pullingModel}
            onInstall={requestInstall}
            onUse={(name) => {
              if (onModelSelect) onModelSelect(name);
              toast.success(t('Now using {model}', { model: name }));
              onClose();
            }}
            onBack={() => setPage(false)}
            onClose={onClose}
          />
        ) : (<>
        {/* Header */}
        <div className={styles.header}>
          <div className={styles.titleGroup}>
            <div className={styles.iconBadge}>
              <Cpu size={22} />
            </div>
            <div>
              <h2 id="dlg-models-title" className={styles.title}>{t('StarkLLM Model Hub')}</h2>
              <p className={styles.subtitle}>{t('Discover, download and manage offline local AI models')}</p>
            </div>
          </div>
          <HelpButton topic="models#hub" label={t('StarkLLM Model Hub')} className={styles.closeBtn} />
          <button 
            className={styles.closeBtn} 
            onClick={onClose} 
            title={t('Close')}
          >
            <X size={18} />
          </button>
        </div>

        {/* Tabs Bar */}
        <div className={styles.tabsBar}>
          <button 
            className={`${styles.tabBtn} ${activeTab === 'explore' ? styles.tabBtnActive : ''}`}
            onClick={() => setActiveTab('explore')}
          >
            <Sparkles size={16} />
            <span>{t('Recommended Models')}</span>
            {loaded ? <span className={styles.countBadge}>{count(catalog.length)}</span> : <CountLoading />}
          </button>
          <button 
            className={`${styles.tabBtn} ${activeTab === 'installed' ? styles.tabBtnActive : ''}`}
            onClick={() => setActiveTab('installed')}
          >
            <HardDrive size={16} />
            <span>{t('Installed Local Models')}</span>
            {loaded ? <span className={styles.countBadge}>{count(installedModels.length)}</span> : <CountLoading />}
          </button>
        </div>

        {/* Modal Body */}
        <div className={styles.body} id="models-list" ref={bodyRef}>
          {/* Active Download Banner */}
          {pullingModel && (
            <div className={styles.progressBanner}>
              <div className={styles.progressHeader}>
                <span className={styles.progressTitle}>
                  <KnotSpinner size={18} />
                  {t('Downloading {model}...', { model: pullingModel })}
                </span>
                <span className={styles.progressPercent}>{count(pullProgress.percent)}%</span>
              </div>
              <div className={styles.progressBarTrack}>
                <div 
                  className={styles.progressBarFill} 
                  style={{ width: `${Math.max(5, pullProgress.percent)}%` }} 
                />
              </div>
              <div className={styles.progressDetail}>
                <span>{pullProgress.status}</span>
                {pullProgress.total > 0 && (
                  <span>
                    {/* the size from the start; the time left only once the first seconds of this download measured the speed */}
                    {pullProgress.secondsLeft == null
                      ? t('{done} of {total}', { done: sizeText(pullProgress.completed, UI_LOCALE), total: sizeText(pullProgress.total, UI_LOCALE) })
                      : t('{done} of {total}, about {time} left', { done: sizeText(pullProgress.completed, UI_LOCALE), total: sizeText(pullProgress.total, UI_LOCALE), time: durationText(pullProgress.secondsLeft) })}
                  </span>
                )}
              </div>
            </div>
          )}

          {(pcText || recommendedText) && (
            <div className={styles.pcBox}>
              {pcText && <div className={styles.pcHardware}>{t('This computer: {hardware}', { hardware: pcText })}</div>}
              {recommendedText && <p className={styles.pcRecommendation}>{withCardLinks(recommendedText)}</p>}
              {recommendation?.vision?.name && (
                <div className={styles.pcHardware}>{withCardLinks(t('For questions about images: {model}', { model: isolate(recommendation.vision.name) }))}</div>
              )}
            </div>
          )}

          {activeTab === 'explore' && offline && (
            <p id="models-offline" className={styles.offlineNote}>
              <WifiOff size={14} aria-hidden="true" />
              <span>{t('Downloading models is off while StarkLLM is fully offline. Models that are already on this computer can be used.')}</span>
            </p>
          )}

          {activeTab === 'explore' && (
            <>
              {canManage === false && (
                <p className={styles.pcHardware}>{t('Ask the administrator of this StarkLLM to install a model. You can choose among the installed ones.')}</p>
              )}

              {/* Custom Model Pull Bar */}
              {canManage && <div className={styles.customPullBox}>
                <input 
                  type="text"
                  placeholder={t('Enter any Ollama model tag (e.g. llama3.1:8b, mistral-nemo, codellama)...')}
                  className={styles.customInput}
                  value={customModelName}
                  onChange={(e) => setCustomModelName(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && requestInstall(customModelName)}
                  disabled={!!pullingModel || offline}
                  aria-describedby={offline ? 'models-offline' : undefined}
                />
                <button 
                  className={styles.pullBtn}
                  onClick={() => requestInstall(customModelName)}
                  disabled={!customModelName.trim() || !!pullingModel || offline}
                  aria-describedby={offline ? 'models-offline' : undefined}
                >
                  <Download size={15} />
                  <span>{t('Pull Model')}</span>
                </button>
              </div>}

              {/* Category Filter Pills */}
              <div className={styles.categoryBar}>
                {categories.map(cat => (
                  <button 
                    key={cat}
                    className={`${styles.catBtn} ${activeCategory === cat ? styles.catBtnActive : ''}`}
                    onClick={() => setActiveCategory(cat)}
                  >
                    {categoryLabel(cat)}
                  </button>
                ))}
              </div>

              {!loaded && <p className={styles.pcHardware} role="status">{t('Loading…')}</p>}
              {/* Catalog Grid */}
              <div className={styles.grid}>
                {offered.map(catalogCard)}
              </div>
              {poor.length > 0 && (
                <details className={styles.poorGroup}>
                  <summary>{poorGroupTitle(language(), count(poor.length))}</summary>
                  <p className={styles.pcHardware}>{poorGroupReason(language())}</p>
                  <div className={styles.grid}>{poor.map(catalogCard)}</div>
                </details>
              )}
              <UncensoredSection models={uncensored} onOpen={() => setPage(true)} />
            </>
          )}

          {activeTab === 'installed' && (
            <div>
              {installedModels.length === 0 ? (
                <div className={styles.emptyState}>
                  <AlertCircle size={36} color="var(--text-muted)" />
                  <p>{t('No models detected in your local Ollama instance.')}</p>
                  <button 
                    className={styles.pullBtn} 
                    style={{ margin: '14px auto 0' }}
                    onClick={() => setActiveTab('explore')}
                  >
                    {t('Browse Recommended Models')}
                  </button>
                </div>
              ) : (
                <div className={styles.grid}>
                  {installedModels.map(m => {
                    const isCurrent = sameModel(currentModel, m.name);
                    return (
                      <div key={m.name} data-model-id={m.name} tabIndex={-1} role="group" aria-label={m.name} className={`${styles.card} ${isPointed(m.name) ? styles.pointedCard : ''}`}>
                        <div>
                          <div className={styles.cardTop}>
                            <h3 className={styles.cardName}>{m.name}<UncensoredMark model={m.name} /><CloudMark place={placeOf(m.name, { [m.name]: m.place })} /></h3>
                            {isCurrent && (
                              <span className={styles.installedBadge}>
                                {t('Active')}
                              </span>
                            )}
                          </div>
                          <div className={styles.metaRow} style={{ marginTop: 10 }}>
                            <span className={styles.metaBadge}>
                              <HardDrive size={12} /> {bytes(m.size)}
                            </span>
                            {m.details?.parameter_size && (
                              <span className={styles.metaBadge}>
                                {m.details.parameter_size}
                              </span>
                            )}
                            {m.details?.quantization_level && (
                              <span className={styles.metaBadge}>
                                {m.details.quantization_level}
                              </span>
                            )}
                            {m.details?.family && (
                              <span className={styles.metaBadge}>
                                {m.details.family}
                              </span>
                            )}
                          </div>
                          <ModelFitBadge fit={m.fit} />
                          <ModelLanguageNote grade={m.language_grade} />
                          <WebTaskFitBadge fit={webTaskFits[m.name]} />
                          <div style={{ height: 12 }} />
                        </div>

                        <div className={styles.cardActions}>
                          <button 
                            className={styles.installBtn}
                            onClick={() => {
                              if (onModelSelect) onModelSelect(m.name);
                              toast.success(t('Now using {model}', { model: m.name }));
                              onClose();
                            }}
                          >
                            <Check size={14} /> {t('Use This Model')}
                          </button>
                          {canManage && (
                            <button
                              className={styles.deleteBtn}
                              onClick={() => handleDeleteModel(m.name)}
                              disabled={!!pullingModel}
                              title={t('Delete model from disk')}
                            >
                              <Trash2 size={14} /> {t('Delete')}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
        </>)}
      </DialogBox>
      {askUncensored && (
        <ConfirmDialog
          title={t('Install an uncensored model?')}
          message={t('{model} answers almost everything, also wrong, harmful or illegal things. You are responsible for what you do with the answers.', { model: uncensored.find((m) => m.name === askUncensored)?.title || askUncensored })}
          confirmLabel={t('Install Model')}
          danger={false}
          confirmDisabled={!readIt}
          onCancel={() => setAskUncensored(null)}
          onConfirm={() => { const name = askUncensored; setAskUncensored(null); handlePullModel(name, true); }}
        >
          <HealthLine onLight />
          <label className={styles.readIt}>
            <input type="checkbox" checked={readIt} onChange={(e) => setReadIt(e.target.checked)} />
            <span>{t('I am an adult, I have read this, and I am responsible for what I do with it.')}</span>
          </label>
        </ConfirmDialog>
      )}
    </div>
  );
}
