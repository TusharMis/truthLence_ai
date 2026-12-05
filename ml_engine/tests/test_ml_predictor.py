
from ml_engine.src.predictor import predict_statement

def test_predict_statement_returns_valid_label():

    statement = "The government has announced a new education policy."
    subject = "education"
    speaker = "Donald Trump"

    prediction = predict_statement(statement, subject, speaker)

    print("ML Prediction:", prediction)

    valid_labels = {
        "pants-fire",
        "false",
        "barely-true",
        "half-true",
        "mostly-true",
        "true"
    }

    assert prediction in valid_labels
