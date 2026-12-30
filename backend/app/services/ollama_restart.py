"""Ollama stopped while StarkLLM is open: started once again, the answer asked for once more (api/chat.py).

Test laptop, A5, 20 Dec 2026 (next1 build): Ollama ended while the app was open. The German app showed the English text
"Error generating response: Could not reach Ollama ..." and left it at that, although the desktop app starts Ollama itself
at its start (desktop/engine.js, ensureOllama: "Starting Ollama..."). Now a chat answer that cannot reach the local Ollama
- starts it the way the start does (Windows: "ollama app.exe" of the user's programs; macOS: the Ollama app with
  "open -g -j", else "ollama serve"; fully offline: OLLAMA_NO_CLOUD=1, desktop/ollama-env.js), waits up to WAIT_SECONDS
  and asks once more;
- never starts a second Ollama: one that answers is left as it is, and only one start is tried per COOLDOWN_SECONDS,
  whatever the number of answers waiting (they share the attempt);
- leaves Ollama alone when StarkLLM does not run it: another address in OLLAMA_BASE_URL, the engine in Docker, a cloud
  model, a server of the user's own (base_url), or STARKLLM_OLLAMA_START=off;
- when it still fails, the user reads in the language of the app what to do (NOTES), never the English error.
Every step is logged."""
import logging
import os
import posixpath
import subprocess
import sys
import threading
import time
from typing import Callable, Iterator, List, Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

WAIT_SECONDS = 30          # the desktop start waits 45 s; a question should not wait that long
POLL_SECONDS = 1.0
COOLDOWN_SECONDS = 120     # one start in this time, however many answers fail
NO_CLOUD = "OLLAMA_NO_CLOUD"
DOCKER_MARK = "/.dockerenv"  # the engine runs in Docker: Ollama is on the host, not StarkLLM's to start
STATUS_STARTING = "ollama_starting"        # the page shows "Starting Ollama ..." (utils/streamStatus.js)

_lock = threading.Lock()
_last_start = 0.0

