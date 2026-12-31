"use client";
import React, { useEffect, useState } from "react";
import { AdminRole, ROLE_MATRIX } from "../lib/rbac";

interface PlanEconomics {
  plan_code: string;
  price_mxn: string;
  google_play_fee_15pct_mxn: string;
  estimated_max_operating_cost_mxn: string;
  net_margin_at_100pct_quota_mxn: string;
  commercially_viable: boolean;
}

export default function CloniaAdminConsole() {
  const [activeRole, setActiveRole] = useState<AdminRole>("SUPERADMIN");
  const [economics, setEconomics] = useState<PlanEconomics[]>([]);
  const perms = ROLE_MATRIX[activeRole];

  useEffect(() => {
    const apiBase = process.env.NEXT_PUBLIC_CLONIA_API_URL || "http://localhost:8000";
    fetch(`${apiBase}/api/v1/billing/plans-economics`)
      .then((r) => r.json())
      .then(setEconomics)
      .catch(() => setEconomics([]));
  }, []);

  return (
    <main className="min-h-screen bg-[#05070D] text-white p-8 font-sans">
      <header className="flex flex-wrap items-center justify-between border-b border-slate-800 pb-6 mb-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            CLONIA AI • Consola Privada de Administración General
          </h1>
          <p className="text-sm text-[#94A3B8]">
            Principio de mínimo privilegio activo: conversaciones privadas, voces y documentos cifrados e inaccesibles.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs uppercase tracking-wider text-[#00D9FF]">Rol Auditado:</span>
          {(["SUPERADMIN", "ADMIN", "FINANZAS", "SOPORTE", "OPERADOR"] as AdminRole[]).map((role) => (
            <button
              key={role}
              onClick={() => setActiveRole(role)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                activeRole === role ? "bg-[#2979FF] text-white" : "bg-[#0B1220] text-[#94A3B8]"
              }`}
            >
              {role}
            </button>
          ))}
        </div>
      </header>

      {perms.canViewFinancialsAndMRR && (
        <section className="bg-[#0B1220] border border-slate-800 rounded-2xl p-6 mb-6">
          <h2 className="text-lg font-semibold mb-4 text-[#00D9FF]">
            Economía Unitaria Real y Control de Costos por Plan (MXN)
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-[#94A3B8] border-b border-slate-800">
                <tr>
                  <th className="py-3">Plan</th>
                  <th className="py-3 text-right">Precio MXN</th>
                  <th className="py-3 text-right">Comisión Google Play (15%)</th>
                  <th className="py-3 text-right">Costo Operativo Máx (IA+Voz+Infra)</th>
                  <th className="py-3 text-right">Margen Neto al 100% de Cuota</th>
                </tr>
              </thead>
              <tbody>
                {economics.map((p) => (
                  <tr key={p.plan_code} className="border-b border-slate-800/60">
                    <td className="py-3 font-semibold">{p.plan_code}</td>
                    <td className="py-3 text-right">${p.price_mxn}</td>
                    <td className="py-3 text-right text-amber-400">-${p.google_play_fee_15pct_mxn}</td>
                    <td className="py-3 text-right text-slate-300">-${p.estimated_max_operating_cost_mxn}</td>
                    <td className="py-3 text-right font-bold text-[#10B981]">
                      ${p.net_margin_at_100pct_quota_mxn} MXN
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
