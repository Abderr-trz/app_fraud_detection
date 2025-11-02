import os
import shutil
import zipfile
import logging
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def setup_logging():
    os.makedirs(os.path.join(ROOT, 'logs'), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.FileHandler(os.path.join(ROOT, 'logs', 'reset.log'), encoding='utf-8'),
            logging.StreamHandler()
        ]
    )


def backup_paths(paths, stamp):
    os.makedirs(os.path.join(ROOT, 'backups'), exist_ok=True)
    backup_zip = os.path.join(ROOT, 'backups', f'reset_backup_{stamp}.zip')
    with zipfile.ZipFile(backup_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for p in paths:
            fp = os.path.join(ROOT, p)
            if os.path.isfile(fp):
                zf.write(fp, arcname=p)
            elif os.path.isdir(fp):
                for r, _, fs in os.walk(fp):
                    for f in fs:
                        full = os.path.join(r, f)
                        arc = os.path.relpath(full, ROOT)
                        zf.write(full, arcname=arc)
    logging.info(f"Backup enregistré: {backup_zip}")
    return backup_zip


def delete_targets():
    deleted = []
    errors = []

    # 1) Modèles anciens
    for f in ['models/best_model.pkl', 'models/logistic_regression.pkl', 'models/random_forest.pkl', 'models/scaler.pkl']:
        fp = os.path.join(ROOT, f)
        if os.path.isfile(fp):
            try:
                os.remove(fp)
                deleted.append(f)
            except Exception as e:
                errors.append((f, str(e)))

    # 2) Visualisations anciennes
    for f in ['data/processedexploration.png']:
        fp = os.path.join(ROOT, f)
        if os.path.isfile(fp):
            try:
                os.remove(fp)
                deleted.append(f)
            except Exception as e:
                errors.append((f, str(e)))

    # 3) Fichiers temporaires/intermédiaires
    for f in ['reports/scheduled_tasks_report.md', 'logs/maintenance.log']:
        fp = os.path.join(ROOT, f)
        if os.path.isfile(fp):
            try:
                os.remove(fp)
                deleted.append(f)
            except Exception as e:
                errors.append((f, str(e)))

    # 4) Caches
    cache_patterns = ['__pycache__', '.ipynb_checkpoints', '.pytest_cache']
    for r, ds, fs in os.walk(ROOT):
        for d in list(ds):
            if d in cache_patterns:
                full = os.path.join(r, d)
                try:
                    shutil.rmtree(full, ignore_errors=True)
                    deleted.append(os.path.relpath(full, ROOT))
                except Exception as e:
                    errors.append((os.path.relpath(full, ROOT), str(e)))

    # 5) Données traitées
    proc_dir = os.path.join(ROOT, 'data', 'processed')
    if os.path.isdir(proc_dir):
        for name in ['train.csv', 'test.csv', 'validation.csv']:
            fp = os.path.join(proc_dir, name)
            if os.path.isfile(fp):
                try:
                    os.remove(fp)
                    deleted.append(os.path.relpath(fp, ROOT))
                except Exception as e:
                    errors.append((os.path.relpath(fp, ROOT), str(e)))

    return deleted, errors


def ensure_structure():
    # Conserver le code et scripts
    keep_dirs = [
        'src', 'kafka_streaming', 'dashboard', 'scripts', 'reports', 'data', 'models'
    ]
    for d in keep_dirs:
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)

    # Nouvelle structure pour dataset / features / résultats
    for d in [
        'data/raw', 'data/interim', 'data/processed', 'results', 'reports/figures'
    ]:
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)

    # Placeholders pour dossiers vides
    placeholders = [
        'models/.gitkeep', 'data/interim/.gitkeep', 'data/processed/.gitkeep',
        'results/.gitkeep', 'reports/figures/.gitkeep'
    ]
    for p in placeholders:
        fp = os.path.join(ROOT, p)
        if not os.path.isfile(fp):
            with open(fp, 'w', encoding='utf-8') as f:
                f.write('')


def write_reset_report(deleted, errors, backup_zip, stamp):
    os.makedirs(os.path.join(ROOT, 'reports'), exist_ok=True)
    path = os.path.join(ROOT, 'reports', 'reset_report.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('# Reset Projet – Nettoyage initial\n\n')
        f.write(f'Date: {stamp}\n\n')
        f.write('## Suppressions\n')
        for d in deleted:
            f.write(f'- {d}\n')
        if errors:
            f.write('\n## Erreurs\n')
            for e in errors:
                f.write(f'- {e[0]}: {e[1]}\n')
        f.write('\n## Backup\n')
        f.write(f'- Fichier: {backup_zip}\n')
        f.write('\n## Structure conservée\n')
        f.write('- Code: src/, kafka_streaming/, dashboard/\n')
        f.write('- Scripts: scripts/\n')
        f.write('- Dataset: data/raw/ (transactions.csv)\n')
        f.write('- Documentation: reports/, README.md\n')
        f.write('\n## Préparation\n')
        f.write('- Dossiers prêts pour nouvel entraînement et visualisations\n')
        f.write('- Aucun ancien modèle ou CSV traités présents\n')
    logging.info(f'Reset report écrit: {path}')
    return path


def main():
    setup_logging()
    stamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    logging.info('--- Début reset projet ---')

    # Sauvegarde des cibles à supprimer
    to_backup = [
        'models', 'data/processed', 'data/processedexploration.png', 'logs'
    ]
    backup_zip = backup_paths(to_backup, stamp)

    # Suppressions ciblées
    deleted, errors = delete_targets()
    logging.info(f'Supprimés: {len(deleted)} | Erreurs: {len(errors)}')

    # Structure
    ensure_structure()

    # Rapport
    report = write_reset_report(deleted, errors, backup_zip, stamp)
    logging.info('--- Reset terminé ---')
    print(report)


if __name__ == '__main__':
    main()