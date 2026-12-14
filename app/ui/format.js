/* Formatting primitives for the registry dashboard. */
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fnum = (v, d = 2) => (v === null || v === undefined || Number.isNaN(Number(v)) ? "—" : Number(v).toLocaleString("en-US", { maximumFractionDigits: d, useGrouping: true }));
const fint = (v) => (v === null || v === undefined ? "—" : Math.round(Number(v)).toLocaleString("en-US", { useGrouping: true }));
const fpct = (v, d = 1) => (v === null || v === undefined ? "—" : `${Number((Number(v) * 100).toFixed(d))}%`);
const fsigned = (v, d = 2) => (v === null || v === undefined ? "—" : `${Number(v) >= 0 ? "+" : ""}${Number(Number(v).toFixed(d))}`);
