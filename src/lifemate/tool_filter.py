"""Train-only tool-set retrieval; runtime queries contain only visible input."""

from __future__ import annotations

import collections
import hashlib
import itertools
import json
import math
import re
import unicodedata
from pathlib import Path

from .environment_context import environment_entities


def terms(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())


def feature_text(item, initial_environment):
    """Use explicit input fields; neither labels nor target state can be features."""
    history = [
        {
            k: turn[k]
            for k in ("role", "text", "tool_calls", "tool_results")
            if k in turn
        }
        for turn in item.get("history", [])
    ]
    apps = item["context"]["installed_apps"]
    return " ".join(
        [item["request"]] * 2
        + [json.dumps(history, ensure_ascii=False, sort_keys=True)]
        + sorted(apps)
        + environment_entities(initial_environment, apps)
    )


def available_tools(item, catalog):
    names = {
        name
        for app in item["context"]["installed_apps"].values()
        for name in app.get("tools", [])
    }
    return (names | {"sys.ask_missing_info"}) & set(catalog)


def ngrams(text):
    words = terms(text)
    return words + [a + " " + b for a, b in itertools.pairwise(words)]


def matrix(texts, vocabulary, idf):
    import numpy as np
    from scipy.sparse import csr_matrix

    values, cols, rows = [], [], []
    for i, text in enumerate(texts):
        counts = collections.Counter(ngrams(text))
        for token, count in counts.items():
            j = vocabulary.get(token)
            if j is not None:
                rows.append(i)
                cols.append(j)
                values.append((1 + math.log(count)) * idf[j])
    result = csr_matrix((values, (rows, cols)), shape=(len(texts), len(vocabulary)))
    norm = np.sqrt(result.multiply(result).sum(axis=1)).A1
    return result.multiply((1 / np.maximum(norm, 1e-12))[:, None]).tocsr()


def train_classifier(texts, labels, names):
    """Fixed C=4 balanced one-vs-rest logistic; tune only set size on heldout."""
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import expit

    df = collections.Counter(token for text in texts for token in set(ngrams(text)))
    tokens = sorted((t for t in df if df[t] >= 2), key=lambda t: (-df[t], t))[:12000]
    vocabulary = {t: i for i, t in enumerate(tokens)}
    idf = np.array([math.log((1 + len(texts)) / (1 + df[t])) + 1 for t in tokens])
    x = matrix(texts, vocabulary, idf)
    weights, bias, convergence = [], [], []
    for name in names:
        y = np.array([name in label for label in labels], dtype=float)
        positive = y.sum()
        if positive in (0, len(y)):
            weights.append(np.zeros(x.shape[1]))
            bias.append(-30.0 if positive == 0 else 30.0)
            convergence.append(True)
            continue
        scale = np.where(
            y > 0, len(y) / (2 * positive), len(y) / (2 * (len(y) - positive))
        )

        def objective(parameters, y=y, scale=scale):
            w, b = parameters[:-1], parameters[-1]
            z = x @ w + b
            residual = (expit(z) - y) * scale
            loss = np.sum(scale * (np.logaddexp(0, z) - y * z)) + 0.125 * (w @ w)
            gradient = np.r_[x.T @ residual + 0.25 * w, residual.sum()]
            return loss, gradient

        fit = minimize(
            objective,
            np.zeros(x.shape[1] + 1),
            jac=True,
            method="L-BFGS-B",
            options={"maxiter": 160, "ftol": 1e-8},
        )
        weights.append(fit.x[:-1])
        bias.append(fit.x[-1])
        convergence.append(bool(fit.success))
    return vocabulary, idf, np.array(weights), np.array(bias), convergence


class ToolSetPredictor:
    def __init__(self, examples, catalog, classifier=None):
        self.examples, self.catalog, self.classifier = examples, catalog, classifier
        self.docs = [collections.Counter(terms(row["text"])) for row in examples]
        self.df = collections.Counter(t for doc in self.docs for t in doc)
        self.avglen = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        self.reads = {}
        frequency, pairs = collections.Counter(), collections.Counter()
        for row in examples:
            label = set(row["tools"])
            frequency.update(label)
            pairs.update(
                (a, b)
                for a in label
                for b in label
                if a != b and catalog[b].get("kind") == "read"
            )
        for (a, b), count in pairs.items():
            if count >= 2 and count / frequency[a] >= 0.2:
                self.reads.setdefault(a, set()).add(b)

    def ranks(self, text, allowed, source_id=None):
        query = collections.Counter(terms(text))
        ranked = []
        for row, doc in zip(self.examples, self.docs):
            if row["id"] == source_id:
                continue
            if row["tools"] and not set(row["tools"]) & allowed:
                continue
            norm = 1.2 * (0.25 + 0.75 * sum(doc.values()) / max(self.avglen, 1))
            score = sum(
                count
                * math.log(1 + (len(self.docs) - self.df[t] + 0.5) / (self.df[t] + 0.5))
                * doc[t]
                * 2.2
                / (doc[t] + norm)
                for t, count in query.items()
                if doc[t]
            )
            ranked.append((-score, row["id"], row["tools"]))
        ranked.sort()
        knn = [set(r[2]) & allowed for r in ranked]
        clf = []
        if self.classifier is not None:
            vocab, idf, weights, bias, names = self.classifier
            scores = (matrix([text], vocab, idf) @ weights.T)[0] + bias
            clf = [
                names[i]
                for i in sorted(range(len(names)), key=lambda i: (-scores[i], names[i]))
                if names[i] in allowed
            ]
        return knn, clf

    def select(self, ranks, allowed, method, k=1, m=1):
        if method not in {"knn", "clf", "union"} or k < 1 or m < 1:
            raise ValueError("Invalid tool filter configuration")
        knn, clf = ranks
        selected = {"sys.ask_missing_info"} & allowed
        if method in {"knn", "union"}:
            selected.update(name for group in knn[:k] for name in group)
        if method in {"clf", "union"}:
            if not clf:
                raise ValueError("Classifier weights are required")
            selected.update(clf[:m])
        for name in list(selected):
            selected.update(self.reads.get(name, set()))
        return selected & allowed

    def predict_names(self, item, initial_environment, method, source_id=None):
        config = self.config["per_method"].get(method)
        if config is None:
            raise ValueError("Tool filter method did not pass its heldout gate")
        allowed = available_tools(item, self.catalog)
        ranks = self.ranks(feature_text(item, initial_environment), allowed, source_id)
        return self.select(ranks, allowed, method, config["k"], config["m"])

    @classmethod
    def load(cls, directory, catalog):
        import numpy as np

        directory = Path(directory)
        config = json.loads((directory / "frozen.json").read_text())
        for name, expected in config["files_sha256"].items():
            if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
                raise ValueError("Tool filter bank hash mismatch")
        bank = json.loads((directory / "bank.json").read_text())
        if (
            bank["catalog_sha256"]
            != hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
        ):
            raise ValueError("Tool catalog differs from fitted bank")
        arrays = np.load(directory / "classifier.npz", allow_pickle=False)
        classifier = (
            bank["vocabulary"],
            arrays["idf"],
            arrays["weights"],
            arrays["bias"],
            bank["names"],
        )
        predictor = cls(bank["examples"], catalog, classifier)
        predictor.config = config
        return predictor
