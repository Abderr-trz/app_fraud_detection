"""
Module des modèles ML
"""

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
import joblib
import yaml
import time
import sys
from pathlib import Path

# Ajouter le dossier parent au path
sys.path.insert(0, str(Path(__file__).parent.parent))

def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

class FraudDetectionModel:
    """Modèle de détection"""
    
    def __init__(self, model_type='random_forest'):
        self.config = load_config()
        self.model_type = model_type
        self.model = None
        self.create_model()
    
    def create_model(self):
        """Crée le modèle"""
        print(f"🔨 Création: {self.model_type}")
        
        if self.model_type == 'random_forest':
            params = self.config['models']['random_forest']
            # Utiliser directement les params du config (qui contient déjà n_jobs)
            self.model = RandomForestClassifier(**params)
        
        elif self.model_type == 'logistic_regression':
            params = self.config['models']['logistic_regression']
            self.model = LogisticRegression(**params)
        
        else:
            raise ValueError(f"Type inconnu: {self.model_type}")
    
    def train(self, X_train, y_train):
        """Entraîne le modèle"""
        print(f"🎓 Entraînement {self.model_type}...")
        
        start = time.time()
        self.model.fit(X_train, y_train)
        duration = time.time() - start
        
        print(f"✅ Entraîné en {duration:.1f}s")
        return self
    
    def predict(self, X):
        """Prédiction"""
        return self.model.predict(X)
    
    def predict_proba(self, X):
        """Probabilités"""
        return self.model.predict_proba(X)
    
    def save_model(self, path=None):
        """Sauvegarde"""
        if path is None:
            if self.model_type == 'random_forest':
                path = self.config['paths']['models']['random_forest']
            elif self.model_type == 'logistic_regression':
                path = self.config['paths']['models']['logistic']
        
        joblib.dump(self.model, path)
        print(f"💾 Sauvegardé: {path}")
    
    @staticmethod
    def load_model(path):
        """Charge un modèle"""
        return joblib.load(path)

def train_all_models():
    """Entraîne tous les modèles"""
    from src.data_loader import load_processed_data
    from src.evaluation import evaluate_model
    
    print("\n" + "="*60)
    print("🤖 ENTRAÎNEMENT DES MODÈLES")
    print("="*60 + "\n")
    
    X_train, X_val, X_test, y_train, y_val, y_test = load_processed_data()
    
    # Random Forest
    print("\n🌲 Random Forest:")
    rf_model = FraudDetectionModel('random_forest')
    rf_model.train(X_train, y_train)
    rf_model.save_model()
    evaluate_model(rf_model.model, X_test, y_test, "Random Forest")
    
    # Logistic Regression
    print("\n📊 Logistic Regression:")
    lr_model = FraudDetectionModel('logistic_regression')
    lr_model.train(X_train, y_train)
    lr_model.save_model()
    evaluate_model(lr_model.model, X_test, y_test, "Logistic Regression")
    
    # Meilleur modèle (Random Forest)
    config = load_config()
    rf_model.save_model(config['paths']['models']['best'])
    print("\n💾 Meilleur modèle sauvegardé (Random Forest)")
    
    print("\n" + "="*60)
    print("✅ ENTRAÎNEMENT TERMINÉ")
    print("="*60 + "\n")

if __name__ == "__main__":
    train_all_models()