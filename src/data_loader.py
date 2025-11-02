import pandas as pd 
import yaml

def load_config():
    """Charge la configuration"""
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

def load_raw_data():
    """Charge les données brutes"""
    config = load_config()
    print(f"📂 Chargement: {config['paths']['data']['raw']}")
    df = pd.read_csv(config['paths']['data']['raw'])
    print(f"✅ {len(df):,} transactions chargées")
    return df

def load_processed_data():
    """Charge les données traitées (schéma configurable)"""
    config = load_config()
    target = config['data'].get('target_column', 'Class')

    train = pd.read_csv(config['paths']['data']['train'])
    val = pd.read_csv(config['paths']['data']['validation'])
    test = pd.read_csv(config['paths']['data']['test'])

    X_train = train.drop(target, axis=1)
    y_train = train[target]
    X_val = val.drop(target, axis=1)
    y_val = val[target]
    X_test = test.drop(target, axis=1)
    y_test = test[target]

    return X_train, X_val, X_test, y_train, y_val, y_test

def validate_data(df):
    """Valide les données selon le schéma config"""
    config = load_config()
    target = config['data'].get('target_column', 'Class')
    num_cols = config['data'].get('features', {}).get('numeric', [])
    cat_cols = config['data'].get('features', {}).get('categorical', [])
    required = set([target] + num_cols + cat_cols)

    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"Colonnes manquantes: {missing}")

    if df.isnull().sum().sum() > 0:
        print("⚠️ Valeurs manquantes détectées")

    return True

def get_data_stats(df):
    """Statistiques des données"""
    stats = {
        'total': len(df),
        'frauds': df['Class'].sum(),
        'fraud_rate': df['Class'].mean(),
        'amount_mean': df['Amount'].mean(),
        'amount_max': df['Amount'].max()
    }
    return stats