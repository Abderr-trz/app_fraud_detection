"""
Initialisation de la base de données
"""
import sqlite3
import pandas as pd
import yaml
import uuid

def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

def create_database():
    """Crée les tables"""
    config = load_config()
    conn = sqlite3.connect(config['paths']['database'])
    cursor = conn.cursor()
    
    print("💾 Création des tables...")
    
    # Table transactions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT UNIQUE,
            time REAL,
            amount REAL,
            class INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Table predictions temps réel
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS realtime_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT,
            time REAL,
            amount REAL,
            prediction INTEGER,
            probability REAL,
            is_fraud BOOLEAN,
            latency_ms REAL,
            model_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Table historique
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS historical_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date DATE,
            total_transactions INTEGER,
            total_frauds INTEGER,
            fraud_rate REAL,
            avg_amount REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()
    
    print("✅ Tables créées")

def load_initial_data():
    """Charge les données initiales"""
    config = load_config()
    conn = sqlite3.connect(config['paths']['database'])
    
    print("📥 Chargement des données initiales...")
    
    # Charger un échantillon
    df = pd.read_csv(config['paths']['data']['train']).head(5000)
    
    # Créer transaction_id
    # Utiliser des identifiants uniques pour éviter les collisions lors de ré-exécutions
    df['transaction_id'] = [f"TXN_{uuid.uuid4().hex}" for _ in range(len(df))]
    
    # Sélectionner colonnes
    target = load_config()['data'].get('target_column', 'Class')
    # Si les colonnes standard ne sont pas présentes, tenter le schéma nouveau dataset
    time_col = 'Time' if 'Time' in df.columns else 'step'
    amount_col = 'Amount' if 'Amount' in df.columns else 'amount'
    df_insert = df[['transaction_id', time_col, amount_col, target]]
    df_insert.columns = ['transaction_id', 'time', 'amount', 'class']
    
    # Éviter d'insérer des doublons si la table contient déjà des données
    try:
        existing_ids = pd.read_sql_query("SELECT transaction_id FROM transactions", conn)
        if not existing_ids.empty:
            before = len(df_insert)
            df_insert = df_insert[~df_insert['transaction_id'].isin(existing_ids['transaction_id'])]
            after = len(df_insert)
            if before != after:
                print(f"ℹ️ {before - after} transactions ignorées (doublons déjà présents)")
    except Exception:
        # Si la table est vide ou la requête échoue, on continue l'insertion
        pass

    # Insérer
    if not df_insert.empty:
        df_insert.to_sql('transactions', conn, if_exists='append', index=False)
    else:
        print("ℹ️ Aucune nouvelle transaction à insérer")
    
    conn.close()
    
    print(f"✅ {len(df_insert):,} transactions chargées")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("💾 INITIALISATION BASE DE DONNÉES")
    print("="*60 + "\n")
    
    create_database()
    load_initial_data()
    
    print("\n" + "="*60 + "\n")
