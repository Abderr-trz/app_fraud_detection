import sqlite3
import pandas as pd
import yaml


def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)


def inspect_database():
    cfg = load_config()
    db_path = cfg['paths']['database']
    print(f"DB: {db_path}")

    conn = sqlite3.connect(db_path)
    tables = ['realtime_predictions', 'transactions', 'historical_data']
    for t in tables:
        try:
            cnt = pd.read_sql_query(f"SELECT COUNT(*) as c FROM {t}", conn).iloc[0]['c']
            print(f"{t}: {cnt} rows")
        except Exception as e:
            print(f"{t}: error {e}")

    print("\nDernières prédictions:")
    try:
        df = pd.read_sql_query(
            """
            SELECT transaction_id, amount, prediction, probability, is_fraud, latency_ms, created_at
            FROM realtime_predictions
            ORDER BY created_at DESC
            LIMIT 5
            """,
            conn,
        )
        if len(df) > 0:
            print(df.to_string(index=False))
        else:
            print("Aucune donnée dans realtime_predictions.")
    except Exception as e:
        print(f"Erreur lecture dernières prédictions: {e}")

    conn.close()


if __name__ == "__main__":
    inspect_database()