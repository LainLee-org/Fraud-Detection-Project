"""Payments, analyst review queue, decision log and summary."""
from flask import Blueprint, current_app, jsonify, request

from ..services import risk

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


@bp.post("/payments")
def submit_payment():
    return jsonify(_service().submit(request.get_json(silent=True))), 201


@bp.get("/payments")
def list_payments():
    return jsonify(risk.payments())


@bp.post("/payments/<transaction_id>/pay")
def pay(transaction_id):
    return jsonify(_service().pay(transaction_id, request.get_json(silent=True)))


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
    return jsonify(_service().check_transfer(request.get_json(silent=True)))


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


@bp.get("/log")
def log():
    return jsonify(risk.decision_log())


@bp.get("/summary")
def summary():
    return jsonify(risk.summary())