# what to do when Ollama stays out of reach; the polite form of the app (Sie, vous, usted, Lei, siz)
NOTES = {
    "en": "StarkLLM could not reach Ollama, the program that runs the AI models on this computer, and could not start it again. Please start Ollama yourself or restart StarkLLM, then ask your question again. Your question stays in the chat.",
    "de": "StarkLLM konnte Ollama nicht erreichen, das Programm, das die KI-Modelle auf diesem Computer ausführt, und konnte es auch nicht neu starten. Bitte starten Sie Ollama selbst oder starten Sie StarkLLM neu und stellen Sie Ihre Frage dann noch einmal. Ihre Frage bleibt im Chat erhalten.",
    "es": "StarkLLM no ha podido conectar con Ollama, el programa que ejecuta los modelos de IA en este ordenador, ni volver a iniciarlo. Inicie Ollama usted mismo o reinicie StarkLLM y vuelva a hacer su pregunta. Su pregunta se conserva en el chat.",
    "fr": "StarkLLM n'a pas pu joindre Ollama, le programme qui fait fonctionner les modèles d'IA sur cet ordinateur, ni le redémarrer. Veuillez démarrer Ollama vous-même ou redémarrer StarkLLM, puis posez à nouveau votre question. Votre question reste dans la discussion.",
    "it": "StarkLLM non è riuscito a raggiungere Ollama, il programma che esegue i modelli di IA su questo computer, né a riavviarlo. Avvii Ollama da sé oppure riavvii StarkLLM, poi ripeta la Sua domanda. La Sua domanda resta nella chat.",
    "pt": "O StarkLLM não conseguiu acessar o Ollama, o programa que roda os modelos de IA neste computador, nem reiniciá-lo. Inicie o Ollama você mesmo ou reinicie o StarkLLM e faça sua pergunta de novo. Sua pergunta continua no chat.",
    "ru": "StarkLLM не смог связаться с Ollama — программой, которая запускает модели ИИ на этом компьютере, — и не смог перезапустить ее. Запустите Ollama сами или перезапустите StarkLLM и задайте вопрос еще раз. Ваш вопрос остался в чате.",
    "uk": "StarkLLM не зміг зв’язатися з Ollama — програмою, яка запускає моделі ШІ на цьому комп’ютері, — і не зміг перезапустити її. Запустіть Ollama самостійно або перезапустіть StarkLLM і поставте запитання ще раз. Ваше запитання залишилося в чаті.",
    "hi": "StarkLLM का Ollama से संपर्क नहीं हो सका (यह वह प्रोग्राम है जो इस कंप्यूटर पर AI मॉडल चलाता है) और वह उसे फिर से शुरू भी नहीं कर सका। Ollama को ख़ुद शुरू करें या StarkLLM को फिर से शुरू करें और सवाल दोबारा पूछें। आपका सवाल चैट में ही है।",
    "id": "StarkLLM tidak dapat menghubungi Ollama, program yang menjalankan model AI di komputer ini, dan tidak dapat memulainya ulang. Jalankan Ollama sendiri atau mulai ulang StarkLLM, lalu ajukan pertanyaan Anda lagi. Pertanyaan Anda tetap ada di chat.",
    "tr": "StarkLLM, bu bilgisayarda yapay zekâ modellerini çalıştıran program olan Ollama'ya ulaşamadı ve onu yeniden başlatamadı. Lütfen Ollama'yı kendiniz başlatın veya StarkLLM'i yeniden başlatın, ardından sorunuzu tekrar sorun. Sorunuz sohbette kalır.",
    "zh": "StarkLLM 无法连接 Ollama（在这台电脑上运行 AI 模型的程序），也无法重新启动它。请您自己启动 Ollama，或重新启动 StarkLLM，然后再提问一次。您的问题会保留在对话中。",
    "ja": "StarkLLM は Ollama（このコンピューターで AI モデルを動かすプログラム）に接続できず、再起動もできませんでした。Ollama をご自身で起動するか、StarkLLM を再起動してから、もう一度ご質問ください。ご質問はチャットに残っています。",
    "ar": "\u062a\u0639\u0630\u0651\u0631 \u0639\u0644\u0649 StarkLLM \u0627\u0644\u0648\u0635\u0648\u0644 \u0625\u0644\u0649 Ollama\u060c \u0627\u0644\u0628\u0631\u0646\u0627\u0645\u062c \u0627\u0644\u0630\u064a \u064a\u0634\u063a\u0651\u0644 \u0646\u0645\u0627\u0630\u062c \u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u062d\u0627\u0633\u0648\u0628\u060c \u0648\u0644\u0645 \u064a\u062a\u0645\u0643\u0646 \u0645\u0646 \u0625\u0639\u0627\u062f\u0629 \u062a\u0634\u063a\u064a\u0644\u0647. \u064a\u064f\u0631\u062c\u0649 \u062a\u0634\u063a\u064a\u0644 Ollama \u0628\u0646\u0641\u0633\u0643 \u0623\u0648 \u0625\u0639\u0627\u062f\u0629 \u062a\u0634\u063a\u064a\u0644 StarkLLM\u060c \u062b\u0645 \u0637\u0631\u062d \u0633\u0624\u0627\u0644\u0643 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649. \u0633\u0624\u0627\u0644\u0643 \u0645\u062d\u0641\u0648\u0638 \u0641\u064a \u0627\u0644\u0645\u062d\u0627\u062f\u062b\u0629.",
    "fa": "StarkLLM \u0646\u062a\u0648\u0627\u0646\u0633\u062a \u0628\u0647 Ollama\u060c \u0628\u0631\u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u06a9\u0647 \u0645\u062f\u0644\u200c\u0647\u0627\u06cc \u0647\u0648\u0634 \u0645\u0635\u0646\u0648\u0639\u06cc \u0631\u0627 \u0631\u0648\u06cc \u0627\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u0627\u062c\u0631\u0627 \u0645\u06cc\u200c\u06a9\u0646\u062f\u060c \u0648\u0635\u0644 \u0634\u0648\u062f \u0648 \u0646\u062a\u0648\u0627\u0646\u0633\u062a \u0622\u0646 \u0631\u0627 \u062f\u0648\u0628\u0627\u0631\u0647 \u0631\u0627\u0647\u200c\u0627\u0646\u062f\u0627\u0632\u06cc \u06a9\u0646\u062f. \u0644\u0637\u0641\u0627\u064b Ollama \u0631\u0627 \u062e\u0648\u062f\u062a\u0627\u0646 \u0627\u062c\u0631\u0627 \u06a9\u0646\u06cc\u062f \u06cc\u0627 StarkLLM \u0631\u0627 \u062f\u0648\u0628\u0627\u0631\u0647 \u0631\u0627\u0647\u200c\u0627\u0646\u062f\u0627\u0632\u06cc \u06a9\u0646\u06cc\u062f \u0648 \u0633\u067e\u0633 \u067e\u0631\u0633\u0634 \u062e\u0648\u062f \u0631\u0627 \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u0641\u0631\u0633\u062a\u06cc\u062f. \u067e\u0631\u0633\u0634 \u0634\u0645\u0627 \u062f\u0631 \u06af\u0641\u062a\u06af\u0648 \u0645\u06cc\u200c\u0645\u0627\u0646\u062f.",
}


def _local(url: str) -> bool:
    try:
        return (urlparse(url).hostname or "").lower() in ("127.0.0.1", "localhost", "::1")
    except ValueError:
        return False


