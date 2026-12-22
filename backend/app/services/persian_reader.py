"""Persian letters -> sounds, with the "ezafe" (the short -e that joins two words and is not written): persian-g2p-tiny
(Mehdi Allahyari, MIT), computed with numpy alone from the file on the model's own page. The model is a small T5 that
reads bytes: two layers that look at the text, two that write the sounds, one sign after the other.

The sounds are written in letters: A = long a, S = sh, C = ch, Z = zh, ? = glottal stop, "-e" / "-ye" = ezafe.
"""
import json
import struct

import numpy as np

WIDTH, HEADS, BUCKETS, FAR = 512, 6, 32, 128        # config.json of the model
END, FIRST = 1, 3                                   # the sign for the end; a byte b is written as b + FIRST
MAX_BYTES, MAX_SOUNDS = 480, 400


def weights(path):
    """The tables of a .safetensors file: a header in JSON, then plain numbers."""
    with open(path, "rb") as f:
        header = json.loads(f.read(struct.unpack("<Q", f.read(8))[0]))
        data = f.read()
    found = {}
    for name, entry in header.items():
        if name != "__metadata__":
            if entry["dtype"] != "F32":
                raise ValueError(f"{name}: {entry['dtype']} is not expected")
            start, end = entry["data_offsets"]
            found[name] = np.frombuffer(data[start:end], dtype="<f4").reshape(entry["shape"])
    return found


def _buckets(distance, both_ways):
    """T5: near distances have a number each, far ones share one."""
    count, offset = BUCKETS, 0
    if both_ways:
        count //= 2
        offset = np.where(distance > 0, count, 0)
        distance = np.abs(distance)
    else:
        distance = np.maximum(-distance, 0)
    exact = count // 2
    far = exact + (np.log(np.maximum(distance, 1) / exact) / np.log(FAR / exact) * (count - exact)).astype(int)
    return offset + np.where(distance < exact, distance, np.minimum(far, count - 1))


def _gelu(x):
    return 0.5 * x * (1 + np.tanh(0.7978845608028654 * (x + 0.044715 * x * x * x)))


class Reader:
    def __init__(self, path):
        self.w = weights(path)

    def _norm(self, x, name):
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-6) * self.w[name + ".weight"]

    def _split(self, x, name):
        """(steps, width) -> (heads, steps, part)"""
        y = x @ self.w[name + ".weight"].T
        return y.reshape(len(x), HEADS, -1).transpose(1, 0, 2)

    def _look(self, q, k, v, name, bias=0.0):
        score = q @ k.transpose(0, 2, 1) + bias
        score = np.exp(score - score.max(-1, keepdims=True))
        score /= score.sum(-1, keepdims=True)
        return (score @ v).transpose(1, 0, 2).reshape(q.shape[1], -1) @ self.w[name + ".o.weight"].T

    def _bias(self, part, here, there):
        table = self.w[f"{part}.block.0.layer.0.SelfAttention.relative_attention_bias.weight"]
        return table[_buckets(there[None, :] - here[:, None], part == "encoder")].transpose(2, 0, 1)

    def _forward(self, x, layer):
        y, name = self._norm(x, layer + ".layer_norm"), layer + ".DenseReluDense."
        return x + (_gelu(y @ self.w[name + "wi_0.weight"].T) * (y @ self.w[name + "wi_1.weight"].T)) @ self.w[name + "wo.weight"].T

    def _read(self, ids):
        x, places = self.w["shared.weight"][ids], np.arange(len(ids))
        bias = self._bias("encoder", places, places)
        for n in (0, 1):
            layer = f"encoder.block.{n}.layer."
            name, y = layer + "0.SelfAttention", self._norm(x, layer + "0.layer_norm")
            x = x + self._look(*(self._split(y, f"{name}.{p}") for p in "qkv"), name, bias)
            x = self._forward(x, layer + "1")
        return self._norm(x, "encoder.final_layer_norm")

    def scores(self, ids):
        """Yields the scores of the next sign; send() the sign that was taken."""
        text = self._read(ids)
        seen = [[self._split(text, f"decoder.block.{n}.layer.1.EncDecAttention.{p}") for p in "kv"] for n in (0, 1)]
        before = [[np.zeros((HEADS, 0, self.w[f"decoder.block.{n}.layer.0.SelfAttention.k.weight"].shape[0] // HEADS), np.float32)] * 2
                  for n in (0, 1)]
        sign, step = 0, 0
        while True:
            x = self.w["shared.weight"][[sign]]
            bias = self._bias("decoder", np.array([step]), np.arange(step + 1))
            for n in (0, 1):
                layer = f"decoder.block.{n}.layer."
                name, y = layer + "0.SelfAttention", self._norm(x, layer + "0.layer_norm")
                before[n] = [np.concatenate((old, self._split(y, f"{name}.{p}")), axis=1) for old, p in zip(before[n], "kv")]
                x = x + self._look(self._split(y, name + ".q"), *before[n], name, bias)
                name, y = layer + "1.EncDecAttention", self._norm(x, layer + "1.layer_norm")
                x = x + self._look(self._split(y, name + ".q"), *seen[n], name)
                x = self._forward(x, layer + "2")
            sign = yield (self._norm(x, "decoder.final_layer_norm") @ self.w["lm_head.weight"].T)[0]
            step += 1

    def __call__(self, text):
        ids = [b + FIRST for b in text.encode("utf-8")[:MAX_BYTES]] + [END]
        signs, scores = [], self.scores(ids)
        best = int(next(scores).argmax())
        while best != END and len(signs) < MAX_SOUNDS:
            signs.append(best)
            best = int(scores.send(best).argmax())
        return bytes(s - FIRST for s in signs if FIRST <= s < 256 + FIRST).decode("utf-8", "ignore").strip()
