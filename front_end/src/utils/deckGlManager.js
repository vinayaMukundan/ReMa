import { ScatterplotLayer } from '@deck.gl/layers';
import { Deck, OrthographicView,OrthographicController, COORDINATE_SYSTEM } from '@deck.gl/core';


// same helpers (HSL) for consistency
function fnv1a(str){let h=2166136261>>>0;for(let i=0;i<str.length;i++){h^=str.charCodeAt(i);h=Math.imul(h,16777619);}return h>>>0;}
function hslToRgb(h,s,l){s=Math.max(0,Math.min(1,s));l=Math.max(0,Math.min(1,l));const c=(1-Math.abs(2*l-1))*s;const hh=(h%360)/60;const x=c*(1-Math.abs((hh%2)-1));let r=0,g=0,b=0;
if(0<=hh&&hh<1)[r,g,b]=[c,x,0];else if(1<=hh&&hh<2)[r,g,b]=[x,c,0];else if(2<=hh&&hh<3)[r,g,b]=[0,c,x];else if(3<=hh&&hh<4)[r,g,b]=[0,x,c];else if(4<=hh&&hh<5)[r,g,b]=[x,0,c];else [r,g,b]=[c,0,x];
const m=l-c/2; r=r+m; g=g+m; b=b+m; return [Math.round(r*255),Math.round(g*255),Math.round(b*255)]; }
function colorForClusterId(clusterId){ const h=fnv1a(String(clusterId??''))%360; const [r,g,b]=hslToRgb(h,0.65,0.52); return `rgb(${r},${g},${b})`; }

export class DeckGlManager {
  constructor(container) {
    this.container = container;
    this.deck = null;
    this.layers = [];
    this.data = [];
    this.initializeDeckGl();
  }

  initializeDeckGl() {
    this.deck = new Deck({
      canvas: this.createCanvas(),
      views: [new OrthographicView({id: 'main'})],
      controller: false,
      // controller:{ type: OrthographicController, scrollZoom: true, dragPan: true },
      initialViewState: { target: [0, 0, 0], zoom: 0 },
      layers: this.layers
    });
  }


  createCanvas() {
    const canvas = document.createElement('canvas');
    canvas.style.width = '100%';
    canvas.style.height = '100%';
    canvas.style.display = 'block';
    this.container.appendChild(canvas);
    return canvas;
  }

  updateData(newData) {
    this.data = this.transformData(newData);
    this.updateLayers();
  }

  transformData(apiData) {
    if (!apiData || !apiData.length) return [];
    return apiData.map(item => ({
      id: item.ClusterID,
      x: item.XCoOrd,
      y: item.YCoOrd,
      count: item.PAPER_COUNT,
      name: item.GeneratedName,
      clusterId: item.ClusterID,                       // always keep for color
      color: colorForClusterId(item.ClusterID),
      original: item
    }));
  }

  updateLayers() {
    if (!this.data.length) {
      this.layers = [];
      this.deck.setProps({ layers: this.layers });
      return;
    }

    const newLayer = new ScatterplotLayer({
      id: 'clusters-layer',
      data: this.data,
      coordinateSystem: COORDINATE_SYSTEM.CARTESIAN,
      coordinateOrigin: [0, 0, 0],
      getPosition: d => [d.x, d.y, 0],
      getRadius: d => Math.sqrt(d.count) * 2,
      // modelMatrix: this._modelMatrixForCurrentAspect?.() || undefined,
      getFillColor: d => {
        // convert rgb(...) to [r,g,b,255]
        const m = /rgb\((\d+),(\d+),(\d+)\)/.exec(d.color);
        return m ? [Number(m[1]), Number(m[2]), Number(m[3]), 230] : [200,200,200,230];
      },
      getLineColor: [0, 0, 0],
      getLineWidth: 1,
      opacity: 0.9,
      stroked: true,
      filled: true,
      radiusMinPixels: 2,
      radiusMaxPixels: 60,
      pickable: true,
      autoHighlight: false,
      onClick: (info) => this.handlePointClick(info),
      onHover: (info) => this.handlePointHover(info)
    });

    this.layers = [newLayer];
    this.deck.setProps({ layers: this.layers });
  }

  handlePointClick(info) {
    if (info.object) {
      const event = new CustomEvent('cluster-click', {
        detail: {
          cluster: info.object.original,
          x: info.object.x,
          y: info.object.y,
          count: info.object.count
        }
      });
      this.container.dispatchEvent(event);
    }
  }

  handlePointHover(info) {
    this.container.style.cursor = info.object ? 'pointer' : 'default';
  }
  destroy() { if (this.deck) this.deck.finalize(); }
}