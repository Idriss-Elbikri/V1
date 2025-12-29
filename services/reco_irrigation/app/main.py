from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
import random
import httpx
import logging

from app.database import engine, get_db
from app import models

# Configuration des logs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialisation de la base de données
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="AgroTrace - Microservice Recommandation Irrigation")

# Configuration CORS pour permettre au Dashboard de communiquer
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"status": "online", "service": "reco_irrigation"}

@app.get("/parcelle/{parcelle_id}")
async def get_irrigation_status(parcelle_id: str, db: Session = Depends(get_db)):
    """
    Endpoint principal : Récupère les données d'une parcelle et interroge Drools.
    """
    logger.info(f"🚀 Requête reçue pour la parcelle ID: {parcelle_id}")
    
    # 1. Récupération des infos de la parcelle depuis la DB
    parcelle_info = {"nom": "Inconnue", "culture": "Blé", "surface": 0}
    try:
        query = text("SELECT id, nom, culture, surface_ha FROM parcelles WHERE CAST(id AS TEXT) = :pid")
        result = db.execute(query, {"pid": parcelle_id}).mappings().first()
        if result:
            parcelle_info = dict(result)
    except Exception as e:
        logger.error(f"❌ Erreur DB: {e}")

    # 2. Simulation de données IoT (pour correspondre à votre simulateur)
    # Ces valeurs seront remplacées par TimescaleDB dans une version finale
    temp_simulee = round(random.uniform(22.0, 31.0), 1)
    hum_simulee = round(random.uniform(30.0, 60.0), 1)
    vent_simule = 12.4

    # 3. Interrogation du moteur de règles Drools (Java)
    etat_final = "Normal"
    reco_finale = "Analyse en cours..."
    
    try:
        async with httpx.AsyncClient() as client:
            # On envoie les données IoT au microservice Java agro_regles
            payload = {
                "temperature": temp_simulee,
                "humidite": hum_simulee,
                "culture": parcelle_info.get("culture", "Blé")
            }
            # Appel vers le conteneur agro_regles sur le port interne 8081
            response = await client.post(
                "http://regles-agro:8081/api/regles/analyser", 
                json=payload, 
                timeout=2.0
            )
            
            if response.status_code == 200:
                data_java = response.json()
                etat_final = data_java.get("etat", "Excellent")
                reco_finale = data_java.get("message", "Aucune action requise")
                logger.info(f"✅ Réponse Drools reçue: {etat_final}")
            else:
                logger.warning(f"⚠️ Drools a répondu avec le code {response.status_code}")
    except Exception as e:
        logger.error(f"❌ Impossible de contacter Drools: {e}")
        reco_finale = "Service de règles indisponible"

    # 4. Retour du JSON structuré attendu par le Dashboard
    return {
        "parcelle_id": parcelle_id,
        "nom": parcelle_info.get("nom"),
        "temperature": temp_simulee,
        "humidite": hum_simulee,
        "vent": vent_simule,
        "etat": etat_final,
        "recommandation": reco_finale,
        "quantite": 0 if "Aucune" in reco_finale else 15,
        "tendance": "Stable",
        "conseil_anticipatif": "Conditions météorologiques optimales pour la culture."
    }

@app.get("/geojson")
async def get_parcelles_geojson(db: Session = Depends(get_db)):
    """Renvoie les parcelles au format GeoJSON pour la carte Leaflet."""
    try:
        # On utilise ST_AsGeoJSON de PostGIS pour transformer la géométrie
        query = text("""
            SELECT jsonb_build_object(
                'type',     'FeatureCollection',
                'features', jsonb_agg(feature)
            )
            FROM (
              SELECT jsonb_build_object(
                'type',       'Feature',
                'id',         id,
                'geometry',   ST_AsGeoJSON(geom)::jsonb,
                'properties', to_jsonb(inputs) - 'geom'
              ) AS feature
              FROM (SELECT * FROM parcelles) inputs
            ) features;
        """)
        result = db.execute(query).scalar()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))