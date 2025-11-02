"""
Module de prétraitement des données
"""
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import RobustScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from imblearn.over_sampling import SMOTE
from imblearn.under_sampling import RandomUnderSampler
import joblib
import yaml

def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

class DataPreprocessor:
    """Préprocesseur de données"""
    
    def __init__(self):
        self.config = load_config()
        self.scaler = RobustScaler()
        self.preprocess = None
    
    def split_data(self, df):
        """Divise les données"""
        print("✂️ Division des données...")
        
        target = self.config['data'].get('target_column', 'Class')
        num_cols = self.config['data'].get('features', {}).get('numeric', [])
        cat_cols = self.config['data'].get('features', {}).get('categorical', [])
        X = df[num_cols + cat_cols]
        y = df[target]
        
        # Train+Val / Test
        test_size = self.config['data']['split_ratios']['test']
        X_temp, X_test, y_temp, y_test = train_test_split(
            X, y, test_size=test_size,
            random_state=self.config['data']['random_state'],
            stratify=y
        )
        
        # Train / Val
        val_ratio = self.config['data']['split_ratios']['validation'] / (1 - test_size)
        X_train, X_val, y_train, y_val = train_test_split(
            X_temp, y_temp, test_size=val_ratio,
            random_state=self.config['data']['random_state'],
            stratify=y_temp
        )
        
        print(f"✅ Train: {len(X_train):,} | Val: {len(X_val):,} | Test: {len(X_test):,}")
        
        return X_train, X_val, X_test, y_train, y_val, y_test
    
    def encode_and_scale_features(self, X_train, X_val, X_test):
        """Encode les catégorielles et normalise les numériques"""
        print("⚙️ Encodage + Normalisation...")

        num_cols = self.config['data'].get('features', {}).get('numeric', [])
        cat_cols = self.config['data'].get('features', {}).get('categorical', [])

        transformers = [
            ('num', RobustScaler(), num_cols),
            ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), cat_cols)
        ]
        self.preprocess = ColumnTransformer(transformers)

        # Fit sur train
        X_train_t = self.preprocess.fit_transform(X_train)
        X_val_t = self.preprocess.transform(X_val)
        X_test_t = self.preprocess.transform(X_test)

        # Noms des features
        try:
            feature_names = self.preprocess.get_feature_names_out()
        except Exception:
            # Fallback si indisponible
            feature_names = [f'f{i}' for i in range(X_train_t.shape[1])]

        X_train_df = pd.DataFrame(X_train_t, columns=feature_names, index=X_train.index)
        X_val_df = pd.DataFrame(X_val_t, columns=feature_names, index=X_val.index)
        X_test_df = pd.DataFrame(X_test_t, columns=feature_names, index=X_test.index)

        print("✅ Encodage+Normalisation terminée")
        return X_train_df, X_val_df, X_test_df
    
    def balance_data(self, X_train, y_train):
        """Équilibre les classes"""
        print("⚖️ Équilibrage...")
        print(f"Avant: Fraudes={y_train.sum()} | Légitimes={(y_train==0).sum()}")
        
        # SMOTE
        smote = SMOTE(random_state=self.config['data']['random_state'])
        X_balanced, y_balanced = smote.fit_resample(X_train, y_train)
        
        # UnderSampling
        under = RandomUnderSampler(random_state=self.config['data']['random_state'])
        X_balanced, y_balanced = under.fit_resample(X_balanced, y_balanced)
        
        print(f"Après: Fraudes={y_balanced.sum()} | Légitimes={(y_balanced==0).sum()}")
        
        return X_balanced, y_balanced
    
    def save_preprocess(self):
        """Sauvegarde le pipeline de prétraitement"""
        joblib.dump(self.preprocess, 'models/preprocess.pkl')
        print("💾 Préprocesseur sauvegardé")
    
    def save_processed_data(self, X_train, X_val, X_test, y_train, y_val, y_test):
        """Sauvegarde les données traitées"""
        print("\n💾 Sauvegarde des données...")
        target = self.config['data'].get('target_column', 'Class')
        
        train = pd.concat([X_train, y_train.rename(target)], axis=1)
        val = pd.concat([X_val, y_val.rename(target)], axis=1)
        test = pd.concat([X_test, y_test.rename(target)], axis=1)
        
        train.to_csv(self.config['paths']['data']['train'], index=False)
        val.to_csv(self.config['paths']['data']['validation'], index=False)
        test.to_csv(self.config['paths']['data']['test'], index=False)
        
        print("✅ Données sauvegardées")

def preprocess_pipeline():
    """Pipeline complet de prétraitement"""
    from data_loader import load_raw_data, validate_data
    
    print("\n" + "="*60)
    print("🔧 PIPELINE DE PRÉTRAITEMENT")
    print("="*60 + "\n")
    
    # Charger
    df = load_raw_data()
    validate_data(df)
    
    # Préparer
    prep = DataPreprocessor()
    X_train, X_val, X_test, y_train, y_val, y_test = prep.split_data(df)
    X_train, X_val, X_test = prep.encode_and_scale_features(X_train, X_val, X_test)
    X_train, y_train = prep.balance_data(X_train, y_train)
    
    # Sauvegarder
    prep.save_processed_data(X_train, X_val, X_test, y_train, y_val, y_test)
    prep.save_preprocess()
    
    print("\n" + "="*60)
    print("✅ PRÉTRAITEMENT TERMINÉ")
    print("="*60 + "\n")

if __name__ == "__main__":
    preprocess_pipeline()