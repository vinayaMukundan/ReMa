export class DataLoader {
  constructor(baseUrl) {
    this.baseUrl = baseUrl;
  }

  async loadFilteredPapersByIds(paperIDs = [], { yearStart = 2000, yearEnd = 2025 } = {}) {
    if (!Array.isArray(paperIDs) || paperIDs.length === 0) {
      paperIDs = ['NULL_PAPER_ID'] //forcefully return NULL result 
    }
    const url = `${this.baseUrl}/paper/filtered-papers`;
    
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paper_ids: paperIDs,yearStart , yearEnd  })
    });

    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    const data = await res.json();
    return data;
  }

  async load(level, { bbox = null, clusterIDs = [], yearStart = 2000, yearEnd = 2025 } = {}) {   
    const url = this.buildUrl(level, bbox, clusterIDs, yearStart, yearEnd);    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    const data = await res.json();
    return data;
  }

  //build url here
  buildUrl(level, bbox, clusterIDs, yearStart, yearEnd) {
    const params = new URLSearchParams();
    params.append('level', String(level));

    if (level === 1 && clusterIDs?.length) {
      // NOTE: API spec uses clusterIDs as comma-separated (not JSON)
      params.append('clusterIDs', clusterIDs.join(','));
    }

    if (level === 2 && bbox && bbox.length === 4) {
      // API spec: bbox=minX,minY,maxX,maxY (not JSON)
      params.append('bbox', bbox.join(','));
    }
    params.append('minyear', String(yearStart));
    params.append('maxyear', String(yearEnd));
    return `${this.baseUrl}/coordinates?${params.toString()}`;
  }
}