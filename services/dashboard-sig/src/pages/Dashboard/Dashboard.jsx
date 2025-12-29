import { useState, useEffect, useCallback } from 'react';
import { MapView, Sidebar, Header, StatsBar } from '../../components';
import { parcellesService, previsionsService, visionService, irrigationService } from '../../services';
import './Dashboard.css';

function Dashboard() {
  const [parcelles, setParcelles] = useState(null);
  const [selectedParcelle, setSelectedParcelle] = useState(null);
  const [previsions, setPrevisions] = useState(null);
  const [visionResults, setVisionResults] = useState(null);
  const [irrigationData, setIrrigationData] = useState(null);
  const [filters, setFilters] = useState({});
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({ totalParcelles: 0, surfaceTotale: 0, parcellesCritiques: 0, irrigationUrgente: 0 });

  const loadParcelles = useCallback(async () => {
    try {
      setLoading(true);
      const data = await parcellesService.getGeoJSON();
      setParcelles(data);
      if (data?.features) {
        setStats({
          totalParcelles: data.features.length,
          surfaceTotale: data.features.reduce((acc, f) => acc + (f.properties?.surface || 0), 0),
          parcellesCritiques: 0, irrigationUrgente: 0
        });
      }
    } catch (e) { console.error("Erreur GeoJSON", e); }
    finally { setLoading(false); }
  }, []);

  const loadParcelleDetails = useCallback(async (pid) => {
    // Nettoyage immédiat de l'ID (enlève tout sauf les chiffres)
    const cleanId = String(pid).replace(/\D/g, '');
    console.log("🚀 Lancement du chargement pour l'ID nettoyé:", cleanId);

    try {
      // On lance les appels API
      const [vis, irrig] = await Promise.all([
        visionService.getByParcelle(cleanId).catch(() => null),
        irrigationService.getByParcelle(cleanId).catch(() => null),
      ]);

      console.log("✅ Données reçues du Backend:", { vis, irrig });

      setVisionResults(vis);
      setIrrigationData(irrig);

      // On synchronise la météo avec ce que renvoie l'irrigation (Python)
      if (irrig) {
        setPrevisions({
          temperature: irrig.temperature,
          humidite: irrig.humidite,
          vent: irrig.vent
        });
      }
    } catch (err) {
      console.error('❌ Erreur lors du chargement des détails:', err);
    }
  }, []);

  useEffect(() => { loadParcelles(); }, [loadParcelles]);

  // FIX CRITIQUE : On surveille uniquement selectedParcelle?.id
  useEffect(() => {
    const pid = selectedParcelle?.id || selectedParcelle?.sensor_id;
    if (pid) {
      loadParcelleDetails(pid);
    }
  }, [selectedParcelle?.id, selectedParcelle?.sensor_id, loadParcelleDetails]);

  const handleParcelleClick = (props) => {
    console.log("🖱️ Clic détecté sur:", props);

    // On s'assure d'extraire l'ID peu importe son nom (id ou sensor_id)
    const rawId = props.id || props.sensor_id;
    const cleanId = String(rawId).replace(/\D/g, ''); // Enlève les points ou lettres

    // On met à jour selectedParcelle en injectant l'ID propre
    setSelectedParcelle({ ...props, id: cleanId });
  };

  return (
    <div className="dashboard">
      <Header filters={filters} onFilterChange={(n, v) => setFilters(p => ({ ...p, [n]: v }))} onRefresh={() => loadParcelles()} />
      <StatsBar stats={stats} />
      <div className="dashboard-content">
        <div className="map-section">
          {loading && <div className="loading-overlay"><div className="loading-spinner"></div></div>}
          <MapView parcelles={parcelles} onParcelleClick={handleParcelleClick} selectedParcelle={selectedParcelle} />
        </div>
        <Sidebar
          selectedParcelle={selectedParcelle}
          previsions={previsions}
          visionResults={visionResults}
          irrigationData={irrigationData}
          onClose={() => setSelectedParcelle(null)}
        />
      </div>
    </div>
  );
}
export default Dashboard;