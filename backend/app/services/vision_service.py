import base64
import logging
import os
import threading
import time

from app.services import garbled_ocr, picture_model, picture_text
from app.services.llm_service import llm_service, LLMBackendError, ModelNotFoundError
from app.services.ocr_service import TRANSCRIBE_PROMPT
from app.core.config import settings

logger = logging.getLogger(__name__)

PULL_RETRY_SECONDS = 300
PAGE_TOKENS = 3000  # a full page of text

class VisionService:
    def __init__(self):
        self.vision_model = settings.DEFAULT_VISION_MODEL
        self._pull_lock = threading.Lock()
        self._pull_failed = None  # (message, time) of the last failed download

    def _download_model(self):
        """The desktop app installs only the text and embedding models, so the vision model is downloaded the
        first time an image or scanned page needs it (found on Windows, 8 Nov 2026: every image failed
        with "model 'llava' not found"). One download at a time; after a failed download the next try waits 5 minutes."""
        with self._pull_lock:
            if self._pull_failed and time.monotonic() - self._pull_failed[1] < PULL_RETRY_SECONDS:
                raise ModelNotFoundError(self._pull_failed[0])
            installed = llm_service.get_available_models()
            if any(m == self.vision_model or m == f"{self.vision_model}:latest" for m in installed):
                return
            logger.info(f"Vision: downloading model '{self.vision_model}' for image indexing")
            try:
                llm_service.pull_model(self.vision_model)
            except Exception as e:
                message = (
                    f"The image model '{self.vision_model}' is not installed and could not be downloaded ({e}). "
                    f"Run 'ollama pull {self.vision_model}', then re-index the file."
                )
                self._pull_failed = (message, time.monotonic())
                raise ModelNotFoundError(message) from e
            self._pull_failed = None
            logger.info(f"Vision: model '{self.vision_model}' installed")

    def generate_image_description(self, image_path: str, prompt: str = None) -> str:
        """
        Takes an image path and uses the best vision model of this PC (picture_model.for_reading) to generate a highly detailed textual description
        to be embedded into the vector database. Allows for an optional custom prompt.

        The words of a page (TRANSCRIBE_PROMPT) are not asked of a model that hardly reads writing, and none is downloaded
        for it: WeakPictureModel says which model would read them.
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at {image_path}")
            
        model, known = picture_model.for_reading(self.vision_model)
        weak = known and picture_model.hardly_reads(model)
        if weak and prompt == TRANSCRIBE_PROMPT:
            raise self._hardly_reads(model)
        with open(image_path, "rb") as img_file:
            img_b64 = base64.b64encode(img_file.read()).decode("utf-8")
            
        default_prompt = "Describe this image in detail. Focus on the main subjects, actions, text, and overall context."
        
        messages = [
            {
                "role": "user",
                "content": prompt if prompt else default_prompt,
                "images": [img_b64]
            }
        ]
        
        # reading a page: the same picture gives the same text, and a model that repeats itself comes to an end
        more = {"options": {"temperature": 0, "num_predict": PAGE_TOKENS}} if prompt else {}
        try:
            try:
                response = llm_service.generate_chat(model, messages, stream=False, **more)
            except ModelNotFoundError:
                self._download_model()
                response = llm_service.generate_chat(self.vision_model, messages, stream=False, **more)
        except LLMBackendError as e:
            if e.kind == "empty_answer":
                return ""  # nothing to describe (e.g. a blank page); callers skip empty descriptions
            raise
        text = response.get("message", {}).get("content", "")
        if weak and prompt and picture_text.described_not_copied(text, transcribe=False):
            raise self._hardly_reads(model)  # "a letter, but the text is not legible"
        return text

    @staticmethod
    def _hardly_reads(model: str) -> garbled_ocr.WeakPictureModel:
        logger.warning(f"Vision: the picture model '{model}' hardly reads writing")
        return garbled_ocr.WeakPictureModel(model, picture_model.recommended()["name"])

    def nothing_read(self) -> None:
        """Called when a picture gave no text at all: raises the reason when the model here hardly reads writing."""
        model, known = picture_model.for_reading(self.vision_model)
        if known and picture_model.hardly_reads(model):
            raise self._hardly_reads(model)

vision_service = VisionService()
