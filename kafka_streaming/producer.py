"""
Producteur Kafka - Simule des transactions en temps réel
"""
from kafka import KafkaProducer
import pandas as pd
import json
import time
import random
import yaml

def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

class TransactionProducer:
    """Producteur de transactions"""
    
    def __init__(self):
        self.config = load_config()
        self.producer = KafkaProducer(
            bootstrap_servers=self.config['kafka']['bootstrap_servers'],
            value_serializer=lambda v: json.dumps(v).encode('utf-8'),
            key_serializer=lambda k: k.encode('utf-8')
        )
        self.topic = self.config['kafka']['topics']['transactions']
    
    def load_data(self):
        """Charge des données en contrôlant la proportion de fraudes, avec source configurable"""
        source = self.config.get('streaming', {}).get('source', 'train')

        if source == 'combined':
            train = pd.read_csv(self.config['paths']['data']['train'])
            val = pd.read_csv(self.config['paths']['data']['validation'])
            test = pd.read_csv(self.config['paths']['data']['test'])
            df = pd.concat([train, val, test], ignore_index=True)
        elif source == 'raw':
            df = pd.read_csv(self.config['paths']['data']['raw'])
        else:
            df = pd.read_csv(self.config['paths']['data']['train'])

        df = df.sample(frac=1, random_state=42).reset_index(drop=True)

        # Construire un mélange avec un ratio de fraudes configurable
        fraud_ratio = self.config.get('streaming', {}).get('fraud_ratio', 0.05)
        total = min(len(df), 5000)  # limiter pour les tests
        n_fraud = int(total * fraud_ratio)
        n_legit = total - n_fraud

        # Colonne cible configurable (compatibilité PaySim: isFraud)
        target_col = self.config.get('data', {}).get('target_column', 'Class')
        if target_col not in df.columns:
            # Fallback si le dataset utilise 'isFraud' ou 'Class'
            target_col = 'isFraud' if 'isFraud' in df.columns else 'Class'

        df_fraud = df[df[target_col] == 1]
        df_legit = df[df[target_col] == 0]

        # Assurer que l'on a au moins quelques fraudes
        df_mix = pd.concat([
            df_legit.sample(n=min(n_legit, len(df_legit)), random_state=42),
            df_fraud.sample(n=min(n_fraud, len(df_fraud)), random_state=42)
        ])

        # Mélanger l'ordre final
        df_mix = df_mix.sample(frac=1, random_state=123).reset_index(drop=True)

        return df_mix
    
    def create_transaction(self, row):
        """Crée un message de transaction"""
        # Pour le nouveau dataset (PaySim), utiliser nameOrig comme clé de partition
        account_id = str(row.get('nameOrig', 'ACC_UNKNOWN'))
        transaction = {
            'transaction_id': f"TXN_{int(time.time()*1000)}_{random.randint(1000,9999)}",
            'timestamp': time.time(),
            'time': float(row.get('step', 0.0)),
            'amount': float(row.get('amount', 0.0)),
            'features': {
                # Numériques
                'step': float(row.get('step', 0.0)),
                'amount': float(row.get('amount', 0.0)),
                'oldbalanceOrg': float(row.get('oldbalanceOrg', 0.0)),
                'newbalanceOrig': float(row.get('newbalanceOrig', 0.0)),
                'oldbalanceDest': float(row.get('oldbalanceDest', 0.0)),
                'newbalanceDest': float(row.get('newbalanceDest', 0.0)),
                # Catégorielle
                'type': str(row.get('type', 'UNKNOWN'))
            },
            'actual_class': int(row.get('isFraud', 0)),  # Pour validation
            'account_id': account_id
        }
        return transaction
    
    def send_transactions(self, rate=10, duration=None):
        """Envoie des transactions"""
        print(f"🌊 Producteur démarré: {rate} transactions/sec")
        
        df = self.load_data()
        delay = 1.0 / rate
        count = 0
        start_time = time.time()
        
        try:
            for idx, row in df.iterrows():
                if duration and (time.time() - start_time) > duration:
                    break
                
                transaction = self.create_transaction(row)
                # Utilise account_id comme clé pour partitionner de façon cohérente
                self.producer.send(self.topic, key=transaction['account_id'], value=transaction)
                count += 1
                
                if count % 100 == 0:
                    elapsed = time.time() - start_time
                    actual_rate = count / elapsed
                    print(f"📊 Envoyées: {count} | Débit: {actual_rate:.1f} TPS")
                
                time.sleep(delay)
        
        except KeyboardInterrupt:
            print("\n⏸️ Arrêt du producteur...")
        
        finally:
            self.producer.flush()
            self.producer.close()
            print(f"✅ Total envoyé: {count} transactions")

if __name__ == "__main__":
    producer = TransactionProducer()
    producer.send_transactions(rate=10)