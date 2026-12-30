"""The 2.10 embedding test (eval/retrieval/same_lang.py): a "+p" model gets the prefixes of its model card on questions
and passages, the plain name gets the text as the engine sends it."""
import importlib.util
import pathlib

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "eval" / "retrieval" / "same_lang.py"


@pytest.fixture(scope="module")
def same_lang():
    spec = importlib.util.spec_from_file_location("same_lang_prompts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeService:
    def __init__(self):
        self.asked = []

    def generate_embeddings(self, model, prompt, *a, **k):
        self.asked.append((model, prompt))
        return [0.0]

    def generate_embeddings_batch(self, model, prompts):
        self.asked.extend((model, p) for p in prompts)
        return [[0.0]] * len(prompts)


def test_prefixes_only_for_a_plus_p_model(same_lang):
    service = FakeService()
    same_lang.with_prompts(service)
    service.generate_embeddings("embeddinggemma", "Wann endet der Vertrag?")
    service.generate_embeddings("embeddinggemma+p", "Wann endet der Vertrag?")
    service.generate_embeddings_batch("qwen3-embedding:0.6b+p", ["Clause 4"])
    service.generate_embeddings("qwen3-embedding:0.6b+p", "rent?")
    assert service.asked == [("embeddinggemma", "Wann endet der Vertrag?"),
                             ("embeddinggemma", "task: search result | query: Wann endet der Vertrag?"),
                             ("qwen3-embedding:0.6b", "Clause 4"),
                             ("qwen3-embedding:0.6b", same_lang.PROMPTS["qwen3-embedding"][0] + "rent?")]


def test_an_unknown_model_with_prefixes_is_refused_and_every_pack_language_is_tested(same_lang):
    with pytest.raises(SystemExit):
        same_lang.prompts_of("bge-m3+p")
    packs = {p.name for p in same_lang.PACKS.iterdir() if p.is_dir()}
    assert set(same_lang.LANGS) == packs
