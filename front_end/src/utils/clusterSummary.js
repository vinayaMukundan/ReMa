// src/utils/clusterSummary.js

const API_BASE = 'http://127.0.0.1:5000/api';

/**
 * Fetches a cluster summary string (already formatted) for a given clusterID.
 * Returns { summary: string, error: string|null }
 */
export async function fetchClusterSummaryForCluster(clusterID) {
  if (!clusterID) {
    return { summary: '', error: 'No clusterID provided.' };
  }

  try {
    const url = `${API_BASE}/cluster-summary?clusterID=${encodeURIComponent(clusterID)}`;
    const res = await fetch(url, { method: 'GET' });

    if (!res.ok) {
      const text = await res.text().catch(() => '');
      throw new Error(`HTTP ${res.status}${text ? ` ${text}` : ''}`);
    }

    // API may return a plain string or an object with ClusterDescription
    const json = await res.json().catch(() => null);
    let raw =
      typeof json === 'string'
        ? json
        : (json && typeof json === 'object' ? (json.ClusterDescription ?? '') : '');

    const summary = formatClusterSummary(raw);
    return { summary, error: null };
  } catch (err) {
    return { summary: '', error: `Failed to load summary: ${err.message}` };
  }
}

/**
 * Formats the raw cluster summary into readable paragraphs.
 * Use \n\n for paragraph breaks; keep it pre-wrap in the UI.
 */
export function formatClusterSummary(raw) {
  if (!raw || typeof raw !== 'string') return '';

  let text = raw.trim();

  // Extract the cluster name if present: Cluster: "NAME" ...
  const m = text.match(/^Cluster:\s*"(.*?)"\s*(.*)$/s);
  if (m) {
    const name = m[1];
    const rest = m[2]?.trim() ?? '';
    text = `${name} ${rest}`;
  }

  // Normalize whitespace
  text = text.replace(/\s+/g, ' ');

  // Remove unwanted spaces before punctuation
  text = text.replace(/\s+([.,;:!?])/g, '$1');

  // Ensure a space after punctuation
  text = text.replace(/([.,;:!?])(?=[^\s"'])/g, '$1 ');

  // Add paragraph breaks before common section heads
  const breaks = [
    /↓\s*Research activity/i,
    /Covering key topics/i,
    /Key papers were published/i,
    /Prominent authors include/i,
    /The most central paper is/i
  ];
  for (const rx of breaks) {
    text = text.replace(rx, (match) => `\n\n${match}`);
  }

  // Clean up quotes spacing
  text = text.replace(/\s+"/g, ' "').replace(/"\s+/g, '" ');

  return text.trim();
}
