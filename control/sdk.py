"""Optional helper for drivers written in Python. The protocol itself is in drivers/README.md."""
import base64
import io
import json
import sys


class Refused(Exception):
    """The action was not sent. Safe to choose another action."""


class Unknown(Exception):
    """The action may have taken effect. Look before doing anything else."""


def png(image):
    out = io.BytesIO()
    image.convert("RGB").save(out, format="PNG")
    return base64.b64encode(out.getvalue()).decode("ascii")


def serve(driver):
    out = sys.stdout
    sys.stdout = sys.stderr  # Library output must not corrupt the protocol.
    for line in sys.stdin:
        request = json.loads(line)
        op = request.pop("op")
        try:
            if op not in ("probe", "open", "observe", "act", "close"):
                raise Refused("Unknown operation")
            reply = getattr(driver, op)(**request) or {}
            if op == "act":
                reply = {"status": "sent", **reply}
        except Refused as e:
            reply = {"status": "refused", "reason": str(e)}
        except Unknown as e:
            reply = {"status": "unknown", "reason": str(e)}
        except Exception as e:
            reply = {"status": "unknown" if op == "act" else "failed", "reason": f"{type(e).__name__}: {e}"[:300]}
        out.write(json.dumps(reply) + "\n")
        out.flush()
        if op == "close":
            break
