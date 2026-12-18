"""AI classification evaluation tests by category (Precision, Recall, F1, False Matches)."""

import json
from collections import defaultdict
from pathlib import Path

from app.models.enums import EmailCategory
from app.schemas.emails import ClassificationOutput
from app.services.classification.provider import DeterministicMockClassifierProvider

FIXTURES_DIR = Path(__file__).resolve().parent.parent.parent / "fixtures"


def test_ai_classification_metrics_by_category() -> None:
    """Evaluate classification precision, recall, F1 per category and false invoice matches."""
    emails = json.loads((FIXTURES_DIR / "emails" / "demo_emails.json").read_text(encoding="utf-8"))
    labels = json.loads(
        (FIXTURES_DIR / "expected" / "email_eval_labels.json").read_text(encoding="utf-8")
    )
    email_by_id = {e["provider_message_id"]: e for e in emails}

    provider = DeterministicMockClassifierProvider()
    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)
    false_invoice_matches = 0

    for label in labels:
        msg = email_by_id[label["provider_message_id"]]
        raw = provider.classify_email(
            sender=msg["sender"],
            subject=msg["subject"],
            body=msg["body"],
        )
        parsed = ClassificationOutput.model_validate_json(raw)
        pred_cat = parsed.category.value
        exp_cat = str(label["expected_category"])

        if pred_cat == exp_cat:
            tp[exp_cat] += 1
        else:
            fp[pred_cat] += 1
            fn[exp_cat] += 1

        if (
            parsed.invoice_reference is not None
            and parsed.invoice_reference != label["expected_invoice_reference"]
        ):
            false_invoice_matches += 1

        if label.get("expected_ambiguous"):
            assert parsed.requires_human_review is True
            assert parsed.invoice_reference is None

    assert false_invoice_matches == 0
    for cat in EmailCategory:
        t = tp[cat.value]
        f_p = fp[cat.value]
        f_n = fn[cat.value]
        if t + f_n == 0:
            continue
        precision = t / (t + f_p) if (t + f_p) else 0.0
        recall = t / (t + f_n) if (t + f_n) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        assert precision >= 0.90, f"Low precision for {cat.value}: {precision}"
        assert recall >= 0.90, f"Low recall for {cat.value}: {recall}"
        assert f1 >= 0.90, f"Low F1 for {cat.value}: {f1}"
