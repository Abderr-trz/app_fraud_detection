"""
Consommateur Kafka - Détecte les fraudes en temps réel
"""
from kafka import KafkaConsumer, KafkaProducer
import json
import joblib
import numpy as np
import sqlite3
import time
import yaml
import pandas as pd

def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

class FraudConsumer:
    """Consommateur et détecteur de fraudes"""
    
    def __init__(self):
        self.config = load_config()
        
        # Kafka
        self.consumer = KafkaConsumer(
            self.config['kafka']['topics']['transactions'],
            bootstrap_servers=self.config['kafka']['bootstrap_servers'],
            value_deserializer=lambda v: json.loads(v.decode('utf-8')),
            auto_offset_reset='latest'
        )
        
        self.producer = KafkaProducer(
            bootstrap_servers=self.config['kafka']['bootstrap_servers'],
            value_serializer=lambda v: json.dumps(v).encode('utf-8')
        )
        
        # Modèle
        self.model = joblib.load(self.config['paths']['models']['best'])
        # Prétraitement (nouveau) ou fallback scaler
        self.preprocess = None
        try:
            self.preprocess = joblib.load('models/preprocess.pkl')
        except Exception:
            try:
                self.scaler = joblib.load('models/scaler.pkl')
            except Exception:
                self.scaler = None
        # Seuil de décision (pour données très déséquilibrées)
        self.threshold = self.config.get('models', {}).get('inference_threshold', 0.5)
        
        # Stats
        self.stats = {'processed': 0, 'frauds': 0, 'start_time': time.time()}
        # Buffer pour écriture data lake
        self.datalake_buffer = []
        storage = self.config.get('storage', {}).get('data_lake', {})
        self.datalake_root = storage.get('root', 'data/lake')
        self.datalake_format = storage.get('format', 'parquet')
    
    def prepare_features(self, transaction):
        """Prépare les features (schéma configurable)"""
        num_cols = self.config['data'].get('features', {}).get('numeric', [])
        cat_cols = self.config['data'].get('features', {}).get('categorical', [])

        # Construire DataFrame brut selon les colonnes attendues
        row = {}
        # Numériques
        for col in num_cols:
            if col == 'step':
                row[col] = float(transaction.get('features', {}).get('step', transaction.get('time', 0.0)))
            elif col == 'amount':
                row[col] = float(transaction.get('features', {}).get('amount', transaction.get('amount', 0.0)))
            else:
                row[col] = float(transaction.get('features', {}).get(col, 0.0))
        # Catégorielles
        for col in cat_cols:
            row[col] = str(transaction.get('features', {}).get(col, 'UNKNOWN'))

        X_raw = pd.DataFrame([row], columns=num_cols + cat_cols)

        # Appliquer le pipeline de prétraitement si disponible
        if self.preprocess is not None:
            X_t = self.preprocess.transform(X_raw)
            try:
                feature_names = self.preprocess.get_feature_names_out()
            except Exception:
                feature_names = [f'f{i}' for i in range(X_t.shape[1])]
            return pd.DataFrame(X_t, columns=feature_names)
        elif self.scaler is not None:
            X_scaled = self.scaler.transform(X_raw)
            return pd.DataFrame(X_scaled, columns=X_raw.columns)
        else:
            # Pas de prétraitement — utiliser brut
            return X_raw
    
    def predict(self, transaction):
        """Fait une prédiction"""
        start = time.time()
        
        # Préparer features transformées
        X = self.prepare_features(transaction)
        
        # Prédire et appliquer un seuil de décision configurable
        proba = self.model.predict_proba(X)[0][1]
        prediction = int(proba >= self.threshold)
        probability = float(proba)
        
        latency = (time.time() - start) * 1000
        
        return prediction, probability, latency
    
    def save_to_database(self, transaction, prediction, probability, latency):
        """Sauvegarde dans la base"""
        conn = sqlite3.connect(self.config['paths']['database'])
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO realtime_predictions 
            (transaction_id, time, amount, prediction, probability, 
             is_fraud, latency_ms, model_name)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            transaction['transaction_id'],
            transaction['time'],
            transaction['amount'],
            prediction,
            probability,
            prediction == 1,
            latency,
            'RandomForest'
        ))
        
        conn.commit()
        conn.close()

    def flush_datalake(self, force=False):
        """Écrit le buffer vers le data lake en lot"""
        if not self.datalake_buffer:
            return
        try:
            import pandas as pd
            df = pd.DataFrame(self.datalake_buffer)
            # Partition par date
            from datetime import datetime
            date_part = datetime.utcnow().strftime('%Y-%m-%d')
            import os
            out_dir = os.path.join(self.datalake_root, 'predictions', f'date={date_part}')
            os.makedirs(out_dir, exist_ok=True)
            ts = int(time.time()*1000)
            if self.datalake_format == 'parquet':
                try:
                    df.to_parquet(os.path.join(out_dir, f'part-{ts}.parquet'))
                except Exception:
                    # fallback CSV si parquet non dispo
                    df.to_csv(os.path.join(out_dir, f'part-{ts}.csv'), index=False)
            else:
                df.to_csv(os.path.join(out_dir, f'part-{ts}.csv'), index=False)
        finally:
            self.datalake_buffer.clear()
    
    def process_transactions(self):
        """Traite les transactions"""
        print("🔍 Consommateur démarré - Détection en cours...")
        
        try:
            for message in self.consumer:
                transaction = message.value
                
                # Prédire
                prediction, probability, latency = self.predict(transaction)
                
                # Sauvegarder
                self.save_to_database(transaction, prediction, probability, latency)
                
                # Envoyer résultat
                result = {
                    'transaction_id': transaction['transaction_id'],
                    'timestamp': transaction['timestamp'],
                    'account_id': transaction.get('account_id'),
                    'amount': transaction['amount'],
                    'prediction': prediction,
                    'probability': probability,
                    'is_fraud': prediction == 1,
                    'latency_ms': latency,
                    'actual_class': transaction.get('actual_class')
                }
                
                self.producer.send(
                    self.config['kafka']['topics']['predictions'],
                    value=result
                )
                
                # Stats
                self.stats['processed'] += 1
                if prediction == 1:
                    self.stats['frauds'] += 1
                    print(f"⚠️ FRAUDE: {transaction['transaction_id']} "
                          f"(prob: {probability:.2%}, latence: {latency:.1f}ms)")

                # Data lake: bufferiser et flusher périodiquement
                self.datalake_buffer.append(result)
                if (len(self.datalake_buffer) >= 500) or (time.time() - self.stats['start_time'] > 60):
                    self.flush_datalake()
                
                if self.stats['processed'] % 100 == 0:
                    elapsed = time.time() - self.stats['start_time']
                    rate = self.stats['processed'] / elapsed
                    fraud_rate = self.stats['frauds'] / self.stats['processed']
                    print(f"📊 Traitées: {self.stats['processed']} | "
                          f"Fraudes: {self.stats['frauds']} ({fraud_rate:.2%}) | "
                          f"Débit: {rate:.1f} TPS")
        
        except KeyboardInterrupt:
            print("\n⏸️ Arrêt du consommateur...")
        
        finally:
            total = self.stats['processed']
            frauds = self.stats['frauds']
            print(f"\n✅ Total traité: {total} | Fraudes: {frauds}")
            # Flush final du data lake
            self.flush_datalake(force=True)

if __name__ == "__main__":
    consumer = FraudConsumer()
    consumer.process_transactions()