def managed(provider: Optional[str], base_url: Optional[str]) -> bool:
    """StarkLLM runs this Ollama itself: the local one, the engine not in Docker, not switched off."""
    from app.core.config import settings
    if (provider or "ollama") != "ollama" or base_url:
        return False
    if os.environ.get("STARKLLM_OLLAMA_START", "").strip().lower() in ("off", "0", "false", "no"):
        return False
    if os.path.exists(DOCKER_MARK):
        return False
    return _local(settings.OLLAMA_BASE_URL)


def command(platform: str = sys.platform, env=None, exists=os.path.exists, offline: bool = False) -> Optional[List[str]]:
    """The command that starts Ollama, as the desktop app's start does it; None when it is not installed here."""
    env = os.environ if env is None else env
    if platform == "win32":
        app = os.path.join(env.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama app.exe")
        return [app] if env.get("LOCALAPPDATA") and exists(app) else None
    if platform == "darwin":
        home = env.get("HOME") or os.path.expanduser("~")
        for app in ("/Applications/Ollama.app", posixpath.join(home, "Applications", "Ollama.app")):
            if exists(posixpath.join(app, "Contents", "MacOS", "Ollama")):
                return ["/usr/bin/open", "-g", "-j"] + (["--env", f"{NO_CLOUD}=1"] if offline else []) + [app]
        folders = [d for d in str(env.get("PATH", "")).split(":") if d.startswith("/")] + ["/usr/local/bin", "/opt/homebrew/bin"]
        for folder in folders:
            if exists(posixpath.join(folder, "ollama")):
                return [posixpath.join(folder, "ollama"), "serve"]
    return None


def reachable() -> bool:
    """Ollama answers on its address (through the network layer, like every other call to Ollama)."""
    from app.core import netguard
    from app.core.config import settings
    try:
        return netguard.get(settings.OLLAMA_BASE_URL.rstrip("/") + "/api/tags", feature="ollama", timeout=2).status_code < 500
    except Exception:
        return False


def _launch(cmd: List[str], offline: bool) -> bool:
    env = dict(os.environ, **({NO_CLOUD: "1"} if offline else {}))
    flags = 0
    if sys.platform == "win32":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        subprocess.Popen(cmd, cwd=os.path.dirname(cmd[0]) or None, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags,
                         start_new_session=sys.platform != "win32")
        return True
    except OSError as e:
        logger.warning(f"Ollama could not be started ({type(e).__name__}: {e})")
        return False


def try_start(*, is_up: Callable[[], bool] = None, launch: Callable[[List[str], bool], bool] = None,
              find: Callable[..., Optional[List[str]]] = None, wait: float = WAIT_SECONDS, sleep=time.sleep,
              now=time.monotonic) -> bool:
    """Ollama answers (again): True. Starts it once when it does not answer and no start was tried in COOLDOWN_SECONDS,
    then waits for it. Answers that fail at the same time share the one attempt."""
    global _last_start
    is_up, launch, find = is_up or reachable, launch or _launch, find or command
    with _lock:
        if is_up():
            logger.info("Ollama answers again: not started a second time")
            return True
        if _last_start and now() - _last_start < COOLDOWN_SECONDS:
            logger.warning("Ollama does not answer; a start was tried a short time ago, not again")
            return False
        _last_start = now()
        from app.core import netguard
        offline = netguard.is_offline()
        cmd = find(offline=offline)
        if not cmd:
            logger.warning("Ollama does not answer and is not installed where StarkLLM starts it")
            return False
        logger.warning("Ollama does not answer during a chat: starting it once, as the start of the app does")
        if not launch(cmd, offline):
            return False
        end = now() + wait
        while now() < end:
            sleep(POLL_SECONDS)
            if is_up():
                logger.info("Ollama answers again after the start")
                return True
        logger.warning(f"Ollama did not answer within {wait:.0f} s of the start")
        return False


def unreachable(e: BaseException) -> bool:
    return getattr(e, "kind", None) == "unreachable"


def once(make: Callable[[], Iterator[str]], provider: Optional[str], base_url: Optional[str],
         on_wait: Callable[[str], None] = None, start: Callable[[], bool] = None) -> Iterator[str]:
    """The model's answer; when the local Ollama cannot be reached before the first piece, it is started once and the
    answer is asked for once more. A second failure goes to the caller as it is."""
    given = False
    try:
        for piece in make():
            given = True
            yield piece
        return
    except Exception as e:
        if given or not unreachable(e) or not managed(provider, base_url):
            raise
        if on_wait:
            on_wait(STATUS_STARTING)
        if not (start or try_start)():
            raise
    logger.info("Ollama started again: the answer is asked for once more")
    yield from make()


def note(e: BaseException, language: Optional[str], provider: Optional[str], base_url: Optional[str]) -> Optional[str]:
    """What the user reads when the local Ollama stays out of reach, in the language of the app; None for other errors."""
    if not unreachable(e) or (provider or "ollama") != "ollama" or base_url:
        return None
    code = str(language or "").strip().lower().replace("_", "-").split("-")[0]
    return NOTES.get(code) or NOTES["en"]
