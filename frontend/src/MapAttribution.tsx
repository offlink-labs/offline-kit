export default function MapAttribution({regional}: {regional?: string}) {
  return <div className="map-attribution map-visible-attribution" role="group" aria-label="Map attribution">
    <div>
      © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>
      {' · '}<a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noreferrer">ODbL 1.0</a>
      {' · '}<a href="https://protomaps.com" target="_blank" rel="noreferrer">Protomaps</a> · Natural Earth
    </div>
    <div>
      Worldwide landcover · © ESA WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium.
      {' '}<a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a>
    </div>
    <details>
      <summary>How the worldwide landcover was adapted</summary>
      <a href="https://doi.org/10.5281/zenodo.5571936" target="_blank" rel="noreferrer">WorldCover 2020 v100</a>
      {' '}was vectorized by Daylight Map Distribution. Protomaps remapped classes, simplified polygons and generated vector tiles.
      Offline Kit extracted zooms 0–5. Attribution links require internet.
    </details>
    {regional && <div>Regional data · {regional}</div>}
  </div>;
}
