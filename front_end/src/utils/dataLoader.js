// dataLoader.js
export class DataLoader {
  constructor(baseUrl) {
    this.baseUrl = baseUrl;
    this.cache = new Map();
  }

  /**
   * Load filtered papers by PaperIDs (POST).
   * Expects server to return rows with XCoOrd, YCoOrd, ClusterID, etc.
   */
  async loadFilteredPapersByIds(paperIDs = [], { yearStart = 2000, yearEnd = 2025 } = {}) {
    if (!Array.isArray(paperIDs) || paperIDs.length === 0) {
      throw new Error('paperIDs is required and must be a non-empty array');
    }
    const key = `filtered|${[...paperIDs].sort().join(',')}|${yearStart}-${yearEnd}`;    if (this.cache.has(key)) return this.cache.get(key);

    const url = `${this.baseUrl}/paper/filtered-papers`;
    // const minyear = yearStart;
    // const maxyear = yearEnd;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paper_ids: paperIDs,yearStart , yearEnd  })
    });
    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    const data = await res.json();
    this.cache.set(key, data);
    return data;
  }

  // Newer method (preferred)
  async load(level, { bbox = null, clusterIDs = [], yearStart = 2000, yearEnd = 2025 } = {}) {    // const cacheKey = this._key(level, bbox, clusterIDs);
    // if (this.cache.has(cacheKey)) return this.cache.get(cacheKey);
    const url = this._buildUrl(level, bbox, clusterIDs, yearStart, yearEnd);    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    const data = await res.json();

    console.log("DATA FROM API - ",data)

    // this.cache.set(cacheKey, data);
    return data;
  }

  // Backward-compat wrapper for existing components
  async loadData(level, bbox = null, clusterIds = [], yearStart = 2000, yearEnd = 2025) {
        return this.load(level, { bbox, clusterIDs: clusterIds, yearStart, yearEnd });
  }

  // NEW: full papers for a single cluster (note: endpoint string as requested)
  async loadPapersByCluster(clusterId) {
    if (clusterId == null) throw new Error('clusterId is required');
    // const key = `papers|${clusterId}`;
    // if (this.cache.has(key)) return this.cache.get(key);

    const url = `${this.baseUrl}/filter-by-clutserid?clusterID=${encodeURIComponent(clusterId)}`;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    const data = await res.json();
    // this.cache.set(key, data);
    return data;
  }

  _buildUrl(level, bbox, clusterIDs, yearStart, yearEnd) {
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

  _key(level, bbox, clusterIDs, yearStart, yearEnd) {
    const b = bbox ? bbox.join(',') : '';
    const c = clusterIDs?.length ? [...clusterIDs].sort().join(',') : '';
    return `${level}|${b}|${c}|${yearStart}-${yearEnd}`;
  }

  clearCache() {
    this.cache.clear();
  }


}
















// export class DataLoader {
//     constructor(baseUrl = 'http://127.0.0.1:5000/api') {
//       this.baseUrl = baseUrl
//       this.cache = new Map()
//     }
  
//     async loadData(level, bbox = null, clusterIds = []) {
//       const cacheKey = this.generateCacheKey(level, bbox, clusterIds)
      
//       if (this.cache.has(cacheKey)) {
//         return this.cache.get(cacheKey)
//       }
  
//       const url = this.buildUrl(level, bbox, clusterIds)
      
//       try {
//         const response = await fetch(url)
//         if (!response.ok) {
//           throw new Error(`HTTP error! status: ${response.status}`)
//         }
        
//         const data = await response.json()
//         this.cache.set(cacheKey, data)
//         return data
//       } catch (error) {
//         console.error('Failed to load data:', error)
//         throw error
//       }
//     }
  
//     buildUrl(level, bbox, clusterIds) {
//       const params = new URLSearchParams()
//       params.append('level', level.toString())
  
//       if (level === 1 && clusterIds.length > 0) {
//         params.append('clusters', JSON.stringify(clusterIds))
//       }
  
//       if (level === 2 && bbox) {
//         params.append('bbox', JSON.stringify(bbox))
//       }
  
//       return `${this.baseUrl}/coordinates?${params.toString()}`
//     }
  
//     generateCacheKey(level, bbox, clusterIds) {
//       return `${level}_${bbox ? bbox.join(',') : ''}_${clusterIds.join(',')}`
//     }
  
//     clearCache() {
//       this.cache.clear()
//     }
  
//     // // Mock data for development
//     // getMockData(level, bbox = null, clusterIds = []) {
//     //   if (level === 0) {
//     //     return this.generateMockClusters()
//     //   } else if (level === 1) {
//     //     return this.generateMockSamples(clusterIds)
//     //   } else {
//     //     return this.generateMockViewportData(bbox)
//     //   }
//     // }
  
//     // generateMockClusters() {
//     //   const clusters = []
//     //   const clusterNames = [
//     //     'Machine Learning', 'Computer Vision', 'NLP', 
//     //     'Robotics', 'Bioinformatics', 'Quantum Computing'
//     //   ]
      
//     //   for (let i = 0; i < 6; i++) {
//     //     clusters.push({
//     //       clusterId: i + 1,
//     //       name: clusterNames[i],
//     //       x: (Math.random() - 0.5) * 2,
//     //       y: (Math.random() - 0.5) * 2,
//     //       count: Math.floor(Math.random() * 50000) + 10000,
//     //       color: `#${Math.floor(Math.random() * 16777215).toString(16)}`
//     //     })
//     //   }
//     //   return clusters
//     // }
  
//     // generateMockSamples(clusterIds) {
//     //   const samples = []
//     //   const papersPerCluster = 100
      
//     //   clusterIds.forEach(clusterId => {
//     //     for (let i = 0; i < papersPerCluster; i++) {
//     //       samples.push({
//     //         paperId: `paper_${clusterId}_${i}`,
//     //         title: `Research Paper ${clusterId}-${i}`,
//     //         x: (Math.random() - 0.5) * 0.5 + (Math.random() - 0.5),
//     //         y: (Math.random() - 0.5) * 0.5 + (Math.random() - 0.5),
//     //         clusterId: clusterId,
//     //         clusterName: `Cluster ${clusterId}`
//     //       })
//     //     }
//     //   })
      
//     //   return samples
//     // }
  
//     // generateMockViewportData(bbox) {
//     //   if (!bbox) return []
      
//     //   const [x1, y1, x2, y2] = bbox
//     //   const pointCount = 2000 // Reduced for performance
      
//     //   const points = []
//     //   for (let i = 0; i < pointCount; i++) {
//     //     points.push({
//     //       paperId: `viewport_${i}`,
//     //       title: `Viewport Paper ${i}`,
//     //       x: x1 + Math.random() * (x2 - x1),
//     //       y: y1 + Math.random() * (y2 - y1),
//     //       clusterId: Math.floor(Math.random() * 6) + 1,
//     //       clusterName: `Cluster ${Math.floor(Math.random() * 6) + 1}`
//     //     })
//     //   }
      
//     //   return points
//     // }
//   }