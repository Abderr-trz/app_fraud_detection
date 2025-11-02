"""
Dashboard Streamlit - Temps Réel + Historique
"""
import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
import yaml
from datetime import datetime, timedelta
import os

# Configuration
st.set_page_config(
    page_title="Détection Fraudes - Temps Réel",
    page_icon="🛡️",
    layout="wide"
)

def load_config():
    with open('config.yaml', 'r') as f:
        return yaml.safe_load(f)

class DashboardData:
    """Gestionnaire de données du dashboard"""
    
    def __init__(self):
        self.config = load_config()
        self.db_path = self.config['paths']['database']
    
    def get_connection(self):
        return sqlite3.connect(self.db_path)

    def ensure_audit_table(self):
        """Crée la table d'audit si nécessaire"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS system_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT,
                user TEXT,
                details TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
        conn.close()

    def reset_processing_data(self, user: str = "unknown"):
        """Réinitialise les données de traitement et journalise l'action"""
        self.ensure_audit_table()
        conn = self.get_connection()
        cursor = conn.cursor()

        # Compter avant suppression
        cursor.execute("SELECT COUNT(*) FROM realtime_predictions")
        before_count = cursor.fetchone()[0]

        # Supprimer uniquement les données de traitement en cours
        cursor.execute("DELETE FROM realtime_predictions")
        conn.commit()

        # Journaliser l'action
        details = f"Deleted {before_count} rows from realtime_predictions"
        cursor.execute(
            "INSERT INTO system_audit (action, user, details) VALUES (?, ?, ?)",
            ("reset", user, details)
        )
        conn.commit()
        conn.close()

        return {"deleted_rows": before_count, "user": user}
    
    def get_realtime_stats(self, last_n_seconds=60):
        """Stats temps réel (dernières X secondes)"""
        conn = self.get_connection()
        
        query = f"""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) as frauds,
            AVG(latency_ms) as avg_latency,
            MAX(amount) as max_amount,
            AVG(probability) as avg_probability
        FROM realtime_predictions
        WHERE created_at >= datetime('now', '-{last_n_seconds} seconds')
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        return df.iloc[0].to_dict()
    
    def get_recent_transactions(self, limit=50):
        """Transactions récentes"""
        conn = self.get_connection()
        
        query = f"""
        SELECT 
            transaction_id,
            amount,
            prediction,
            probability,
            is_fraud,
            latency_ms,
            created_at
        FROM realtime_predictions
        ORDER BY created_at DESC
        LIMIT {limit}
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        return df
    
    def get_historical_stats(self):
        """Statistiques historiques"""
        conn = self.get_connection()
        
        query = """
        SELECT 
            DATE(created_at) as date,
            COUNT(*) as total_transactions,
            SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) as fraud_count,
            AVG(amount) as avg_amount
        FROM realtime_predictions
        GROUP BY DATE(created_at)
        ORDER BY date DESC
        LIMIT 30
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        if len(df) > 0:
            df['fraud_rate'] = (df['fraud_count'] / df['total_transactions']) * 100
        
        return df
    
    def get_hourly_stats(self):
        """Stats par heure (dernières 24h)"""
        conn = self.get_connection()
        
        query = """
        SELECT 
            strftime('%Y-%m-%d %H:00:00', created_at) as hour,
            COUNT(*) as transaction_count,
            SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) as fraud_count
        FROM realtime_predictions
        WHERE created_at >= datetime('now', '-24 hours')
        GROUP BY hour
        ORDER BY hour
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        return df
    
    def get_fraud_by_amount_range(self):
        """Distribution des fraudes par tranche de montant"""
        conn = self.get_connection()
        
        query = """
        SELECT 
            CASE 
                WHEN amount < 50 THEN '0-50'
                WHEN amount < 100 THEN '50-100'
                WHEN amount < 200 THEN '100-200'
                WHEN amount < 500 THEN '200-500'
                ELSE '500+'
            END as amount_range,
            COUNT(*) as count,
            SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) as frauds
        FROM realtime_predictions
        GROUP BY amount_range
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        return df

    def get_global_stats(self):
        """Statistiques globales cumulées sur toutes les prédictions"""
        conn = self.get_connection()
        query = """
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) as frauds,
            AVG(latency_ms) as avg_latency,
            MAX(amount) as max_amount,
            AVG(probability) as avg_probability
        FROM realtime_predictions
        """
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df.iloc[0].to_dict() if len(df) > 0 else {
            'total': 0, 'frauds': 0, 'avg_latency': None, 'max_amount': None, 'avg_probability': None
        }

    def get_last_prediction(self):
        """Retourne la dernière prédiction insérée"""
        conn = self.get_connection()
        df = pd.read_sql_query(
            """
            SELECT transaction_id, amount, prediction, probability, is_fraud, latency_ms, created_at
            FROM realtime_predictions
            ORDER BY created_at DESC
            LIMIT 1
            """,
            conn
        )
        conn.close()
        return df.iloc[0].to_dict() if len(df) == 1 else None

    def get_service_status(self, freshness_seconds=10):
        """Statut du flux basé sur la fraîcheur de la dernière écriture"""
        conn = self.get_connection()
        df = pd.read_sql_query("SELECT MAX(created_at) as last_ts FROM realtime_predictions", conn)
        conn.close()
        last_ts = df.iloc[0]['last_ts'] if len(df) > 0 else None
        now = datetime.now()
        if last_ts:
            try:
                last_dt = datetime.fromisoformat(str(last_ts))
            except Exception:
                try:
                    last_dt = datetime.strptime(str(last_ts), "%Y-%m-%d %H:%M:%S")
                except Exception:
                    last_dt = None
        else:
            last_dt = None
        if not last_dt:
            return {'alive': False, 'seconds_since_last': None, 'last_at': None}
        delta = (now - last_dt).total_seconds()
        return {'alive': delta <= freshness_seconds, 'seconds_since_last': delta, 'last_at': str(last_ts)}

    def get_audit_log(self, limit=20):
        """Dernières entrées du journal système"""
        self.ensure_audit_table()
        conn = self.get_connection()
        df = pd.read_sql_query(
            "SELECT id, action, user, details, created_at FROM system_audit ORDER BY created_at DESC LIMIT ?",
            conn,
            params=(limit,)
        )
        conn.close()
        return df

    def get_recent_transactions_filtered(self, limit=50, fraud_filter="Tous", min_amount=None, max_amount=None, min_prob=None):
        """Transactions récentes avec filtres"""
        conn = self.get_connection()
        where = ["1=1"]
        params = []
        if fraud_filter == "Fraudes":
            where.append("is_fraud = 1")
        elif fraud_filter == "Non-fraudes":
            where.append("is_fraud = 0")
        if min_amount is not None:
            where.append("amount >= ?")
            params.append(float(min_amount))
        if max_amount is not None:
            where.append("amount <= ?")
            params.append(float(max_amount))
        if min_prob is not None:
            where.append("probability >= ?")
            params.append(float(min_prob))
        query = f"""
        SELECT transaction_id, amount, prediction, probability, is_fraud, latency_ms, created_at
        FROM realtime_predictions
        WHERE {' AND '.join(where)}
        ORDER BY created_at DESC
        LIMIT {limit}
        """
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df

# Interface du dashboard
def main():
    data_manager = DashboardData()
    
    # Titre
    st.title("🛡️ Système de Détection de Fraudes")
    st.markdown("### Monitoring Temps Réel + Historique")
    
    # Sidebar
    st.sidebar.title("⚙️ Configuration")
    refresh_rate = st.sidebar.slider("Taux de rafraîchissement (sec)", 1, 10, 2)
    time_window = st.sidebar.slider("Fenêtre temps réel (sec)", 30, 300, 60)
    stats_mode = st.sidebar.radio("Mode de statistiques", ["Fenêtre", "Global"], index=0)

    # ===== SECTION RÉINITIALISATION SÉCURISÉE =====
    st.sidebar.markdown("---")
    st.sidebar.header("🔄 Réinitialisation Système")
    security_cfg = data_manager.config.get("security", {})
    # Préférence à la variable d'environnement pour le token (ne pas stocker en dur)
    reset_token_cfg = os.getenv("RESET_TOKEN") or security_cfg.get("reset_token", "")

    with st.sidebar.expander("Options de réinitialisation", expanded=False):
        responsible_user = st.text_input("Utilisateur responsable", key="reset_user")
        reset_token_input = st.text_input("Token de réinitialisation", type="password", key="reset_token")
        confirm_phrase = st.text_input("Tapez 'RESET' pour confirmer", key="reset_phrase")
        confirm_checkbox = st.checkbox("Je confirme la réinitialisation complète", key="reset_confirm")
        do_reset = st.button("Réinitialiser maintenant", type="primary", key="reset_button")

        if do_reset:
            if not confirm_checkbox or confirm_phrase.strip().upper() != "RESET":
                st.error("Confirmation manquante: cochez la case et tapez 'RESET'.")
            elif reset_token_input != reset_token_cfg:
                st.error("Token de réinitialisation invalide ou manquant.")
            else:
                result = data_manager.reset_processing_data(responsible_user or "unknown")
                st.success(f"Réinitialisation effectuée: {result['deleted_rows']} lignes supprimées. Responsable: {result['user']}")
                # Marquer l'instant de réinitialisation dans la session
                st.session_state["last_reset_at"] = datetime.now().isoformat()

    # ===== VUE AVANCÉE AVEC ONGLETS =====
    st.markdown("---")
    st.subheader("📋 Vue Avancée")
    tab_overview, tab_realtime, tab_predictions, tab_history, tab_system = st.tabs([
        "Vue d'ensemble", "Temps réel", "Prédictions", "Historique", "Système"
    ])

    # --- Vue d'ensemble ---
    with tab_overview:
        colA, colB, colC, colD = st.columns(4)
        global_stats = data_manager.get_global_stats()
        with colA:
            st.metric("Total Transactions", f"{global_stats['total']:,.0f}")
        with colB:
            frauds = global_stats['frauds'] if global_stats['frauds'] else 0
            rate = (frauds / global_stats['total'] * 100) if global_stats['total'] > 0 else 0
            st.metric("Fraudes Cumulées", f"{frauds:,.0f}", delta=f"{rate:.2f}%")
        with colC:
            st.metric("Latence Moyenne", f"{global_stats['avg_latency']:.1f} ms" if global_stats['avg_latency'] else "N/A")
        with colD:
            st.metric("Montant Max", f"{global_stats['max_amount']:.2f} €" if global_stats['max_amount'] else "N/A")

        st.markdown("#### Statut du Flux")
        status = data_manager.get_service_status(freshness_seconds=max(2, refresh_rate))
        if status['alive']:
            st.success(f"Actif • Dernière écriture il y a {status['seconds_since_last']:.1f}s (à {status['last_at']})")
        else:
            st.warning("Inactif ou en pause • Aucune écriture récente détectée")

        st.markdown("#### Dernière Prédiction")
        last = data_manager.get_last_prediction()
        if last:
            L1, L2, L3 = st.columns(3)
            with L1:
                st.metric("Transaction", str(last['transaction_id']))
            with L2:
                st.metric("Probabilité", f"{float(last['probability']):.2%}")
            with L3:
                st.metric("Latence", f"{float(last['latency_ms']):.1f} ms")
            st.caption(f"Prédiction: {'Fraude' if int(last['is_fraud']) == 1 else 'Non-fraude'} | Montant: {float(last['amount']):.2f} € | Horodatage: {last['created_at']}")
        else:
            st.info("Pas de dernière prédiction disponible")

        st.markdown("#### Modèle & Seuil")
        model_name = "RandomForest"
        threshold = data_manager.config.get('models', {}).get('inference_threshold', 0.5)
        st.write(f"Modèle: `{model_name}` • Seuil d'inférence: `{threshold}`")

    # --- Temps réel ---
    with tab_realtime:
        stats_rt = data_manager.get_realtime_stats(time_window)
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric(f"Transactions ({time_window}s)", f"{stats_rt['total']:,.0f}")
        with c2:
            fraud_count = stats_rt['frauds'] if stats_rt['frauds'] else 0
            st.metric("Fraudes Détectées", f"{fraud_count:,.0f}", delta=f"{(fraud_count/stats_rt['total']*100 if stats_rt['total'] > 0 else 0):.2f}%")
        with c3:
            st.metric("Latence Moyenne", f"{stats_rt['avg_latency']:.1f} ms" if stats_rt['avg_latency'] else "N/A")
        with c4:
            st.metric("Montant Max", f"{stats_rt['max_amount']:.2f} €" if stats_rt['max_amount'] else "N/A")

    # --- Prédictions ---
    with tab_predictions:
        st.subheader("Filtres")
        colf1, colf2, colf3, colf4 = st.columns(4)
        with colf1:
            fraud_filter = st.selectbox("Type", ["Tous", "Fraudes", "Non-fraudes"], index=0)
        with colf2:
            min_amount = st.number_input("Montant min", min_value=0.0, value=0.0, step=10.0)
        with colf3:
            max_amount = st.number_input("Montant max", min_value=0.0, value=1000.0, step=10.0)
        with colf4:
            min_prob = st.slider("Probabilité min", 0.0, 1.0, 0.0, 0.01)

        filt_df = data_manager.get_recent_transactions_filtered(100, fraud_filter, min_amount, max_amount if max_amount > 0 else None, min_prob if min_prob > 0 else None)
        if len(filt_df) > 0:
            def highlight_fraud2(row):
                return ['background-color: #ffcccc'] * len(row) if row['is_fraud'] else [''] * len(row)
            df_disp = filt_df.copy()
            df_disp['probability'] = df_disp['probability'].apply(lambda x: f"{x:.2%}")
            df_disp['amount'] = df_disp['amount'].apply(lambda x: f"{x:.2f} €")
            st.dataframe(df_disp.style.apply(highlight_fraud2, axis=1), use_container_width=True, height=350)
            csv_data = filt_df.to_csv(index=False).encode('utf-8')
            st.download_button("Télécharger CSV", data=csv_data, file_name="predictions_recent.csv", mime="text/csv")
        else:
            st.info("Aucune transaction selon ces filtres")

    # --- Historique ---
    with tab_history:
        st.subheader("Statistiques Journalières (30 derniers jours)")
        hist_df = data_manager.get_historical_stats()
        if len(hist_df) > 0:
            colh1, colh2 = st.columns(2)
            with colh1:
                fig = px.line(hist_df, x='date', y='total_transactions', title='Transactions par Jour', markers=True)
                fig.update_layout(height=300)
                st.plotly_chart(fig, use_container_width=True)
            with colh2:
                fig = px.line(hist_df, x='date', y='fraud_rate', title='Taux de Fraude (%)', markers=True, color_discrete_sequence=['red'])
                fig.update_layout(height=300)
                st.plotly_chart(fig, use_container_width=True)
            st.dataframe(hist_df[['date', 'total_transactions', 'fraud_count', 'fraud_rate', 'avg_amount']], use_container_width=True)
        else:
            st.info("Pas de données historiques")

    # --- Système ---
    with tab_system:
        st.subheader("Journal d'audit")
        audit_df = data_manager.get_audit_log(20)
        if len(audit_df) > 0:
            st.dataframe(audit_df, use_container_width=True)
        else:
            st.info("Aucune entrée d'audit")
        st.subheader("Base de données")
        db_path = data_manager.db_path
        try:
            size_mb = os.path.getsize(db_path) / (1024 * 1024)
            st.caption(f"Fichier: `{db_path}` • Taille: {size_mb:.2f} MB")
        except Exception:
            st.caption(f"Fichier: `{db_path}` • Taille indisponible")
    
    # ===== SECTION TEMPS RÉEL =====
    st.markdown("---")
    st.header("⚡ Temps Réel")
    
    # Métriques temps réel
    stats_rt = data_manager.get_realtime_stats(time_window) if stats_mode == "Fenêtre" else {
        **__import__('pandas').DataFrame([__import__('pandas').read_sql_query(
            "SELECT COUNT(*) as total, SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) as frauds, AVG(latency_ms) as avg_latency, MAX(amount) as max_amount, AVG(probability) as avg_probability FROM realtime_predictions",
            data_manager.get_connection()
        ).iloc[0].to_dict()]).iloc[0].to_dict()
    }
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            f"Transactions ({time_window}s)",
            f"{stats_rt['total']:,.0f}",
            delta="Temps réel"
        )
    
    with col2:
        fraud_count = stats_rt['frauds'] if stats_rt['frauds'] else 0
        st.metric(
            "Fraudes Détectées",
            f"{fraud_count:,.0f}",
            delta=f"{(fraud_count/stats_rt['total']*100 if stats_rt['total'] > 0 else 0):.2f}%"
        )
    
    with col3:
        st.metric(
            "Latence Moyenne",
            f"{stats_rt['avg_latency']:.1f} ms" if stats_rt['avg_latency'] else "N/A"
        )
    
    with col4:
        st.metric(
            "Montant Max",
            f"{stats_rt['max_amount']:.2f} €" if stats_rt['max_amount'] else "N/A"
        )

    # Dernière prédiction exacte (alignée terminal)
    st.subheader("🎯 Dernière Prédiction")
    conn_tmp = data_manager.get_connection()
    last_df = pd.read_sql_query(
        """
        SELECT transaction_id, amount, prediction, probability, is_fraud, latency_ms, created_at
        FROM realtime_predictions
        ORDER BY created_at DESC
        LIMIT 1
        """,
        conn_tmp
    )
    conn_tmp.close()

    if len(last_df) == 1:
        last = last_df.iloc[0]
        lcol1, lcol2, lcol3 = st.columns(3)
        with lcol1:
            st.metric("Transaction", str(last['transaction_id']))
        with lcol2:
            st.metric("Probabilité", f"{float(last['probability']):.2%}")
        with lcol3:
            st.metric("Latence", f"{float(last['latency_ms']):.1f} ms")
        st.caption(f"Prédiction: {'Fraude' if int(last['is_fraud']) == 1 else 'Non-fraude'} | Montant: {float(last['amount']):.2f} € | Horodatage: {last['created_at']}")
    else:
        st.info("Pas de dernière prédiction disponible")
    
    # Transactions récentes
    st.subheader("🔍 Transactions Récentes (50 dernières)")
    recent_df = data_manager.get_recent_transactions(50)
    
    if len(recent_df) > 0:
        # Colorier les fraudes
        def highlight_fraud(row):
            if row['is_fraud']:
                return ['background-color: #ffcccc'] * len(row)
            return [''] * len(row)
        
        display_df = recent_df[['transaction_id', 'amount', 'prediction', 
                                'probability', 'is_fraud', 'latency_ms', 'created_at']]
        display_df['probability'] = display_df['probability'].apply(lambda x: f"{x:.2%}")
        display_df['amount'] = display_df['amount'].apply(lambda x: f"{x:.2f} €")
        
        st.dataframe(
            display_df.style.apply(highlight_fraud, axis=1),
            use_container_width=True,
            height=300
        )
    else:
        st.info("Aucune transaction récente")
    
    # ===== SECTION HISTORIQUE =====
    st.markdown("---")
    st.header("📊 Historique")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Évolution par heure
        st.subheader("📈 Évolution Horaire (24h)")
        hourly_df = data_manager.get_hourly_stats()
        
        if len(hourly_df) > 0:
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            
            fig.add_trace(
                go.Bar(
                    x=hourly_df['hour'],
                    y=hourly_df['transaction_count'],
                    name="Transactions",
                    marker_color='lightblue'
                ),
                secondary_y=False
            )
            
            fig.add_trace(
                go.Scatter(
                    x=hourly_df['hour'],
                    y=hourly_df['fraud_count'],
                    name="Fraudes",
                    line=dict(color='red', width=2),
                    mode='lines+markers'
                ),
                secondary_y=True
            )
            
            fig.update_xaxes(title_text="Heure")
            fig.update_yaxes(title_text="Transactions", secondary_y=False)
            fig.update_yaxes(title_text="Fraudes", secondary_y=True)
            fig.update_layout(height=400)
            
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Pas de données horaires")
    
    with col2:
        # Distribution par montant
        st.subheader("💰 Fraudes par Montant")
        amount_df = data_manager.get_fraud_by_amount_range()
        
        if len(amount_df) > 0:
            fig = go.Figure()
            
            fig.add_trace(go.Bar(
                x=amount_df['amount_range'],
                y=amount_df['count'],
                name='Total',
                marker_color='lightgreen'
            ))
            
            fig.add_trace(go.Bar(
                x=amount_df['amount_range'],
                y=amount_df['frauds'],
                name='Fraudes',
                marker_color='red'
            ))
            
            fig.update_layout(
                xaxis_title="Tranche de Montant (€)",
                yaxis_title="Nombre de Transactions",
                barmode='group',
                height=400
            )
            
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Pas de données de montant")
    
    # Historique journalier
    st.subheader("📅 Statistiques Journalières (30 derniers jours)")
    hist_df = data_manager.get_historical_stats()
    
    if len(hist_df) > 0:
        col1, col2 = st.columns(2)
        
        with col1:
            # Évolution des transactions
            fig = px.line(
                hist_df,
                x='date',
                y='total_transactions',
                title='Nombre de Transactions par Jour',
                markers=True
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Taux de fraude
            fig = px.line(
                hist_df,
                x='date',
                y='fraud_rate',
                title='Taux de Fraude par Jour (%)',
                markers=True,
                color_discrete_sequence=['red']
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
        
        # Tableau historique
        st.dataframe(
            hist_df[['date', 'total_transactions', 'fraud_count', 'fraud_rate', 'avg_amount']],
            use_container_width=True
        )
    else:
        st.info("Pas de données historiques")
    
    # Auto-refresh (compatible avec versions Streamlit antérieures)
    time.sleep(refresh_rate)
    try:
        # Streamlit >= 1.27
        st.rerun()
    except AttributeError:
        # Versions antérieures utilisent l'API expérimentale
        st.experimental_rerun()

if __name__ == "__main__":
    main()