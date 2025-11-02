import os
import sys
import yaml


def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)


def test_consumer_prediction_pipeline():
    # S'assurer que le dossier racine du projet est dans sys.path
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    # Import tardif pour ne pas charger Kafka au module import
    from kafka_streaming.consumer import FraudConsumer

    cfg = load_config()
    consumer = FraudConsumer()

    # Construire une transaction factice conforme au schéma
    txn = {
        'transaction_id': 'TXN_TEST_0001',
        'timestamp': 0,
        'time': 0.0,
        'amount': 123.45,
        'features': {
            'step': 1,
            'amount': 123.45,
            'oldbalanceOrg': 1000.0,
            'newbalanceOrig': 876.55,
            'oldbalanceDest': 200.0,
            'newbalanceDest': 323.45,
            'type': 'TRANSFER',
        }
    }

    # Préparer les features et prédire
    X = consumer.prepare_features(txn)
    assert X.shape[0] == 1, "Une seule ligne attendue"
    pred, proba, latency = consumer.predict(txn)

    # Vérifications de base
    assert pred in (0, 1), "La prédiction doit être binaire"
    assert 0.0 <= proba <= 1.0, "La probabilité doit être dans [0,1]"
    assert latency >= 0, "La latence doit être non négative"