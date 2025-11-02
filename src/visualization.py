"""
Module de visualisation
"""
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from sklearn.metrics import roc_curve, precision_recall_curve

sns.set_style("whitegrid")

def plot_class_distribution(df, save_path="reports/figures/class_distribution.png"):
    """Distribution des classes"""
    fig, ax = plt.subplots(figsize=(10, 6))
    
    counts = df['Class'].value_counts()
    ax.bar(['Légitime', 'Fraude'], counts.values, color=['green', 'red'])
    ax.set_title('Distribution des Transactions')
    ax.set_ylabel('Nombre de transactions')
    
    for i, v in enumerate(counts.values):
        ax.text(i, v, f'{v:,}', ha='center', va='bottom')
    
    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    print(f"📊 Graphique sauvegardé: {save_path}")
    plt.close()

def plot_confusion_matrix(cm, save_path="reports/figures/confusion_matrix.png"):
    """Matrice de confusion"""
    fig, ax = plt.subplots(figsize=(8, 6))
    
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=ax)
    ax.set_title('Matrice de Confusion')
    ax.set_xlabel('Prédiction')
    ax.set_ylabel('Réalité')
    
    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    print(f"📊 Graphique sauvegardé: {save_path}")
    plt.close()

def plot_roc_curve(y_test, y_proba, save_path="reports/figures/roc_curve.png"):
    """Courbe ROC"""
    fpr, tpr, _ = roc_curve(y_test, y_proba)
    
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.plot(fpr, tpr, linewidth=2, label='ROC Curve')
    ax.plot([0, 1], [0, 1], 'k--', label='Random')
    ax.set_xlabel('False Positive Rate')
    ax.set_ylabel('True Positive Rate')
    ax.set_title('Courbe ROC')
    ax.legend()
    ax.grid(True)
    
    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    print(f"📊 Graphique sauvegardé: {save_path}")
    plt.close()