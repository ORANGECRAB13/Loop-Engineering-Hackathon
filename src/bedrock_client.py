"""src/bedrock_client.py
Minimal Bedrock Converse wrapper used by src/loop.py for both the
"decide the next call" (plan) and "draft the escalation" reasoning
steps. Pinned modelId/region per Task 0's verified-working config.
"""
import boto3

MODEL = "us.anthropic.claude-sonnet-4-6"
REGION = "us-west-2"

_rt = boto3.client("bedrock-runtime", region_name=REGION)


def reason(system: str, user: str) -> str:
    r = _rt.converse(
        modelId=MODEL,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": user}]}],
    )
    return r["output"]["message"]["content"][0]["text"]
