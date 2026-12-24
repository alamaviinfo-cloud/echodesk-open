import type { Distribution } from "~/types";

/** What the printable sheet needs from the page: words, number/date display and the organization's name. */
export interface DistributionSheetContext {
  t: (key: string, params?: Record<string, unknown>) => string;
  fmt: {
    number: (value: number) => string;
    date: (value: string | null) => string;
    money: (value: number, currency: string | null) => string;
  };
  org: string;
  recipient: string;
}

function esc(v: unknown) {
  return String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c] as string));
}

const STYLES = `
    *{font-family:Arial,Helvetica,sans-serif;color:#1e293b}
    body{margin:40px;font-size:13px}
    .head{text-align:center;border-bottom:2px solid #1e293b;padding-bottom:12px;margin-bottom:20px}
    .head h1{font-size:18px;margin:0 0 4px}
    .head h2{font-size:14px;font-weight:600;margin:0;color:#475569}
    table.info{width:100%;border-collapse:collapse;margin-bottom:20px}
    table.info td{border:1px solid #cbd5e1;padding:8px 10px;vertical-align:top}
    table.info td.k{background:#f1f5f9;font-weight:600;width:38%}
    .stmt{font-style:italic;color:#475569;margin:20px 0 32px}
    .signrow{display:flex;gap:40px;margin-top:40px}
    .sigbox{flex:1;text-align:center}
    .siglbl{font-weight:600;margin:0 0 8px}
    .sigarea{height:100px;border:1px dashed #94a3b8;border-radius:6px;display:flex;align-items:center;justify-content:center}
    .sigarea img{max-height:90px;max-width:100%}
    .signame{margin:8px 0 0;border-top:1px solid #1e293b;padding-top:6px}
    @media print{body{margin:20mm}}`;

/** The signed acknowledgment sheet of one distribution, as a whole printable HTML document (every value escaped). */
export function distributionSheetDocument(d: Distribution, { t, fmt, org, recipient }: DistributionSheetContext): string {
  const qty = `${fmt.number(d.quantity)}${d.unit ? " " + d.unit : ""}`;
  const rows: [string, string][] = [
    [t("beneficiaries.aidType"), t(`beneficiaries.aid_${d.aid_type}`)],
    [t("beneficiaries.recipient"), recipient],
    [t("beneficiaries.quantity"), qty],
    [t("beneficiaries.date"), fmt.date(d.distributed_at)],
    [t("beneficiaries.status"), t(`beneficiaries.dst_${d.status}`)],
  ];
  if (d.value) rows.push([t("beneficiaries.value"), fmt.money(d.value, d.currency_code || null)]);
  if (d.description) rows.push([t("beneficiaries.description"), d.description]);
  if (d.distributed_by_name) rows.push([t("beneficiaries.distributedBy"), d.distributed_by_name]);
  rows.push([t("beneficiaries.idVerified"), d.id_verified ? t("common.yes") : t("common.no")]);
  const body = rows.map(([k, v]) => `<tr><td class="k">${esc(k)}</td><td>${esc(v)}</td></tr>`).join("");
  const sig = d.signature_url
    ? `<img src="${esc(d.signature_url)}" alt="${esc(t("beneficiaries.signatureOf", { name: recipient }))}" />`
    : `<div class="sigblank"></div>`;
  const html = `
    <div class="head">
      <h1>${esc(org)}</h1>
      <h2>${esc(t("beneficiaries.sheetTitle"))}</h2>
    </div>
    <table class="info">${body}</table>
    <p class="stmt">${esc(t("beneficiaries.sheetStatement"))}</p>
    <div class="signrow">
      <div class="sigbox">
        <p class="siglbl">${esc(t("beneficiaries.sheetRecipientSign"))}</p>
        <div class="sigarea">${sig}</div>
        <p class="signame">${esc(recipient)}</p>
      </div>
      <div class="sigbox">
        <p class="siglbl">${esc(t("beneficiaries.sheetStaffSign"))}</p>
        <div class="sigarea"></div>
        <p class="signame">${esc(d.distributed_by_name || "")}</p>
      </div>
    </div>`;
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${esc(t("beneficiaries.sheetTitle"))}</title><style>${STYLES}</style></head><body>${html}</body></html>`;
}

/** Writes the sheet into an already opened window and prints it. */
export function printDistributionSheet(w: Window, documentHtml: string) {
  w.document.write(documentHtml);
  w.document.close();
  w.focus();
  setTimeout(() => w.print(), 350);
}
