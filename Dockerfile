# Point de départ : l'image officielle d'Airflow
FROM apache/airflow:3.4.0

# Copie de la liste des bibliothèques du projet dans l'image
COPY requirements.txt .

# Installation des bibliothèques, en gardant la version d'Airflow intacte
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r requirements.txt