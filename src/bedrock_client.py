"""src/bedrock_client.py
Minimal Bedrock Converse wrapper used by src/loop.py for both the
"decide the next call" (plan) and "draft the escalation" reasoning
steps. Pinned modelId/region per Task 0's verified-working config.

Review fix (Finding 2): converse() calls are unguarded network calls to a
third-party service -- Task 3's own acceptance run hit a real ~25-minute
ResourceNotFoundException ("use case details ... not been submitted") on
first contact. reason() now retries transient failures with exponential
backoff and raises a typed BedrockUnavailable after exhausting retries, so
callers can degrade gracefully instead of crashing or silently hanging.

Task 6 (Finding: fan-out needs a cheap model without touching loop.py):
reason() gained an optional `model` param, and -- since existing callers
(src/loop.py, src/run_learns.py) call reason(system, user) with no model
kwarg and are not to be modified -- also consults the GREENLIGHT_MODEL env
var as a process-wide override, checked at CALL time (not import time) so
a caller like src/fanout.py can set it once for its whole process. Neither
mechanism changes any existing caller's behavior: no model kwarg and no
env var set (today's default) still resolves to MODEL (sonnet-4-6).
Precedence: explicit `model` arg > GREENLIGHT_MODEL env var > MODEL.
"""
import os
import time

import boto3
from botocore.exceptions import BotoCoreError, ClientError

MODEL = "us.anthropic.claude-sonnet-4-6"
REGION = "us-west-2"

# Exponential backoff between retries of a transient failure: 2s, 4s, 8s.
# Up to 3 retries -> up to 4 total attempts.
_RETRY_DELAYS_S = (2, 4, 8)

# ClientError codes treated as transient (worth retrying).
_TRANSIENT_ERROR_CODES = {
    "ThrottlingException",
    "TooManyRequestsException",
    "ServiceUnavailableException",
    "ModelTimeoutException",
    "InternalServerException",
}

_rt = boto3.client("bedrock-runtime", region_name=REGION)


class BedrockUnavailable(Exception):
    """Raised by reason() when Bedrock's converse API could not be reached
    or did not respond successfully after exhausting retries. Callers
    should catch this and degrade to a human escalation, never let it
    surface as a bare traceback."""


def _is_transient(exc: Exception) -> bool:
    if isinstance(exc, ClientError):
        error = exc.response.get("Error", {}) if hasattr(exc, "response") else {}
        code = error.get("Code", "")
        message = error.get("Message", "")
        if code in _TRANSIENT_ERROR_CODES:
            return True
        # The specific gate Task 3 actually hit: the model/account isn't
        # provisioned yet ("Model use case details have not been
        # submitted..."), which is transient -- it clears once the account
        # finishes provisioning, not something a retry-agnostic caller
        # should treat as a hard failure. A ResourceNotFoundException for a
        # genuinely wrong modelId would NOT match this message and is
        # correctly left non-transient.
        if code == "ResourceNotFoundException" and "use case details" in message.lower():
            return True
        return False
    # botocore-level connection/timeout errors (ReadTimeoutError,
    # ConnectTimeoutError, EndpointConnectionError, etc.) are all
    # BotoCoreError subclasses and are all transient.
    if isinstance(exc, BotoCoreError):
        return True
    return False


def reason(system: str, user: str, model: str | None = None) -> str:
    effective_model = model or os.environ.get("GREENLIGHT_MODEL") or MODEL
    last_exc: Exception | None = None
    attempts = len(_RETRY_DELAYS_S) + 1  # 1 initial try + 3 retries
    for attempt in range(attempts):
        try:
            r = _rt.converse(
                modelId=effective_model,
                system=[{"text": system}],
                messages=[{"role": "user", "content": [{"text": user}]}],
            )
            return r["output"]["message"]["content"][0]["text"]
        except Exception as exc:  # noqa: BLE001 -- deliberately broad, see BedrockUnavailable
            last_exc = exc
            is_last_attempt = attempt == attempts - 1
            if is_last_attempt or not _is_transient(exc):
                break
            time.sleep(_RETRY_DELAYS_S[attempt])

    raise BedrockUnavailable(
        f"Bedrock converse failed after {attempt + 1} attempt(s): "
        f"{last_exc!r}"
    ) from last_exc
