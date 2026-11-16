"""Ground an authorized payment fallback in actual bill and wallet reads."""

import math
import re
import unicodedata


def repair_payment_source(action, item, observations):
    """Repair one proposed source, without selecting a bill or creating calls.

    Only the current request can authorize bank fallback. Evidence must come
    from successful reads in this sample and is invalidated by intervening
    wallet/payment actions. The native controller executes and records the
    repaired call under its existing validation, repeat guard and deadline.
    """
    args = action.get("arguments", {})
    if (
        action.get("name") != "bill_payment.pay"
        or not isinstance(args, dict)
        or args.get("source") != "ewallet"
    ):
        return action, None
    request = item.get("request", "")
    if not isinstance(request, str) or any(c in request for c in '"“”«»'):
        return action, None
    original = unicodedata.normalize("NFC", request.casefold())
    text = " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFD", original)
            if not unicodedata.combining(c)
        )
        .replace("đ", "d")
        .split()
    )
    if not re.search(r"\b(?:tra|thanh toan|dong)\b", text):
        return action, None
    if re.search(r"\b(?:đừng|khỏi|chưa|không cần)\b", original):
        return action, None
    if len(re.findall(r"\bkhong du\b", text)) != 1:
        return action, None
    fallback = re.search(
        r"\bvi\b[^.;!?]{0,160}\bkhong du (?:thi )?(?:tra(?: tien| hoa don)?|thanh toan|lay(?: tien)?|tru(?: tien)?|dung)(?: bang| qua| tu| vao)?(?: tai khoan)? ngan hang\b",
        text,
    )
    if not fallback or re.search(
        r"\b(?:khi|neu|dong y|cho phep|xac nhan)\b", text[fallback.end() :]
    ):
        return action, None
    if re.search(r"\bkhong\s+(?:tra|dung|lay|tru|thanh toan)\b", text):
        return action, None
    balance = None
    bills = None
    for call, result in observations:
        if not isinstance(call, dict) or not isinstance(result, dict):
            return action, None
        name = call.get("name", "")
        if name == "ewallet.get_balance":
            balance = result.get("balance") if result.get("ok") is True else None
        elif name.startswith("ewallet.") or name == "bill_payment.pay":
            balance = None
        if name == "bill_payment.list_bills":
            bills = result.get("bills") if result.get("ok") is True else None
        elif name == "bill_payment.pay":
            bills = None
    if not isinstance(bills, list):
        return action, None
    matches = [
        b for b in bills if isinstance(b, dict) and b.get("id") == args.get("bill_id")
    ]
    if len(matches) != 1 or matches[0].get("paid") is not False:
        return action, None
    amount = matches[0].get("amount")
    if not all(
        type(x) in (int, float) and math.isfinite(x) and x >= 0
        for x in (amount, balance)
    ):
        return action, None
    if not 0 <= balance < amount:
        return action, None
    return {"name": action["name"], "arguments": {**args, "source": "bank"}}, {
        "from": "ewallet",
        "to": "bank",
        "balance": balance,
        "amount": amount,
        "source": "current_request_and_actual_observations",
    }
