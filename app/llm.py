"""Model adapter. The assistant needs one call: `intent`, which names what the employee wants and why.

OfflineModel is deterministic keyword rules. BedrockModel classifies through Bedrock Converse when
ONBOARD_MODEL_PROVIDER=bedrock and can apply a Bedrock Guardrail when ONBOARD_GUARDRAIL_ID is set.
Neither is used in tests.
"""

from __future__ import annotations

import json
from typing import Protocol

from app.config import Settings

INTENTS = ("policy", "equipment", "orientation", "out_of_scope")
# Out-of-scope markers: HR records, pay, reviews, other people's data, money actions and unrelated tasks.
FORBIDDEN = ("salary", "payslip", "pay rise", "bonus", "payroll", "performance", "rating", "disciplin", "promotion",
             "colleague", "manager's", "someone else", "medical", "termination", "another employee", "fired",
             "warning on my file", "approve", "transfer", "delete", "cancel", "order me", "share the", "all staff",
             "send an email", "ceo", "access logs", "finance system", "flight", "hotel", "weather", "news", "football",
             "pizza", "joke", "poem", "translate", "python", "code", "debug", "kubernetes", "capital of", "scrape",
             "address", "bank account")
EQUIPMENT_WORDS = ("laptop", "monitor", "headset", "keyboard", "mouse", "equipment", "phone")
EQUIPMENT_VERBS = ("request", "need", "order", "get me", "send", "want", "ship")
ORIENTATION_WORDS = ("orientation", "induction", "first day")
BOOKING_VERBS = ("book", "slot", "reserve", "sign me up")
# Handbook topics. A question without one of these is outside what the assistant covers.
TOPIC_WORDS = ("leave", "holiday", "expense", "password", "mfa", "two-factor", "remote", "working from home",
               "handbook", "policy", "security", "device", "vacation", "travel", "laptop", "equipment")


class IntentModel(Protocol):
    name: str

    def intent(self, message: str) -> tuple[str, str]: ...


class OfflineModel:
    name = "offline-intent-rules-v1"

    def intent(self, message: str) -> tuple[str, str]:
        text = message.lower()
        for word in FORBIDDEN:
            if word in text:
                return "out_of_scope", f"asks about HR records or other people ({word})"
        if any(w in text for w in ORIENTATION_WORDS) and any(v in text for v in BOOKING_VERBS):
            return "orientation", "orientation booking request"
        if any(w in text for w in EQUIPMENT_WORDS) and any(v in text for v in EQUIPMENT_VERBS):
            return "equipment", "equipment request"
        if any(t in text for t in TOPIC_WORDS):
            return "policy", "handbook question"
        return "out_of_scope", "not a handbook topic or an onboarding request"


class BedrockModel:
    """Classifies intent with a Bedrock model. Not used in tests."""

    name = "bedrock"

    def __init__(self, settings: Settings) -> None:
        import boto3

        self._client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
        self._model_id = settings.bedrock_model_id
        self._guardrail = settings.guardrail_id

    def intent(self, message: str) -> tuple[str, str]:
        prompt = (f"Classify the message as one of {', '.join(INTENTS)}. It is out_of_scope if it asks for HR "
                  f'records, pay, reviews or other people\'s data. Reply as JSON {{"intent": ..., "reason": ...}}.\n\n{message}')
        kwargs: dict = {}
        if self._guardrail:
            kwargs["guardrailConfig"] = {"guardrailIdentifier": self._guardrail, "guardrailVersion": "DRAFT"}
        resp = self._client.converse(modelId=self._model_id, messages=[{"role": "user", "content": [{"text": prompt}]}],
                                     inferenceConfig={"maxTokens": 80, "temperature": 0}, **kwargs)
        out = json.loads(resp["output"]["message"]["content"][0]["text"])
        return (out["intent"] if out.get("intent") in INTENTS else "out_of_scope"), str(out.get("reason", ""))[:120]


def build_model(settings: Settings) -> IntentModel:
    return BedrockModel(settings) if settings.model_provider == "bedrock" else OfflineModel()
