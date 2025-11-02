"""
Module d'évaluation des modèles
"""
from sklearn.metrics import (
    classification_report, confusion_matrix,
    roc_auc_score, precision_recall_curve, roc_curve
)
import pandas as pd
import numpy as np

def evaluate_model(model, X_test, y_test, model_name="Model"):
    """Évalue un modèle"""
    print(f"\n📊 Évaluation: {model_name}")
    print("="*50)
    
    # Prédictions
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]
    
    # Rapport de classification
    print("\nRapport de classification:")
    print(classification_report(y_test, y_pred))
    
    # Matrice de confusion
    cm = confusion_matrix(y_test, y_pred)
    print("\nMatrice de confusion:")
    print(f"TN: {cm[0,0]:6d} | FP: {cm[0,1]:6d}")
    print(f"FN: {cm[1,0]:6d} | TP: {cm[1,1]:6d}")
    
    # ROC-AUC
    auc = roc_auc_score(y_test, y_proba)
    print(f"\nROC-AUC Score: {auc:.4f}")
    
    # Métriques
    metrics = {
        'tn': int(cm[0,0]),
        'fp': int(cm[0,1]),
        'fn': int(cm[1,0]),
        'tp': int(cm[1,1]),
        'roc_auc': float(auc)
    }
    
    return metrics

def save_predictions(model, X_test, y_test, output_path="data/results/predictions.csv"):
    """Sauvegarde les prédictions"""
    print(f"\n💾 Sauvegarde des prédictions: {output_path}")
    
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]
    
    results = pd.DataFrame({
        'actual': y_test,
        'predicted': y_pred,
        'probability': y_proba,
        'correct': y_test == y_pred
    })
    
    results.to_csv(output_path, index=False)
    print(f"✅ {len(results):,} prédictions sauvegardées")