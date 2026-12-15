"""Payments, analyst review queue, decision log and summary."""
from flask import Blueprint, current_app, jsonify, request

from ..services import assistant, risk

bp = Blueprint("payments", __name__)


def _service():
    """Load the model and history on first use."""
    service = current_app.extensions.get("risk")
    if service is None:
        config = current_app.config
        try:
            service = risk.RiskService(
                config["DATASET_DIR"], config["MODEL_DIR"], config["SECRET_KEY"],
                config["THRESHOLD_REVIEW"], config["THRESHOLD_BLOCK"])
        except FileNotFoundError:
            raise risk.PaymentError(
                "Model or data missing. Run scripts/generate_data.py, then "
                "scripts/train_model.py.", 503) from None
        current_app.extensions["risk"] = service
    return service


@bp.errorhandler(risk.PaymentError)
def payment_error(error):
    return jsonify(error="request_error", message=str(error)), error.status


def _guard():
    return current_app.extensions["guard"]


@bp.post("/payments")
def submit_payment():
    data = request.get_json(silent=True)
    if refused := _guard().check_phone(data):
        return refused
    result = _service().submit(data)
    _guard().record_phone(data, result["reasons"])
    return jsonify(result), 201


@bp.get("/payments")
def list_payments():
    return jsonify(risk.payments())


@bp.post("/payments/<transaction_id>/pay")
def pay(transaction_id):
    return jsonify(_service().pay(transaction_id, request.get_json(silent=True)))


@bp.get("/payments/<transaction_id>/case-report")
def case_report(transaction_id):
    """A full record of one payment for an investigation. Read only."""
    return jsonify(_service().case_report(transaction_id))


@bp.post("/payments/<transaction_id>/report")
def report(transaction_id):
    return jsonify(_service().report(transaction_id, request.get_json(silent=True)))


@bp.get("/options")
def options():
    return jsonify(_service().options())


@bp.get("/evaluation")
def evaluation():
    return jsonify(_service().evaluation(request.args.get("method", "qr")))


@bp.post("/transfer/check")
def check_transfer():
    """Destination check before sending a transfer."""
    data = request.get_json(silent=True)
    if refused := _guard().check_phone(data):
        return refused
    result = _service().check_transfer(data)
    _guard().record_phone(data, result["reasons"])
    return jsonify(result)


@bp.post("/qr/decode")
def decode_qr():
    """Read the image in memory; it is not saved."""
    image = request.files.get("image")
    if image is None:
        raise risk.PaymentError("Attach a picture in the 'image' field.")
    return jsonify(_service().read_qr(
        image.filename or "", image.read(), request.form.get("city"),
        request.form.get("payer_id")))


@bp.get("/reviews")
def queue():
    return jsonify(risk.review_queue())


@bp.post("/reviews/<transaction_id>")
def record_review(transaction_id):
    return jsonify(_service().review(transaction_id, request.get_json(silent=True)))


@bp.get("/assistant")
def assistant_status():
    """Whether the AI assistant has a key. Never returns the key."""
    config = current_app.config
    configured = bool(config["AI_API_KEY"])
    return jsonify(configured=configured,
                   provider=assistant.provider_name(config) if configured else None)


@bp.post("/reviews/<transaction_id>/assist")
def assist(transaction_id):
    """A brief, or the answer to one question, about a flagged payment. Advice only."""
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise risk.PaymentError("Send a JSON object.")
    topic, question = data.get("topic"), data.get("question")
    if topic is not None and topic not in assistant.TOPICS:
        raise risk.PaymentError(f"'topic' must be one of: {', '.join(assistant.TOPICS)}.")
    if question is not None:
        if not isinstance(question, str) or topic is not None:
            raise risk.PaymentError("Send either a 'topic' or a text 'question'.")
        question = assistant.clean_question(question)

    case = risk.case_for_assistant(transaction_id)
    config = current_app.config
    template = (assistant.template_answer(case, topic) if topic else assistant.summary(case))
    asked = assistant.TOPICS[topic] if topic else question or "Write a brief of this case."

    name = assistant.provider_name(config)

    def reply(source, text, reason=None):
        used = f"topic: {topic}" if topic else "question" if question else "brief"
        risk.record_assistant_use(transaction_id, f"{used} ({source})")
        return jsonify(source=source, text=text, provider=name if source == "ai" else None,
                       reason=reason)

    if not config["AI_API_KEY"]:
        if question:  # a free question needs the AI service
            return jsonify(source="unavailable", text=(
                "Free questions need the AI assistant, which is not set up. "
                "Use one of the suggested questions."))
        return reply("template", template)
    cache = current_app.extensions.setdefault("assist_cache", {})
    key = (transaction_id, asked)
    if key in cache:
        return reply("ai", cache[key])
    wait = _guard().ai.take(transaction_id)
    if wait:
        if question:
            return jsonify(source="unavailable", text=(
                f"Question limit reached for this case. Try again in {max(1, round(wait / 60))} minutes."))
        return reply("template", template)
    try:
        text = assistant.ask_model(config, assistant.facts_for(case), asked)
    except Exception as error:  # any network or service failure: the template still answers
        reason = assistant.explain_failure(error)
        if question:
            return jsonify(source="unavailable", provider=None, reason=reason,
                           text=f"{reason} Use one of the suggested questions.")
        return reply("template", template, reason)
    cache[key] = text
    return reply("ai", text)


@bp.get("/log")
def log():
    return jsonify(risk.decision_log())


@bp.get("/summary")
def summary():
    return jsonify(risk.summary())
